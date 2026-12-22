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

APPROACH_M = 300  # length of road simulated before a junction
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
    """The edges to simulate: into and out of every signalised junction, along the main stream."""
    into, out = {}, {}
    for (a, b), q in turns.items():
        into.setdefault(b, []).append((q, a))
        out.setdefault(a, []).append((q, b))
    signals = [t.getConnections() for t in net.getTrafficLights()]
    before = {a.getEdge().getID() for links in signals for a, _, _ in links}
    after = {b.getEdge().getID() for links in signals for _, b, _ in links}
    keep = before | after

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


def cut_network(net_file, keep, out_file):
    """Keep only these edges, and let traffic flow freely at junctions without signals: we only judge the signals."""
    def netconvert(*options):
        subprocess.run([netconvert_binary(), "--output-file", str(out_file), "--no-warnings", *map(str, options)],
                       check=True, capture_output=True)

    keep_file, nodes_file = out_file.with_suffix(".keep.txt"), out_file.with_suffix(".nod.xml")
    keep_file.write_text("\n".join(sorted(keep)), encoding="utf-8")
    netconvert("--sumo-net-file", net_file, "--keep-edges.input-file", keep_file)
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


def scenario(pieces, level, spread, seed):
    """One day: overall traffic level, and every entering and leaving street busier or quieter by up to `spread`."""
    rng = random.Random(seed)
    factor = {}
    for key in sorted({("in", p[0]) for _, _, p in pieces} | {("out", p[-1]) for _, _, p in pieces}):
        factor[key] = 1 + rng.uniform(-spread, spread)
    return [(w * level * (factor["in", p[0]] * factor["out", p[-1]]) ** 0.5, t, p) for w, t, p in pieces]


def write_cars(pieces, seed, out_file):
    rng = random.Random(seed)
    hours = (WARM_UP_S + MEASURED_S) / 3600
    cars = []
    for w, started, p in pieces:
        n = int(w * hours) + (rng.random() < w * hours % 1)
        cars += [(rng.uniform(0, WARM_UP_S + MEASURED_S), p) for _ in range(n)]
    cars.sort(key=lambda c: c[0])
    with open(out_file, "w", encoding="utf-8") as f:
        f.write("<routes>\n")
        for i, (t, p) in enumerate(cars):
            f.write(f'<vehicle id="{i}" depart="{t:.1f}" departLane="best" departSpeed="max"><route edges="{" ".join(p)}"/></vehicle>\n')
        f.write("</routes>\n")
    return len(cars)


def run(net_file, cars_file, plans_file, out_file):
    """Average seconds lost per car (waiting, braking, queueing to enter), stops per car, and cars that got stuck."""
    import sumo

    cmd = [str(Path(sumo.SUMO_HOME) / "bin" / "sumo"), "-n", str(net_file), "-r", str(cars_file), "--no-step-log", "--no-warnings",
           "--end", str(WARM_UP_S + MEASURED_S), "--tripinfo-output", str(out_file), "--tripinfo-output.write-unfinished",
           "--time-to-teleport", "300", "--collision.action", "none", "--statistic-output", str(out_file) + ".stat"]
    if plans_file:
        cmd += ["-a", str(plans_file)]
    subprocess.run(cmd, check=True, capture_output=True)
    lost, stops, n = 0.0, 0, 0
    for _, t in ET.iterparse(out_file):
        if t.tag == "tripinfo" and float(t.get("depart")) >= WARM_UP_S:
            lost += float(t.get("timeLoss")) + float(t.get("departDelay"))
            stops += int(t.get("waitingCount"))
            n += 1
        t.clear()
    stat = ET.parse(str(out_file) + ".stat").getroot()
    return {"cars": n, "lost_s": lost / n, "stops": stops / n, "stuck": int(stat.find("teleports").get("total")),
            "not_entered": int(stat.find("vehicles").get("waiting"))}
