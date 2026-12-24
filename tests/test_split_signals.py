import unittest
from types import SimpleNamespace as Thing

from lampion.osm_import import split_signals, trust_the_arrows, turns_across


class Point:
    def __init__(self, name, at=(0, 0)):
        self.name, self.at, self.incoming, self.outgoing = name, at, [], []

    def getID(self):
        return self.name

    def getIncoming(self):
        return self.incoming

    def getOutgoing(self):
        return self.outgoing


class Road:
    def __init__(self, a, b, length):
        self.a, self.b, self.length = a, b, length
        a.outgoing.append(self)
        b.incoming.append(self)

    def getID(self):
        return self.a.name + self.b.name

    def getFromNode(self):
        return self.a

    def getToNode(self):
        return self.b

    def getLength(self):
        return self.length

    def getRawShape(self):
        return [self.a.at, self.b.at]

    def getOutgoing(self):
        return self.b.outgoing


road = Road


def signal(points, stages):
    """A signal with one road to each point and one green after the other."""
    lanes = [Thing(getEdge=lambda p=p: Thing(getToNode=lambda: p)) for p in points]
    states = ["r" * k + light + "r" * (stages - 1 - k) for k in range(stages) for light in "Gy"]
    return Thing(getConnections=lambda: [(x, None, 0) for x in lanes],
                 getPrograms=lambda: {"0": Thing(getPhases=lambda: [Thing(state=s) for s in states])})


def split(*signals):
    return split_signals(Thing(getTrafficLights=lambda: signals))


class SplitSignalsTest(unittest.TestCase):
    def test_only_signals_at_several_points_with_too_many_stages_are_joined(self):
        a, b, c, d, e, f = map(Point, "abcdef")
        self.assertEqual(split(signal([a, b, c], 7), signal([d, e], 3), signal([f], 6)), [{"a", "b", "c"}])

    def test_a_point_between_them_is_joined_but_the_next_junction_is_not(self):
        a, b, inner, far, beside = map(Point, ("a", "b", "inner", "far", "beside"))
        road(a, inner, 5)
        road(inner, b, 5)
        road(a, far, 200)
        road(far, b, 200)
        road(a, beside, 5)
        self.assertEqual(split(signal([a, b], 7)), [{"a", "b", "inner"}])


class TurnsTest(unittest.TestCase):
    def test_a_loop_inside_the_junction_is_not_a_turn(self):
        # From the north n to p; there straight on to q and east e, or back up over r to the west w: a loop.
        n, p, q, r, e, w = (Point(*x) for x in (("n", (0, 100)), ("p", (0, 10)), ("q", (0, 0)), ("r", (5, 20)), ("e", (100, 0)), ("w", (-100, 20))))
        for a, b in ((n, p), (p, q), (q, e), (q, r), (r, w)):
            road(a, b, 10)
        net = Thing(getNode={x.name: x for x in (p, q, r)}.get)
        self.assertEqual(turns_across(net, {"p", "q", "r"}), {("np", "qe")})


class LanesTest(unittest.TestCase):
    def test_painted_arrows_add_missing_lanes_but_never_remove_any(self):
        road = {"lanes": "3", "lanes:forward": "2", "lanes:backward": "1", "turn:lanes:forward": "through", "turn:lanes:backward": "left|through"}
        self.assertEqual(trust_the_arrows(road), {**road, "lanes": "4", "lanes:backward": "2"})
        self.assertEqual(trust_the_arrows({"oneway": "yes", "lanes": "1", "turn:lanes": "left|right"})["lanes"], "2")
        for fine in ({"lanes": "2"}, {"lanes": "2", "turn:lanes": "left|through|right"}, {"highway": "primary"}):
            self.assertEqual(trust_the_arrows(fine), fine)


if __name__ == "__main__":
    unittest.main()
