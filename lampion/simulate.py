"""Judge signal plans in SUMO: only the signalised junctions and the roads leading to them, with the estimated traffic.

Small streets are left out, and at junctions without signals nobody has to give way. With an estimate of the traffic
those jam easily, and that would hide what the signals do. Cars start where their route enters this part of the network and vanish where it leaves.
"""

import json
import random
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from lampion.osm_import import netconvert_binary

# Who drives the cars. ASSUMPTION, not measured: chosen by us so that about 1650 cars per hour of green pass one lane.
# speed: compared to the limit (average, spread); tau: seconds kept to the car in front; reaction: s lost at green.
DRIVERS = {
    "calm": dict(share=0.20, speed=(0.85, 0.05), accel=2.0, decel=3.5, tau=1.3, sigma=0.5, gap=2.5, reaction=0.3, color="70,130,220"),
    "average": dict(share=0.50, speed=(1.00, 0.07), accel=2.6, decel=4.5, tau=1.0, sigma=0.5, gap=2.0, reaction=0.1, color="235,235,235"),
    "hurried": dict(share=0.15, speed=(1.15, 0.06), accel=3.2, decel=5.0, tau=0.8, sigma=0.4, gap=1.5, reaction=0.0, color="230,60,50"),
    "distracted": dict(share=0.07, speed=(0.95, 0.10), accel=2.2, decel=4.5, tau=1.2, sigma=0.8, gap=2.5, reaction=0.8, color="240,190,40"),
    "van": dict(share=0.08, speed=(0.97, 0.07), accel=2.2, decel=4.0, tau=1.1, sigma=0.5, gap=2.0, reaction=0.1, color="160,110,60",
                length=6.0, shape="delivery"),
}
# Buses and trucks: how many there are comes from the official counts (maps/<name>/heavy_shares.json).
HEAVY = {
    "bus": dict(speed=(0.92, 0.04), accel=1.2, decel=3.5, tau=1.2, sigma=0.4, gap=2.5, reaction=0.2, color="40,160,80", length=12.0, shape="bus"),
    "truck": dict(speed=(0.90, 0.05), accel=1.2, decel=3.5, tau=1.3, sigma=0.4, gap=2.5, reaction=0.2, color="150,80,170", length=8.5, shape="truck"),
    "trailer": dict(speed=(0.88, 0.05), accel=0.9, decel=3.2, tau=1.4, sigma=0.4, gap=3.0, reaction=0.3, color="100,40,120", length=16.5,
                    shape="truck/semitrailer"),
}

# Drivers who wait for a gap accept smaller ones with time (0-1). ASSUMPTION: without it SUMO's left-turning drivers
# wait at the stop line until the oncoming street is empty, and block everybody behind them.
IMPATIENCE = 0.5

APPROACH_M = 300  # length of road simulated before a junction
MAIN_ROADS = ("trunk", "primary", "secondary")  # simulated up to the edge of town
LINK_M = 800  # junctions closer than this along a road are simulated together
WARM_UP_S, MEASURED_S = 900, 3600


def load_routes(outputs, hour):
    return json.loads((outputs / f"routes_{hour}.json").read_text(encoding="utf-8"))


def street_flows(routes):
    """(cars per hour on every edge, cars per hour from edge to edge)."""
    edges, turns = Counter(), Counter()
    for w, r in routes:
        for e in r:
            edges[e] += w
        for turn in zip(r, r[1:]):
            turns[turn] += w
    return edges, turns


def signal_edges(net, turns):
    """The edges to simulate: main roads, and into and out of every signalised junction, along the main stream."""
    into, out = {}, {}
    for (a, b), q in turns.items():
        into.setdefault(b, []).append((q, a))
        out.setdefault(a, []).append((q, b))
    signals = [t.getConnections() for t in net.getTrafficLights()]
    before = {a.getEdge().getID() for links in signals for a, _, _ in links}
    after = {b.getEdge().getID() for links in signals for _, b, _ in links}
    used = {e for turn in turns for e in turn}
    keep = before | after | {e for e in used if net.getEdge(e).getType().split(".")[-1].split("_")[0] in MAIN_ROADS}

    def follow(edge, neighbours, goal):
        path, length = [edge], net.getEdge(edge).getLength()
        while length < LINK_M and path[-1] in neighbours:
            nxt = max(neighbours[path[-1]])[1]
            if nxt in path:
                break
            path.append(nxt)
            length += net.getEdge(nxt).getLength()
            if nxt in goal:
                return path  # reached the next signalised junction
        while len(path) > 1 and length - net.getEdge(path[-1]).getLength() > APPROACH_M:
            length -= net.getEdge(path.pop()).getLength()
        return path

    for e in before - after:
        keep.update(follow(e, into, after))
    return keep


