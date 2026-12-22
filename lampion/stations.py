"""Find the official counting stations of a town on the map (Magyar Közút counts, any Hungarian town).

    python -m lampion.stations mako --pbf hungary.osm.pbf --counts counts.pdf --population grid_population.xlsx

The counts say "road 25, from km 13.147 to km 15.508". Two kinds of marks tie such kilometres to the map:
kilometre stones in OpenStreetMap, and junctions: road sections that meet share a junction code in the PDF.

Counted roads that cross the edge of the built-up area become gates, where outside traffic enters.
Writes maps/<name>/count_edges.json for lampion.demand. An existing file is never overwritten.
On small roads with few marks about 1 in 12 stations lands on a wrong section, so look at the result.
"""

import argparse
import heapq
import json
import math
import re
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np
import openpyxl
import sumolib
from pyproj import Transformer
from scipy.spatial import cKDTree

from lampion.counts import ROOT, parse, pdf_text

# Like counts.SECTION, but with the kilometre of the station and the junction codes of both ends.
SECTION = re.compile(r"^(?P<road>\S+) .+? (?:\S+ vármegye|Budapest) (?P<at>\d+\+ ?\d+) (?P<a>\d+ \+ \d+) (?P<b>\d+ \+ \d+) "
                     r"(?P<from_node>\S+) (?P<to_node>\S+) .*% (?P<station>\S+)$", re.M)
ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential"}
STEP_KM = 0.025  # distance of the points along a road
MIN_RESIDENTS = 200  # per km2 in the built-up area
TO_GRID = Transformer.from_crs(4326, 3035, always_xy=True)


def flat_km(points):
    """(lon, lat) to flat kilometres; good enough to find what is near what in Hungary."""
    return np.radians(np.asarray(points)[:, :2]) * 6371 * [math.cos(math.radians(47.2)), 1]


def distance_km(p, q):
    return math.radians(1) * 6371 * math.hypot((p[0] - q[0]) * math.cos(math.radians((p[1] + q[1]) / 2)), p[1] - q[1])


# ---------- Reading ----------

def read_sections(text):
    def km(s):
        whole, metres = s.split("+")
        return int(whole) + int(metres) / 1000

    return [{**m.groupdict(), "at": km(m["at"]), "a": km(m["a"]), "b": km(m["b"])} for m in SECTION.finditer(text)]


def read_roads(pbf):
    """({road number: [[(node id, lon, lat), ...] per way]}, [kilometre stones as (lon, lat, km, road or None)])."""
    import osmium

    stones, ways = [], defaultdict(list)
    for n in osmium.FileProcessor(str(pbf), osmium.osm.NODE).with_filter(osmium.filter.TagFilter(("highway", "milestone"))):
        km = re.match(r"\s*(\d+)(?:[.,](\d+))?", n.tags.get("distance", ""))
        if km:
            stones.append((n.lon, n.lat, float(f"{km[1]}.{km[2] or 0}"), n.tags.get("ref", "").replace(" ", "") or None))
    for w in (osmium.FileProcessor(str(pbf)).with_locations().with_filter(osmium.filter.EntityFilter(osmium.osm.WAY))
              .with_filter(osmium.filter.KeyFilter("ref"))):
        if w.tags.get("highway") in ROADS:
            nodes = [(n.ref, n.lon, n.lat) for n in w.nodes if n.location.valid()]
            for ref in w.tags["ref"].split(";"):
                ways[ref.strip()].append(nodes)
    return ways, stones


# ---------- A road as one line, and official kilometres along it ----------

