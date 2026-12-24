"""What a town could rebuild where a junction is overloaded: other lane arrows, one more lane, or a roundabout.

    python -m lampion.rebuild eger          (after lampion.optimize)

A junction is overloaded when its fullest green is more than FULL used, even with our plan. Every idea is built into the
simulated road network, all lights get new plans for it, and SUMO drives the traffic of the judge through. Only what
clearly helps there, and does not harm the rest of the town, is suggested.

1. Arrows: which lane may go where is painted anew. Costs no space.
2. Lane: one more lane before the junction, as long as the queue needs. Only where lampion.space finds the room.
3. Roundabout: with one or two lanes around. Only where the circle fits between the houses.

The delay formula picks the best few of about a hundred lane layouts; for roundabouts the simulation alone decides.
Writes outputs/<name>/signals/rebuild.json.
"""

import argparse
import copy
import json
import math
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
import sumolib
from sumolib.geomhelper import polyLength, positionAtShapeOffset

from lampion import optimize, simulate
from lampion.osm_import import ROOT, netconvert_binary
from lampion.space import LANE, PAVEMENT, Obstacles
from lampion.stages import best_stages, waits

FULL = 0.9  # share of the green that is used; above it a small surprise is enough for a queue that does not end
SURE = 0.75  # still overloaded with this share of the traffic: then the typical error of the estimate (25%) does not matter
SHORTEST, LONGEST = 40, 120  # m of new lane
MOST_LANES = 5  # at a stop line
MERGE = 80  # m of extra lane behind the junction
RINGS = {1: 34, 2: 54}  # lanes around: outer diameter in m. Usual: 27-55 m with one lane, from 46 m with two (FHWA)
ARM_GAP = 16  # m along the circle between two roads
HELPS = 0.15  # an idea must save at least this share of the waiting at the junction
WORSE = 5  # percent; the town has to be slower than this for a warning, less can be chance with two simulated days
CHEAPER = 0.8  # the cheaper idea wins if it saves at least this share of what the best one saves
WORKERS = 6


# ---------- The road network as text that can be changed ----------

class Roads:
    """nodes, edges, connections and signals of a SUMO network. steps: how old routes become new ones."""

    def __init__(self, net_file):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([netconvert_binary(), "--sumo-net-file", str(net_file), "--plain-output-prefix", f"{folder}/x", "--no-warnings"],
                           check=True, capture_output=True)
            self.nod, self.edg, self.con, self.tll = (ET.parse(f"{folder}/x.{part}.xml").getroot() for part in ("nod", "edg", "con", "tll"))
        self.steps = []

    def copy(self):
        return copy.deepcopy(self)

    def edge(self, i):
        return next(e for e in self.edg.iter("edge") if e.get("id") == i)

    def links(self, **ends):
        """The connections with these attributes, e.g. to="E1"."""
        return [c for c in self.con.iter("connection") if all(c.get("from" if k == "from_" else k) == v for k, v in ends.items())]

    def forget_signal(self, tls):
        """SUMO then builds new stages, or none if there is no signal any more."""
        for x in [x for x in self.tll if tls in (x.get("id"), x.get("tl"))]:
            self.tll.remove(x)

    def write(self, out_file):
        with tempfile.TemporaryDirectory() as folder:
            for part in ("nod", "edg", "con", "tll"):
                ET.ElementTree(getattr(self, part)).write(f"{folder}/x.{part}.xml", encoding="utf-8")
            subprocess.run([netconvert_binary(), *(x for o, part in zip("nexi", ("nod", "edg", "con", "tll")) for x in (f"-{o}", f"{folder}/x.{part}.xml")),
                            "--output-file", str(out_file), "--output.street-names", "--no-warnings"], check=True, capture_output=True)

    def route(self, path):
        for step in self.steps:
            path = step(path)
        return path


def shape_of(e, net):
    text = e.get("shape")
    return [tuple(map(float, p.split(","))) for p in text.split()] if text else [net.getNode(e.get(k)).getCoord()[:2] for k in ("from", "to")]


def as_text(shape):
    return " ".join(f"{x:.2f},{y:.2f}" for x, y, *_ in shape)


def cut_shape(shape, at):
    """The two parts of a line, cut `at` metres after its start."""
    point, first, gone = positionAtShapeOffset(shape, at), [shape[0]], 0.0
    for k, (p, q) in enumerate(zip(shape, shape[1:])):
        gone += math.dist(p, q)
        if gone >= at:
            return first + [point], [point] + list(shape[k + 1:])
        first.append(q)
    return first, [point, shape[-1]]


