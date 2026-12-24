"""Calculate good general signal plans for every junction, and judge them in SUMO on traffic they have never seen.

    python -m lampion.optimize eger

The traffic is an estimate, so a plan that is perfect for exactly that traffic would be overfitted. Every plan is
calculated for many scenarios at once (quiet to busy; every street up to 30% off) and then simulated on other scenarios,
next to ordinary plans: every junction timed well for its own traffic, but not together. As in real signals, there is one
plan for the morning, one for midday and one for the afternoon; the opponent has the same.
(Not next to the plans in the map: those are SUMO's guesses, and TomTom shows that the real signals work far better.)

1. Green times: every stage gets its safe minimum, then each further second goes where it saves the most waiting.
2. Cycle: junctions that follow each other share the cycle (60-120 s) with the least total waiting.
   A small junction may do its cycle twice in that time.
3. Green wave: start times are shifted until the cars from one junction meet as much green as possible at the next.

Needs outputs/<name>/routes_<hour>.json from lampion.demand. Writes to outputs/<name>/signals/:
plans_<hour>.add.xml (for SUMO), plans.add.xml (all three together, the program is named after the hour), plans.json
(with the reasons), watch_<hour>_<ordinary|new>.sumocfg (to watch in sumo-gui).
"""

import argparse
import copy
import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import sumolib

from lampion import simulate, view
from lampion.osm_import import ROOT

HOURS = ("morning", "midday", "afternoon")
LEVELS = (0.7, 1.0, 1.15)  # quiet, normal and busy, compared to the estimate
SPREAD = 0.3
DESIGN_SEEDS, JUDGE_SEEDS = (1, 2), (101, 102)
CHANCE = 2  # percent; smaller differences between two plans mean nothing
PLAN_FILES = {"ordinary": "ordinary_{}.add.xml", "new": "plans_{}.add.xml"}

# Safety limits, in seconds.
YELLOW, ALL_RED = 3, 2
MIN_GREEN, MIN_CYCLE, MAX_CYCLE = 8, 60, 120
WALKING_SPEED, LANE_WIDTH = 1.2, 3.25  # m/s, m

SATURATION = 1550  # cars per hour of green on one lane, measured in SUMO with the drivers of lampion.simulate
TURN_SATURATION = 1300
GAP, FOLLOW_UP = 4.5, 2.5  # s a left turn needs in the oncoming traffic, and behind another left turn
CAR_SPACE = 7.5  # m of lane that one waiting car needs
SHORT_LANE = 40  # m; a shorter turning lane fills up, and then the cars in it block the lanes behind


def queue_lanes(lane):
    """The lanes where cars for this lane really wait: further back, if the road at the stop line is too short; and how
    many cars fit between them and the stop line."""
    edge, found, length = lane.getEdge(), [lane.getIndex()], 0.0
    while length + edge.getLength() < SHORT_LANE:
        before = [(e, links) for e, links in edge.getIncoming().items() if any(c.getDirection() != "t" for c in links)]
        if len(before) != 1 or any(c.getTLSID() for c in before[0][1]):
            break  # roads join here, or this is already behind the previous signals
        # By position across the road (left stays left), because lane links are unreliable on very short roads.
        feeding = sorted({c.getFromLane().getIndex() for c in before[0][1]})
        here, there = edge.getLaneNumber(), len(feeding)
        found = [x for n, x in enumerate(feeding) if any(n * here < (f + 1) * there and f * there < (n + 1) * here for f in found)]
        length += edge.getLength()
        edge = before[0][0]
    return [edge.getLane(x).getID() for x in found], int(length / CAR_SPACE)


