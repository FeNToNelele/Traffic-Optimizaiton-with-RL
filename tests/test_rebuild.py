import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import sumolib

from lampion import city, rebuild
from lampion.osm_import import netconvert_binary
from lampion.space import Obstacles

ARMS = {"n": (0, 200), "e": (200, 0), "s": (0, -200), "w": (-200, 0)}


def cross(folder):
    """A crossroads with signals, 200 m long roads, one lane each way."""
    nodes = '<node id="c" x="0" y="0" type="traffic_light"/>' + "".join(f'<node id="{a}" x="{x}" y="{y}"/>' for a, (x, y) in ARMS.items())
    edges = "".join(f'<edge id="{a}c" from="{a}" to="c" numLanes="1" speed="13.9"/><edge id="c{a}" from="c" to="{a}" numLanes="1" speed="13.9"/>' for a in ARMS)
    (folder / "x.nod.xml").write_text(f"<nodes>{nodes}</nodes>", encoding="utf-8")
    (folder / "x.edg.xml").write_text(f"<edges>{edges}</edges>", encoding="utf-8")
    file = folder / "x.net.xml"
    subprocess.run([netconvert_binary(), "-n", folder / "x.nod.xml", "-e", folder / "x.edg.xml", "-o", file, "--no-turnarounds",
                    "--offset.disable-normalization", "--no-warnings"],
                   check=True, capture_output=True)
    return file


class RebuildTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, before = Path(folder.name), dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(before)))
        os.environ.update(city.sumo_environment())
        file = cross(self.folder)
        self.net = sumolib.net.readNet(str(file), withPrograms=True, withFoes=True)
        self.town = {"net": self.net, "roads": rebuild.Roads(file), "obstacles": self.around()}

    def around(self, *things):
        o = Obstacles.__new__(Obstacles)
        o.things = list(things)
        o.boxes = [(min(x for x, _ in line), min(y for _, y in line), max(x for x, _ in line), max(y for _, y in line)) for _, line in things]
        return o

    def built(self, idea):
        return rebuild.rebuilt(self.town, "c", idea, self.folder / "new.net.xml")

    def drivable(self, net, path):
        return all(net.getEdge(a).getConnections(net.getEdge(b)) for a, b in zip(path, path[1:]))

    def lanes_from_south(self):
        ideas, no_room = rebuild.lane_ideas(self.town, "c", [{("sc", "cn"): 900, ("sc", "cw"): 100}])
        return [i for i in ideas if i["kind"] == "lane"], no_room

    def test_a_new_lane_begins_before_the_junction_and_all_routes_still_work(self):
        idea = next(i for i in self.lanes_from_south()[0] if i["layout"] == [(0, 1), (2,)])
        roads, net = self.built([idea])
        self.assertEqual([net.getEdge(e).getLaneNumber() for e in ("sc.far", "sc", "nc")], [1, 2, 1])
        self.assertAlmostEqual(net.getEdge("sc").getLength(), idea["length"], delta=15)  # the junction itself takes some of it
        self.assertEqual(roads.route(["sc", "cw"]), ["sc.far", "sc", "cw"])
        for a in ARMS:
            for b in set(ARMS) - {a}:
                self.assertTrue(self.drivable(net, roads.route([a + "c", "c" + b])))
        self.assertEqual({c.getFromLane().getIndex() for c in net.getEdge("sc").getOutgoing()[net.getEdge("cw")]}, {1})  # left turns: left lane
        self.assertIn("c", [t.getID() for t in net.getTrafficLights()])

    def test_two_lanes_ahead_need_a_second_lane_behind_the_junction(self):
        idea = next(i for i in self.lanes_from_south()[0] if i["layout"] == [(0, 1), (1, 2)])
        self.assertEqual(idea["behind"], ["cn"])
        self.assertEqual(self.built([idea])[1].getEdge("cn").getLaneNumber(), 2)
        self.town["obstacles"] = self.around(("house", [(6, 30), (6, 60)]), ("house", [(-6, 30), (-6, 60)]))
        self.assertIsNone(self.built([idea]))

    def test_no_new_lane_where_houses_stand_on_both_sides(self):
        near = ("house", [(6, -60), (6, -20)])
        self.town["obstacles"] = self.around(near)
        self.assertTrue(self.lanes_from_south()[0])  # the road can move to the other side
        self.town["obstacles"] = self.around(near, ("house", [(-6, -60), (-6, -20)]))
        ideas, no_room = self.lanes_from_south()
        self.assertEqual((ideas, no_room[0]["because"]), ([], "house"))

    def test_no_new_lane_on_a_bridge(self):
        self.town["obstacles"] = self.around(("bridge", [(0, -70), (0, -15)]))
        ideas, no_room = self.lanes_from_south()
        self.assertEqual((ideas, no_room[0]["because"]), ([], "bridge"))

    def test_the_road_itself_and_streets_that_cross_are_not_in_the_way(self):
        self.town["obstacles"] = self.around(("road", [(0, -200), (0, 200)]), ("road", [(-200, -40), (200, -40)]))
        self.assertTrue(self.lanes_from_south()[0])
        self.town["obstacles"] = self.around(("road", [(9, -200), (9, 0)]), ("road", [(-9, -200), (-9, 0)]))
        self.assertFalse(self.lanes_from_south()[0])

    def test_a_roundabout_replaces_the_signal_and_all_routes_go_around_it(self):
        x, y, blocked = rebuild.ring_place(self.town, {"c"}, 1)
        self.assertIsNone(blocked)
        for lanes in rebuild.RINGS:
            roads, net = self.built([{"kind": "ring", "lanes": lanes, "x": x, "y": y}])
            self.assertEqual(net.getTrafficLights(), [])
            parts = {(a, b): len(roads.route([a + "c", "c" + b])) - 2 for a in ARMS for b in ARMS}
            self.assertEqual([parts["s", b] for b in "enws"], [1, 2, 3, 4])  # traffic goes round to the right
            for a, b in parts:
                self.assertTrue(self.drivable(net, roads.route([a + "c", "c" + b])))

    def test_a_roundabout_needs_free_space(self):
        self.town["obstacles"] = self.around(("house", [(12, 12), (30, 12), (30, 30), (12, 30), (12, 12)]), ("house", [(-12, -12), (-30, -12), (-30, -30), (-12, -12)]))
        kind, metres = rebuild.ring_place(self.town, {"c"}, 1)[2]
        self.assertEqual(kind, "house")
        self.assertGreater(metres, 0)

    def test_arrows_never_cross_and_every_move_has_a_lane(self):
        found = rebuild.layouts(3, 2, [(0, 1), (2,)])
        self.assertEqual(sorted(found), [[(0,), (0, 1, 2)], [(0,), (1, 2)], [(0, 1), (1, 2)], [(0, 1, 2), (2,)]])


