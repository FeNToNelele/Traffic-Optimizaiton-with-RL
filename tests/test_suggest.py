import unittest

from lampion.optimize import next_signals
from lampion.suggest import suggestions


def junction(streets, ordinary, new, busy=0.5):
    return {"stages": [[s] for s in streets],
            "plans": {"morning": {"cycle": 90, "busy": [busy], "ordinary_lost": ordinary, "lost": new}}}


class SuggestTest(unittest.TestCase):
    def test_best_first_and_every_junction_once(self):
        found = suggestions([junction(["Main", "A"], 5, 4), junction(["Main", "B"], 5, 3), junction(["Main"], 5, 5.5),
                             junction(["C"], 9, 5), junction(["D"], 2, 3), junction(["E"], 2, 1.9), junction(["F"], 9, 9, busy=1.2)], "morning")
        self.assertEqual([(s["kind"], s["junctions"], s["saved"]) for s in found],
                         [("timing", [3], 4), ("wave", [0, 1, 2], 2.5), ("price", [4], -1), ("full", [6], 0)])

    def test_unnamed_roads_do_not_make_a_wave(self):
        found = suggestions([junction(["unnamed road"], 5, 4)] * 3, "morning")
        self.assertEqual({s["kind"] for s in found}, {"timing"})

    def test_a_queue_belongs_to_the_signal_ahead(self):
        class J:
            def __init__(self, name, a, b):
                self.id, self.links = name, [(None, a, b)]

        ahead = next_signals([J("first", "2", "3"), J("second", "4", "5")], [(10, 0, ["1", "2", "3", "4", "5"])])
        self.assertEqual(ahead, {"1": "first", "2": "first", "3": "second", "4": "second"})


if __name__ == "__main__":
    unittest.main()