def split_road(roads, net, i, metres, end):
    """Cuts the edge in two. The part at the junction keeps its name; end: the junction is at the end of the edge."""
    e = roads.edge(i)
    shape, far = shape_of(e, net), copy.deepcopy(e)
    length = polyLength(shape)
    first, second = cut_shape(shape, length - metres if end else metres)
    node, name = f"{i}.cut", f"{i}.far"
    ET.SubElement(roads.nod, "node", id=node, x=f"{second[0][0]:.2f}", y=f"{second[0][1]:.2f}", type="unregulated")
    far.set("id", name)
    e.set("shape", as_text(second if end else first))
    far.set("shape", as_text(first if end else second))
    for x in (e, far):
        x.attrib.pop("length", None)
    (far if end else e).set("to", node)
    (e if end else far).set("from", node)
    roads.edg.append(far)
    for c in [*roads.con.iter("connection"), *roads.tll.iter("connection")]:
        if c.get("to" if end else "from") == i:
            c.set("to" if end else "from", name)
    a, b = (name, i) if end else (i, name)
    for lane in range(int(e.get("numLanes"))):
        ET.SubElement(roads.con, "connection", {"from": a, "to": b, "fromLane": str(lane), "toLane": str(lane)})
    roads.steps.append(lambda path: [y for x in path for y in ((a, b) if x == i else (x,))])
    return name


def add_lane(roads, chain, right, end):
    """One more lane on these edges, which follow each other. end: they lead to a junction, otherwise they leave it."""
    def move(c, key, by):
        c.set(key, str(int(c.get(key)) + by))

    for n, i in enumerate(chain):
        e = roads.edge(i)
        lanes = int(e.get("numLanes"))
        e.set("numLanes", str(lanes + 1))
        for lane in list(e.findall("lane")):
            e.remove(lane)
        if right:
            for c in roads.links(to=i):
                move(c, "toLane", 1)
            for c in roads.links(from_=i):
                move(c, "fromLane", 1)
    joints = list(zip(chain, chain[1:]))
    for a, b in joints:
        last = str(int(roads.edge(a).get("numLanes")) - 1), str(int(roads.edge(b).get("numLanes")) - 1)
        ET.SubElement(roads.con, "connection", {"from": a, "to": b, "fromLane": "0" if right else last[0], "toLane": "0" if right else last[1]})
    # Where the new lane begins, or ends, people change into it, or out of it.
    outer, side = (chain[0], "to") if end else (chain[-1], "from")
    new = 0 if right else int(roads.edge(outer).get("numLanes")) - 1
    neighbour = str(new + (1 if right else -1))
    for c in roads.links(**{"to" if end else "from_": outer}):
        if c.get(f"{side}Lane") == neighbour:
            twin = copy.deepcopy(c)
            twin.set(f"{side}Lane", str(new))
            roads.con.append(twin)


# ---------- Ideas ----------

def chain_of(net, edge, ahead):
    """The edges of the same road up to the next junction, seen from this one; the nearest first."""
    chain, length = [edge], edge.getLength()
    while length < LONGEST:
        links = chain[-1].getOutgoing() if ahead else chain[-1].getIncoming()
        links = {e: cs for e, cs in links.items() if any(c.getDirection() != "t" for c in cs)}
        if len(links) != 1 or any(c.getTLSID() for cs in links.values() for c in cs) or next(iter(links)) in chain:
            break
        chain.append(next(iter(links)))
        length += chain[-1].getLength()
    return chain


def room_beside(obstacles, chain, ahead):
    """(metres from the junction on which a lane fits, what ends it, metres to that)."""
    done = 0.0
    for e in chain:
        back = next((b for b in e.getToNode().getOutgoing() if b.getToNode() == e.getFromNode()), None)
        places = obstacles.beside(e, e.getLaneNumber() * LANE, back.getLaneNumber() * LANE if back else 0)
        length = e.getLength()
        for at, free, (kind, metres) in sorted((length - b if ahead else b, f, t) for b, f, t in places):
            if free < LANE:
                return done + at, kind, metres
        done += length
    end = chain[-1].getToNode() if ahead else chain[-1].getFromNode()
    return done - (21 if end.getType() == "traffic_light" else 0), "junction", 0  # the lanes at the next signal stay as they are


