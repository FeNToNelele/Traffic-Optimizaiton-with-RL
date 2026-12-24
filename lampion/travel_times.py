"""Check the simulated travel times against TomTom's typical ones, with as few requests as possible.

One request holds a whole tour: a chain of drives from one edge of town to another, with a stop every few hundred
metres. TomTom answers with the time between every two stops, for a normal Tuesday (from past traffic, so it does not
matter when you ask). Every answer is kept, so nothing is ever asked twice.

    python -m lampion.travel_times eger           shows the tours and the number of requests, sends nothing
    python -m lampion.travel_times eger --send 9  asks at most 9 things that are not in data/traffic/ yet, then compares

Needs outputs/<name>/ from lampion.demand and lampion.optimize, and TOMTOM_API_KEY in .env.
TomTom is only a check here: nothing in the traffic estimate is calculated from it.
"""

import argparse
import json
import math
import os
import statistics
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import sumolib

from lampion import simulate
from lampion.osm_import import ROOT
from lampion.traffic import get_json, load_env

DEPART = {"morning": "07:10:00", "midday": "12:00:00", "afternoon": "15:40:00"}
# A normal weekday, compared to the official design hour (about the 30th-50th busiest of the year at Eger's two stations
# that count all year; a normal peak has 87-92% of it).
NORMAL_DAY = {"morning": 0.9, "midday": 1.0, "afternoon": 0.9}
TOURS = 3  # requests per hour of the day
TOUR_S = 2100  # length of a tour on empty roads, so that it still ends within the hour in traffic
STOP_M = 400  # distance between stops
MAX_STOPS = 150  # TomTom's limit
MAX_LENGTH_ERROR = 0.1  # if TomTom's way is longer or shorter than ours, it took other streets


# ---------- Which way to drive ----------

def drives(routes, net, gates):
    """{(from gate, to gate): edges}: the busiest route between every two edges of town, inside the simulated network."""
    best = {}
    for w, r in routes:
        a, b = gates.get(r[0]), gates.get(r[-1])
        if a and b and a != b and w > best.get((a, b), (0,))[0]:
            pieces = [p for _, _, p in simulate.cut_routes([(1, r)], net)]
            if pieces:
                best[a, b] = w, max(pieces, key=len)
    return {k: p for k, (_, p) in best.items()}


def plan_tours(options, cars, net):
    """Chains of drives that together see as much traffic (cars x metres) as possible."""
    seen, tours = set(), []

    def gain(path):
        return sum(cars[e] * net.getEdge(e).getLength() for e in path if e not in seen)

    def seconds(path):
        return sum(net.getEdge(e).getLength() / net.getEdge(e).getSpeed() for e in path)

    for _ in range(TOURS):
        tour, left, at = [], TOUR_S, None
        while True:
            fits = [k for k, p in options.items() if at in (None, k[0]) and seconds(p) <= left and gain(p) > 0]
            if not fits:
                break
            k = max(fits, key=lambda k: gain(options[k]) / seconds(options[k]))
            tour.append(options[k])
            seen.update(options[k])
            left -= seconds(options[k])
            at = k[1]
        if tour:
            tours.append(tour)
    return tours


def stops(tour, net):
    """[(drive number, position in the drive)]: the middle of an edge, about every STOP_M metres."""
    out = []
    for n, path in enumerate(tour):
        since = STOP_M
        for i, e in enumerate(path):
            length = net.getEdge(e).getLength()
            # Long enough to be clearly on this street and not on the junction.
            if since + length / 2 >= STOP_M and length >= 30 or i == len(path) - 1:
                out.append((n, i))
                since = -length / 2
            since += length
    return out


def place(edge, net):
    x, y = sumolib.geomhelper.positionAtShapeOffset(edge.getShape(), edge.getLength() / 2)
    lon, lat = net.convertXY2LonLat(x, y)
    return f"{lat:.5f},{lon:.5f}"


# ---------- TomTom: one request per tour and hour ----------

