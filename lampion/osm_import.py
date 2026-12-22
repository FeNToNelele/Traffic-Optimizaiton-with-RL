"""Import an area from OpenStreetMap into a SUMO network.

Downloads the roads of a rectangle, builds a SUMO network with netconvert, then lists
every signalised junction with its street names and approaches, and one traffic
measurement point on each approach (used by lampion.traffic).

    python -m lampion.osm_import eger --bbox 47.8966,20.3627,47.9134,20.3871

To avoid loading the OpenStreetMap servers, cut the area out of a downloaded country file
instead (e.g. https://download.geofabrik.de/europe/hungary.html). This also keeps buildings
and facilities, which lampion.demand needs:

    python -m lampion.osm_import eger --bbox 47.862,20.315,47.945,20.430 --pbf hungary.osm.pbf

Output in maps/<name>/:
    area.osm.xml      raw OpenStreetMap data
    map.net.xml       SUMO network
    junctions.json    signalised junctions, their approaches and lane counts
    segments.json     measurement points, one per approach
"""

import argparse
import json
import os
import shutil
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

import sumolib

ROOT = Path(__file__).resolve().parent.parent
# Public Overpass servers, tried in order until one answers.
OVERPASS_URLS = [
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]
# Measurement point distance upstream of the stop line: far enough to be on the
# approach road itself, not inside the junction.
POINT_BEFORE_JUNCTION_M = 30
# Shorter approaches are links inside a bigger junction, not real roads.
MIN_APPROACH_M = 20


def download_osm(bbox, out_file):
    south, west, north, east = bbox
    query = f'[out:xml][timeout:120];(way["highway"]({south},{west},{north},{east}););(._;>;);out body;'
    data = urllib.parse.urlencode({"data": query}).encode()
    errors = []
    for url in OVERPASS_URLS:
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "lampion-osm-import"})
            with urllib.request.urlopen(req, timeout=180) as response:
                body = response.read()
        except Exception as e:
            errors.append(f"{url}: {e}")
            continue
        if b"<osm" in body[:500]:
            out_file.write_bytes(body)
            return
        errors.append(f"{url}: no map data in the answer")
    # Fallback: the main OpenStreetMap API. Gives everything (not only roads), and only
    # for small areas (max 50,000 points), but it is the most reliable server.
    url = f"https://api.openstreetmap.org/api/0.6/map?bbox={west},{south},{east},{north}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "lampion-osm-import"})
        with urllib.request.urlopen(req, timeout=180) as response:
            out_file.write_bytes(response.read())
            return
    except Exception as e:
        errors.append(f"{url}: {e}")
    raise SystemExit("OpenStreetMap download failed:\n  " + "\n  ".join(errors))


def extract_osm(pbf, bbox, out_file):
    """Cut roads, turn restrictions, buildings, land use and facilities out of a .osm.pbf file."""
    import osmium

    south, west, north, east = bbox
    keep = ("highway", "building", "landuse", "amenity", "shop", "office")

    def inside(location):
        return location.valid() and south <= location.lat <= north and west <= location.lon <= east

    ways = set()
    with osmium.BackReferenceWriter(str(out_file), ref_src=str(pbf), overwrite=True) as writer:
        for o in osmium.FileProcessor(str(pbf)).with_locations():
            if o.is_node():
                if inside(o.location) and any(k in o.tags for k in keep):
                    writer.add(o)
            elif o.is_way():
                if any(k in o.tags for k in keep) and any(inside(n.location) for n in o.nodes):
                    ways.add(o.id)
                    writer.add(o)
            elif o.tags.get("type") == "restriction":
                if all(m.ref in ways for m in o.members if m.type == "w"):
                    writer.add(o)


def netconvert_binary():
    found = shutil.which("netconvert")
    if found:
        return found
    if "SUMO_HOME" in os.environ:
        return str(Path(os.environ["SUMO_HOME"]) / "bin" / "netconvert")
    raise SystemExit("netconvert not found: install SUMO and set SUMO_HOME")