def layouts(moves, lanes, now):
    """All ways to paint the arrows: for every lane, from the right, the moves (from right to left) it may do; without `now`."""
    out = []

    def fill(done):
        first = done[-1][-1] if done else -1
        for start in ((0,) if not done else (first, first + 1)):
            for stop in range(start, moves):
                now_done = done + [tuple(range(start, stop + 1))]
                if len(now_done) < lanes:
                    fill(now_done)
                elif stop == moves - 1:
                    out.append(now_done)
    fill([])
    return [x for x in out if x != now]


def paint(roads, edge, moves, layout):
    """The connections of an approach with these arrows. False if more lanes lead into a road than it has."""
    for c in roads.links(from_=edge):
        if c.get("to") in moves:
            roads.con.remove(c)
        else:
            c.set("fromLane", str(len(layout) - 1))  # U-turns
    for m, to in enumerate(moves):
        mine, there = [lane for lane, arrows in enumerate(layout) if m in arrows], int(roads.edge(to).get("numLanes"))
        if len(mine) > there:
            return False
        shift = 0 if m == 0 and len(moves) > 1 else there - len(mine) if m == len(moves) - 1 and len(moves) > 1 else min(mine[0], there - len(mine))
        for n, lane in enumerate(mine):
            ET.SubElement(roads.con, "connection", {"from": edge, "to": to, "fromLane": str(lane), "toLane": str(n + shift)})
    return True


def turn_angle(a, b):
    """Degrees to the left (minus: right)."""
    (x1, y1), (x2, y2) = a.getShape()[-2:]
    (x3, y3), (x4, y4) = b.getShape()[:2]
    return (math.degrees(math.atan2(y4 - y3, x4 - x3) - math.atan2(y2 - y1, x2 - x1)) + 180) % 360 - 180


def lane_ideas(town, tls, turns):
    """[{"kind": "arrows" | "lane", ...}] for every approach, and [what does not fit]."""
    net, ideas, no_room = town["net"], [], []
    signal = net.getTLS(tls)
    for edge in sorted({c[0].getEdge() for c in signal.getConnections()}, key=lambda e: e.getID()):
        a = edge.getID()
        cars = {b.getID(): max(t.get((a, b.getID()), 0) for t in turns) for b in edge.getOutgoing()}
        # Only moves that people really do keep an arrow; the net has U-turns and dead ends too.
        moves = sorted((b for b in edge.getOutgoing() if any(c.getDirection() != "t" for c in edge.getOutgoing()[b])), key=lambda b: turn_angle(edge, b))
        total = sum(cars.values())
        if not moves or total < 100:
            continue
        lanes, names = edge.getLaneNumber(), [b.getID() for b in moves]
        now = [tuple(m for m, b in enumerate(moves) if any(c.getFromLane().getIndex() == n for c in edge.getOutgoing()[b])) for n in range(lanes)]
        way = [next(c.getDirection() for c in edge.getOutgoing()[b] if c.getDirection() != "t").lower() for b in moves]  # r, s or l
        base = {"approach": a, "street": edge.getName(), "moves": names, "turns": way, "now": now}

        def behind(layout):
            """The roads that need one more lane behind the junction, because more lanes lead into them than they have."""
            return [b.getID() for m, b in enumerate(moves) if sum(m in arrows for arrows in layout) > b.getLaneNumber()]

        ideas += [{**base, "kind": "arrows", "layout": x, "behind": []} for x in layouts(len(moves), lanes, now) if not behind(x)]
        if lanes >= MOST_LANES:
            continue
        chain = chain_of(net, edge, False)
        room, kind, metres = room_beside(town["obstacles"], chain, False)
        need = min(LONGEST, max(SHORTEST, round(2 * total / (lanes + 1) / 3600 * 100 * optimize.CAR_SPACE, -1)))
        length = min(room, need)
        if length < SHORTEST:
            no_room.append({"what": "lane", "street": edge.getName(), "approach": a, "because": kind, "metres": round(metres, 1)})
            continue
        ideas += [{**base, "kind": "lane", "layout": x, "length": int(length), "behind": behind(x)} for x in layouts(len(moves), lanes + 1, None)]
    return ideas, no_room


