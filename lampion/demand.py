"""Estimate car traffic on every street of a town, for one hour of the day.

1. Homes: residents of each census grid cell are spread over its homes by floor area.
2. Destinations: workplaces, schools, shops and services from OpenStreetMap.
3. Trips: how many people drive where depends on the hour (TRIPS_PER_100_RESIDENTS).
   Nearer destinations are more likely, and very short trips are walked.
4. Outside traffic enters and leaves at the gates (count stations at the edge of town).
5. Routes: streets get slower as they fill up. In each round some drivers switch to the
   route that is fastest at that moment, until hardly anyone gains by switching.
6. Fit: route volumes are scaled until they match the official counts.

    python -m lampion.demand eger --population grid_population.xlsx --counts counts.pdf --hour morning

Needs maps/<name>/ from lampion.osm_import --pbf, and maps/<name>/count_edges.json:
{station code: {"edges": [both directions], "gate": true if at the edge of town}}.
List the entering edge of a gate first. lampion.stations writes this file for any Hungarian town,
with the count itself as "vehicles".
"""

import argparse
import json
import math
import random
import re
import statistics
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import openpyxl
import numpy as np
import sumolib
from pyproj import Transformer
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from lampion.counts import parse, pdf_text

ROOT = Path(__file__).resolve().parent.parent

# ASSUMPTIONS, not measurements. The overall trip level, DISTANCE_SCALE, THROUGH, LIGHT_DELAY and
# MISJUDGEMENT were tuned for the morning on the counts of 10 Hungarian towns and checked on 10 others.
# Car trips in the hour per 100 residents, by purpose.
TRIPS_PER_100_RESIDENTS = {
    "morning": {("home", "work"): 8.1, ("home", "school"): 2.7, ("school", "work"): 1.8, ("home", "shop"): 0.9},
    "midday": {("home", "shop"): 2.7, ("shop", "home"): 2.7, ("work", "shop"): 0.9, ("home", "work"): 0.9, ("work", "home"): 0.9},
    "afternoon": {("work", "home"): 6.3, ("work", "shop"): 1.8, ("shop", "home"): 3.6, ("home", "shop"): 1.8, ("school", "home"): 0.9},
}
# The official hourly counts are for the peak; traffic in this hour compared to it.
SHARE_OF_PEAK = {"morning": 1.0, "midday": 0.7, "afternoon": 1.0}
# At a count station the quieter direction carries at least this share of the traffic.
MIN_DIRECTION_SHARE = 0.35
# Share of the gate traffic that enters the town in the hour; the rest leaves.
GATE_INBOUND = {"morning": 0.6, "midday": 0.5, "afternoon": 0.4}
# Share of entering traffic that only passes through to another gate.
THROUGH = 0.4
# A destination this much farther (m) is about a third as attractive.
DISTANCE_SCALE = {"work": 2100, "school": 1050, "shop": 1400, "home": 2100}
# Trips of this length (m) are walked by about a third of people, shorter ones by more.
WALK_SCALE = 1000

# Vehicles per hour one lane can carry, and seconds a "difficult" junction costs.
LANE_CAPACITY = {"motorway": 1900, "trunk": 1800, "primary": 1400, "secondary": 1200, "tertiary": 900}
SMALL_STREET_CAPACITY = 500
# Real speed on an empty street compared to the limit: parked cars, crossings, narrow lanes.
REAL_SPEED = {"primary": 0.9, "secondary": 0.8, "tertiary": 0.7}
SMALL_STREET_SPEED = 25 / 3.6  # m/s
GREEN_SHARE = 0.5  # part of the time an approach has green at a traffic light
LIGHT_DELAY, GIVE_WAY_DELAY, U_TURN_DELAY = 8, 5, 60

