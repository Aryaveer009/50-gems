import sys
import unittest
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import move_study  # noqa: E402

from gems.bars import INDIA, Bar  # noqa: E402


def day_of_bars(day, price):
    """70 five-minute bars from 09:15, all closing at one price."""
    first = datetime.combine(day, time(9, 15), INDIA)
    value = Decimal(price)
    return [Bar("MADEUP", first + timedelta(minutes=5 * i), value, value, value, value, 1) for i in range(70)]


class MoveStudyTest(unittest.TestCase):
    def test_costs_of_a_20000_rupee_trade(self):
        self.assertAlmostEqual(move_study.same_day_cost(), 0.00372, places=5)
        self.assertAlmostEqual(move_study.overnight_cost(), 0.00677, places=5)

    def test_moves_are_measured_between_the_right_closes(self):
        days = {day: {"MADEUP": day_of_bars(day, price)}
                for day, price in ((date(2022, 1, 3), 100), (date(2022, 1, 4), 110))}
        found = move_study.moves(days)
        self.assertEqual(found["1 hour"], [0.0] * 8)  # four hours on each of two days
        self.assertEqual(found["10:15 to 15:00"], [0.0, 0.0])
        self.assertEqual([round(move, 6) for move in found["1 day"]], [0.1])
        self.assertEqual(found["5 days"], [])

    def test_how_often_right_must_be(self):
        self.assertEqual(move_study.right_needed(0.0, 0.01), 0.5)
        self.assertEqual(move_study.right_needed(0.005, 0.01), 0.75)
        self.assertGreater(move_study.right_needed(0.004, 0.003), 1)


if __name__ == "__main__":
    unittest.main()
