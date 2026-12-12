"""Export a SUMO network, its routes and its signal plans into the data file the UI prototype reads.

Usage: python tools/export_ui_model.py
Writes ui-prototype/model.js (window.LAMPION_MODEL = {...}).
"""
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAP_DIR = ROOT / "maps" / "eger_netedit_realistic"
NET = MAP_DIR / "map.net.xml"
ROUTES = MAP_DIR / "merged_routes.rou.xml"
TIMING = MAP_DIR / "realistic_timing.tll.xml"
OUT = ROOT / "ui-prototype" / "model.js"

# The hand-drawn Eger network has no street names; these come from the route ids
# (e.g. route "negysav_felsovaros" starts at J1 and ends at J13).
PLACE_NAMES = {
    "J1": "Négysáv", "J4": "Belváros", "J6": "Petőfi tér", "J10": "Dr. Nagy Sándor utca",
    "J11": "Rózsa Károly utca", "J12": "Kossuth Zsuzsa utca", "J13": "Felsőváros",
}
JUNCTION_NAMES = {
    "J3": "Négysáv / Belváros", "J5": "Petőfi tér", "J8": "Dr. Nagy Sándor utca",
    "J9": "Kossuth Zsuzsa utca / Rózsa Károly utca",
}


def main():
    net = ET.parse(NET).getroot()
    junctions = {j.get("id"): j for j in net.iter("junction") if not j.get("id").startswith(":")}
    edges = {e.get("id"): e for e in net.iter("edge") if not e.get("function") and e.get("from")}

    # Vehicles per hour on every edge, summed over the flows that use it.
    routes = ET.parse(ROUTES).getroot()
    route_edges = {r.get("id"): r.get("edges").split() for r in routes.iter("route")}
    flow = defaultdict(float)
    for f in routes.iter("flow"):
        if f.get("route") in route_edges and f.get("vehsPerHour"):
            for e in route_edges[f.get("route")]:
                flow[e] += float(f.get("vehsPerHour"))

    def place_behind(edge_id):
        """Walk back from an edge to the first named place or signalised junction."""
        seen = set()
        e = edges[edge_id]
        while True:
            src = e.get("from")
            if src in PLACE_NAMES:
                return PLACE_NAMES[src]
            if src in JUNCTION_NAMES:
                return JUNCTION_NAMES[src]
            prev = [x for x in edges.values() if x.get("to") == src and x.get("from") != e.get("to")]
            if not prev or src in seen:
                return src
            seen.add(src)
            e = prev[0]

    # Which incoming edge each signal link belongs to.
    link_from = defaultdict(dict)
    for c in net.iter("connection"):
        if c.get("tl") and c.get("linkIndex") is not None:
            link_from[c.get("tl")][int(c.get("linkIndex"))] = c.get("from")

    plans = {t.get("id"): [(int(float(p.get("duration"))), p.get("state")) for p in t.iter("phase")]
             for t in ET.parse(TIMING).getroot().iter("tlLogic")}

    out_junctions = []
    for jid, name in JUNCTION_NAMES.items():
        j = junctions[jid]
        incoming = [e for e in edges.values() if e.get("to") == jid]
        arms = [{
            "edge": e.get("id"), "from": place_behind(e.get("id")),
            "lanes": sum(1 for _ in e.iter("lane")), "q": round(flow[e.get("id")]),
        } for e in incoming]

        phases = plans.get(jid, [])
        controlled = any("G" in s or "y" in s for _, s in phases)
        stages = []
        for dur, state in phases:
            if not controlled:
                break
            if "y" in state:
                if stages:
                    stages[-1]["intergreen"] += dur
                continue
            if not stages or stages[-1]["intergreen"]:
                stages.append({"green": 0, "intergreen": 0, "linkSeconds": defaultdict(float), "peds": False, "parts": []})
            st = stages[-1]
            st["green"] += dur
            st["parts"].append(dur)
            for i, ch in enumerate(state):
                if ch in "Gg":
                    src = link_from[jid].get(i, "")
                    if src.startswith(":"):
                        st["peds"] = True
                    else:
                        st["linkSeconds"][src] += dur
        # Each arm belongs to the stage that gives it the most green.
        for a in arms:
            best = max(range(len(stages)), key=lambda k: stages[k]["linkSeconds"].get(a["edge"], 0), default=None)
            a["stage"] = best if best is not None and stages[best]["linkSeconds"].get(a["edge"], 0) > 0 else None
        out_junctions.append({
            "id": jid, "name": name, "x": float(j.get("x")), "y": float(j.get("y")),
            "controlled": controlled, "arms": arms,
            "stages": [{"green": s["green"], "intergreen": s["intergreen"], "peds": s["peds"], "parts": s["parts"]} for s in stages],
        })

    out_edges = []
    done = set()
    for e in edges.values():
        a, b = e.get("from"), e.get("to")
        key = tuple(sorted((a, b)))
        if key in done:
            continue
        done.add(key)
        back = [x.get("id") for x in edges.values() if x.get("from") == b and x.get("to") == a]
        out_edges.append({
            "ids": [e.get("id")] + back, "from": a, "to": b,
            "q": round(flow[e.get("id")] + sum(flow[x] for x in back)),
            "lanes": sum(1 for _ in e.iter("lane")),
        })

    nodes = {jid: {"x": float(j.get("x")), "y": float(j.get("y")), "name": PLACE_NAMES.get(jid)} for jid, j in junctions.items()}
    model = {"source": str(MAP_DIR.relative_to(ROOT)).replace("\\", "/"), "nodes": nodes, "edges": out_edges, "junctions": out_junctions}
    OUT.write_text("window.LAMPION_MODEL = " + json.dumps(model, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(out_junctions)} junctions, {len(out_edges)} roads")


if __name__ == "__main__":
    main()
