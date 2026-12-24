"""What to improve in a town, best first: from the plans and what the simulation measured at every junction.

"saved" is in car-hours per hour: 5 means that all drivers together wait 5 hours less in every such hour, compared with
ordinary plans (every junction timed well, but on its own). It comes from a simulation with all new plans together.
"""

from collections import Counter, defaultdict

LEAST_SAVED = 1  # car-hours per hour; less is not worth a suggestion
LEAST_TOGETHER = 3  # junctions on one street that make a green wave
UNNAMED = "unnamed road"


def suggestions(junctions, hour):
    """[{"kind", "junctions": [index], "saved", ...}] for the junctions of plans.json. Kinds:
    wave: coordinate these junctions on one street; timing: use the new plan here; full: more cars than any plan can pass;
    price: people wait longer here, so that others gain."""
    saved = [j["plans"][hour]["ordinary_lost"] - j["plans"][hour]["lost"] for j in junctions]
    streets = defaultdict(list)
    for i, j in enumerate(junctions):
        for name in {n for stage in j["stages"] for n in stage} - {UNNAMED}:
            streets[name].append(i)
    left, out = set(range(len(junctions))), []
    while True:
        # The street that saves the most, counting only junctions that are not in a suggestion yet.
        groups = {s: [i for i in at if i in left] for s, at in streets.items()}
        groups = {s: at for s, at in groups.items() if len(at) >= LEAST_TOGETHER}
        street = max(groups, key=lambda s: sum(saved[i] for i in groups[s]), default=None)
        if street is None or sum(saved[i] for i in groups[street]) < LEAST_SAVED:
            break
        at = groups[street]
        cycle = Counter(junctions[i]["plans"][hour]["cycle"] for i in at).most_common(1)[0][0]
        out.append({"kind": "wave", "street": street, "junctions": at, "cycle": cycle, "saved": round(sum(saved[i] for i in at), 1)})
        left -= set(at)
    for i in left:
        if abs(saved[i]) >= LEAST_SAVED:
            out.append({"kind": "timing" if saved[i] > 0 else "price", "junctions": [i], "saved": round(saved[i], 1)})
    out.sort(key=lambda s: -s["saved"])
    full = [i for i, j in enumerate(junctions) if max(j["plans"][hour]["busy"]) > 1]
    return out + [{"kind": "full", "junctions": [i], "saved": 0} for i in full]