def lengthen(roads, net, chain, metres, end):
    """The part of this chain that is `metres` long, in driving direction; the last edge is cut if it is much longer."""
    part, left = [], metres
    for e in chain:
        part.append(e.getID())
        if e.getLength() > left + 20:
            split_road(roads, net, e.getID(), left, end)
        left -= e.getLength()
        if left <= 0:
            break
    return part[::-1] if end else part


def on_the_right(idea):
    """Is the new lane the rightmost one? Otherwise it is the leftmost."""
    layout, now = idea["layout"], idea["now"]
    return layout[1:] == now or layout[:-1] != now and layout[0] == (0,)


def build_lanes(town, roads, idea):
    """The network with this idea, or None if it does not work out."""
    net, a, layout = town["net"], idea["approach"], idea["layout"]
    if idea["kind"] == "lane":
        add_lane(roads, lengthen(roads, net, chain_of(net, net.getEdge(a), False), idea["length"], True), on_the_right(idea), True)
    for to in idea["behind"]:
        if int(roads.edge(to).get("numLanes")) == net.getEdge(to).getLaneNumber():  # not built yet for another idea
            chain = chain_of(net, net.getEdge(to), True)
            wider = next((n for n, e in enumerate(chain) if e.getLaneNumber() > chain[0].getLaneNumber()), None)
            until = min(MERGE, sum(e.getLength() for e in chain[:wider])) if wider else MERGE
            if room_beside(town["obstacles"], chain[:wider], True)[0] < until:
                return None
            part = lengthen(roads, net, chain[:wider], until, False)
            add_lane(roads, part, True, False)
            if wider and part[-1] == chain[wider - 1].getID():  # the new lane goes on in the wider road
                for c in roads.links(from_=part[-1], to=chain[wider].getID()):
                    roads.con.remove(c)
                for lane in range(int(roads.edge(part[-1]).get("numLanes"))):
                    ET.SubElement(roads.con, "connection", {"from": part[-1], "to": chain[wider].getID(), "fromLane": str(lane), "toLane": str(lane)})
    return roads if paint(roads, a, idea["moves"], layout) else None


def ring_place(town, points, lanes):
    """(x, y, None) where the circle fits, at most 8 m from the middle of the junction, or (x, y, (what is in the way, metres missing))."""
    x0, y0 = np.mean([town["net"].getNode(p).getCoord()[:2] for p in points], axis=0)
    need = RINGS[lanes] / 2 + PAVEMENT
    spots = [(x0 + dx, y0 + dy) for dx in range(-8, 9, 2) for dy in range(-8, 9, 2) if math.hypot(dx, dy) <= 8]
    free = {s: town["obstacles"].around(*s) for s in spots}
    fits = [s for s in spots if free[s][1] >= need]
    if fits:
        return (*min(fits, key=lambda s: math.dist(s, (x0, y0))), None)
    best = max(spots, key=lambda s: free[s][1])
    return (*best, (free[best][0], round(need - free[best][1], 1)))


def join_places(arms, gap):
    """[(angle, [(edge, leads in)])]: where the roads join the circle, at least `gap` radians apart; [] if there are too many.
    The two directions of a street share a place. arms: [(angle, edge, leads in)]"""
    turn = 2 * math.pi
    spots = []
    for angle, e, leads_in in sorted(arms, key=lambda a: a[0]):
        mate = min((s for s in spots if len(s[1]) == 1 and s[1][0][1] != leads_in and abs((angle - s[0] + math.pi) % turn - math.pi) < math.radians(40)),
                   key=lambda s: (s[1][0][0].get("name") != e.get("name"), abs((angle - s[0] + math.pi) % turn - math.pi)), default=None)
        if mate:
            mate[0] = (mate[0] + ((angle - mate[0] + math.pi) % turn - math.pi) / 2) % turn
            mate[1].append((e, leads_in))
        else:
            spots.append([angle, [(e, leads_in)]])
    if len(spots) * gap > turn:
        return []
    spots.sort(key=lambda s: s[0])
    for _ in range(300):  # push them apart
        for a, b in zip(spots, spots[1:] + spots[:1]):
            missing = gap - (b[0] - a[0]) % turn if len(spots) > 1 else 0
            if missing > 0:
                a[0], b[0] = (a[0] - missing / 2) % turn, (b[0] + missing / 2) % turn
    return sorted(spots, key=lambda s: s[0])


