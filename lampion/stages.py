"""Which directions get green together at a junction. SUMO's import only guesses it, and at a full junction this decides
how many cars can pass.

Safety: directions that cross are green together only if SUMO's own stages allow it too (left turns that give way to the
oncoming traffic), a busy left turn keeps its own arrow (ARROW), every road is stopped in some stage so that people can walk across, and all cars of a lane get
green at the same time. A traffic engineer still has to check a new stage on the spot.
"""

from itertools import combinations, permutations

import numpy as np

from lampion.optimize import MAX_CYCLE, split

MAX_STAGES = 4
LEAST_GAIN = 0.1  # new stages must save at least this share of the waiting, otherwise the usual ones stay
CYCLES = (60, 90, MAX_CYCLE)
FINALISTS = 8
ARROW = 50000  # turning cars x oncoming cars per hour and oncoming lane (at most 2 count): above it a left turn needs its own
# green. A usual rule in the USA, e.g. Broward County, Florida, traffic policy memo TPM 25-001.


def together(junction, net):
    """may[i][k]: links i and k may be green at the same time. gives_way[i][k]: and then i lets k go first."""
    n = len(junction.links)
    connections = [next(c for c in net.getEdge(a).getOutgoing()[net.getEdge(b)] if c.getFromLane().getID() == lane and c.getTLLinkIndex() == i)
                   for (lane, a, b), i in zip(junction.links, junction.index)]
    nodes = [net.getEdge(a).getToNode() for _, a, _ in junction.links]
    may, gives_way = np.zeros((n, n), bool), np.zeros((n, n), bool)
    for i in range(n):
        for k in range(n):
            usual = [s for s in range(len(junction.stages)) if junction.green(s, i) and junction.green(s, k)]
            crossing = nodes[i] != nodes[k] or nodes[i].areFoes(nodes[i].getLinkIndex(connections[i]), nodes[k].getLinkIndex(connections[k]))
            may[i, k] = i == k or not crossing or bool(usual)
            gives_way[i, k] = crossing and any(junction.stages[s][junction.index[i]] == "g" for s in usual)
    return may & may.T, gives_way


def one_signal(junction):
    """Links that share a lane need the same signal: [[link, ...], ...]"""
    signals = []
    for k, (lane, _, _) in enumerate(junction.links):
        same = next((s for s in signals if any(junction.links[i][0] == lane for i in s)), None)
        same.append(k) if same else signals.append([k])
    return signals


def possible_stages(junction, net):
    """All stages to which no further signal can be added, as SUMO states: with left turns that give way, and without."""
    may, gives_way = together(junction, net)
    return sorted({s for allowed in (may, may & ~gives_way & ~gives_way.T) for s in full_stages(junction, allowed, gives_way)})


def full_stages(junction, may, gives_way):
    signals = one_signal(junction)
    fits = [[all(may[i, k] for i in a for k in b) for b in signals] for a in signals]
    if not all(fits[a][a] for a in range(len(signals))):
        return []
    stages, todo = set(), [frozenset()]
    seen = set(todo)
    while todo:
        stage = todo.pop()
        more = [a for a in range(len(signals)) if a not in stage and all(fits[a][b] for b in stage)]
        if not more:
            stages.add(stage)
        for a in more:
            if stage | {a} not in seen:
                seen.add(stage | {a})
                todo.append(stage | {a})
    states = []
    for stage in sorted(stages, key=sorted):
        green = [k for a in stage for k in signals[a]]
        state = ["r"] * len(junction.stages[0])
        for i in green:
            state[junction.index[i]] = "g" if any(gives_way[i, k] for k in green) else "G"
        states.append("".join(state))
    return states


def orders(junction, net):
    """Every order of 2 to MAX_STAGES possible stages that serves all links and stops every road once."""
    used, roads = junction.index, {}
    for (_, a, _), i in zip(junction.links, junction.index):
        roads.setdefault(a, []).append(i)
    states = possible_stages(junction, net)
    for n in range(2, MAX_STAGES + 1):
        for chosen in combinations(states, n):
            served = all(any(s[i] in "Gg" for s in chosen) for i in used)
            needed = all(any(all(t is s or t[i] == "r" for t in chosen) and s[i] != "r" for i in used) for s in chosen)
            walk = all(any(all(s[i] == "r" for i in mine) for s in chosen) for mine in roads.values())
            if served and needed and walk:
                yield from ([chosen[0], *rest] for rest in permutations(chosen[1:]))


def lost_links(before, after):
    """The links that had green without giving way to anyone, and with the new stages no longer have it."""
    free = [{k for k, i in enumerate(j.index) if any(s[i] == "G" for s in j.stages)} for j in (before, after)]
    return free[0] - free[1]


def lost_arrows(before, after):
    return sorted({before.names[before.links[k][1]] for k in lost_links(before, after)})


def need_arrow(junction, net, hours):
    """The links that must keep their own green, because in some hour of the day too many cars would have to find a gap."""
    _, gives_way = together(junction, net)
    need = set()
    for k, (_, a, b) in enumerate(junction.links):
        against = [junction.links[i] for i in np.flatnonzero(gives_way[k])]
        lanes = min(2, len({lane for lane, _, _ in against}))
        for turns in hours:
            cars = [sum(t.get(m, 0) for t in turns) / len(turns) for m in [(a, b), *{(x, y) for _, x, y in against}]]
            if cars[0] * sum(cars[1:]) > ARROW * lanes:
                need.add(k)
    return need


def waits(junction, hours, step=1):
    """Waiting with these stages, summed over the hours of the day; each hour has its own best cycle and greens."""
    total = 0.0
    for turns in hours:
        load = [np.array(x) for x in zip(*(junction.load(t) for t in turns))]
        total += min(split(junction, *load, cycle, step)[1] for cycle in CYCLES)
    return total


def best_stages(junction, net, hours):
    """The junction with the stages that cost the least waiting. hours: for every hour of the day a list of {(from, to): cars}."""
    need = need_arrow(junction, net, hours)
    options = [j for j in (junction.with_stages(stages, net) for stages in orders(junction, net)) if not need & lost_links(junction, j)]
    busy = [[max(turns, key=lambda t: sum(t.values()))] for turns in hours]  # a quick look first, then the best ones properly
    options = sorted(options, key=lambda j: waits(j, busy, step=5))[:FINALISTS]
    best = min(options, key=lambda j: waits(j, hours), default=junction)
    return best if best is not junction and waits(best, hours) < (1 - LEAST_GAIN) * waits(junction, hours) else junction