def road_line(ways):
    """The road from end to end as points every 25 m: array of (lon, lat, km along the line)."""
    pos, graph = {}, defaultdict(dict)
    for nodes in ways:
        for p, q in zip(nodes, nodes[1:]):
            pos[p[0]], pos[q[0]] = p[1:], q[1:]
            graph[p[0]][q[0]] = graph[q[0]][p[0]] = distance_km(p[1:], q[1:])
    parts, seen = [], set()
    for n in list(graph):
        if n not in seen:
            seen.add(n)
            part = [n]
            for x in part:  # grows while we walk through it
                new = [y for y in graph[x] if y not in seen]
                seen.update(new)
                part += new
            parts.append(part)
    # Join the parts, nearest first: roundabouts have no number, and a road can follow another one for a while.
    parts = sorted(parts, key=len, reverse=True)[:40]
    points = [flat_km([pos[n] for n in p]) for p in parts]
    trees = [cKDTree(p) for p in points]
    links = []
    for i in range(len(parts)):
        for j in range(i):
            d, k = trees[j].query(points[i], distance_upper_bound=5)
            m = int(np.argmin(d))
            if np.isfinite(d[m]):
                links.append((d[m], i, j, parts[i][m], parts[j][k[m]]))
    group = list(range(len(parts)))
    for _, i, j, a, b in sorted(links):
        if group[i] != group[j]:
            graph[a][b] = graph[b][a] = distance_km(pos[a], pos[b])
            group = [group[j] if g == group[i] else g for g in group]

    def farthest(start):
        best, previous, heap = {start: 0}, {}, [(0, start)]
        while heap:
            d, x = heapq.heappop(heap)
            for y, length in graph[x].items():
                if d + length < best.get(y, math.inf):
                    best[y], previous[y] = d + length, x
                    heapq.heappush(heap, (d + length, y))
        return max(best, key=best.get), previous, best

    start = farthest(parts[0][0])[0]
    end, previous, along = farthest(start)
    path = [end]
    while path[-1] != start:
        path.append(previous[path[-1]])
    corners = np.array([(*pos[n], along[n]) for n in reversed(path)])
    s = np.append(np.arange(0, corners[-1, 2], STEP_KM), corners[-1, 2])
    return np.column_stack([np.interp(s, corners[:, 2], corners[:, i]) for i in (0, 1)] + [s])


def consistent(marks):
    """The longest run of marks (km along the line, official km) that agree: in one direction, 1 km is 1 km."""
    best = []
    for sign in (1, -1):
        m = sorted(set(marks), key=lambda x: (sign * x[0], x[1]))
        run = []  # (length of the best run ending here, the mark before)
        for i, (s, km) in enumerate(m):
            before = [(run[j][0], j) for j in range(i)
                      if km > m[j][1] and abs(km - m[j][1] - sign * (s - m[j][0])) < 0.12 + 0.04 * sign * (s - m[j][0])]
            length, j = max(before, default=(0, None))
            run.append((length + 1, j))
        if run and max(run)[0] > len(best):
            i = max(range(len(run)), key=lambda k: run[k][0])
            best = []
            while i is not None:
                best.append(m[i])
                i = run[i][1]
    return sorted(best, key=lambda x: x[1])


def with_ends(marks, length, first, last, single_section):
    """For a road with few marks: if its length on the map fits the official one, its ends are marks too."""
    found = consistent(marks)
    if len(found) >= 3 or abs(length - (last - first)) > 0.1 + 0.04 * length:
        return found
    fits = [consistent(marks + ends) for ends in ([(0, first), (length, last)], [(0, last), (length, first)])]
    score = [len({round(km, 2) for _, km in f}) for f in fits]
    if score[0] != score[1]:
        return fits[score[1] > score[0]]
    # The direction is unknown, which only matters if there are several sections.
    return fits[0] if single_section else found


def convert(x, xs, ys):
    """Interpolate; outside the known range go on with 1 km per km."""
    order = np.argsort(xs)
    xs, ys = np.asarray(xs)[order], np.asarray(ys)[order]
    sign = 1 if ys[-1] > ys[0] else -1
    return float(np.interp(x, xs, ys)) + sign * (min(0, x - xs[0]) + max(0, x - xs[-1]))


def locate_roads(wanted, ways, stones, sections):
    """{road: (line, marks)} for the wanted road numbers."""
    by_road, nodes = defaultdict(list), defaultdict(set)
    for s in sections:
        by_road[s["road"]].append(s)
        nodes[s["from_node"]].add((s["road"], s["a"]))
        nodes[s["to_node"]].add((s["road"], s["b"]))
    crossing = {(r, km, other) for ends in nodes.values() for r, km in ends if r in wanted for other, _ in ends if other != r}
    lines = {r: road_line(ways[r]) for r in wanted | {o for *_, o in crossing} if r in ways}
    trees = {r: cKDTree(flat_km(line)) for r, line in lines.items()}

    marks = defaultdict(list)
    for lon, lat, km, ref in stones:
        near = [(*trees[r].query(flat_km([(lon, lat)])[0]), r) for r in ([ref] if ref else wanted) if r in trees]
        if near and min(near)[0] < 0.03:
            _, i, r = min(near)
            marks[r].append((lines[r][i, 2], km))
    for r, km, other in crossing:
        if r in lines and other in lines:
            d, _ = trees[other].query(flat_km(lines[r]), distance_upper_bound=0.05)
            s = lines[r][np.isfinite(d), 2]
            if len(s):
                # A roundabout or dual carriageway gives several points for one junction.
                places = np.split(s, np.flatnonzero(np.diff(s) > 0.3) + 1)
                if len(places) <= 4:
                    marks[r] += [((p[0] + p[-1]) / 2, km) for p in places]
    out = {}
    for r in wanted & set(lines):
        road = by_road[r]
        out[r] = lines[r], with_ends(marks[r], lines[r][-1, 2], min(s["a"] for s in road), max(s["b"] for s in road), len(road) == 1)
    return out


