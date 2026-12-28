"""All prices here are made up."""

import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from strong_hour import evaluate  # noqa: E402

from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402

OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)
QUIET = ("100.00", "100.40", "99.60", "100.00")


def day(last, count=12, start=OPENING):
    rows = [QUIET] * (count - 1) + [last]
    return [Bar("SAMPLE", start + i * BAR_LENGTH, *map(Decimal, row), volume=1000) for i, row in enumerate(rows)]


STRONG = ("100.00", "101.50", "100.00", "101.40")


class StrongHourTest(unittest.TestCase):
    def test_prices_and_times(self):
        idea = evaluate(day(STRONG))
        self.assertEqual((idea.buy_price, idea.stop_price, idea.target_price),
                         (Decimal("101.40"), Decimal("99.60"), Decimal("105.00")))
        self.assertEqual(idea.created_at, datetime(2027, 1, 4, 10, 15, tzinfo=INDIA))
        self.assertEqual(idea.expires_at, datetime(2027, 1, 4, 14, 45, tzinfo=INDIA))

    def test_a_rise_under_one_percent_gives_nothing(self):
        self.assertIsNone(evaluate(day(("100.00", "101.00", "100.00", "100.95"))))

    def test_a_share_that_fell_back_gives_nothing(self):
        self.assertIsNone(evaluate(day(("100.00", "103.00", "100.00", "101.20"))))

    def test_only_at_quarter_past_ten(self):
        self.assertIsNone(evaluate(day(STRONG, count=11)))
        self.assertIsNone(evaluate(day(STRONG, count=13)))

    def test_a_late_start_or_a_gap_gives_nothing(self):
        self.assertIsNone(evaluate(day(STRONG, start=OPENING + BAR_LENGTH)))
        bars = day(STRONG, count=13)
        del bars[5]
        self.assertIsNone(evaluate(bars))


if __name__ == "__main__":
    unittest.main()