class ChoiceTest(unittest.TestCase):
    before = {h: {"here": 100, "town": 50} for h in rebuild.optimize.HOURS}

    def after(self, here, town=45):
        return {h: {"here": here, "town": town} for h in rebuild.optimize.HOURS}

    def test_the_cheaper_idea_wins_if_it_is_nearly_as_good(self):
        arrows, lane, ring = [{"kind": "arrows"}], [{"kind": "lane"}], [{"kind": "ring"}]
        found = rebuild.suggest([(lane, self.after(40)), (arrows, self.after(50)), (ring, self.after(38))], self.before, ["morning"])
        self.assertEqual([o["parts"] for o in found], [arrows, ring, lane])
        found = rebuild.suggest([(lane, self.after(20)), (arrows, self.after(80))], self.before, ["morning"])
        self.assertEqual(found[0]["parts"], lane)

    def test_it_is_said_when_the_jam_moves_on(self):
        after = {**self.after(20, town=40), "morning": {"here": 20, "town": 54}}
        self.assertEqual(rebuild.suggest([([{"kind": "ring"}], after)], self.before, ["afternoon"])[0]["worse"], {"morning": 8})

    def test_simple_ideas_come_before_big_ones_that_save_little_more(self):
        wait = {"A": 40, "B": 38, "C": 90}
        ideas = [{"approach": "x", "kind": "lane", "layout": [(0,), (1,)], "behind": b, "n": n} for n, b in (("A", []), ("B", ["y"]), ("C", []))]
        look = lambda jobs: [wait[i[0]["n"]] if i else 100 for _, i in jobs]
        self.assertEqual([[p["n"] for p in i] for i in rebuild.candidates(look, "c", ideas)], [["A"]])

    def test_ideas_that_help_little_or_harm_the_town_are_dropped(self):
        self.assertEqual(rebuild.suggest([([{"kind": "lane"}], self.after(90)), ([{"kind": "ring"}], self.after(10, town=55)),
                                          ([{"kind": "ring"}], dict.fromkeys(self.before))],
                                         self.before, ["morning"]), [])


if __name__ == "__main__":
    unittest.main()