# ---------- The town ----------

def grid_cells(lons, lats):
    east, north = TO_GRID.transform(lons, lats)
    return list(zip((np.asarray(north) // 1000).astype(int).tolist(), (np.asarray(east) // 1000).astype(int).tolist()))


def town_area(residents, bbox):
    """Census cells of the built-up area around the most populous cell of the map, and the empty cells next to it
    (industry and shopping areas have few residents)."""
    west, south, east, north = bbox
    on_map = set(grid_cells(*(g.ravel() for g in np.meshgrid(np.linspace(west, east, 60), np.linspace(south, north, 60)))))

    def around(c):
        return [(c[0] + i, c[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]

    built = [max(on_map, key=lambda c: residents.get(c, 0))]
    for c in built:  # grows while we walk through it
        built += [n for n in around(c) if n not in built and residents.get(n, 0) >= MIN_RESIDENTS]
    return set(built) | {n for c in built for n in around(c) if residents.get(n, 0) < MIN_RESIDENTS}


def missing_map(area, bbox):
    """The --bbox (south,west,north,east) the map should have had, or None if it covers the town and its gates."""
    rows, columns = zip(*area)
    margin = 500
    norths, easts = [min(rows) * 1000 - margin, (max(rows) + 1) * 1000 + margin], [min(columns) * 1000 - margin, (max(columns) + 1) * 1000 + margin]
    lon, lat = TO_GRID.transform([easts[0], easts[0], easts[1], easts[1]], norths * 2, direction="INVERSE")
    west, south, east, north = bbox
    if min(lat) >= south and min(lon) >= west and max(lat) <= north and max(lon) <= east:
        return None
    return f"{min(lat):.3f},{min(lon):.3f},{max(lat):.3f},{max(lon):.3f}"


def without_short_runs(inside, shortest_out, shortest_in):
    """Close short gaps and drop short pieces: they come from the raggedness of the grid."""
    inside = inside.copy()
    for value, shortest in ((False, shortest_out), (True, shortest_in)):
        borders = [0, *(np.flatnonzero(np.diff(inside.astype(int))) + 1), len(inside)]
        for a, b in list(zip(borders, borders[1:]))[1:-1]:
            if inside[a] == value and b - a < shortest / STEP_KM:
                inside[a:b] = not value
    return inside


def find_edges(net, line, i, towards):
    """[edge in the direction of growing (towards=1) or falling (-1) position, the opposite edge], or None."""
    x, y = net.convertLonLat2XY(*line[i, :2])
    (x1, y1), (x2, y2) = [net.convertLonLat2XY(*line[k, :2]) for k in (max(0, i - 1), min(len(line) - 1, i + 1))]
    found = []
    for sign in (towards, -towards):
        best = []
        for e, d in net.getNeighboringEdges(x, y, 60):
            road = e.getType().split(".")[-1]
            if not e.allows("passenger") or road.endswith("_link"):
                continue
            shape = e.getShape()
            a, b = min(zip(shape, shape[1:]), key=lambda s: sumolib.geomhelper.distancePointToLine((x, y), *s))
            along = ((b[0] - a[0]) * (x2 - x1) + (b[1] - a[1]) * (y2 - y1)) * sign
            if along > 0.8 * math.dist(a, b) * math.hypot(x2 - x1, y2 - y1):
                # Side streets are unnumbered and minor: prefer the bigger road.
                minor = ["motorway", "trunk", "primary", "secondary", "tertiary", road].index(road)
                best.append((d + 5 * minor, e.getID()))
        if not best:
            return None
        found.append(min(best)[1])
    return found if found[0] != found[1] else None


def place(net, ways, stones, counts_text, residents):
    """The contents of count_edges.json, the counted roads that could not be placed, and missing_map()."""
    sections = read_sections(counts_text)
    volumes = {(s, r["road"], r["from_km"]): r["design_hour_vehicles"] for s, v in parse(counts_text).items() for r in v}
    sections = [s for s in sections if (s["station"], s["road"], s["a"]) in volumes]
    x1, y1, x2, y2 = net.getBoundary()
    (west, south), (east, north) = net.convertXY2LonLat(x1, y1), net.convertXY2LonLat(x2, y2)
    bbox = west, south, east, north
    area = town_area(residents, bbox)
    wanted = {s["road"] for s in sections
              if any(west < lon < east and south < lat < north for w in ways.get(s["road"], []) for _, lon, lat in w)}

    out, lost = {}, []

    def add(section, road, line, i, towards, gate):
        edges = find_edges(net, line, i, towards)
        if not edges:
            lost.append(f"{road} ({section['station']})")
            return
        key, n = section["station"], 2
        while key in out:  # one count can stand for several places
            key, n = f"{section['station']}-{n}", n + 1
        out[key] = {"road": road, "edges": edges, "gate": gate, "vehicles": section["vehicles"]}

    for road, (line, marks) in sorted(locate_roads(wanted, ways, stones, sections).items()):
        own = [{**s, "vehicles": volumes[s["station"], road, s["a"]]} for s in sections if s["road"] == road]
        inside = without_short_runs(np.array([c in area for c in grid_cells(line[:, 0], line[:, 1])]), 1.0, 0.4)
        borders = np.flatnonzero(np.diff(inside.astype(int)))
        motorway = re.match(r"M\d", road)
        if not inside.any() or motorway and len(borders) != 1:
            continue  # not in the town, or a motorway that only passes it
        s, km = zip(*marks) if len(marks) > 1 else ((), ())
        used = set()
        for i in borders:
            outwards = 1 if inside[i] else -1
            i = int(np.clip(i + outwards * round(0.1 / STEP_KM), 0, len(line) - 1))
            if s:
                here = convert(line[i, 2], s, km)
                section = next((x for x in own if x["a"] <= here <= x["b"]), None)
            else:  # kilometres unknown: the typical count of the road
                section = {"station": f"road-{road}", "a": None, "vehicles": statistics.median(x["vehicles"] for x in own)}
            if section:
                used.add((section["station"], section["a"]))
                add(section, road, line, i, -outwards, True)
            else:
                lost.append(road)
        if s and not motorway:
            for x in own:
                at = convert(min(max(x["at"], x["a"] + 0.05), x["b"] - 0.05), km, s)
                i = int(np.abs(line[:, 2] - at).argmin())
                if (x["station"], x["a"]) not in used and 0 <= at <= line[-1, 2] and inside[i]:
                    add(x, road, line, i, 1, False)
    return out, lost, missing_map(area, bbox)


def main():
    parser = argparse.ArgumentParser(description="Find the official counting stations of a town on its map.")
    parser.add_argument("name", help="folder name under maps/")
    parser.add_argument("--pbf", type=Path, required=True, help="OpenStreetMap file of the whole country")
    parser.add_argument("--counts", type=Path, required=True, help="Magyar Közút yearly counts (pdf)")
    parser.add_argument("--population", type=Path, required=True, help="KSH 1 km census grid (xlsx)")
    args = parser.parse_args()

    map_dir = ROOT / "maps" / args.name
    out_file = map_dir / "count_edges.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists; rename or delete it first")
    net = sumolib.net.readNet(str(map_dir / "map.net.xml"))
    rows = openpyxl.load_workbook(args.population, read_only=True).active.iter_rows(min_row=2, values_only=True)
    residents = {(int(m[1]), int(m[2])): n or 0 for cell, n in rows if (m := re.match(r"1kmN(\d+)E(\d+)", str(cell)))}
    stations, lost, bbox = place(net, *read_roads(args.pbf), pdf_text(args.counts), residents)
    out_file.write_text(json.dumps(stations, ensure_ascii=False, indent=1), encoding="utf-8")

    for s, v in stations.items():
        print(f"{s:<12}{v['road']:<8}{'gate' if v['gate'] else 'inside':<8}{v['vehicles']:>6.0f}/h  "
              f"{net.getEdge(v['edges'][0]).getName()}")
    print(f"{sum(v['gate'] for v in stations.values())} gates, {sum(not v['gate'] for v in stations.values())} stations inside"
          f"{', not placed: ' + ', '.join(lost) if lost else ''} -> {out_file}")
    if bbox:
        print(f"WARNING: the map is smaller than the town, so some gates are missing. Import it again with --bbox {bbox}")


if __name__ == "__main__":
    main()