HOME_BUILDINGS = {"apartments", "house", "detached", "residential", "terrace", "semidetached_house", "dormitory"}
NOT_A_PLACE = {"garage", "garages", "shed", "roof", "carport", "hut", "ruins", "church", "chapel", "service", "farm_auxiliary"}
# Floor area (m2) per person who travels to work in the peak. Factories have few people per
# m2, and with shift work about half of them travel at other times.
FLOOR_PER_WORKER = {"industrial": 200, "warehouse": 300, "retail": 60, "commercial": 40}
OTHER_FLOOR_PER_WORKER = 40
# Drivers misjudge the travel time of a street by about this much (standard deviation).
MISJUDGEMENT = 0.4
WORK_LANDUSE = {"industrial", "commercial", "retail"}
SCHOOLS = {"school", "kindergarten", "college", "university"}
SERVICES = {"hospital", "clinic", "doctors", "townhall", "courthouse", "theatre", "cinema", "restaurant",
            "marketplace", "bank", "pharmacy"}
BIG_SHOPS = {"supermarket", "mall", "doityourself", "department_store"}


# ---------- Places ----------

def polygon_area(p):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1]))) / 2


def centre(p):
    return sum(x for x, _ in p) / len(p), sum(y for _, y in p) / len(p)


def read_places(osm_file, net):
    """{"home" | "work" | "school" | "shop": [(x, y, size), ...]} in network coordinates."""
    nodes, areas, points = {}, [], []
    for _, e in ET.iterparse(osm_file):
        if e.tag not in ("node", "way"):
            continue
        tags = {t.get("k"): t.get("v") for t in e.findall("tag")}
        if e.tag == "node":
            nodes[e.get("id")] = net.convertLonLat2XY(float(e.get("lon")), float(e.get("lat")))
            if tags:
                points.append((nodes[e.get("id")], tags))
        elif "highway" not in tags:
            shape = [nodes[n.get("ref")] for n in e.findall("nd") if n.get("ref") in nodes]
            if len(shape) > 2:
                areas.append((shape, tags))
        e.clear()

    work_zones = [(s, t["landuse"]) for s, t in areas if t.get("landuse") in WORK_LANDUSE]
    boxes = [(min(x for x, _ in s), min(y for _, y in s), max(x for x, _ in s), max(y for _, y in s), s, use)
             for s, use in work_zones]
    places = defaultdict(list)

    def add_facility(xy, tags):
        if tags.get("amenity") in SCHOOLS:
            places["school"].append((*xy, 1))
        elif "shop" in tags or tags.get("amenity") in SERVICES:
            places["shop"].append((*xy, 10 if tags.get("shop") in BIG_SHOPS else 1))

    for xy, tags in points:
        add_facility(xy, tags)
        if "shop" in tags or "office" in tags or tags.get("amenity") in SERVICES:
            places["work"].append((*xy, 3))  # a small workplace inside some building
    for shape, tags in areas:
        x, y = centre(shape)
        add_facility((x, y), tags)
        kind = tags.get("building")
        if not kind or kind in NOT_A_PLACE:
            continue
        levels = re.match(r"\d+", tags.get("building:levels", ""))
        floor = polygon_area(shape) * (int(levels[0]) if levels else 4 if kind == "apartments" else 1)
        if floor < 40:
            continue
        zone = next((use for a, b, c, d, s, use in boxes
                     if a <= x <= c and b <= y <= d and sumolib.geomhelper.isWithin((x, y), s)), None)
        facility = any(k in tags for k in ("amenity", "shop", "office"))
        if kind in HOME_BUILDINGS or (kind == "yes" and not zone and not facility):
            places["home"].append((x, y, floor))
        else:
            use = kind if kind in FLOOR_PER_WORKER else zone
            places["work"].append((x, y, floor / FLOOR_PER_WORKER.get(use, OTHER_FLOOR_PER_WORKER)))
    return places


def spread_residents(homes, population_xlsx, net):
    """Replace the floor area of each home by its share of the census cell's residents."""
    to_grid = Transformer.from_crs(4326, 3035, always_xy=True)
    cells = defaultdict(list)
    for x, y, floor in homes:
        east, north = to_grid.transform(*net.convertXY2LonLat(x, y))
        cells[f"1kmN{int(north // 1000)}E{int(east // 1000)}"].append((x, y, floor))
    residents = dict(openpyxl.load_workbook(population_xlsx, read_only=True).active.iter_rows(min_row=2, values_only=True))
    out = []
    for cell, members in cells.items():
        total = sum(f for _, _, f in members)
        out += [(x, y, residents.get(cell, 0) * f / total) for x, y, f in members]
    return out