def build_network(osm_file, net_file):
    # The urban types matter: without them streets that have no speed limit in OSM get 80-100 km/h.
    typemaps = [Path(os.environ.get("SUMO_HOME", "")) / "data" / "typemap" / f
                for f in ("osmNetconvert.typ.xml", "osmNetconvertUrbanDe.typ.xml")]
    cmd = [
        netconvert_binary(),
        "--osm-files", str(osm_file),
        "--output-file", str(net_file),
        "--keep-edges.by-vclass", "passenger",  # cars only for now
        "--remove-edges.isolated",
        "--geometry.remove", "--roundabouts.guess", "--ramps.guess",
        "--junctions.join",  # merge the many OSM nodes of one big junction
        "--tls.guess-signals", "--tls.discard-simple", "--tls.join",
        "--output.street-names", "--output.original-names",
        "--no-warnings",
    ]
    if all(t.exists() for t in typemaps):
        cmd += ["--type-files", ",".join(map(str, typemaps))]
    subprocess.run(cmd, check=True)


def point_before_end(shape, distance):
    """Point `distance` metres before the end of a polyline (or its start if shorter)."""
    remaining = distance
    for (x1, y1), (x2, y2) in zip(reversed(shape[:-1]), reversed(shape[1:])):
        length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        if length >= remaining:
            t = remaining / length
            return x2 + (x1 - x2) * t, y2 + (y1 - y2) * t
        remaining -= length
    return shape[0]


def describe_junctions(net_file):
    net = sumolib.net.readNet(str(net_file))
    junctions, segments = [], []
    for tls in net.getTrafficLights():
        incoming = {}
        for in_lane, _out_lane, _link in tls.getConnections():
            edge = in_lane.getEdge()
            incoming[edge.getID()] = edge
        approaches = []
        for edge in incoming.values():
            if edge.getLength() < MIN_APPROACH_M:
                continue
            x, y = point_before_end(edge.getShape(), POINT_BEFORE_JUNCTION_M)
            lon, lat = net.convertXY2LonLat(x, y)
            street = edge.getName() or "unnamed road"
            seg_id = f"{tls.getID()}:{edge.getID()}"
            approaches.append({"edge": edge.getID(), "street": street, "lanes": edge.getLaneNumber(),
                               "segment": seg_id})
            segments.append({"id": seg_id, "name": street, "lat": round(lat, 6), "lon": round(lon, 6)})
        if not approaches:
            continue
        nodes = {e.getToNode() for e in incoming.values()}
        x = sum(n.getCoord()[0] for n in nodes) / len(nodes)
        y = sum(n.getCoord()[1] for n in nodes) / len(nodes)
        lon, lat = net.convertXY2LonLat(x, y)
        streets = sorted({a["street"] for a in approaches if a["street"] != "unnamed road"})
        junctions.append({"id": tls.getID(), "name": " / ".join(streets) or tls.getID(),
                          "lat": round(lat, 6), "lon": round(lon, 6), "approaches": approaches})
    return junctions, segments


def main():
    parser = argparse.ArgumentParser(description="Import an OpenStreetMap area into SUMO.")
    parser.add_argument("name", help="folder name under maps/, e.g. eger")
    parser.add_argument("--bbox", required=True, help="south,west,north,east in degrees")
    parser.add_argument("--pbf", type=Path, help="cut the area out of this file instead of downloading it")
    parser.add_argument("--reuse-osm", action="store_true", help="skip the download if area.osm.xml exists")
    args = parser.parse_args()

    bbox = [float(v) for v in args.bbox.split(",")]
    out_dir = ROOT / "maps" / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    osm_file, net_file = out_dir / "area.osm.xml", out_dir / "map.net.xml"

    if args.pbf:
        print(f"extracting the area from {args.pbf}...")
        extract_osm(args.pbf, bbox, osm_file)
    elif not (args.reuse_osm and osm_file.exists()):
        print("downloading OpenStreetMap data...")
        download_osm(bbox, osm_file)
    print("building SUMO network...")
    build_network(osm_file, net_file)
    junctions, segments = describe_junctions(net_file)

    (out_dir / "junctions.json").write_text(json.dumps(junctions, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "segments.json").write_text(json.dumps(segments, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(junctions)} signalised junctions, {len(segments)} measurement points -> {out_dir}")
    for j in junctions:
        print(f"  {j['name']}  ({len(j['approaches'])} approaches)")


if __name__ == "__main__":
    main()
