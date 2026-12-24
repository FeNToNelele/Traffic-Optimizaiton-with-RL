"""Import official Hungarian road counts (Magyar Közút, yearly PDF).

Get "Az országos közutak <year>. évre vonatkozó keresztmetszeti forgalma" from
https://internet.kozut.hu/kozerdeku-adatok/orszagos-kozuti-adatbank/forgalomszamlalas/

    python -m lampion.counts counts.pdf --map eger-center

Needs maps/<name>/count_stations.json: which counting station covers which approach
({segment id: station code}, checked by hand). Writes maps/<name>/counts.json.

All volumes are for the whole road, both directions together.
"""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# One road section, e.g. "25 II. rendű főút Heves vármegye 13+ 905 13 + 147 15 + 508 C100148
# C100339 2,366 L a 3 M 4 2024 felszorzott 10,0% 3103". Fictive stations have no year.
SECTION = re.compile(
    r"^(?P<road>\S+) .+? (?:\S+ vármegye|Budapest) \d+\+ ?\d+ "
    r"(?P<from_km>\d+) \+ (?P<from_m>\d+) (?P<to_km>\d+) \+ (?P<to_m>\d+) "
    r".*?(?: (?P<year>\d{4}))? (?P<source>mért|képzett|felszorzott|becsült)(?: \d+)? "
    r"(?P<error>\d+,\d)% (?P<station>\S+)$", re.M)
# The volumes of a station: its code, then 19 numbers. PCU = passenger car units.
VOLUMES = re.compile(r"^(?P<station>\S+) (?P<design_hour_pcu>\d+) \d+ \d+ (?P<daily>\d+) (?P<daily_pcu>\d+)(?: \d+){6} \d+ "
                     r"(?P<bus>\d+) (?P<long_bus>\d+) (?P<truck>\d+) (?P<trailer>\d+) (?P<semitrailer>\d+) \d+ \d+$", re.M)


def pdf_text(pdf, mode="-raw"):
    if not shutil.which("pdftotext"):
        raise SystemExit("pdftotext not found: it comes with Git for Windows (mingw64/bin) and TeX Live")
    return subprocess.run(["pdftotext", mode, "-enc", "UTF-8", str(pdf), "-"],
                          check=True, capture_output=True, encoding="utf-8").stdout


def parse(text):
    """{station code: [section, ...]}; a station can cover several sections."""
    volumes = {m["station"]: m for m in VOLUMES.finditer(text)}
    stations = {}
    for s in SECTION.finditer(text):
        v = volumes.get(s["station"])
        if not v:
            continue
        daily, daily_pcu, hour_pcu = int(v["daily"]), int(v["daily_pcu"]), int(v["design_hour_pcu"])
        stations.setdefault(s["station"], []).append({
            "road": s["road"],
            "from_km": int(s["from_km"]) + int(s["from_m"]) / 1000,
            "to_km": int(s["to_km"]) + int(s["to_m"]) / 1000,
            "daily_vehicles": daily,
            "design_hour_vehicles": round(hour_pcu * daily / daily_pcu),
            "bus_share": round((int(v["bus"]) + int(v["long_bus"])) / daily, 4),
            "truck_share": round(int(v["truck"]) / daily, 4),
            "trailer_share": round((int(v["trailer"]) + int(v["semitrailer"])) / daily, 4),
            "error_pct": float(s["error"].replace(",", ".")),  # of the daily volume, 90% confidence
            "source": s["source"],
            "last_counted": int(s["year"]) if s["year"] else None,
        })
    return stations


def main():
    parser = argparse.ArgumentParser(description="Import Magyar Közút road counts for a map.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--map", required=True, help="folder name under maps/")
    args = parser.parse_args()

    map_dir = ROOT / "maps" / args.map
    station_of = json.loads((map_dir / "count_stations.json").read_text(encoding="utf-8"))
    names = {s["id"]: s["name"] for s in json.loads((map_dir / "segments.json").read_text(encoding="utf-8"))}
    stations = parse(pdf_text(args.pdf))

    counts = {}
    for segment, station in station_of.items():
        if len(stations.get(station, [])) != 1:
            raise SystemExit(f"station {station}: expected 1 section, found {len(stations.get(station, []))}")
        counts[segment] = {"station": station, **stations[station][0]}
    out_file = map_dir / "counts.json"
    out_file.write_text(json.dumps(counts, ensure_ascii=False, indent=1), encoding="utf-8")

    for segment, c in counts.items():
        print(f"{names[segment]:<24} {c['daily_vehicles']:>6}/day {c['design_hour_vehicles']:>5}/h  "
              f"±{c['error_pct']:.0f}%  {c['source']}, counted {c['last_counted']}")
    print(f"{len(counts)} of {len(names)} approaches have a count -> {out_file}")


if __name__ == "__main__":
    main()
