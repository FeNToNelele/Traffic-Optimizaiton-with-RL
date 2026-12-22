import unittest

import numpy as np

try:
    from lampion.stations import consistent, convert, distance_km, read_sections, road_line, with_ends, without_short_runs
except ImportError as e:  # needs SUMO from the venv
    raise unittest.SkipTest(str(e))


class SectionTest(unittest.TestCase):
    def test_kilometres_and_junction_codes_are_read(self):
        [s] = read_sections("25 II. rendű főút Heves vármegye 13+ 905 13 + 147 15 + 508 C100148 C100339 2,366 L a 3 M 4 "
                            "2024 felszorzott 10,0% 3103")
        self.assertEqual((s["road"], s["station"], s["at"], s["a"], s["b"]), ("25", "3103", 13.905, 13.147, 15.508))
        self.assertEqual((s["from_node"], s["to_node"]), ("C100148", "C100339"))


class MarksTest(unittest.TestCase):
    def test_marks_that_contradict_the_others_are_dropped(self):
        self.assertEqual(consistent([(0, 10), (1, 11), (1.5, 40), (2, 12), (3, 13)]), [(0, 10), (1, 11), (2, 12), (3, 13)])

    def test_road_drawn_against_its_kilometres(self):
        marks = consistent([(0, 13), (1, 12), (2, 11)])
        s, km = zip(*marks)
        self.assertAlmostEqual(convert(12.5, km, s), 0.5)
        self.assertAlmostEqual(convert(10, km, s), 3)  # beyond the last mark
        self.assertAlmostEqual(convert(3, s, km), 10)

    def test_one_mark_and_the_ends_give_the_direction(self):
        self.assertEqual(with_ends([(1, 9)], 5, 5, 10, False), [(5, 5), (1, 9), (0, 10)])

    def test_unknown_direction_is_not_guessed(self):
        self.assertEqual(with_ends([], 5, 5, 10, False), [])

    def test_ends_are_not_used_if_the_length_does_not_fit(self):
        self.assertEqual(with_ends([(1, 9)], 7, 5, 10, False), [(1, 9)])


class LineTest(unittest.TestCase):
    def test_gap_at_a_roundabout_is_bridged(self):
        west, east = [(1, 20.00, 47), (2, 20.01, 47)], [(3, 20.011, 47), (4, 20.02, 47)]
        line = road_line([east, west])
        self.assertAlmostEqual(line[-1, 2], distance_km((20, 47), (20.02, 47)), places=3)

    def test_short_pieces_outside_the_town_are_ignored(self):
        inside = np.array([False] * 60 + [True] * 100 + [False] * 10 + [True] * 100 + [False] * 60)
        cleaned = without_short_runs(inside, 1.0, 0.4)
        self.assertEqual(np.flatnonzero(np.diff(cleaned.astype(int))).tolist(), [59, 269])


if __name__ == "__main__":
    unittest.main()
