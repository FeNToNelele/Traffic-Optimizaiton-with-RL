import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import sumolib

from lampion import simulate
from lampion.optimize import (ALL_RED, MAX_CYCLE, MIN_CYCLE, MIN_GREEN, YELLOW, Junction, calculate, green_wave, ordinary_plans, passing,
                              program, split, waiting)
from lampion.osm_import import ROOT, is_public, lane_links


def one_lane_each(a, b):
    """Two roads with one lane each, one stage each."""
    return np.array([[a, b]], float), np.array([[[1800, 0], [0, 1800]]], float), np.full((1, 2, 2), np.inf)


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

    def test_the_opponent_keeps_the_same_safety_limits(self):
        plans = ordinary_plans(self.junctions, [[(200, 0.0, [a, b]) for a, b in {(a, b) for j in self.junctions for _, a, b in j.links}]])
        for j in self.junctions:
            phases = program(j, plans[j.id]["greens"])
            assert sum(d for d, _ in phases) == plans[j.id]["cycle"] <= MAX_CYCLE
            assert all(g >= least for g, least in zip(plans[j.id]["greens"], j.min_green))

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
        volume, *lanes = one_lane_each(400, 400)
        assert waiting(volume * 1.5, *lanes, [40, 40], 90) > 1.5 * waiting(volume, *lanes, [40, 40], 90)

    def test_a_lane_whose_cars_need_different_greens_is_not_forgotten(self):
        j = Junction.__new__(Junction)
        j.links, j.index, j.stages = [("x", "in", "left"), ("x", "in", "right")], [0, 1], ["Gr", "rG"]
        j.lanes, j.queues, j.ahead = ["lane"], [["lane"], ["lane"]], [2, 2]
        volume, rate, most = j.load({("in", "left"): 300, ("in", "right"): 100})
        self.assertEqual(volume.tolist(), [400])
        assert (rate > 0).all()
        # Two cars fit ahead of the shared lane, so the third car of the other direction blocks it; by then 3 x 3 (or 3 / 3) have passed.
        np.testing.assert_allclose(most, [[2 + 3 * 3, 2 + 3 / 3]])
        # Longer greens do not help such a lane, more frequent ones do.
        assert passing(rate, most, [50, 50], 110) < passing(rate, most, [25, 25], 60)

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


class MapTest(unittest.TestCase):
    def test_petrol_stations_are_kept_but_private_drives_are_not(self):
        self.assertTrue(is_public({"highway": "service"}))
        self.assertTrue(is_public({"highway": "residential", "access": "private"}))
        self.assertFalse(is_public({"highway": "service", "access": "private"}))
        self.assertFalse(is_public({"highway": "service", "service": "parking_aisle"}))

    def test_both_lanes_can_reach_the_middle_when_a_road_widens(self):
        self.assertEqual(lane_links(2, 2), [(0, 0), (1, 1)])
        self.assertEqual(lane_links(2, 3), [(0, 0), (0, 1), (1, 1), (1, 2)])

    def test_turning_lanes_do_not_end_at_a_small_signal_before_the_junction(self):
        net = sumolib.net.readNet(str(ROOT / "maps" / "eger" / "map.net.xml"))
        onward = net.getEdge("-26254500#2").getOutgoing()[net.getEdge("-623917437")]  # Vörösmarty Mihály utca
        self.assertEqual({c.getFromLane().getIndex() for c in onward}, {0, 1, 2, 3})


class DriversTest(unittest.TestCase):
    def test_cars_that_never_got_in_have_waited_too(self):
        end = simulate.WARM_UP_S + simulate.MEASURED_S
        cars = {"early": (10, "a"), "drove": (1000, "a"), "queued": (end - 360, "b")}
        lost, entering = simulate.time_lost(cars, {"early": (500, 0), "drove": (30, 10)})
        self.assertEqual(lost, (40 + 360) / 2)
        self.assertAlmostEqual(entering["b"], 0.1)  # one car, a tenth of an hour

    def test_shares_of_the_drivers_add_up(self):
        self.assertAlmostEqual(sum(d["share"] for d in simulate.DRIVERS.values()), 1)

    def test_buses_and_trucks_appear_as_often_as_counted(self):
        with tempfile.TemporaryDirectory() as folder:
            cars = Path(folder) / "cars.rou.xml"
            simulate.write_cars([(4000, 0.0, ["a", "b"]), (4000, 0.0, ["c", "d"])], 1, cars, {("a", "b"): (0.05, 0.03, 0.02)})
            vehicles = [(v.get("type"), v.find("route").get("edges")) for v in ET.parse(cars).getroot().iter("vehicle")]
        counted = [kind for kind, route in vehicles if route == "a b"]
        self.assertAlmostEqual(counted.count("bus") / len(counted), 0.05, delta=0.015)
        self.assertAlmostEqual(counted.count("truck") / len(counted), 0.03, delta=0.015)
        self.assertFalse([kind for kind, route in vehicles if route == "c d" and kind in simulate.HEAVY])


if __name__ == "__main__":
    unittest.main()