class Junction:
    """One set of signals: its stages (movements that are green together) and its lanes."""

    def __init__(self, tls, net):
        self.id = tls.getID()
        links = sorted(tls.getConnections(), key=lambda c: c[2])
        self.links = [(a.getID(), a.getEdge().getID(), b.getEdge().getID()) for a, b, _ in links]
        self.index = [c[2] for c in links]
        phases = [(p.duration, p.state) for p in next(iter(tls.getPrograms().values())).getPhases()]
        self.stages = [s for d, s in phases if d >= 5 and "y" not in s and "G" in s.upper()]
        self.stop_every_road()
        self.names = {a.getEdge().getID(): a.getEdge().getName() or "unnamed road" for a, _, _ in links}
        self.queues, self.ahead = zip(*(queue_lanes(a) for a, _, _ in links))
        self.lanes = sorted({lane for lanes in self.queues for lane in lanes})
        self.set_times(net)

    def set_times(self, net):
        self.intergreen = [YELLOW + ALL_RED if self.lost_links(s) else 0 for s in range(len(self.stages))]
        self.min_green = self.minimum(net)

    def with_stages(self, stages, net):
        """The same junction with other stages (see lampion.stages)."""
        other = copy.copy(self)
        other.stages = stages
        other.set_times(net)
        return other

    def green(self, stage, k):
        return self.stages[stage][self.index[k]] in "Gg"

    def stop_every_road(self):
        """SUMO often leaves right turns green all the time; then nobody could walk across that road."""
        for road in {a for _, a, _ in self.links}:
            mine = [k for k, link in enumerate(self.links) if link[1] == road]
            green = [[k for k in mine if self.green(s, k)] for s in range(len(self.stages))]
            if all(green):
                free = [s for s in range(len(green)) if all(any(k in g for t, g in enumerate(green) if t != s) for k in green[s])]
                if not free:
                    raise ValueError(f"signals {self.id}: no stage can stop {road}")
                s = min(free, key=lambda s: len(green[s]))
                stop = {self.index[k] for k in green[s]}
                self.stages[s] = "".join("r" if i in stop else c for i, c in enumerate(self.stages[s]))

    def lost_links(self, stage):
        """Signals that turn red after this stage."""
        now, then = self.stages[stage], self.stages[(stage + 1) % len(self.stages)]
        return [i for i in range(len(now)) if now[i] in "Gg" and then[i] not in "Gg"]

    def minimum(self, net):
        """Every road at the junction must be stopped long enough once per cycle for people to walk across it."""
        least = [MIN_GREEN] * len(self.stages)
        for road in self.names:
            edge = net.getEdge(road)
            back = [e.getLaneNumber() for e in edge.getFromNode().getIncoming() if e.getFromNode() == edge.getToNode()]
            width = (edge.getLaneNumber() + max(back, default=edge.getLaneNumber())) * LANE_WIDTH
            stopped = [s for s in range(len(self.stages))
                       if not any(self.green(s, k) for k, link in enumerate(self.links) if link[1] == road)]
            if stopped:
                # They start at green and may finish during yellow and all-red; at least 5 s to step off.
                need = math.ceil(5 + width / WALKING_SPEED - YELLOW - ALL_RED)
                stage = max(stopped, key=lambda s: least[s])
                least[stage] = max(least[stage], need)
        return least

    def load(self, turns):
        """Per lane: cars per hour, cars per hour of green it can pass in each stage (0 if stopped), and the most cars it
        can pass in one green, because sooner or later a car that has no green yet blocks the others."""
        flow = {(a, b): turns.get((a, b), 0.0) for _, a, b in self.links}
        lanes_of = defaultdict(list)
        for k, (_, a, b) in enumerate(self.links):
            lanes_of[a, b] += [(lane, k) for lane in self.queues[k]]
        volume, parts = dict.fromkeys(self.lanes, 0.0), defaultdict(list)
        # Drivers spread over the lanes they may use; those with only one lane first.
        for move in sorted(lanes_of, key=lambda m: len({lane for lane, _ in lanes_of[m]})):
            options = dict(lanes_of[move])
            order = sorted(options, key=volume.get)
            for n in range(len(order), 0, -1):
                level = (flow[move] + sum(volume[x] for x in order[:n])) / n
                if level >= volume[order[n - 1]]:
                    break
            for lane in order[:n]:
                parts[lane].append((level - volume[lane], options[lane]))
                volume[lane] = level
        rate = np.zeros((len(self.lanes), len(self.stages)))
        most = np.full(rate.shape, np.inf)
        for s, state in enumerate(self.stages):
            for i, lane in enumerate(self.lanes):
                cars = [(q, k) for q, k in parts[lane] if q > 0.05 * volume[lane]] or [(1, k) for _, k in parts[lane]]
                moving = [(q, k) for q, k in cars if self.green(s, k)]
                if not moving:
                    continue
                if len(moving) < len(cars):
                    odds = sum(q for q, _ in moving) / sum(q for q, k in cars if not self.green(s, k))
                    room = min(self.ahead[k] for _, k in cars)
                    most[i, s] = room + (room + 1) * odds
                cars, time = moving, 0.0
                for q, k in cars:
                    _, a, b = self.links[k]
                    pace = SATURATION
                    if state[self.index[k]] == "g":  # has to find gaps in the traffic with priority
                        against = sum(flow[m] for m in {(x, y) for j, (_, x, y) in enumerate(self.links)
                                                        if x != a and state[self.index[j]] == "G"})
                        v = max(1.0, 1.5 * against) / 3600
                        pace = min(TURN_SATURATION, 3600 * v * math.exp(-v * GAP) / (1 - math.exp(-v * FOLLOW_UP)))
                        pace = max(pace, 120)  # one or two turn at the end of green
                    time += q / pace
                rate[i, s] = sum(q for q, _ in cars) / time
        return np.array([volume[x] for x in self.lanes]), rate, most


