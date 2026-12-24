"""What the app needs to show a light from close by: its old and new plan second by second, its turns, the road itself,
and the drive along a green wave.

"old" is the opponent of lampion.optimize: every light timed well, but on its own. The real timings are not known.
Coordinates are metres, y grows downwards.
"""

import math
import xml.etree.ElementTree as ET
from collections import defaultdict

from sumolib.geomhelper import distancePointToPolygon

from lampion.optimize import PLAN_FILES

NEAR = 130  # m around a light in which the road is drawn lane by lane
REACH = 9  # m of an arrow before the stop line and behind the junction
SIDES = ("n", "ne", "e", "se", "s", "sw", "w", "nw")


def flat(points):
    return [[round(x, 1), round(-y, 1)] for x, y in points]


def programs(folder, hours):
    """{junction id: {hour: {"old" | "new": {"start", "phases": [[seconds, state]]}}}}"""
    out = defaultdict(lambda: defaultdict(dict))
    for hour in hours:
        for name, file in PLAN_FILES.items():
            for p in ET.parse(folder / file.format(hour)).getroot().iter("tlLogic"):
                out[p.get("id")][hour]["old" if name == "ordinary" else "new"] = {
                    "start": int(p.get("offset")), "phases": [[int(x.get("duration")), x.get("state")] for x in p]}
    return out


def coming_from(edge):
    """The side of the junction where this road comes from."""
    (x1, y1), (x2, y2) = edge.getShape()[-2:]
    return SIDES[round(math.degrees(math.atan2(x1 - x2, y1 - y2)) / 45) % 8]


def turn(connection):
    """l, s, r, or t for turning around."""
    return connection.getDirection().lower()  # SUMO writes L and R for half turns


def signalled(tls):
    """[(lane, lane it leads to, link index, turn)], without turning around."""
    found = [(a, b, i, turn(next(c for c in a.getOutgoing() if c.getToLane() == b))) for a, b, i in tls.getConnections()]
    return sorted((x for x in found if x[3] != "t"), key=lambda x: x[2])


def moves(tls, plans):
    """[{"road", "from", "turns", "links"}]: the turns of one road that always have the same light, in every plan."""
    states = [state for hour in plans.values() for p in hour.values() for _, state in p["phases"]]
    found = {}
    for a, _, i, side in signalled(tls):
        e = a.getEdge()
        m = found.setdefault((e.getID(), "".join(s[i] for s in states)), {"road": e.getName(), "from": coming_from(e), "turns": [], "links": []})
        m["links"].append(i)
        if side not in m["turns"]:
            m["turns"].append(side)
    order = {side: n for n, side in enumerate(SIDES)}
    return sorted(found.values(), key=lambda m: (order[m["from"]], m["road"], min("lsr".index(t) for t in m["turns"])))


def part(shape, metres):
    """The first `metres` of a line."""
    out = [shape[0]]
    for p in shape[1:]:
        d = math.dist(out[-1], p)
        if d >= metres:
            return [*out, tuple(a + (b - a) * metres / d for a, b in zip(out[-1], p))]
        metres -= d
        out.append(p)
    return out


def arrows(tls):
    """{link index: {"before", "behind"}}: the lane up to the stop line, and the lane it leads to."""
    out = {}
    for a, b, i, _ in signalled(tls):
        before, behind = part(a.getShape()[::-1], REACH)[::-1], part(b.getShape(), REACH)
        out[i] = {"before": flat(before), "behind": flat(behind)}
    return out


def surface(net, places):
    """The road around these places: {"lanes": [line], "middles": [the shape of a junction]}."""
    def near(shape):
        return any(distancePointToPolygon(p, shape) < NEAR for p in places)

    lanes = [lane for e in net.getEdges() if e.allows("passenger") and near(e.getShape()) for lane in e.getLanes() if lane.allows("passenger")]
    nodes = {n for lane in lanes for n in (lane.getEdge().getFromNode(), lane.getEdge().getToNode()) if len(n.getShape()) > 2}
    return {"lanes": [flat(x.getShape()) for x in lanes], "middles": [flat(n.getShape()) for n in sorted(nodes, key=lambda n: n.getID())]}


def drive(way, number, net):
    """The lights on this way: [{"junction", "links", "after": seconds of driving since the one before, "metres"}].
    number: {signal id: number of the junction in the app}"""
    def straight(links):
        return min(links, key=lambda c: "slr".find(turn(c)) % 9, default=None)

    first = straight([c for e in way[0].getIncoming() for c in e.getOutgoing().get(way[0], []) if c.getTLSID() in number])
    last = straight([c for links in way[-1].getOutgoing().values() for c in links if c.getTLSID() in number])
    out, seconds, metres = [], 0.0, 0.0
    turns = [(None, first)] + [(a, straight(a.getOutgoing().get(b, []))) for a, b in zip(way, way[1:])] + [(way[-1], last)]
    for e, c in turns:
        if e:
            seconds += e.getLength() / (0.9 * e.getSpeed())
            metres += e.getLength()
        if c is None or c.getTLSID() not in number:
            continue
        j = number[c.getTLSID()]
        if out and out[-1]["junction"] == j:
            out[-1]["links"].append(c.getTLLinkIndex())  # a big junction with two stop lines
            continue
        out.append({"junction": j, "links": [c.getTLLinkIndex()], "after": round(seconds) if out else 0, "metres": round(metres) if out else 0})
        seconds = metres = 0.0
    return out
