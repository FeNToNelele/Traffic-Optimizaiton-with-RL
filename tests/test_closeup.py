import os
import tempfile
import unittest
from pathlib import Path

import sumolib

from lampion import city, closeup
from tests.test_rebuild import cross


class CloseupTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, before = Path(folder.name), dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(before)))
        os.environ.update(city.sumo_environment())
        self.net = sumolib.net.readNet(str(cross(self.folder)))
        self.tls = self.net.getTrafficLights()[0]
        self.link = {(a.getEdge().getID(), b.getEdge().getID()): i for a, b, i in self.tls.getConnections()}

    def state(self, green):
        """One letter per link; green: {(from, to): letter}"""
        return "".join(next((x for way, x in green.items() if self.link[way] == i), "r") for i in range(len(self.link)))

    def plans(self, *states):
        return {"morning": {"new": {"start": 0, "phases": [[30, s] for s in states]}}}

    def test_both_plans_are_read_with_their_start(self):
        for name, start in (("ordinary", 7), ("plans", 40)):
            (self.folder / f"{name}_morning.add.xml").write_text(
                f'<additional><tlLogic id="c" offset="{start}"><phase duration="30" state="Gr"/><phase duration="3" state="yr"/></tlLogic></additional>', encoding="utf-8")
        found = closeup.programs(self.folder, ["morning"])["c"]["morning"]
        self.assertEqual({k: p["start"] for k, p in found.items()}, {"old": 7, "new": 40})
        self.assertEqual(found["new"]["phases"], [[30, "Gr"], [3, "yr"]])

    def test_turns_with_the_same_light_are_one_row(self):
        straight, right, left = ("sc", "cn"), ("sc", "ce"), ("sc", "cw")
        rows = [m for m in closeup.moves(self.tls, self.plans(self.state({straight: "G", right: "G"}), self.state({left: "G"}))) if m["from"] == "s"]
        self.assertEqual([sorted(m["turns"]) for m in rows], [["l"], ["r", "s"]])
        self.assertEqual(rows[0]["links"], [self.link[left]])

    def test_a_left_turn_that_has_to_give_way_is_a_row_of_its_own(self):
        rows = closeup.moves(self.tls, self.plans(self.state({("sc", "cn"): "G", ("sc", "ce"): "G", ("sc", "cw"): "g"})))
        self.assertEqual(len([m for m in rows if m["from"] == "s"]), 2)

    def test_arrows_lead_across_the_junction(self):
        arrow = closeup.arrows(self.tls)[self.link["sc", "cn"]]
        ys = [y for _, y in arrow["before"] + arrow["behind"]]
        self.assertEqual(ys, sorted(ys, reverse=True))  # to the north; y grows downwards
        self.assertAlmostEqual(arrow["before"][0][1] - arrow["before"][-1][1], closeup.REACH, delta=0.2)

    def test_the_road_is_drawn_only_near_a_light(self):
        self.assertEqual(len(closeup.surface(self.net, [(0, 0)])["lanes"]), 8)
        self.assertEqual(closeup.surface(self.net, [(5000, 0)])["lanes"], [])

    def test_a_drive_finds_the_light_on_the_way(self):
        way = [self.net.getEdge("sc"), self.net.getEdge("cn")]
        self.assertEqual(closeup.drive(way, {"c": 4}, self.net), [{"junction": 4, "links": [self.link["sc", "cn"]], "after": 0, "metres": 0}])


if __name__ == "__main__":
    unittest.main()