def passing(rate, most, greens, cycle):
    """Cars per hour that a lane can pass."""
    g = np.asarray(greens) + 1.0  # drivers use some of the yellow, but start slowly
    return np.maximum(np.minimum(rate * g, 3600 * most).sum(-1) / cycle, 1.0)


def waiting(volume, rate, most, greens, cycle):
    """Total waiting (car-hours per hour) with the usual delay formula; arrays are [scenario, lane(, stage)]."""
    g = np.asarray(greens) + 1.0
    capacity = passing(rate, most, greens, cycle)
    share = ((rate > 0) * g).sum(-1) / cycle
    x = volume / capacity
    regular = 0.5 * cycle * (1 - share) ** 2 / (1 - np.minimum(1, x) * share)
    overflow = 900 * ((x - 1) + np.sqrt((x - 1) ** 2 + 4 * x / capacity))
    return (volume * (regular + overflow)).sum(-1) / 3600


def split(junction, volume, rate, most, cycle, step=1):
    """Green per stage: the minimum, then `step` by `step` seconds where it saves the most. (greens, average waiting)."""
    greens = np.array(junction.min_green, dtype=float)
    spare = cycle - sum(junction.intergreen) - int(greens.sum())
    if spare < 0:
        return None, math.inf
    options = np.eye(len(greens))
    for left in range(spare, 0, -step):
        greens += min(step, left) * options[int(np.argmin([waiting(volume, rate, most, greens + o, cycle).mean() for o in options]))]
    return greens.astype(int), waiting(volume, rate, most, greens, cycle).mean()


def follow_ups(junctions, pieces, net):
    """Cars from one junction to the next: {(from, its link, to, its link): [cars per hour, seconds between them]}."""
    at = {(a, b): (j.id, k) for j in junctions for k, (_, a, b) in enumerate(j.links)}
    streams = {}
    for w, _, p in pieces:
        last, elapsed = None, 0.0
        for turn in zip(p, p[1:]):
            here = at.get(turn)
            if last is not None:
                edge = net.getEdge(turn[0])
                elapsed += edge.getLength() / (0.9 * edge.getSpeed())
            if here:
                if last and last[0] != here[0]:
                    streams.setdefault((*last, *here), [0.0, elapsed])[0] += w
                last, elapsed = here, 0.0
    return streams


def next_signals(junctions, pieces):
    """{edge: id of the junction that a queue on it belongs to}: the next signal on the way of most cars."""
    at = {(a, b): j.id for j in junctions for _, a, b in j.links}
    votes = defaultdict(Counter)
    for w, _, p in pieces:
        ahead = None
        for turn in reversed(list(zip(p, p[1:]))):
            ahead = at.get(turn, ahead)
            if ahead:
                votes[turn[0]][ahead] += w
    return {e: v.most_common(1)[0][0] for e, v in votes.items()}


def groups(junctions, streams, least=50):
    """Junctions connected by at least `least` cars per hour share a cycle."""
    group = {j.id: j.id for j in junctions}
    for (a, _, b, _), (q, _) in streams.items():
        if q >= least and group[a] != group[b]:
            old = group[a]
            group = {k: group[b] if v == old else v for k, v in group.items()}
    out = defaultdict(list)
    for j in junctions:
        out[group[j.id]].append(j)
    return list(out.values())


def windows(junction, greens, k):
    """Is link k green, for every second of the cycle."""
    on = []
    for s, g in enumerate(greens):
        now, then = junction.green(s, k), junction.green((s + 1) % len(greens), k)
        on += [now] * int(g) + [now and then] * junction.intergreen[s]
    return np.array(on)


