"""tools/try_switch.py, on made-up prices only."""

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import try_switch as s  # noqa: E402


def fund(closes, first=date(2030, 1, 1)):
    return {first + timedelta(days=i): (c, c) for i, c in enumerate(closes)}


class Switch(unittest.TestCase):
    def test_it_changes_the_day_after_the_line_is_crossed_and_pays_for_it(self):
        funds = {"NIFTYBEES": fund([10, 11, 12, 13, 6, 6, 6]), "GOLDBEES": fund([5, 5, 5, 5, 5, 5, 10])}
        moves, changes = s.run(funds, 3, cost=0.01)
        days = sorted(funds["NIFTYBEES"])
        self.assertEqual(changes, [days[3], days[5]])  # in on day 3; the fall of day 4 is acted on at day 5
        self.assertAlmostEqual(moves[1][1], 6 / 13 - 1)  # still holding the Nifty fund through the fall
        self.assertAlmostEqual(moves[2][1], -0.01)
        self.assertAlmostEqual(moves[3][1], 1.0)  # gold doubles

    def test_missing_years_are_not_counted_as_one_day(self):
        early, late = fund([10, 10, 10, 10, 10]), fund([90, 90, 90, 90, 90], date(2034, 1, 1))
        funds = {"NIFTYBEES": {**early, **late}, "GOLDBEES": {**early, **late}}
        moves, _ = s.run(funds, 3)
        self.assertEqual(len(moves), 4)
        self.assertTrue(all(abs(m) < 0.02 for _, m in moves))
        self.assertTrue(all(m == 0 for _, m in s.steady(funds, {"NIFTYBEES": 1.0}, [d for d, _ in moves])))

    def test_worst_fall_is_from_the_highest_point(self):
        moves = [(date(2030, 1, i + 1), m) for i, m in enumerate((0.5, -0.5, 0.1))]
        self.assertAlmostEqual(s.measure(moves)[1], -50.0)


if __name__ == "__main__":
    unittest.main()
