import random
import unittest
from unittest.mock import patch

try:
    from lampion.demand import connected_edges, find_routes, fit, make_trips, pick_destination, polygon_area, volume
except ImportError as e:  # needs SUMO from the venv
    raise unittest.SkipTest(str(e))


class DestinationTest(unittest.TestCase):
    middle = {"home": (0, 0), "corner": (50, 0), "near": (1500, 0), "far": (9000, 0)}

    def share(self, targets, wanted):
        rng = random.Random(1)
        picks = [pick_destination("home", targets, 2000, self.middle, rng) for _ in range(2000)]
        return picks.count(wanted) / len(picks)

    def test_nearer_is_likelier_than_farther(self):
        self.assertGreater(self.share([("near", 1), ("far", 1)], "near"), 0.9)

    def test_next_door_is_walked_not_driven(self):
        self.assertLess(self.share([("corner", 1), ("near", 1)], "corner"), 0.15)

    def test_bigger_place_attracts_more(self):
        self.assertGreater(self.share([("near", 1), ("far", 200)], "far"), 0.7)


class TripsTest(unittest.TestCase):
    def test_gate_volume_adds_up_to_its_count(self):
        middle = {"h": (0, 0), "w": (3000, 0), "in1": (0, 5000), "out1": (0, 5010), "in2": (0, -5000), "out2": (0, -5010)}
        sizes = {"home": {"h": 0.0001}, "work": {"w": 1}, "school": {"w": 1}, "shop": {"w": 1}}
        gates = {("in1", "out1"): 1000, ("in2", "out2"): 1000}
        trips = make_trips(sizes, gates, "morning", middle, random.Random(1))
        at_gate_1 = sum(bool({"in1", "out1"} & set(t)) for t in trips)
        self.assertAlmostEqual(at_gate_1, 1000, delta=20)


class GateTest(unittest.TestCase):
    def test_places_behind_a_gate_are_left_out(self):
        town, gate, village = Street("town", 10, "primary"), Street("gate", 10, "primary"), Street("village", 10, "primary")
        town.next, gate.next, village.next = [gate], [town, village], [gate]
        for e in (town, gate, village):
            e.getIncoming = lambda e=e: [x for x in (town, gate, village) if e in x.next]
        self.assertEqual(connected_edges(None, town), {"town", "gate", "village"})
        self.assertEqual(connected_edges(None, town, {"gate"}), {"town"})


class Street:
    """The few parts of a sumolib edge that find_routes uses."""
    def __init__(self, id, length, kind):
        self.id, self.length, self.kind, self.next = id, length, kind, []
    def getID(self): return self.id
    def getLength(self): return self.length
    def getSpeed(self): return 50 / 3.6
    def getType(self): return f"highway.{self.kind}"
    def getLaneNumber(self): return 1
    def allows(self, _): return True
    def getToNode(self): return Street("junction", 0, "priority")
    def getOutgoing(self): return {e: [self] for e in self.next}
    def getDirection(self): return "s"
    def getState(self): return "M"


class RouteChoiceTest(unittest.TestCase):
    def share_on_short(self, cars, short_kind="tertiary", misjudgement=0):
        start, end = Street("start", 10, "motorway"), Street("end", 10, "motorway")
        short, long = Street("short", 1000, short_kind), Street("long", 1300, "tertiary")
        start.next, short.next, long.next = [short, long], [end], [end]
        net = type("Net", (), {"getEdges": lambda self: [start, short, long, end]})()
        with patch("lampion.demand.MISJUDGEMENT", misjudgement):
            routes, _ = find_routes([("start", "end")] * cars, net, 30, random.Random(1))
        self.assertEqual(len(routes), cars)
        return sum("short" in r for r in routes) / cars

    def test_empty_roads_everyone_takes_the_shortest(self):
        self.assertEqual(self.share_on_short(50), 1)

    def test_misjudgement_sends_some_drivers_the_longer_way(self):
        self.assertTrue(0.5 < self.share_on_short(500, misjudgement=0.2) < 1)

    def test_traffic_jam_pushes_some_drivers_to_the_longer_road(self):
        self.assertTrue(0.4 < self.share_on_short(2500) < 0.8)

    def test_small_street_is_avoided_when_a_main_road_is_faster(self):
        self.assertEqual(self.share_on_short(50, "residential"), 0)


class FitTest(unittest.TestCase):
    def test_counts_are_matched_and_unseen_streets_are_kept(self):
        routes = [["a", "x"]] * 60 + [["A", "x"]] * 40 + [["c"]] * 50
        w = fit(routes, {"1": (("a", "A"), 150)})
        self.assertAlmostEqual(volume(routes, w, ("a", "A")), 150, delta=1)
        self.assertAlmostEqual(volume(routes, w, ("a",)), 90, delta=1)  # the split is kept
        self.assertAlmostEqual(volume(routes, w, ("c",)), 50, delta=1)

    def test_one_sided_traffic_is_evened_out(self):
        routes = [["a"]] * 90 + [["A"]] * 10
        w = fit(routes, {"1": (("a", "A"), 100)})
        self.assertAlmostEqual(volume(routes, w, ("a",)), 65, delta=1)
        self.assertAlmostEqual(volume(routes, w, ("A",)), 35, delta=1)

    def test_polygon_area(self):
        self.assertEqual(polygon_area([(0, 0), (4, 0), (4, 3), (0, 3)]), 12)


if __name__ == "__main__":
    unittest.main()
