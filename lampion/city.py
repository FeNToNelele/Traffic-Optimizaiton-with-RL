"""From the name of a town to tested signal plans, in one command.

    python -m lampion.city Gyöngyös

1. Map: streets, buildings and facilities, cut out of one country file (no OpenStreetMap server is asked).
2. Counts: the official counting stations of the town.
3. Traffic: estimated for the morning, midday and afternoon.
4. Plans: calculated, then tested in SUMO.
5. app.json: everything the web app (lampion.app) shows.

Finished steps are kept; --again repeats all but the map. Works for Hungarian towns, because it needs the Hungarian
counts and census. The three source files go to data/sources/ and are downloaded only if they are missing.
"""

import argparse
import json
import math
import os
import pickle
import re
import subprocess
import sys
import unicodedata
import urllib.request
from pathlib import Path

import openpyxl
import sumolib

from lampion import stations, suggest
from lampion.counts import pdf_text
from lampion.osm_import import ROOT

SOURCES = ROOT / "data" / "sources"
PBF, COUNTS, POPULATION = SOURCES / "hungary.osm.pbf", SOURCES / "counts.pdf", SOURCES / "population.xlsx"
KOZUT = "https://internet.kozut.hu/download/az-orszagos-kozutak-2025-evre-vonatkozo-keresztmetszeti-forgalma/?wpdmdl=18849"
DOWNLOADS = {PBF: "https://download.geofabrik.de/europe/hungary-latest.osm.pbf", COUNTS: KOZUT,
             POPULATION: "https://www.ksh.hu/docs/eng/inspire/grid_population.xlsx"}
HOURS = ("morning", "midday", "afternoon")
STEPS = ("sources", "map", "counts", "traffic", "plans", "app")
MIN_TOWN, MAX_TOWN = 8000, 250000  # residents; smaller places rarely have traffic lights, Budapest is too big to simulate at once
STREET_TYPES = ("motorway", "trunk", "primary", "secondary", "tertiary")