# ---------- Trips ----------

def connected_edges(net, start, gates=()):
    """Edges that can be reached from `start` and back without passing a gate.

    What lies behind a gate, like a neighbouring village, is already part of its count.
    """
    def reach(step):
        seen, todo = {start}, [start]
        while todo:
            for e in step(todo.pop()):
                if e not in seen and e.allows("passenger") and e.getID() not in gates:
                    seen.add(e)
                    todo.append(e)
        return seen
    return {e.getID() for e in reach(lambda e: e.getOutgoing()) & reach(lambda e: e.getIncoming())}


def attach_to_edges(places, net, usable):
    """Sum the places onto their nearest usable street: {kind: {edge id: size}}."""
    out = {}
    for kind, items in places.items():
        out[kind] = defaultdict(float)
        for x, y, size in items:
            near = [(d, e.getID()) for e, d in net.getNeighboringEdges(x, y, 200) if e.getID() in usable]
            if near:
                out[kind][min(near)[1]] += size
    return out


def pick_destination(origin, targets, scale, middle, rng):
    """Bigger and nearer is likelier; the walking share is taken off the short trips."""
    x, y = middle[origin]
    weights = []
    for edge, size in targets:
        d = math.dist((x, y), middle[edge])
        weights.append(size * math.exp(-d / scale) * (1 - math.exp(-d / WALK_SCALE)))
    return rng.choices(targets, weights)[0][0] if sum(weights) > 0 else None


def make_trips(sizes, gates, hour, middle, rng):
    """[(from edge, to edge)]; gates = {(entering edge, leaving edge): vehicles per hour}."""
    residents = sum(sizes["home"].values())
    trips = []

    def add(origins, targets, scale, n):
        origins, targets = list(origins.items()), list(targets.items())
        for origin, _ in rng.choices(origins, [s for _, s in origins], k=round(n)):
            dest = pick_destination(origin, targets, scale, middle, rng)
            if dest and dest != origin:
                trips.append((origin, dest))

    for (a, b), per_100 in TRIPS_PER_100_RESIDENTS[hour].items():
        add(sizes[a], sizes[b], DISTANCE_SCALE[b], residents * per_100 / 100)

    # Commuters come for work in the morning and go home in the afternoon.
    inside = sizes["work"] if hour != "afternoon" else sizes["home"]
    leaving_from = sizes["home"] if hour != "afternoon" else sizes["work"]
    for (enter, leave), volume in gates.items():
        inbound = volume * GATE_INBOUND[hour]
        others = {out: v for (_, out), v in gates.items() if out != leave}
        add({enter: 1}, others, math.inf, inbound * THROUGH)
        # Through traffic also uses this gate to leave, so only the rest starts in town.
        add({enter: 1}, inside, math.inf, inbound * (1 - THROUGH))
        outbound = volume - inbound
        add(leaving_from, {leave: 1}, math.inf, outbound - inbound * THROUGH)
    return trips