def green_wave(members, greens, streams, cycle):
    """Start times (s) of the cycles, so that cars from one junction wait as little as possible at the next.
    A junction with half the cycle simply does everything twice (np.resize repeats it)."""
    jun = {j.id: j for j in members}
    legs = []
    for (a, ka, b, kb), (q, t) in streams.items():
        if a in jun and b in jun and q >= 10:
            leave = np.resize(windows(jun[a], greens[a], ka), cycle).astype(float)
            # The queue leaves first: twice as many cars in the first half of green.
            leave *= np.where(np.cumsum(leave) <= leave.sum() / 2, 2, 1)
            red = ~np.resize(windows(jun[b], greens[b], kb), cycle)
            wait = np.zeros(cycle)  # seconds until green, for a car that arrives at second i
            for i in reversed(range(2 * cycle)):
                wait[i % cycle] = wait[(i + 1) % cycle] + 1 if red[i % cycle] else 0
            arrive = leave / leave.sum()
            # Average waiting for every shift between the two cycles.
            cost = np.array([(arrive * wait[(np.arange(cycle) + d) % cycle]).sum() for d in range(cycle)])
            legs.append((a, b, q, round(t), cost))
    near = defaultdict(list)
    for leg in legs:
        near[leg[0]].append(leg)
        near[leg[1]].append(leg)

    def cost(j, offset, start):
        total = 0.0
        for a, b, q, t, c in near[j]:
            sa, sb = offset if a == j else start[a], offset if b == j else start[b]
            total += q * c[(sa + t - sb) % cycle]
        return total

    best, best_cost = None, math.inf
    for seed in range(5):  # a few different beginnings, because this can end in a local optimum
        rng = np.random.default_rng(seed)
        start = {j: int(rng.integers(cycle)) if seed else 0 for j in jun}
        for _ in range(20):
            before = dict(start)
            for j in sorted(jun, key=lambda j: -sum(leg[2] for leg in near[j])):
                start[j] = min(range(cycle), key=lambda o: (cost(j, o, start), o != start[j]))
            if start == before:
                break
        total = sum(cost(j, start[j], start) for j in jun)
        if total < best_cost:
            best, best_cost = start, total
    return best


def program(junction, greens):
    """[(seconds, state)] with yellow and all-red between the stages."""
    out = []
    for s, g in enumerate(greens):
        now, then = junction.stages[s], junction.stages[(s + 1) % len(greens)]
        out.append((int(g), now))
        lost = junction.lost_links(s)
        if lost:
            for seconds, ending in ((YELLOW, "y"), (ALL_RED, "r")):
                out.append((seconds, "".join(ending if i in lost else (min(now[i], then[i], key="gG".index) if now[i] in "Gg" else "r")
                                             for i in range(len(now)))))
    return out