def ask(places, depart, key):
    query = urllib.parse.urlencode({"key": key, "departAt": depart, "computeTravelTimeFor": "all",
                                    "routeRepresentation": "summaryOnly", "travelMode": "car"})
    data = get_json(f"https://api.tomtom.com/routing/1/calculateRoute/{':'.join(places)}/json?{query}")
    return [leg["summary"] for leg in data["routes"][0]["legs"]]


# ---------- The same way in the simulation ----------

def simulated_times(net_file, cars_file, plans_file, folder):
    """{edge: average seconds} after the warm-up."""
    import sumo

    out, wish = folder / f"{cars_file.name}.edges.xml", folder / f"{cars_file.name}.edges.add.xml"
    wish.write_text(f'<additional><edgeData id="t" file="{out.name}" begin="{simulate.WARM_UP_S}"/></additional>', encoding="utf-8")
    extra = f"{plans_file},{wish}"
    subprocess.run([str(Path(sumo.SUMO_HOME) / "bin" / "sumo"), "-n", str(net_file), "-r", str(cars_file), "-a", extra,
                    "--no-step-log", "--no-warnings", "--time-to-teleport", "300", "--collision.action", "none",
                    "--end", str(simulate.WARM_UP_S + simulate.MEASURED_S)], check=True, capture_output=True)
    return {e.get("id"): float(e.get("traveltime")) for e in ET.parse(out).getroot().iter("edge") if e.get("traveltime")}


def leg_sum(path, i, j, value):
    """From the middle of edge i to the middle of edge j."""
    return value(path[i]) / 2 + sum(map(value, path[i + 1:j])) + value(path[j]) / 2


def inside_junctions(path, i, j, net):
    """Metres between the streets: SUMO does not count the way across a junction as part of a street."""
    edges = [net.getEdge(e) for e in path[i:j + 1]]
    return sum(math.dist(a.getShape()[-1], b.getShape()[0]) for a, b in zip(edges, edges[1:]))