def slug(name):
    """Folder name: "Gyöngyös" -> "gyongyos"."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def step(name):
    """The web app reads these lines to show the progress."""
    print(f"STEP {STEPS.index(name) + 1}/{len(STEPS)} {name}", flush=True)


def sumo_environment():
    """SUMO comes with the Python package; netconvert needs to know where it is."""
    import sumo

    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    env.setdefault("SUMO_HOME", sumo.SUMO_HOME)
    env["PATH"] = str(Path(env["SUMO_HOME"]) / "bin") + os.pathsep + env["PATH"]
    return env


# ---------- Things of the whole country, prepared once ----------

def get_sources():
    SOURCES.mkdir(parents=True, exist_ok=True)
    for file, url in DOWNLOADS.items():
        if not file.exists():
            print(f"downloading {file.name}...", flush=True)
            part = file.with_suffix(".part")
            urllib.request.urlretrieve(url, part)
            part.rename(file)


def residents_by_cell():
    rows = openpyxl.load_workbook(POPULATION, read_only=True).active.iter_rows(min_row=2, values_only=True)
    return {(int(m[1]), int(m[2])): n or 0 for cell, n in rows if (m := re.match(r"1kmN(\d+)E(\d+)", str(cell)))}


def town_list():
    """[{"name", "slug", "residents", "bbox"}], biggest first. The bbox covers the built-up area and its gates."""
    file = SOURCES / "towns.json"
    if file.exists():
        return json.loads(file.read_text(encoding="utf-8"))
    import osmium

    residents, towns, taken = residents_by_cell(), [], set()
    places = [(n.tags["name"], n.tags["place"], n.lon, n.lat)
              for n in osmium.FileProcessor(str(PBF), osmium.osm.NODE).with_filter(osmium.filter.TagFilter(("place", "city"), ("place", "town")))
              if "name" in n.tags]
    for name, _, lon, lat in sorted(places, key=lambda p: p[1] != "city"):
        near = (lon - 0.02, lat - 0.014, lon + 0.02, lat + 0.014)
        area = stations.town_area(residents, near)
        middle = stations.grid_cells([lon], [lat])[0]
        if middle in taken:
            continue  # part of a bigger town
        built = {c for c in area if residents.get(c, 0) >= stations.MIN_RESIDENTS}
        taken |= built
        people = sum(residents[c] for c in built)
        bbox = stations.missing_map(area, (0, 0, 0, 0))
        if MIN_TOWN <= people <= MAX_TOWN:
            towns.append({"name": name, "slug": slug(name), "residents": round(people), "bbox": bbox})
    towns.sort(key=lambda t: -t["residents"])
    file.write_text(json.dumps(towns, ensure_ascii=False, indent=1), encoding="utf-8")
    return towns


def counted_roads():
    """stations.read_roads for the whole country, kept because reading it takes a while."""
    file = SOURCES / "roads.pickle"
    if not file.exists():
        file.write_bytes(pickle.dumps(stations.read_roads(PBF)))
    return pickle.loads(file.read_bytes())


def country_map():
    """{"roads": [[[x, y], ...]], "towns": {slug: [x, y]}} in km for choosing a town; y grows downwards."""
    file = SOURCES / "country.json"
    if not file.exists():
        def km(lon, lat):
            return [round((lon - 16) * 75.7, 1), round((48.7 - lat) * 111.3, 1)]

        roads = []
        for number, ways in counted_roads()[0].items():
            if re.fullmatch(r"M?\d{1,2}", number):
                for nodes in ways:
                    line = [km(lon, lat) for _, lon, lat in nodes]
                    kept = [p for i, p in enumerate(line[:-1]) if i % 8 == 0] + line[-1:]
                    roads.append(kept)
        towns = {}
        for t in town_list():
            south, west, north, east = map(float, t["bbox"].split(","))
            towns[t["slug"]] = km((west + east) / 2, (south + north) / 2)
        file.write_text(json.dumps({"roads": roads, "towns": towns}), encoding="utf-8")
    return json.loads(file.read_text(encoding="utf-8"))


# ---------- What the web app shows ----------

def app_data(town):
    """Streets, junctions, plans and how sure we are, as plain numbers. Coordinates are metres, y grows downwards."""
    map_dir, outputs = ROOT / "maps" / town["slug"], ROOT / "outputs" / town["slug"]
    net = sumolib.net.readNet(str(map_dir / "map.net.xml"))
    flows = [json.loads((map_dir / f"flows_{h}.json").read_text(encoding="utf-8")) for h in HOURS]
    plans = json.loads((outputs / "signals" / "plans.json").read_text(encoding="utf-8"))
    counts = json.loads((map_dir / "count_edges.json").read_text(encoding="utf-8"))
    counted = {e for v in counts.values() for e in v["edges"]}
    streets = []
    for e in net.getEdges():
        cars = [f.get(e.getID(), 0) for f in flows]
        kind = e.getType().split(".")[-1].split("_")[0]
        if not any(cars) and kind not in STREET_TYPES:
            continue
        shape = [e.getFromNode().getCoord()[:2], *e.getShape(), e.getToNode().getCoord()[:2]]  # without gaps at the junctions
        streets.append({"line": [[round(x), round(-y)] for x, y in shape], "name": e.getName(), "cars": cars,
                        "lanes": e.getLaneNumber(), "main": kind in STREET_TYPES, "counted": e.getID() in counted})
    signals = {t.getID(): t for t in net.getTrafficLights()}
    junctions = []
    for p in plans["junctions"]:
        ends = {c[0].getEdge().getToNode() for c in signals[p["id"]].getConnections()}
        xs, ys = zip(*(n.getCoord()[:2] for n in ends))
        roads = {}
        for a, _, _ in signals[p["id"]].getConnections():
            e = a.getEdge()
            roads[e.getID()] = {"name": e.getName(), "cars": [f.get(e.getID(), 0) for f in flows], "lanes": e.getLaneNumber()}
        if p["name"] == p["id"]:  # only very short streets lead to it
            p["name"] = " / ".join(sorted({r["name"] for r in roads.values() if r["name"]}))
        junctions.append({**p, "x": round(sum(xs) / len(xs)), "y": round(-sum(ys) / len(ys)), "roads": list(roads.values())})
    accuracy = {h: json.loads((outputs / f"accuracy_{h}.json").read_text(encoding="utf-8")) for h in HOURS}
    return {"name": town["name"], "slug": town["slug"], "residents": town["residents"], "hours": HOURS, "streets": streets,
            "junctions": junctions, "judged": plans["judged"], "verdict": plans["verdict"], "accuracy": accuracy,
            "suggestions": {h: suggest.suggestions(junctions, h) for h in HOURS}}


# ---------- The steps ----------

def run(town, again=False):
    env, map_dir, outputs = sumo_environment(), ROOT / "maps" / town["slug"], ROOT / "outputs" / town["slug"]

    def module(name, *args, **options):
        return subprocess.Popen([sys.executable, "-m", f"lampion.{name}", *map(str, args)], cwd=ROOT, env=env, **options)

    def wait(*processes):
        if any([p.wait() for p in processes]):
            raise SystemExit(f"{town['name']}: this step failed, see the messages above")

    step("map")
    if not (map_dir / "junctions.json").exists():
        wait(module("osm_import", town["slug"], "--bbox", town["bbox"], "--pbf", PBF))

    step("counts")
    count_file = map_dir / "count_edges.json"
    if not count_file.exists():
        net = sumolib.net.readNet(str(map_dir / "map.net.xml"))
        found, lost, _ = stations.place(net, *counted_roads(), pdf_text(COUNTS), residents_by_cell())
        count_file.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(found)} counting stations{', not placed: ' + ', '.join(lost) if lost else ''}", flush=True)

    step("traffic")
    todo = [h for h in HOURS if again or not (outputs / f"accuracy_{h}.json").exists()]
    wait(*(module("demand", town["slug"], "--population", POPULATION, "--counts", COUNTS, "--hour", h) for h in todo))

    step("plans")
    if again or todo or not (outputs / "signals" / "plans.json").exists():
        wait(module("optimize", town["slug"]))

    step("app")
    (outputs / "app.json").write_text(json.dumps(app_data(town), ensure_ascii=False), encoding="utf-8")
    print(f"{town['name']} is ready", flush=True)


def main():
    parser = argparse.ArgumentParser(description="From the name of a town to tested signal plans.")
    parser.add_argument("town", help="name of a Hungarian town")
    parser.add_argument("--again", action="store_true", help="calculate traffic and plans again, keep the map")
    args = parser.parse_args()
    step("sources")
    get_sources()
    town = next((t for t in town_list() if t["slug"] == slug(args.town)), None)
    if not town:
        raise SystemExit(f"{args.town}: not found among the Hungarian towns with {MIN_TOWN} to {MAX_TOWN} residents")
    run(town, args.again)


if __name__ == "__main__":
    main()