def build_ring(town, roads, points, x, y, lanes):
    """A roundabout instead of these nodes: every road that crosses the circle ends or begins on it."""
    net, radius = town["net"], RINGS[lanes] / 2 - 2.5 * lanes  # the middle of the lanes
    inside = {n.getID() for n in net.getNodes() if n.getID() in points or math.dist(n.getCoord()[:2], (x, y)) < radius + 5}
    if any(net.getNode(n).getType() == "traffic_light" for n in inside - set(points)):
        return None  # the next junction is too close
    arms = []  # (angle, edge, leads in)
    for e in list(roads.edg.iter("edge")):
        starts, ends = e.get("from") in inside, e.get("to") in inside
        if not (starts or ends):
            continue
        for c in roads.links(from_=e.get("id")) + roads.links(to=e.get("id")):
            if ends and c.get("from") == e.get("id") or starts and c.get("to") == e.get("id"):
                roads.con.remove(c)
        if starts and ends:
            roads.edg.remove(e)
            continue
        shape = shape_of(e, net)
        if starts:
            shape = shape[::-1]
        at = next((s for s in np.arange(0, polyLength(shape), 0.5) if math.dist(positionAtShapeOffset(shape, s), (x, y)) <= radius + 3), polyLength(shape))
        if at < 5:
            return None  # hardly anything is left of this road
        far = positionAtShapeOffset(shape, max(0.0, at - 15))  # where the road comes from; its end may point past the middle
        shape = cut_shape(shape, max(at / 2, at - 12))[0]
        arms.append((math.atan2(far[1] - y, far[0] - x) % (2 * math.pi), e, ends))
        e.set("shape", as_text(shape if ends else shape[::-1]))
        e.attrib.pop("length", None)
    arms.sort(key=lambda a: a[0])
    spots = join_places(arms, ARM_GAP / radius)
    if len(spots) < 3:
        return None
    for n in [n for n in roads.nod.iter("node") if n.get("id") in inside]:
        roads.nod.remove(n)
    name = f"ring{round(x)}_{round(y)}"
    on = lambda angle: (x + radius * math.cos(angle), y + radius * math.sin(angle))
    entry, leave = {}, {}
    for k, (angle, edges) in enumerate(spots):
        ET.SubElement(roads.nod, "node", id=f"{name}.{k}", x=f"{on(angle)[0]:.2f}", y=f"{on(angle)[1]:.2f}", type="priority")
        for e, leads_in in edges:
            # The last metres run straight onto the circle; one-way roads into it a little to the right of those out of it.
            beside = 0 if e.get("spreadType", "right") == "right" else 2 if leads_in else -2
            shape = shape_of(e, net) if leads_in else shape_of(e, net)[::-1]
            shape = shape + [on(angle + beside / radius)]
            e.set("shape", as_text(shape if leads_in else shape[::-1]))
            e.set("to" if leads_in else "from", f"{name}.{k}")
            (entry if leads_in else leave)[e.get("id")] = k
        until = spots[(k + 1) % len(spots)][0]
        turn = (until - angle) % (2 * math.pi)
        ET.SubElement(roads.edg, "edge", {"id": f"{name}.{k}to", "from": f"{name}.{k}", "to": f"{name}.{(k + 1) % len(spots)}", "numLanes": str(lanes),
                                          "speed": "8.33", "priority": "20", "shape": as_text([on(angle + turn * s / 8) for s in range(9)])})
    ring = [f"{name}.{k}to" for k in range(len(spots))]

    def connect(a, b, pairs):
        for i, k in pairs:
            ET.SubElement(roads.con, "connection", {"from": a, "to": b, "fromLane": str(i), "toLane": str(k)})

    for k, (_, edges) in enumerate(spots):
        connect(ring[k - 1], ring[k], [(i, i) for i in range(lanes)])
        for e, leads_in in edges:
            there = int(e.get("numLanes"))
            if leads_in:
                connect(e.get("id"), ring[k], [(0, i) for i in range(lanes)] if there == 1 else [(i, i) for i in range(min(there, lanes))])
            else:  # only the outer lane may leave
                connect(ring[k - 1], e.get("id"), [(0, i) for i in range(there)])
    ET.SubElement(roads.edg, "roundabout", nodes=" ".join(f"{name}.{k}" for k in range(len(spots))), edges=" ".join(ring))

    left = {e.get("id") for e in roads.edg.iter("edge")}

    def around(path):
        out = []
        for e in (e for e in path if e in left):
            if out and out[-1] in entry and e in leave:
                k = entry[out[-1]]
                out.append(ring[k])
                while (k := (k + 1) % len(ring)) != leave[e]:
                    out.append(ring[k])
            out.append(e)
        return out

    roads.steps.append(around)
    return roads