def calculate(junctions, scenarios, net):
    """{junction id: {"cycle", "greens", "start", "busy": [how full each stage is]}} for a list of traffic scenarios."""
    turns = [simulate.street_flows([(w, p) for w, _, p in s])[1] for s in scenarios]
    loads = {}
    for j in junctions:
        loads[j.id] = [np.array(x) for x in zip(*(j.load(t) for t in turns))]
    average = [(w / len(scenarios), t, p) for s in scenarios for w, t, p in s]
    streams = follow_ups(junctions, average, net)
    plans = {}
    for members in groups(junctions, streams):
        options = {}
        for cycle in range(MIN_CYCLE, MAX_CYCLE + 1, 5):
            # Small junctions may run at half the common cycle: nobody waits long there, and the green wave still works.
            own = [cycle] + [cycle // 2] * (cycle % 2 == 0 and cycle // 2 >= MIN_CYCLE)
            result = {j.id: min(((*split(j, *loads[j.id], c), c) for c in own), key=lambda r: r[1]) for j in members}
            options[cycle] = sum(w for _, w, _ in result.values()), result
        cycle = min(options, key=lambda c: options[c][0])
        greens = {j: g for j, (g, _, _) in options[cycle][1].items()}
        start = green_wave(members, greens, streams, cycle)
        for j in members:
            volume, rate, most = (x.mean(0) for x in loads[j.id])
            own = options[cycle][1][j.id][2]
            share = volume / passing(rate, most, greens[j.id], own)
            full = [max((share[i] for i in range(len(volume)) if rate[i, s] > 0), default=0)
                    for s in range(len(j.stages))]
            plans[j.id] = {"cycle": own, "greens": greens[j.id].tolist(), "start": start[j.id] % own, "busy": [round(float(x), 2) for x in full]}
    return plans


def ordinary_plans(junctions, scenarios):
    """The opponent: every junction gets its own best cycle and greens for the normal traffic, nobody is coordinated."""
    turns = [simulate.street_flows([(w, p) for w, _, p in s])[1] for s in scenarios]
    rng = np.random.default_rng(1)
    plans = {}
    for j in junctions:
        loads = [np.array(x) for x in zip(*(j.load(t) for t in turns))]
        options = {cycle: split(j, *loads, cycle) for cycle in range(MIN_CYCLE, MAX_CYCLE + 1, 5)}
        cycle = min(options, key=lambda c: options[c][1])
        plans[j.id] = {"cycle": cycle, "greens": options[cycle][0].tolist(), "start": int(rng.integers(cycle))}
    return plans


def write_plans(junctions, plans, out_file):
    """plans: {hour: {junction id: plan}}"""
    lines = ["<additional>"]
    for hour, j in ((h, j) for h in plans for j in junctions):
        p = plans[hour][j.id]
        lines.append(f'  <tlLogic id="{j.id}" type="static" programID="{hour}" offset="{p["start"]}">')
        lines += [f'    <phase duration="{d}" state="{s}"/>' for d, s in program(j, p["greens"])]
        lines.append("  </tlLogic>")
    out_file.write_text("\n".join([*lines, "</additional>"]), encoding="utf-8")


def judge(net_file, pieces, mixes, folder, workers=9):
    """Simulate both sets of plans on traffic that was not used for the calculation: {(hour, level, seed, plan): result}."""
    jobs = []
    for level in sorted(LEVELS, reverse=True):  # the slowest simulations first
        for hour in pieces:
            for seed in JUDGE_SEEDS:
                cars = folder / f"cars_{hour}_{level}_{seed}.rou.xml"
                simulate.write_cars(simulate.scenario(pieces[hour], level, SPREAD, f"{hour}{seed}"), seed, cars, mixes[hour])
                jobs += [((hour, level, seed, name), cars, folder / file.format(hour)) for name, file in PLAN_FILES.items()]
    with ThreadPoolExecutor(workers) as pool:
        results = pool.map(lambda job: simulate.run(net_file, job[1], job[2], folder / f"trips_{'_'.join(map(str, job[0]))}.xml"), jobs)
        return dict(zip([key for key, _, _ in jobs], results))


def main():
    from lampion.stages import best_stages, lost_arrows  # they use this file themselves

    parser = argparse.ArgumentParser(description="Calculate general signal plans and judge them in SUMO.")
    parser.add_argument("name", help="folder name under maps/")
    args = parser.parse_args()

    map_file = ROOT / "maps" / args.name / "map.net.xml"
    outputs = ROOT / "outputs" / args.name
    folder = outputs / "signals"
    folder.mkdir(parents=True, exist_ok=True)

    routes = {h: simulate.load_routes(outputs, h) for h in HOURS}
    town = sumolib.net.readNet(str(map_file), withPrograms=True)
    all_turns = simulate.street_flows([r for h in HOURS for r in routes[h]])[1]
    net_file = folder / "signals.net.xml"
    simulate.cut_network(map_file, simulate.signal_edges(town, all_turns), net_file)
    net = sumolib.net.readNet(str(net_file), withPrograms=True, withFoes=True)
    pieces = {h: simulate.cut_routes(routes[h], net) for h in HOURS}
    heavy = json.loads((map_file.parent / "heavy_shares.json").read_text(encoding="utf-8"))
    mixes = {h: simulate.heavy_mix(routes[h], net, heavy) for h in HOURS}
    usual = [Junction(t, net) for t in net.getTrafficLights()]  # with the stages that SUMO guesses
    if not usual:
        raise SystemExit("no traffic lights on this map")
    design = {h: [simulate.scenario(pieces[h], level, SPREAD, f"{h}{seed}") for level in LEVELS for seed in DESIGN_SEEDS] for h in HOURS}
    turns = [[simulate.street_flows([(cars, path) for cars, _, path in s])[1] for s in design[h]] for h in HOURS]
    junctions = [best_stages(j, net, turns) for j in usual]

    plans, ordinary = {}, {}
    for h in HOURS:
        plans[h] = calculate(junctions, design[h], net)
        ordinary[h] = ordinary_plans(usual, [pieces[h]])
        write_plans(junctions, {h: plans[h]}, folder / PLAN_FILES["new"].format(h))
        write_plans(usual, {h: ordinary[h]}, folder / PLAN_FILES["ordinary"].format(h))
    write_plans(junctions, plans, folder / "plans.add.xml")

    view.write_places(map_file.parent / "area.osm.xml", town, net, folder / "places.add.xml")
    middle = np.mean([e.getToNode().getCoord()[:2] for j in junctions for e in map(net.getEdge, j.names)], axis=0)
    view.write_settings(folder / "view.xml", *middle)
    for hour in HOURS:
        cars = folder / f"cars_{hour}_1.0_{JUDGE_SEEDS[0]}.rou.xml"
        for (name, file), left in zip(PLAN_FILES.items(), (0, 960)):
            view.write_config(folder / f"watch_{hour}_{name}.sumocfg", net_file, cars, [folder / "places.add.xml", folder / file.format(hour)],
                              simulate.WARM_UP_S + simulate.MEASURED_S, left)

    print("simulating traffic that was not used for the calculation...", flush=True)
    results = judge(net_file, pieces, mixes, folder)
    lost_at = {}  # car-hours per hour, average of all tests in that hour of the day
    for h in HOURS:
        ahead = next_signals(junctions, pieces[h])
        for name in PLAN_FILES:
            runs = [r["lost_at"] for key, r in results.items() if key[0] == h and key[3] == name]
            total = lost_at[h, name] = Counter()
            for run in runs:
                for edge, hours in run.items():
                    if edge in ahead:
                        total[ahead[edge]] += hours / len(runs)

    names = {j["id"]: j["name"] for j in json.loads((map_file.parent / "junctions.json").read_text(encoding="utf-8"))}
    report = []
    for j, before in zip(junctions, usual):
        streets = [sorted({j.names[a] for k, (_, a, _) in enumerate(j.links) if j.green(s, k)}) for s in range(len(j.stages))]
        report.append({"id": j.id, "name": names.get(j.id, j.id), "stages": streets, "min_green": j.min_green,
                       "new_stages": j is not before, "lost_arrows": lost_arrows(before, j),
                       "plans": {h: {**plans[h][j.id], "ordinary_cycle": ordinary[h][j.id]["cycle"],
                                     "ordinary_greens": ordinary[h][j.id]["greens"], "lost": round(lost_at[h, "new"][j.id], 2),
                                     "ordinary_lost": round(lost_at[h, "ordinary"][j.id], 2)} for h in HOURS}})
        print(f"\n{report[-1]['name']}" + (" (new stages, an engineer has to check them)" if j is not before else ""))
        for h in HOURS:
            p = plans[h][j.id]
            print(f"  {h}: cycle {p['cycle']} s (on its own {ordinary[h][j.id]['cycle']} s), starts at {p['start']} s")
            for s, g in enumerate(p["greens"]):
                why = "the safe minimum is enough" if g == j.min_green[s] else f"minimum {j.min_green[s]} s, more because of the traffic"
                print(f"   green {g:>3} s  {' + '.join(streets[s])}: {100 * p['busy'][s]:.0f}% full on average ({why})")
    print(f"\n{'traffic':<18}{'lost per car (s)':>24}{'stops per car':>22}")
    judged = []
    for hour, level in ((h, x) for h in HOURS for x in LEVELS):
        old, new = ({k: float(np.mean([results[hour, level, s, n][k] for s in JUDGE_SEEDS]))
                     for k in ("cars", "lost_s", "stops", "stuck", "not_entered")} for n in PLAN_FILES)
        judged.append({"hour": hour, "level": level, "ordinary": old, "new": new})
        print(f"{hour:<11}x{level:<6}{old['lost_s']:>10.0f} -> {new['lost_s']:<10.0f}{old['stops']:>9.1f} -> {new['stops']:<9.1f}"
              f"{'WORSE' if new['lost_s'] > old['lost_s'] else ''}")
    # Per hour of the day, because a single case can differ by a few percent just by chance.
    verdict = {}
    for h in HOURS:
        old, new = (sum(x[n]["lost_s"] for x in judged if x["hour"] == h) for n in PLAN_FILES)
        percent = 100 * (new / old - 1)
        verdict[h] = {"percent": round(percent, 1), "result": "same" if abs(percent) <= CHANCE else "better" if percent < 0 else "worse"}
        print(f"{h}: {percent:+.1f}% lost time, {verdict[h]['result']}{': do not use these plans' if verdict[h]['result'] == 'worse' else ''}")
    (folder / "plans.json").write_text(json.dumps({"verdict": verdict, "judged": judged, "junctions": report},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    print("Whether they beat today's real signals is unknown until the real timings are known.")


if __name__ == "__main__":
    main()
