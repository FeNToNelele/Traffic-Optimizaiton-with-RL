import unittest

from lampion.traffic import combine, match_here, reading


def here_result(points, speed_ms, free_ms, confidence, name="road"):
    return {"location": {"description": name, "shape": {"links": [{"points": points}]}},
            "currentFlow": {"speed": speed_ms, "freeFlow": free_ms, "confidence": confidence}}


class CombineTest(unittest.TestCase):
    def test_both_live_and_close_are_averaged(self):
        r = combine([reading("tomtom", 40, 50, 0.9), reading("here", 44, 50, 0.9)])
        self.assertEqual(r["speed_kmh"], 42.0)
        self.assertTrue(r["live"])
        self.assertNotIn("disagree", r["note"])

    def test_large_disagreement_is_flagged(self):
        r = combine([reading("tomtom", 20, 50, 0.9), reading("here", 45, 50, 0.9)])
        self.assertIn("disagree", r["note"])

    def test_live_reading_beats_estimate(self):
        r = combine([reading("tomtom", 20, 50, 0.9), reading("here", 45, 50, 0.3)])
        self.assertEqual(r["speed_kmh"], 20.0)
        self.assertEqual(r["note"], "tomtom")

    def test_one_source_down_still_gives_value(self):
        r = combine([None, reading("here", 30, 50, 0.8)])
        self.assertEqual(r["speed_kmh"], 30.0)

    def test_estimates_only_are_marked(self):
        r = combine([reading("tomtom", 30, 50, 0.4), None])
        self.assertFalse(r["live"])
        self.assertIn("estimate only", r["note"])

    def test_nothing_answered(self):
        r = combine([None, None])
        self.assertEqual(r["speed_kmh"], "")


class MatchHereTest(unittest.TestCase):
    def test_picks_closest_road_and_converts_to_kmh(self):
        near = here_result([{"lat": 47.9000, "lng": 20.3660}, {"lat": 47.9010, "lng": 20.3660}], 10, 14, 0.9, "near")
        far = here_result([{"lat": 47.9000, "lng": 20.3700}, {"lat": 47.9010, "lng": 20.3700}], 5, 14, 0.9, "far")
        r = match_here({"lat": 47.9005, "lon": 20.3661}, [far, near])
        self.assertEqual(r["note"], "near")
        self.assertEqual(r["speed_kmh"], 36.0)

    def test_no_road_nearby_raises(self):
        far = here_result([{"lat": 47.9000, "lng": 20.3800}], 5, 14, 0.9)
        with self.assertRaises(LookupError):
            match_here({"lat": 47.9005, "lon": 20.3661}, [far])


if __name__ == "__main__":
    unittest.main()