# ---------- Testing an idea ----------

def load(name):
    """Everything about a town that the ideas need."""
    map_dir, outputs = ROOT / "maps" / name, ROOT / "outputs" / name
    folder = outputs / "signals"
    net_file = folder / "signals.net.xml"
    net = sumolib.net.readNet(str(net_file), withPrograms=True, withFoes=True)
    pieces = {h: simulate.cut_routes(simulate.load_routes(outputs, h), net) for h in optimize.HOURS}
    design = {h: [simulate.scenario(pieces[h], level, optimize.SPREAD, f"{h}{seed}") for level in optimize.LEVELS for seed in optimize.DESIGN_SEEDS]
              for h in optimize.HOURS}
    stages = {}
    for logic in ET.parse(folder / "plans.add.xml").getroot().iter("tlLogic"):
        phases = [(float(p.get("duration")), p.get("state")) for p in logic]
        stages[logic.get("id")] = [s for d, s in phases if d >= optimize.MIN_GREEN and "y" not in s]
    town = {"name": name, "folder": folder, "net": net, "roads": Roads(net_file), "obstacles": Obstacles(map_dir, net), "pieces": pieces, "design": design,
            "stages": stages, "plans": json.loads((folder / "plans.json").read_text(encoding="utf-8"))["junctions"]}
    town["turns"] = turns_of(design)
    town["ahead"] = {h: optimize.next_signals([optimize.Junction(t, net) for t in net.getTrafficLights()], pieces[h]) for h in optimize.HOURS}
    return town


def turns_of(design):
    return [[simulate.street_flows([(cars, path) for cars, _, path in s])[1] for s in design[h]] for h in optimize.HOURS]


def build(town, tls, idea):
    """The changed network as text, or None. idea: a list of lane ideas for different approaches, or one roundabout."""
    roads = town["roads"].copy()
    if idea:
        roads.forget_signal(tls)
    for part in idea:
        if part["kind"] == "ring":
            points = {c[0].getEdge().getToNode().getID() for c in town["net"].getTLS(tls).getConnections()}
            for n in roads.nod.iter("node"):
                if n.get("id") in points:
                    n.set("type", "priority")
            roads = build_ring(town, roads, points, part["x"], part["y"], part["lanes"])
        else:
            roads = build_lanes(town, roads, part)
        if roads is None:
            return None
    return roads


def rebuilt(town, tls, idea, file):
    """(roads, network) or None if SUMO cannot build it."""
    roads = build(town, tls, idea)
    if roads is None:
        return None
    try:
        roads.write(file)
    except subprocess.CalledProcessError:
        return None
    return roads, sumolib.net.readNet(str(file), withPrograms=True, withFoes=True)


def quick_look(job):
    """Waiting by the delay formula, with the best stages for this idea."""
    tls, idea = job
    with tempfile.TemporaryDirectory() as folder:
        found = rebuilt(TOWN, tls, idea, Path(folder) / "net.xml")
        if not found or tls not in {t.getID() for t in found[1].getTrafficLights()}:
            return math.inf
        net = found[1]
        return waits(best_stages(optimize.Junction(net.getTLS(tls), net), net, TOWN["turns"]), TOWN["turns"])


def drive(job):
    """{"town": seconds lost per car, "here": car-hours lost per hour at this junction, "busy": fullest green}, or None."""
    tls, idea, h = job
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        found = rebuilt(TOWN, tls, idea, folder / "net.xml")
        if not found:
            return None
        roads, net = found
        junctions = []
        for t in net.getTrafficLights():
            j = optimize.Junction(t, net)
            changed = t.getID() == tls and idea
            junctions.append(best_stages(j, net, TOWN["turns"]) if changed else j.with_stages(TOWN["stages"][t.getID()], net))
        plans = optimize.calculate(junctions, [[(w, t, roads.route(p)) for w, t, p in s] for s in TOWN["design"][h]], net)
        optimize.write_plans(junctions, {h: plans}, folder / "plans.xml")
        here = {e for e, at in TOWN["ahead"][h].items() if at == tls}

        def one_day(seed):
            cars = ET.parse(TOWN["folder"] / f"cars_{h}_1.0_{seed}.rou.xml")
            for r in cars.getroot().iter("route"):
                r.set("edges", " ".join(roads.route(r.get("edges").split())))
            cars.write(folder / f"cars{seed}.xml", encoding="utf-8")
            return simulate.run(folder / "net.xml", folder / f"cars{seed}.xml", folder / "plans.xml", folder / f"trips{seed}.xml")

        with ThreadPoolExecutor() as days:
            runs = list(days.map(one_day, optimize.JUDGE_SEEDS))
        return {"town": round(float(np.mean([r["lost_s"] for r in runs])), 1),
                "here": round(float(np.mean([sum(v for e, v in r["lost_at"].items() if e.removesuffix(".far") in here or e.startswith("ring"))
                                             for r in runs])), 2),
                "busy": max(plans[tls]["busy"]) if tls in plans else None}


