import unittest

import numpy as np
import sumolib

from lampion import simulate
from lampion.optimize import (ALL_RED, MAX_CYCLE, MIN_CYCLE, MIN_GREEN, YELLOW, Junction, calculate, green_wave, program, split,
                              waiting)
from lampion.osm_import import ROOT


def one_lane_each(a, b):
    """Two roads with one lane each, one stage each."""
    return np.array([[a, b]], float), np.array([[[1800, 0], [0, 1800]]], float)


class TwoStages:
    min_green, intergreen = [8, 8], [5, 5]


class SafetyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.net = sumolib.net.readNet(str(ROOT / "maps" / "eger" / "map.net.xml"), withPrograms=True)
        cls.junctions = [Junction(t, cls.net) for t in cls.net.getTrafficLights()]
        # Made-up traffic: 1 to 400 cars per hour on every movement.
        rng = np.random.default_rng(1)
        moves = sorted({(a, b) for j in cls.junctions for _, a, b in j.links})
        cls.plans = calculate(cls.junctions, [[(int(rng.integers(1, 400)), 0.0, list(m)) for m in moves] for _ in range(2)], cls.net)

    def test_plans_keep_the_safety_limits(self):
        for j in self.junctions:
            phases = program(j, self.plans[j.id]["greens"])
            assert sum(d for d, _ in phases) == self.plans[j.id]["cycle"]
            assert MIN_CYCLE <= self.plans[j.id]["cycle"] <= MAX_CYCLE
            assert all(g >= least >= MIN_GREEN for g, least in zip(self.plans[j.id]["greens"], j.min_green))

    def test_green_ends_with_yellow_and_nobody_starts_before_all_red(self):
        for j in self.junctions:
            phases = program(j, self.plans[j.id]["greens"])
            for (_, before), (seconds, now) in zip(phases[-1:] + phases, phases):
                for was, is_ in zip(before, now):
                    assert not (was in "Gg" and is_ == "r"), "green to red without yellow"
                    assert not (was == "y" and is_ != "r"), "yellow must end in red"
                if "y" in now:
                    assert seconds == YELLOW
                    assert not any(was == "r" and is_ in "Gg" for was, is_ in zip(before, now))
                if "y" in before:
                    assert seconds == ALL_RED
                    assert not any(was in "ry" and is_ in "Gg" for was, is_ in zip(before, now))

    def test_people_have_time_to_walk_across_every_road(self):
        for j in self.junctions:
            phases = program(j, self.plans[j.id]["greens"])
            for road in j.names:
                mine = [j.index[k] for k, link in enumerate(j.links) if link[1] == road]
                stopped = [d if all(state[i] == "r" for i in mine) else 0 for d, state in phases] * 2
                longest = run = 0
                for d in stopped:
                    run = run + d if d else 0
                    longest = max(longest, run)
                assert longest >= self.net.getEdge(road).getLaneNumber() * 3.25 / 1.2 + 5


class CalculationTest(unittest.TestCase):
    def test_the_busier_road_gets_more_green_and_the_cycle_is_filled(self):
        greens, _ = split(TwoStages, *one_lane_each(900, 300), 90)
        assert greens[0] > greens[1] >= 8
        assert greens.sum() + 10 == 90

    def test_more_traffic_waits_longer(self):
        volume, rate = one_lane_each(400, 400)
        assert waiting(volume * 1.5, rate, [40, 40], 90) > 1.5 * waiting(volume, rate, [40, 40], 90)

    def test_green_wave_follows_the_driving_time(self):
        class Light:
            intergreen = [5, 5]

            def __init__(self, name):
                self.id = name

            def green(self, stage, k):
                return stage == k

        a, b = Light("a"), Light("b")
        greens = {"a": [40, 40], "b": [40, 40]}
        start = green_wave([a, b], greens, {("a", 0, "b", 0): [500, 27.0]}, 90)
        assert (start["b"] - start["a"]) % 90 == 27

    def test_scenarios_differ_but_stay_near_the_estimate(self):
        pieces = [(100, 0.0, [f"in{i}", f"out{i}"]) for i in range(50)]
        first, second = (simulate.scenario(pieces, 1.0, 0.3, seed) for seed in (1, 2))
        assert first != second
        assert all(70 <= w <= 130 for w, _, _ in first)
        assert first == simulate.scenario(pieces, 1.0, 0.3, 1)


if __name__ == "__main__":
    unittest.main()