def find_routes(trips, net, rounds, rng):
    """Let drivers look for faster routes until the traffic settles.

    Returns the route of each trip as a list of edge ids, and the gap: how much longer (%)
    the drivers' routes take on average than the fastest ones available to them.
    """
    edges = [e for e in net.getEdges() if e.allows("passenger")]
    index = {e.getID(): i for i, e in enumerate(edges)}
    free_time, capacity = np.zeros(len(edges)), np.zeros(len(edges))
    a, b, delay = [], [], []
    for i, e in enumerate(edges):
        road = e.getType().split(".")[1].split("_")[0] if "." in e.getType() else ""
        lit = e.getToNode().getType().startswith("traffic_light")
        speed = e.getSpeed() * REAL_SPEED.get(road, 1) if road in LANE_CAPACITY else min(e.getSpeed(), SMALL_STREET_SPEED)
        free_time[i] = e.getLength() / speed
        capacity[i] = e.getLaneNumber() * LANE_CAPACITY.get(road, SMALL_STREET_CAPACITY) * (GREEN_SHARE if lit else 1)
        for target, connections in e.getOutgoing().items():
            if target.getID() in index:
                c = connections[0]
                a.append(i)
                b.append(index[target.getID()])
                delay.append(U_TURN_DELAY if c.getDirection() == "t" else LIGHT_DELAY if lit
                             else GIVE_WAY_DELAY if c.getState() in "m=sw" else 0)
    a, b, delay = np.array(a), np.array(b), np.array(delay, dtype=float)

    origins = sorted({index[o] for o, _ in trips})
    row = {o: k for k, o in enumerate(origins)}
    pairs = [(row[index[o]], index[d]) for o, d in trips]
    routes = [None] * len(trips)
    gap = 0
    judge = np.random.default_rng(rng.randrange(2**32))
    for n in range(rounds + 1):
        flow = np.bincount([i for r in routes if r for i in r], minlength=len(edges))
        time = free_time * (1 + 0.15 * (flow / capacity) ** 4)  # the usual "BPR" congestion curve
        if n < rounds:  # the last round only measures the gap, with the true times
            time = time * judge.lognormal(0, MISJUDGEMENT, len(edges))
        # Moving from edge a to edge b costs the junction delay plus driving along b.
        cost, previous = dijkstra(csr_matrix((time[b] + delay, (a, b)), shape=(len(edges),) * 2),
                                  indices=origins, return_predecessors=True)
        if n:
            step = dict(zip(zip(a.tolist(), b.tolist()), (time[b] + delay).tolist()))
            now = sum(step[x] for r in routes if r for x in zip(r, r[1:]))
            best = sum(cost[o, d] for (o, d), r in zip(pairs, routes) if r)
            gap = 100 * (now / best - 1)
        if n == rounds:
            break
        for k, (o, d) in enumerate(pairs):
            # Everybody in the first round, then a half, a third, a quarter... reconsider.
            if rng.random() < 1 / (n + 1) and np.isfinite(cost[o, d]):
                route = [d]
                while route[-1] != origins[o]:
                    route.append(int(previous[o, route[-1]]))
                routes[k] = route[::-1]
    return [[edges[i].getID() for i in r] for r in routes if r], gap


# ---------- Fit to the counts ----------

def fit(routes, targets, rounds=60):
    """Weight per route so that the traffic over each station matches its count.

    targets = {station: ((edge, opposite edge), vehicles per hour)}. The counts are for both
    directions together; the split comes from the trips, within MIN_DIRECTION_SHARE.
    """
    weights = [1.0] * len(routes)
    crossing = {s: [[i for i, r in enumerate(routes) if e in r] for e in edges] for s, (edges, _) in targets.items()}
    for _ in range(rounds):
        for s, (_, count) in targets.items():
            there, back = [sum(weights[i] for i in side) for side in crossing[s]]
            if not there + back:
                continue
            share = min(1 - MIN_DIRECTION_SHARE, max(MIN_DIRECTION_SHARE, there / (there + back)))
            for side, now, wanted in zip(crossing[s], (there, back), (count * share, count * (1 - share))):
                for i in side:
                    # Limits stop a few routes from carrying all of the correction.
                    weights[i] = min(5.0, max(0.2, weights[i] * wanted / now))
    return weights


def volume(routes, weights, edges):
    return sum(w for r, w in zip(routes, weights) if any(e in r for e in edges))