def cut_network(net_file, keep, out_file, give_way=False):
    """Keep only these edges, and let traffic flow freely at junctions without signals: we only judge the signals."""
    def netconvert(*options):
        subprocess.run([netconvert_binary(), "--output-file", str(out_file), "--no-warnings", *map(str, options)],
                       check=True, capture_output=True)

    keep_file, nodes_file = out_file.with_suffix(".keep.txt"), out_file.with_suffix(".nod.xml")
    keep_file.write_text("\n".join(sorted(keep)), encoding="utf-8")
    netconvert("--sumo-net-file", net_file, "--keep-edges.input-file", keep_file)
    if give_way:
        return
    free = [j.get("id") for j in ET.parse(out_file).getroot().iter("junction")
            if j.get("type") not in ("traffic_light", "dead_end", "internal")]
    nodes_file.write_text("<nodes>" + "".join(f'<node id="{n}" type="unregulated"/>' for n in free) + "</nodes>", encoding="utf-8")
    netconvert("--sumo-net-file", out_file, "--node-files", nodes_file)


def cut_routes(routes, net):
    """[(cars per hour, seconds driven before, edges)]: the pieces of the routes inside the cut-out network."""
    pieces = []
    for w, r in routes:
        piece, elapsed, started = [], 0.0, 0.0
        for e in r + [None]:
            edge = net.getEdge(e) if e is not None and net.hasEdge(e) else None
            joined = edge and piece and net.getEdge(piece[-1]).getConnections(edge)
            if piece and not joined:
                if len(piece) > 1:
                    pieces.append((w, started, piece))
                piece = []
            if edge:
                if not piece:
                    started = elapsed
                piece.append(e)
                elapsed += edge.getLength() / edge.getSpeed()
    return pieces


def heavy_mix(routes, net, shares):
    """{piece of route: (share of buses, of trucks, of trucks with trailers)}, from the stations the whole route passes.

    Routes that pass no station are side street traffic: no heavy vehicles.
    """
    total, heavy = Counter(), [Counter() for _ in HEAVY]
    for w, r in routes:
        passed = [shares[e] for e in r if e in shares]
        mean = [sum(s[k] for s in passed) / len(passed) for k in range(len(HEAVY))] if passed else [0] * len(HEAVY)
        for _, _, p in cut_routes([(w, r)], net):
            total[tuple(p)] += w
            for k, share in enumerate(mean):
                heavy[k][tuple(p)] += w * share
    return {p: tuple(h[p] / w for h in heavy) for p, w in total.items()}


def scenario(pieces, level, spread, seed):
    """One day: overall traffic level, and every entering and leaving street busier or quieter by up to `spread`."""
    rng = random.Random(seed)
    factor = {}
    for key in sorted({("in", p[0]) for _, _, p in pieces} | {("out", p[-1]) for _, _, p in pieces}):
        factor[key] = 1 + rng.uniform(-spread, spread)
    return [(w * level * (factor["in", p[0]] * factor["out", p[-1]]) ** 0.5, t, p) for w, t, p in pieces]


def vehicle_types():
    lines = []
    for name, v in {**DRIVERS, **HEAVY}.items():
        mean, spread = v["speed"]
        lines.append(f'<vType id="{name}" vClass="passenger" length="{v.get("length", 4.5)}" minGap="{v["gap"]}" accel="{v["accel"]}" '
                     f'decel="{v["decel"]}" tau="{v["tau"]}" sigma="{v["sigma"]}" impatience="{IMPATIENCE}" '
                     f'startupDelay="{v["reaction"]}" color="{v["color"]}" '
                     f'speedFactor="normc({mean},{spread},{mean - 3 * spread:.2f},{mean + 3 * spread:.2f})" '
                     f'guiShape="{v.get("shape", "passenger")}"/>')
    return lines


