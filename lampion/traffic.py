"""Collect live traffic speeds from two independent sources (TomTom and HERE).

Both sources are queried every run. If one fails, the other still gives a value.
When both work, they are compared, and a large disagreement is flagged.

Run once:            python -m lampion.traffic
Run every hour:      python -m lampion.traffic --every 60

API keys are read from the .env file in the project root:
    TOMTOM_API_KEY=...
    HERE_API_KEY=...
"""

import argparse
import csv
import json
import math
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Above these confidence values the provider says the speed comes from live probes,
# below it is partly or fully a historical estimate.
LIVE_CONFIDENCE = {"tomtom": 0.6, "here": 0.7}
# Two live readings further apart than this are flagged as a disagreement.
MAX_DISAGREEMENT = 0.20
# A HERE road segment counts as "the same road" if it passes this close to the point.
MATCH_RADIUS_M = 40

FIELDS = ["time", "segment", "source", "speed_kmh", "free_flow_kmh", "confidence", "live", "note"]


def load_env(path=ROOT / ".env"):
    """Put KEY=VALUE lines from .env into os.environ (existing values win)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_json(url):
    with urllib.request.urlopen(url, timeout=20) as response:
        return json.load(response)


def reading(source, speed, free_flow, confidence, note=""):
    return {
        "source": source,
        "speed_kmh": round(speed, 1),
        "free_flow_kmh": round(free_flow, 1),
        "confidence": round(confidence, 2),
        "live": confidence >= LIVE_CONFIDENCE[source],
        "note": note,
    }


# ---------- TomTom: one request per point ----------

def fetch_tomtom(segment, key):
    query = urllib.parse.urlencode({"key": key, "point": f"{segment['lat']},{segment['lon']}", "unit": "kmph"})
    data = get_json(f"https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/18/json?{query}")["flowSegmentData"]
    note = "road closed" if data.get("roadClosure") else ""
    return reading("tomtom", data["currentSpeed"], data["freeFlowSpeed"], data["confidence"], note)


# ---------- HERE: one request for the whole area, then match each point ----------

def fetch_here_area(segments, key, margin=0.002):
    lats = [s["lat"] for s in segments]
    lons = [s["lon"] for s in segments]
    bbox = f"{min(lons) - margin},{min(lats) - margin},{max(lons) + margin},{max(lats) + margin}"
    query = urllib.parse.urlencode({"in": f"bbox:{bbox}", "locationReferencing": "shape", "apiKey": key})
    return get_json(f"https://data.traffic.hereapi.com/v7/flow?{query}")["results"]


def distance_to_shape_m(lat, lon, shape_points):
    """Shortest distance in metres from a point to a polyline (flat-earth, fine at street scale)."""
    ky = 111_320.0
    kx = ky * math.cos(math.radians(lat))
    pts = [((p["lng"] - lon) * kx, (p["lat"] - lat) * ky) for p in shape_points]
    if len(pts) == 1:
        return math.hypot(*pts[0])
    best = math.inf
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy
        t = 0.0 if length2 == 0 else max(0.0, min(1.0, -(x1 * dx + y1 * dy) / length2))
        best = min(best, math.hypot(x1 + t * dx, y1 + t * dy))
    return best


def match_here(segment, results):
    """Pick the HERE result whose road passes closest to the point."""
    best, best_d = None, math.inf
    for r in results:
        points = [p for link in r["location"]["shape"]["links"] for p in link["points"]]
        d = distance_to_shape_m(segment["lat"], segment["lon"], points)
        if d < best_d:
            best, best_d = r, d
    if best is None or best_d > MATCH_RADIUS_M:
        raise LookupError(f"no HERE road within {MATCH_RADIUS_M} m")
    flow = best["currentFlow"]
    speed = flow.get("speedUncapped", flow["speed"]) * 3.6  # HERE gives m/s
    return reading("here", speed, flow["freeFlow"] * 3.6, flow.get("confidence", 0.0),
                   best["location"].get("description", ""))


# ---------- Combine the two sources ----------

def combine(readings):
    """Merge the per-source readings of one segment into one value.

    Live readings are preferred over estimates. Two live readings are averaged,
    and flagged if they disagree by more than MAX_DISAGREEMENT.
    """
    ok = [r for r in readings if r]
    if not ok:
        return {"source": "combined", "speed_kmh": "", "free_flow_kmh": "", "confidence": "",
                "live": False, "note": "no source answered"}
    live = [r for r in ok if r["live"]]
    use = live or ok
    speed = sum(r["speed_kmh"] for r in use) / len(use)
    free = sum(r["free_flow_kmh"] for r in use) / len(use)
    names = " + ".join(r["source"] for r in use)
    note = names if live else f"{names}, estimate only"
    if len(use) == 2:
        a, b = use[0]["speed_kmh"], use[1]["speed_kmh"]
        if max(a, b) > 0 and abs(a - b) / max(a, b) > MAX_DISAGREEMENT:
            note += f", disagree {a:.0f} vs {b:.0f}"
    return {"source": "combined", "speed_kmh": round(speed, 1), "free_flow_kmh": round(free, 1),
            "confidence": round(min(r["confidence"] for r in use), 2), "live": bool(live), "note": note}


# ---------- One collection run ----------

def collect(segments, out_dir):
    tomtom_key = os.environ.get("TOMTOM_API_KEY")
    here_key = os.environ.get("HERE_API_KEY")
    now = datetime.now(timezone.utc)

    sources = [name for name, key in (("tomtom", tomtom_key), ("here", here_key)) if key]
    if not sources:
        raise SystemExit("No API key: put TOMTOM_API_KEY and/or HERE_API_KEY into .env")

    here_results, here_error = None, ""
    if here_key:
        try:
            here_results = fetch_here_area(segments, here_key)
        except Exception as e:  # network or API error: keep going with TomTom
            here_error = f"HERE failed: {e}"

    stamp = now.isoformat(timespec="seconds")
    rows = []
    for seg in segments:
        per_source = []
        for source in sources:
            try:
                if source == "tomtom":
                    r = fetch_tomtom(seg, tomtom_key)
                else:
                    if here_results is None:
                        raise RuntimeError(here_error)
                    r = match_here(seg, here_results)
                row = r
            except Exception as e:  # one source failing must not stop the other
                r = None
                row = {"source": source, "speed_kmh": "", "free_flow_kmh": "", "confidence": "",
                       "live": False, "note": f"error: {e}"}
            per_source.append(r)
            rows.append({"time": stamp, "segment": seg["id"], **row})
        rows.append({"time": stamp, "segment": seg["id"], **combine(per_source)})

    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{now:%Y-%m-%d}.csv"
    new_file = not out_file.exists()
    with out_file.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
    return rows, out_file


def main():
    parser = argparse.ArgumentParser(description="Collect live traffic speeds from TomTom and HERE.")
    parser.add_argument("--segments", type=Path, default=ROOT / "maps" / "eger-center" / "segments.json")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "traffic")
    parser.add_argument("--every", type=float, help="repeat every N minutes (default: run once)")
    args = parser.parse_args()

    load_env()
    segments = json.loads(args.segments.read_text(encoding="utf-8"))
    while True:
        rows, out_file = collect(segments, args.out)
        for r in rows:
            if r["source"] == "combined":
                print(f"{r['segment']:<14} {r['speed_kmh']!s:>6} km/h (free {r['free_flow_kmh']!s:>5})  {r['note']}")
        print(f"saved to {out_file}")
        if not args.every:
            break
        time.sleep(args.every * 60)


if __name__ == "__main__":
    main()