def main():
    parser = argparse.ArgumentParser(description="Compare simulated travel times with TomTom's typical ones.")
    parser.add_argument("name", help="folder name under maps/")
    parser.add_argument("--send", type=int, default=0, metavar="N", help="really send at most N requests")
    args = parser.parse_args()

    outputs, folder = ROOT / "outputs" / args.name, ROOT / "outputs" / args.name / "signals"
    net_file = folder / "signals.net.xml"
    net = sumolib.net.readNet(str(net_file))
    stations = json.loads((ROOT / "maps" / args.name / "count_edges.json").read_text(encoding="utf-8"))
    gates = {e: s for s, v in stations.items() if v["gate"] for e in v["edges"]}
    routes = {h: simulate.load_routes(outputs, h) for h in DEPART}
    everything = [r for h in DEPART for r in routes[h]]
    cars = simulate.street_flows(everything)[0]

    # The tours are kept too: a new traffic estimate must not cause new requests.
    store = ROOT / "data" / "traffic" / "travel_times" / args.name
    tours_file = store / "tours.json"
    tours = json.loads(tours_file.read_text()) if tours_file.exists() else plan_tours(drives(everything, net, gates), cars, net)

    def metres(e):
        return net.getEdge(e).getLength()

    all_m = sum(cars[e.getID()] * e.getLength() for e in net.getEdges())
    seen = {e for tour in tours for path in tour for e in path}
    print(f"{len(tours)} tours see {sum(map(metres, seen)) / 1000:.0f} km of road and "
          f"{100 * sum(cars[e] * metres(e) for e in seen) / all_m:.0f}% of the simulated traffic")
    tuesday = date.today() + timedelta(days=14)
    while tuesday.weekday() != 1:
        tuesday += timedelta(days=1)

    legs, missing = [], []
    for n, tour in enumerate(tours):
        points = stops(tour, net)
        if len(points) > MAX_STOPS:
            raise SystemExit(f"tour {n} has {len(points)} stops, TomTom allows {MAX_STOPS}")
        for hour, clock in DEPART.items():
            file = store / f"{hour}_{n}.json"
            if not file.exists():
                missing.append((file, [place(net.getEdge(tour[d][i]), net) for d, i in points], f"{tuesday}T{clock}"))
            legs += [(hour, file, k, tour[d], i, j) for k, ((d, i), (d2, j)) in enumerate(zip(points, points[1:])) if d == d2]
        print(f"   tour {n}: {len(tour)} drives, {len(points)} stops")
    print(f"{len(missing)} requests needed")
    if missing and args.send:
        load_env()
        store.mkdir(parents=True, exist_ok=True)
        tours_file.write_text(json.dumps(tours))
        for file, places, depart in missing[:args.send]:  # stops at the first error, so a mistake costs one request
            file.write_text(json.dumps(ask(places, depart, os.environ["TOMTOM_API_KEY"])))
            print("   saved", file.name)
    if len(missing) > args.send:
        return

    answers = {f: json.loads(f.read_text()) for f in {leg[1] for leg in legs}}
    heavy = json.loads((ROOT / "maps" / args.name / "heavy_shares.json").read_text(encoding="utf-8"))
    for h in DEPART:
        pieces = [(w * NORMAL_DAY[h], t, p) for w, t, p in simulate.cut_routes(routes[h], net)]
        simulate.write_cars(pieces, 101, folder / f"normal_{h}.rou.xml", simulate.heavy_mix(routes[h], net, heavy))
    # With our plans: the real ones are unknown, and SUMO's guesses jam streets that flow in reality.
    with ThreadPoolExecutor() as pool:
        ours = dict(zip(DEPART, pool.map(lambda h: simulated_times(net_file, folder / f"normal_{h}.rou.xml", folder / f"plans_{h}.add.xml", folder),
                                         DEPART)))
    print(f"\n{'':<11}{'stretches':>10}{'km/h empty road':>22}{'km/h in traffic':>22}{'typical error':>15}{'within 25%':>12}")
    print(f"{'':<21}{'ours / TomTom':>22}{'ours / TomTom':>22}")
    streets = {}
    for hour in DEPART:
        rows = []
        for h, file, k, path, i, j in legs:
            across = inside_junctions(path, i, j, net)
            real, m = answers[file][k], leg_sum(path, i, j, metres) + across
            if h != hour or abs(real["lengthInMeters"] / m - 1) > MAX_LENGTH_ERROR:
                continue
            across /= net.getEdge(path[i]).getSpeed()
            empty = across + leg_sum(path, i, j, lambda e: metres(e) / net.getEdge(e).getSpeed())
            sim = across + leg_sum(path, i, j, lambda e: ours[hour].get(e, metres(e) / net.getEdge(e).getSpeed()))
            rows.append((m, empty, real["noTrafficTravelTimeInSeconds"], sim, real["historicTrafficTravelTimeInSeconds"]))
            longest = Counter()
            for e in path[i:j + 1]:
                longest[net.getEdge(e).getName() or "unnamed road"] += metres(e)
            total = streets.setdefault(longest.most_common(1)[0][0], {}).setdefault(hour, [0, 0, 0])
            for x, v in enumerate((m, sim, rows[-1][-1])):
                total[x] += v
        total = [sum(c) for c in zip(*rows)]
        errors = [abs(r[3] / r[4] - 1) for r in rows]
        speed = [3.6 * total[0] / t for t in total[1:]]
        print(f"{hour:<11}{len(rows):>10}{speed[0]:>13.0f} / {speed[1]:<6.0f}{speed[2]:>13.0f} / {speed[3]:<6.0f}"
              f"{100 * statistics.median(errors):>14.0f}%{100 * sum(e <= 0.25 for e in errors) / len(errors):>11.0f}%")

    print(f"\n{'km/h, ours / TomTom':<34}" + "".join(f"{h:>14}" for h in DEPART))
    for name, by_hour in sorted(streets.items(), key=lambda s: -max(v[0] for v in s[1].values())):
        print(f"{name:<34}" + "".join(f"{3.6 * m / s:>8.0f} / {3.6 * m / t:<3.0f}" if m else " " * 14
                                             for m, s, t in (by_hour.get(h, (0, 0, 0)) for h in DEPART)))


if __name__ == "__main__":
    main()
