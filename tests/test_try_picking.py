"""tools/try_picking.py, on made-up trades only."""

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import try_picking as p  # noqa: E402

FIRST = date(2027, 6, 1)


def trades(each, count=30, before=FIRST):
    return [(before - timedelta(days=i + 1), each, each) for i in range(count)]


class Picking(unittest.TestCase):
    def test_it_takes_recent_winners_one_a_share_and_two_a_rule(self):
        setups = {("r1", "A"): trades(0.03), ("r1", "B"): trades(0.02), ("r1", "C"): trades(0.015),
                  ("r2", "A"): trades(0.01), ("r2", "D"): trades(0.005), ("r3", "E"): trades(-0.01)}
        self.assertEqual(p.pick(setups, FIRST), [("r1", "A"), ("r1", "B"), ("r2", "D")])

    def test_trades_not_yet_made_do_not_count(self):
        later = [(FIRST + timedelta(days=i), 1.0, 1.0) for i in range(5)]
        self.assertEqual(p.pick({("r1", "A"): trades(-0.01) + later}, FIRST), [])

    def test_too_few_trades_are_not_picked(self):
        self.assertEqual(p.pick({("r1", "A"): trades(0.02, count=19)}, FIRST), [])

    def test_the_month_after_is_counted_apart_from_the_past(self):
        setups = {("r1", "A"): trades(0.02) + [(FIRST + timedelta(days=3), -0.05, -0.05)]}
        found = p.walk(setups, [FIRST], timedelta())
        self.assertEqual([t[2] for t in found["after"]], [-0.05])
        self.assertTrue(all(t[2] == 0.02 for t in found["picked_on"]))


if __name__ == "__main__":
    unittest.main()
