import unittest
from unittest import mock

from lampion import travel_times


class Edge:
    def __init__(self, length):
        self.length = length

    def getLength(self):
        return self.length

    def getSpeed(self):
        return 10.0


class Net:
    """Edge "a100" is 100 m long."""

    def getEdge(self, name):
        return Edge(float(name[1:]))


class ToursTest(unittest.TestCase):
    def test_a_tour_continues_where_the_last_drive_ended(self):
        options = {("A", "B"): ["a500"], ("B", "C"): ["b400"], ("D", "E"): ["c300"]}
        tours = travel_times.plan_tours(options, {"a500": 900, "b400": 500, "c300": 700}, Net())
        self.assertEqual(tours, [[["a500"], ["b400"]], [["c300"]]])

    def test_stops_are_spread_out_and_not_on_very_short_streets(self):
        path = ["a200", "b10", "c200", "d10", "e200", "f200", "g200"]
        self.assertEqual(travel_times.stops([path], Net()), [(0, 0), (0, 4), (0, 6)])  # 420 m from the first to the second

    def test_time_is_measured_from_middle_to_middle(self):
        self.assertEqual(travel_times.leg_sum(["a", "b", "c"], 0, 2, {"a": 10, "b": 5, "c": 20}.get), 20)


class RequestsTest(unittest.TestCase):
    def test_one_request_per_tour_with_all_stops_in_it(self):
        answer = {"routes": [{"legs": [{"summary": {"lengthInMeters": 1}}, {"summary": {"lengthInMeters": 2}}]}]}
        with mock.patch.object(travel_times, "get_json", return_value=answer) as sent:
            legs = travel_times.ask(["47.1,20.1", "47.2,20.2", "47.3,20.3"], "2027-01-12T07:10:00", "KEY")
        self.assertEqual(sent.call_count, 1)
        self.assertIn("47.1,20.1:47.2,20.2:47.3,20.3", sent.call_args[0][0])
        self.assertEqual([leg["lengthInMeters"] for leg in legs], [1, 2])


if __name__ == "__main__":
    unittest.main()