def start(name):
    global TOWN
    TOWN = load(name)


# ---------- Choosing ----------

COST = {"arrows": 1, "lane": 3, "ring": 8}  # only an order, from paint to a new junction; not money


def overloaded(plan):
    return [h for h in optimize.HOURS if max(plan["plans"][h]["busy"], default=0) > FULL]


def doubt(town, plan, hours):
    """Why the overload may not be real: "road" if more cars are estimated than the road to the junction has room for even
    without a signal; "estimate" if it is gone with a quarter less traffic; None if neither."""
    net, hours_at = town["net"], [optimize.HOURS.index(h) for h in hours]
    flows = [simulate.street_flows([(cars, path) for cars, _, path in town["pieces"][h]])[0] for h in optimize.HOURS]
    for edge in {c[0].getEdge() for c in net.getTLS(plan["id"]).getConnections()}:
        if any(flows[h][e.getID()] > optimize.SATURATION * e.getLaneNumber() for e in chain_of(net, edge, False) for h in hours_at):
            return "road"
    return "estimate" if max(max(plan["plans"][h]["busy"]) for h in hours) * SURE <= FULL else None


def cost(idea):
    return sum(COST[p["kind"]] + COST["lane"] * len(p.get("behind", [])) for p in idea)


def candidates(look, tls, ideas):
    """The lane ideas worth simulating: the best arrows, the best new lanes on two approaches, the best two ideas together.
    Best: the simplest among those that save nearly as much as possible."""
    def simplest(options):  # [(waiting, idea)]
        least = min(w for w, _ in options)
        near = [(w, i) for w, i in options if now - w >= CHEAPER * (now - least)]
        return min(near, key=lambda o: (cost(o[1]), sum(len(arrows) for p in o[1] for arrows in p["layout"]), o[0]))

    now, *waiting = look([(tls, [])] + [(tls, [i]) for i in ideas])
    good = [(w, [i]) for w, i in zip(waiting, ideas) if w < (1 - HELPS) * now]
    if not good:
        return []
    kinds = sorted({(i["approach"], i["kind"]) for _, (i,) in good})
    best = {k: simplest([(w, i) for w, i in good if (i[0]["approach"], i[0]["kind"]) == k]) for k in kinds}
    picked = [i for kind, most in (("arrows", 1), ("lane", 2)) for _, i in sorted((v for k, v in best.items() if k[1] == kind), key=lambda o: o[0])[:most]]
    pairs = [best[k][1] + best[m][1] for k in kinds for m in kinds if k < m and k[0] != m[0]]
    pairs = [(w, i) for w, i in zip(look([(tls, i) for i in pairs]), pairs) if w < (1 - HELPS) * min(w for w, _ in good)]
    return picked + ([simplest(pairs)[1]] if pairs else [])


def saves(after, before, hours):
    """Share of the waiting at the junction that is gone in these hours; none if it could not be built."""
    return 1 - sum(after[h]["here"] for h in hours) / sum(before[h]["here"] for h in hours) if all(after[h] for h in hours) else 0.0


def suggest(results, before, hours):
    """The ideas that help there and in the town as a whole, the one to recommend first. worse: the hours in which the town gets
    slower, by how many percent, because the jam moves on. results: [(idea, {hour: what drive() measured})]"""
    out = []
    for idea, after in results:
        saved = saves(after, before, hours)
        if saved >= HELPS and sum(after[h]["town"] for h in before) < sum(before[h]["town"] for h in before):
            change = {h: round(100 * (after[h]["town"] / before[h]["town"] - 1)) for h in before}
            out.append({"parts": idea, "saved": round(saved, 2), "cost": cost(idea), "worse": {h: p for h, p in change.items() if p > WORSE},
                        "after": after})
    enough = [o for o in out if o["saved"] >= CHEAPER * max(o["saved"] for o in out)]
    first = min(enough, key=lambda o: (o["cost"], -o["saved"]), default=None)
    return sorted(out, key=lambda o: (o is not first, -o["saved"]))


