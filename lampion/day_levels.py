"""How busy each month and Sundays are, compared to an average weekday (Magyar Közút, yearly PDF).

Get "A közúti forgalom figyelemmel kísérése, I. kötet" from
https://internet.kozut.hu/kozerdeku-adatok/orszagos-kozuti-adatbank/forgalomszamlalas/

    python -m lampion.day_levels monitor.pdf --map eger

Uses the town's stations (maps/<name>/count_edges.json) that are counted all year. Writes
maps/<name>/day_levels.json: {"weekday" | "sunday": [January, ..., December]}. Multiply the
flows of lampion.demand by the level, e.g. 0.88 for a weekday in January.

The levels are for whole days. On Sundays the hours also differ (no morning peak), so use
the Sunday level only with the midday flows.
"""

import argparse
import json
import re
import statistics
from pathlib import Path

from lampion.counts import ROOT, pdf_text

TITLE = "Havi átlagos napi forgalom 2"
# "2501  3+ 611  Eger  6384  Heves Vármegyei Igazgatóság": road, km, town, station, operator
HEADER = re.compile(r"^\s*\S+\s+\d+\+\s*\d+\s{2,}.*?\s{2,}(\d+)\s{2,}", re.M)
LABELS = re.compile(r"Január|Február|Március|Április|Május|Június|Július|Augusztus|Szeptember|Október|November|December"
                    r"|\d{4}\. év|Átlagos|Vasárnap|Hétköznap")


def parse(text):
    """{station code: {"weekday": [12 levels], "sunday": [12 levels]}}; doubtful tables are left out."""
    levels = {}
    for table in text.split(TITLE)[1:]:
        header = HEADER.search(table)
        volumes = []
        for line in table.splitlines():
            n = [int(x) for x in re.findall(r"\d+", LABELS.sub(" ", line))]
            # Rows start with: all vehicles, the same in car units, motor vehicles, in car units.
            if (len(n) >= 4 and n[0] > 50 and n[1] >= 0.9 * n[0] and 0.6 * n[0] < n[2] <= n[0]
                    and 0.9 * n[2] <= n[3] <= n[1]):
                volumes.append(n[2])
        if not header or len(volumes) != 39:
            continue
        # 12 months and the year, each with: average day, Sunday, weekday.
        rows = [volumes[i:i + 3] for i in range(0, 39, 3)]
        saturdays = [(7 * day - 5 * weekday - sunday) / weekday for day, sunday, weekday in rows]
        year_day, _, year_weekday = rows[12]
        if (all(0.2 < s < 2 for s in saturdays)
                and abs(statistics.mean(r[0] for r in rows[:12]) / year_day - 1) < 0.03):
            levels[header[1]] = {"weekday": [r[2] / year_weekday for r in rows[:12]],
                                 "sunday": [r[1] / year_weekday for r in rows[:12]]}
    return levels


def main():
    parser = argparse.ArgumentParser(description="Import how busy each month and Sundays are.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--map", required=True, help="folder name under maps/")
    args = parser.parse_args()

    map_dir = ROOT / "maps" / args.map
    levels = parse(pdf_text(args.pdf, "-layout"))
    stations = json.loads((map_dir / "count_edges.json").read_text(encoding="utf-8"))
    own = {s: levels[s] for s in stations if s in levels}
    if not own:
        raise SystemExit("none of the town's stations is counted all year")
    out = {day: [round(statistics.mean(s[day][m] for s in own.values()), 2) for m in range(12)]
           for day in ("weekday", "sunday")}
    out_file = map_dir / "day_levels.json"
    out_file.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"from {', '.join(stations[s]['road'] for s in own)}")
    for day, values in out.items():
        print(f"{day:<8}", *values)
    print("->", out_file)


if __name__ == "__main__":
    main()