def write_cars(pieces, seed, out_file, mix=None):
    """mix: from heavy_mix; without it there are no buses and trucks."""
    rng = random.Random(seed)
    hours = (WARM_UP_S + MEASURED_S) / 3600
    cars = []
    for w, started, p in pieces:
        n = int(w * hours) + (rng.random() < w * hours % 1)
        heavy = (mix or {}).get(tuple(p), (0,) * len(HEAVY))
        shares = [(1 - sum(heavy)) * v["share"] for v in DRIVERS.values()] + list(heavy)
        kinds = rng.choices([*DRIVERS, *HEAVY], shares, k=n)
        cars += [(rng.uniform(0, WARM_UP_S + MEASURED_S), p, kind) for kind in kinds]
    cars.sort(key=lambda c: c[0])
    with open(out_file, "w", encoding="utf-8") as f:
        f.write("\n".join(["<routes>", *vehicle_types()]) + "\n")
        for i, (t, p, kind) in enumerate(cars):
            f.write(f'<vehicle id="{i}" type="{kind}" depart="{t:.1f}" departLane="best" departSpeed="max">'
                    f'<route edges="{" ".join(p)}"/></vehicle>\n')
        f.write("</routes>\n")
    return len(cars)


def time_lost(cars, trips):
    """(seconds lost per car on the road and queueing to enter, {first edge: car-hours per hour queueing to enter it}).

    cars: {id: (wanted departure, first edge)}, trips: {id: (seconds lost on the road, seconds queueing to enter)}.
    Every car of the measured time counts, also those that never got in; otherwise a plan would gain by keeping cars out."""
    lost, entering, n = 0.0, Counter(), 0
    for i, (wanted, edge) in cars.items():
        if wanted < WARM_UP_S:
            continue
        on_road, queued = trips.get(i, (0.0, WARM_UP_S + MEASURED_S - wanted))
        lost += on_road + queued
        entering[edge] += queued / MEASURED_S
        n += 1
    return lost / n, entering


def run(net_file, cars_file, plans_file, out_file):
    """Average seconds lost per car (waiting, braking, queueing to enter), stops per car, cars that got stuck, and
    the car-hours lost per hour on every edge (with the queue to enter it)."""
    import sumo

    cmd = [str(Path(sumo.SUMO_HOME) / "bin" / "sumo"), "-n", str(net_file), "-r", str(cars_file), "--no-step-log", "--no-warnings",
           "--end", str(WARM_UP_S + MEASURED_S), "--tripinfo-output", str(out_file), "--tripinfo-output.write-unfinished",
           "--time-to-teleport", "300", "--collision.action", "none", "--statistic-output", str(out_file) + ".stat"]
    edges_file, wish = Path(f"{out_file}.edges"), Path(f"{out_file}.add.xml")
    wish.write_text(f'<additional><edgeData id="lost" file="{edges_file.name}" begin="{WARM_UP_S}" excludeEmpty="true"/></additional>',
                    encoding="utf-8")
    cmd += ["-a", ",".join(str(f) for f in (plans_file, wish) if f)]
    subprocess.run(cmd, check=True, capture_output=True)
    trips, stops, n = {}, 0, 0
    for _, t in ET.iterparse(out_file):
        if t.tag == "tripinfo":
            trips[t.get("id")] = float(t.get("timeLoss")), float(t.get("departDelay"))
            if float(t.get("depart")) >= WARM_UP_S:
                stops += int(t.get("waitingCount"))
                n += 1
        t.clear()
    cars = {v.get("id"): (float(v.get("depart")), v.find("route").get("edges").split()[0]) for v in ET.parse(cars_file).getroot().iter("vehicle")}
    lost, lost_at = time_lost(cars, trips)
    for e in ET.parse(edges_file).getroot().iter("edge"):
        lost_at[e.get("id")] += float(e.get("timeLoss", 0)) / MEASURED_S
    stat = ET.parse(str(out_file) + ".stat").getroot()
    return {"cars": n, "lost_s": lost, "stops": stops / n, "stuck": int(stat.find("teleports").get("total")),
            "not_entered": int(stat.find("vehicles").get("waiting")),
            "lost_at": lost_at}
