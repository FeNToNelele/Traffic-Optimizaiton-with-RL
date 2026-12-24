"""How much free room there is beside a road, or around a junction, before something is in the way.

Known obstacles, from OpenStreetMap: buildings, bridges, water, railways, walls and other roads running alongside. Not
known: who owns the land, trees, pipes and cables. So "there is room" means "worth a survey", not "can be built".
"""

import json
import math
import xml.etree.ElementTree as ET

from sumolib.geomhelper import distancePointToPolygon, polyLength, positionAtShapeOffset

LANE = 3.25  # m
PAVEMENT = 2.0  # m that must stay for people on foot, on each side
STEP = 2  # m between two measurements along a road
SEEN = 40  # m; further away nothing matters
NOT_FOR_CARS = ("footway", "path", "cycleway", "steps", "pedestrian", "track", "corridor", "service", "bridleway", "platform")


def ray(p, d, line, parallel=False):
    """Metres from point p in direction d (length 1) to this line. parallel: only parts that run across the ray count."""
    best = math.inf
    for (x1, y1), (x2, y2) in zip(line, line[1:]):
        ex, ey = x2 - x1, y2 - y1
        across = d[0] * ey - d[1] * ex
        if abs(across) < 1e-9 or parallel and abs(across) < 0.87 * math.hypot(ex, ey):
            continue
        far, along = ((x1 - p[0]) * ey - (y1 - p[1]) * ex) / across, ((x1 - p[0]) * d[1] - (y1 - p[1]) * d[0]) / across
        if far >= 0 and 0 <= along <= 1:
            best = min(best, far)
    return best


class Obstacles:
    def __init__(self, map_dir, net):
        """map_dir: with area.osm.xml and, if there is one, obstacles.json."""
        root = ET.parse(map_dir / "area.osm.xml").getroot()
        at = {n.get("id"): net.convertLonLat2XY(float(n.get("lon")), float(n.get("lat"))) for n in root.iter("node")}
        self.things = []  # (kind, line)
        for way in root.iter("way"):
            tags = {t.get("k"): t.get("v") for t in way.iter("tag")}
            line = [at[r.get("ref")] for r in way.iter("nd") if r.get("ref") in at]
            if len(line) < 2:
                continue
            if "building" in tags:
                self.things.append(("house", line))
            elif "highway" in tags and tags["highway"] not in NOT_FOR_CARS:
                self.things.append(("bridge" if tags.get("bridge", "no") != "no" else "road", line))
        extra = map_dir / "obstacles.json"
        for o in json.loads(extra.read_text(encoding="utf-8")) if extra.exists() else []:
            self.things.append((o["kind"], [net.convertLonLat2XY(*p) for p in o["line"]]))
        self.boxes = [(min(x for x, _ in line), min(y for _, y in line), max(x for x, _ in line), max(y for _, y in line)) for _, line in self.things]

    def near(self, x, y, reach):
        return [t for t, (x1, y1, x2, y2) in zip(self.things, self.boxes) if x1 - reach < x < x2 + reach and y1 - reach < y < y2 + reach]

    def beside(self, edge, width, opposite):
        """[(metres before the end of the edge, free metres, (kind, metres) of the nearest thing)]. Both sides count together,
        because the whole road can be moved a little. width: of this direction; opposite: of the other one (0: none)."""
        lane = edge.getLanes()[0]
        shape, half, out = lane.getShape(), lane.getWidth() / 2, []
        length = polyLength(shape)
        for back in range(0, max(1, int(length)), STEP):
            p, q = positionAtShapeOffset(shape, length - back), positionAtShapeOffset(shape, max(0.0, length - back - 1))
            if p == q:
                p, q = shape[-1], shape[0]
            size = math.dist(p, q) or 1
            right = (p[1] - q[1]) / size, -(p[0] - q[0]) / size
            left, free, nearest = (-right[0], -right[1]), 0.0, ("none", SEEN)
            things = self.near(*p, SEEN + 20)
            for side, own in ((right, half), (left, width + opposite - half)):
                room = SEEN
                for kind, line in things:
                    if kind == "bridge":  # this road is on it, or runs right beside it
                        gap = 0.0 if min(ray(p, side, line, True), ray(p, (-side[0], -side[1]), line, True)) < width + opposite else math.inf
                    else:
                        gap = ray(p, side, line, kind == "road") - own
                        if kind == "road":
                            gap = gap - LANE if gap > 0 else math.inf  # nearer is this road itself; one lane is the other one's half
                    if gap < room:
                        room = max(0.0, gap)
                        if room < nearest[1]:
                            nearest = kind, room
                free += max(0.0, room - PAVEMENT)
            out.append((back, 0.0 if nearest[0] == "bridge" else free, nearest))
        return out

    def around(self, x, y):
        """(kind, metres) of the nearest thing around this point that a roundabout could not cover."""
        blocks = [(k, line) for k, line in self.near(x, y, 60) if k not in ("road",)]
        return min(((k, distancePointToPolygon((x, y), line)) for k, line in blocks), key=lambda t: t[1], default=("none", 60.0))