def drawing(town, part):
    """Where the new lane is, as a line towards the junction."""
    line, left = [], part["length"]
    for e in chain_of(town["net"], town["net"].getEdge(part["approach"]), False):
        shape = e.getShape()
        length = polyLength(shape)
        line = (list(cut_shape(shape, length - left)[1]) if length > left else list(shape)) + line
        left -= length
        if left <= 0:
            break
    return [[round(x, 1), round(y, 1)] for x, y in line]


def main():
    parser = argparse.ArgumentParser(description="Suggest what to rebuild where a junction is overloaded.")
    parser.add_argument("name", help="folder name under maps/")
    args = parser.parse_args()
    town, report = load(args.name), []
    with ProcessPoolExecutor(WORKERS, initializer=start, initargs=(args.name,)) as pool:
        look = lambda jobs: list(pool.map(quick_look, jobs))
        places = []
        for index, plan in enumerate(town["plans"]):
            hours, tls = overloaded(plan), plan["id"]
            if not hours:
                continue
            ideas, no_room = lane_ideas(town, tls, [x for h in town["turns"] for x in h])
            picked = candidates(look, tls, ideas)
            points = {c[0].getEdge().getToNode().getID() for c in town["net"].getTLS(tls).getConnections()}
            for lanes in RINGS:
                x, y, blocked = ring_place(town, points, lanes)
                if blocked:
                    no_room.append({"what": "ring", "lanes": lanes, "because": blocked[0], "metres": blocked[1]})
                else:
                    picked.append([{"kind": "ring", "lanes": lanes, "x": round(float(x), 1), "y": round(float(y), 1), "across": RINGS[lanes]}])
            places.append((index, plan, hours, [[]] + picked, no_room))

        def simulated(jobs):
            """{(place, idea, hour): result}, for jobs like these keys."""
            return dict(zip(jobs, pool.map(drive, [(places[p][1]["id"], places[p][3][i], h) for p, i, h in jobs])))

        # The hours without overload are only needed for ideas that help, to see that they do no harm then.
        results = simulated([(p, i, h) for p, place in enumerate(places) for i in range(len(place[3])) for h in (optimize.HOURS if i == 0 else place[2])])
        measured = lambda p, i: {h: results[p, i, h] for h in optimize.HOURS if (p, i, h) in results}
        results |= simulated([(p, i, h) for p, place in enumerate(places) for i in range(1, len(place[3]))
                              if saves(measured(p, i), measured(p, 0), place[2]) >= HELPS for h in optimize.HOURS if h not in place[2]])
    for p, (index, plan, hours, ideas, no_room) in enumerate(places):
        before = measured(p, 0)
        tried = [(idea, measured(p, i)) for i, idea in enumerate(ideas) if i]
        found = suggest(tried, before, hours)
        no_room += [{"what": "ring", "lanes": idea[0]["lanes"], "because": "junction", "metres": 0} for idea, after in tried
                    if idea[0]["kind"] == "ring" and not any(after.values())]
        for part in (x for o in found for x in o["parts"] if x["kind"] == "lane"):
            part |= {"line": drawing(town, part), "new": 0 if on_the_right(part) else len(part["layout"]) - 1}
        report.append({"junction": index, "hours": hours, "doubt": doubt(town, plan, hours), "before": before, "ideas": found, "no_room": no_room,
                       "tried": [{"parts": idea, "after": after} for idea, after in tried]})
        print(f"{plan['name']}: overloaded {', '.join(hours)}" + (f" (doubt: {report[-1]['doubt']})" if report[-1]["doubt"] else ""))
        for o in found:
            print(f"   {100 * o['saved']:.0f}% less waiting there: " + " + ".join(
                f"{p['kind']} {p.get('street', '')} {p.get('layout', p.get('across'))} {p.get('length', '')}" for p in o["parts"]))
        for n in no_room:
            print(f"   no room for {n['what']} {n.get('street', n.get('lanes'))}: {n['because']}, {n['metres']} m")
    (town["folder"] / "rebuild.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
