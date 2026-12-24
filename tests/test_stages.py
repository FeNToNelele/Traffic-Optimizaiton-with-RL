import unittest

import numpy as np
import sumolib

from lampion.optimize import Junction, program
from lampion.osm_import import ROOT
from lampion.stages import best_stages, lost_arrows, lost_links, need_arrow, one_signal, orders, together, waits


class StagesTest(unittest.TestCase):
    """Every order of stages that the choice may pick, at the junctions of two towns."""

    @classmethod
    def setUpClass(cls):
        cls.towns = []
        for town in ("eger", "gyongyos"):
            net = sumolib.net.readNet(str(ROOT / "maps" / town / "map.net.xml"), withPrograms=True, withFoes=True)
            cls.towns.append((net, [Junction(t, net) for t in net.getTrafficLights()]))

    def options(self):
        for net, junctions in self.towns:
            for j in junctions:
                for stages in list(orders(j, net))[:200]:
                    yield net, j, stages

    def test_crossing_directions_are_never_green_together_unless_the_usual_stages_do_it(self):
        for net, junctions in self.towns:
            for j in junctions:
                may, _ = together(j, net)
                usual = {(i, k) for s in range(len(j.stages)) for i in range(len(j.links)) for k in range(len(j.links)) if j.green(s, i) and j.green(s, k)}
                for stages in list(orders(j, net))[:200]:
                    for s in stages:
                        green = [k for k, i in enumerate(j.index) if s[i] in "Gg"]
                        for i in green:
                            for k in green:
                                a, b = net.getEdge(j.links[i][1]).getToNode(), net.getEdge(j.links[k][1]).getToNode()
                                assert may[i, k]
                                assert (i, k) in usual or a == b, "another point of the junction, and not known to be safe"

    def test_everybody_gets_green_and_every_road_is_stopped_once(self):
        for _, j, stages in self.options():
            for k, i in enumerate(j.index):
                assert any(s[i] in "Gg" for s in stages)
            for road in j.names:
                mine = [i for (_, a, _), i in zip(j.links, j.index) if a == road]
                assert any(all(s[i] == "r" for i in mine) for s in stages)

    def test_all_cars_of_a_lane_get_green_at_the_same_time(self):
        for _, j, stages in self.options():
            for signal in one_signal(j):
                for s in stages:
                    assert len({s[j.index[k]] in "Gg" for k in signal}) == 1

    def test_only_a_clear_gain_changes_the_stages(self):
        net, junctions = self.towns[1]
        rng = np.random.default_rng(1)
        for j in junctions:
            hours = [[{(a, b): int(rng.integers(20, 400)) for _, a, b in j.links}] for _ in range(2)]
            best = best_stages(j, net, hours)
            assert best is j or waits(best, hours) <= 0.9 * waits(j, hours)
            assert lost_arrows(j, j) == []
            assert not need_arrow(j, net, hours) & lost_links(j, best), "a busy left turn keeps its arrow"
            phases = program(best, best.min_green)
            assert all(len(state) == len(j.stages[0]) for _, state in phases)


    def test_a_busy_left_turn_needs_its_own_green_and_a_quiet_one_does_not(self):
        net, junctions = self.towns[1]
        turning = [(j, k) for j in junctions for k in range(len(j.links)) if together(j, net)[1][k].any()]
        assert turning
        for j, k in turning:
            for cars, needs in ((1000, True), (10, False)):
                assert (k in need_arrow(j, net, [[{(a, b): cars for _, a, b in j.links}]])) == needs


if __name__ == "__main__":
    unittest.main()