def main():
    parser = argparse.ArgumentParser(description="Estimate the traffic of every street for one hour.")
    parser.add_argument("name", help="folder name under maps/")
    parser.add_argument("--population", type=Path, required=True, help="KSH 1 km census grid (xlsx)")
    parser.add_argument("--counts", type=Path, required=True, help="Magyar Közút yearly counts (pdf)")
    parser.add_argument("--hour", choices=TRIPS_PER_100_RESIDENTS, default="morning")
    parser.add_argument("--rounds", type=int, default=20, help="route choice rounds")
    args = parser.parse_args()

    map_dir = ROOT / "maps" / args.name
    net = sumolib.net.readNet(str(map_dir / "map.net.xml"))
    rng = random.Random(1)

    stations = json.loads((map_dir / "count_edges.json").read_text(encoding="utf-8"))
    counted = parse(pdf_text(args.counts))
    targets = {s: (v["edges"], (v.get("vehicles") or counted[s][0]["design_hour_vehicles"]) * SHARE_OF_PEAK[args.hour])
               for s, v in stations.items()}

    # Only streets that can be reached from a counted road and back, so no trip gets stuck.
    inner = next((v for v in stations.values() if not v["gate"]), None)
    if not inner:
        raise SystemExit("no counting station inside the town, so the traffic cannot be estimated")
    gate_edges = {e for v in stations.values() if v["gate"] for e in v["edges"]}
    usable = connected_edges(net, net.getEdge(inner["edges"][0]), gate_edges)
    middle = {e.getID(): sumolib.geomhelper.positionAtShapeOffset(e.getShape(), e.getLength() / 2) for e in net.getEdges()}

    places = read_places(map_dir / "area.osm.xml", net)
    places["home"] = spread_residents(places["home"], args.population, net)
    sizes = attach_to_edges(places, net, usable)
    print("residents", round(sum(sizes["home"].values())), {k: len(v) for k, v in places.items()})

    gates = {tuple(v["edges"]): targets[s][1] for s, v in stations.items() if v["gate"]}
    trips = make_trips(sizes, gates, args.hour, middle, rng)
    print(len(trips), "car trips, looking for routes...")
    routes, gap = find_routes(trips, net, args.rounds, rng)
    print(f"{len(trips) - len(routes)} trips without a route; routes are {gap:.1f}% slower than the fastest possible")
    weights = fit(routes, targets)

    flows = defaultdict(float)
    for r, w in zip(routes, weights):
        for e in r:
            flows[e] += w
    out_file = map_dir / f"flows_{args.hour}.json"
    out_file.write_text(json.dumps({e: round(q) for e, q in sorted(flows.items())}, indent=1), encoding="utf-8")

    # The routes themselves, for lampion.optimize: [[vehicles per hour, [edge, ...]], ...]
    routes_file = ROOT / "outputs" / args.name / f"routes_{args.hour}.json"
    routes_file.parent.mkdir(parents=True, exist_ok=True)
    routes_file.write_text(json.dumps([[round(w, 3), r] for w, r in zip(weights, routes)]), encoding="utf-8")

    # Share of buses, trucks and trucks with trailers at the stations, for lampion.simulate.
    heavy = {e: [counted[s][0][k] for k in ("bus_share", "truck_share", "trailer_share")]
             for s, v in stations.items() if s in counted for e in v["edges"]}
    (map_dir / "heavy_shares.json").write_text(json.dumps(heavy, indent=1), encoding="utf-8")

    errors = []
    print(f"{'station':<9}{'count':>7}{'before fit':>12}{'fitted':>8}{'hidden':>8}{'directions':>13}")
    for s, (edges, count) in targets.items():
        before = volume(routes, [1.0] * len(routes), edges)
        fitted = volume(routes, weights, edges)
        # Honest test: fit again without this station, then predict it. Not possible at gates,
        # where the count itself decides how much traffic enters.
        hidden = "gate"
        if not stations[s]["gate"]:
            hidden = round(volume(routes, fit(routes, {k: v for k, v in targets.items() if k != s}), edges))
            errors.append(100 * abs(hidden / count - 1))
        # The counts cannot check this split, so look at it: far from 50/50 is suspicious.
        split = "/".join(f"{volume(routes, weights, {e}):.0f}" for e in stations[s]["edges"])
        print(f"{s:<9}{count:>7.0f}{before:>12.0f}{fitted:>8.0f}{hidden:>8}{split:>13}  {stations[s]['road']}")
    if errors:
        print(f"typical (median) error on a street without a count: {statistics.median(errors):.0f}%, worst {max(errors):.0f}%")
    accuracy = {"stations": len(targets), "gates": len(gates), "residents": round(sum(sizes["home"].values())), "errors_pct": errors}
    (routes_file.parent / f"accuracy_{args.hour}.json").write_text(json.dumps(accuracy), encoding="utf-8")
    print("->", out_file)


if __name__ == "__main__":
    main()
