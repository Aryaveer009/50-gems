"""All prices here are made up."""

import random
import sys
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import try_strong_hour as trial  # noqa: E402

from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402

QUIET = ("100.00", "100.40", "99.60", "100.00")
STRONG = ("100.00", "101.50", "100.00", "101.40")
FIRST, SECOND, THIRD = date(2023, 1, 2), date(2023, 1, 3), date(2023, 1, 4)


def bars(day, tenth_fifteen=QUIET, count=70):
    opening = datetime(day.year, day.month, day.day, 9, 15, tzinfo=INDIA)
    rows = [QUIET] * count
    rows[11] = tenth_fifteen  # the bar that ends at 10:15
    after = tenth_fifteen[3]
    rows[12:] = [(after, after, after, after)] * (count - 12)
    return [Bar("INFY", opening + i * BAR_LENGTH, *map(Decimal, row), volume=1000) for i, row in enumerate(rows)]


DAYS = {FIRST: {"INFY": bars(FIRST)}, SECOND: {"INFY": bars(SECOND, STRONG)}, THIRD: {"INFY": bars(THIRD)}}


class TrialTest(unittest.TestCase):
    def setUp(self):
        trial._DAYS.clear()
        trial._DAYS.update(DAYS)
        self.addCleanup(trial._DAYS.clear)

    def test_the_real_rule_buys_once_and_sells_at_the_time_limit(self):
        results = trial.play(("0.05", None, False))
        self.assertEqual([(r.day, r.asked_at, r.exit_reason) for r in results], [(SECOND, "10:15", "time limit")])
        self.assertLess(results[0].r, 0)  # the price never moved after the buy, so only costs are lost

    def test_a_random_buy_keeps_the_real_stop_distance(self):
        distance = trial.stop_distances(DAYS, trial.play(("0.05", None, False)))[0][1]
        self.assertEqual(distance, (Decimal("101.40") - Decimal("99.60")) / Decimal("101.40"))
        first_hour = DAYS[THIRD]["INFY"][:12]
        idea = trial.random_rule({("INFY", THIRD): distance}, own_low=False)(first_hour)
        self.assertEqual(idea.buy_price, Decimal("100.00"))
        self.assertAlmostEqual(float((idea.buy_price - idea.stop_price) / idea.buy_price), float(distance), 3)
        self.assertEqual(idea.expires_at - idea.created_at, timedelta(minutes=270))
        low = trial.random_rule({("INFY", THIRD): distance}, own_low=True)(first_hour)
        self.assertEqual(low.stop_price, Decimal("99.60"))

    def test_a_random_rule_speaks_only_at_quarter_past_ten_on_its_day(self):
        rule = trial.random_rule({("INFY", THIRD): Decimal("0.01")}, own_low=False)
        self.assertIsNone(rule(DAYS[THIRD]["INFY"][:11]))
        self.assertIsNone(rule(DAYS[SECOND]["INFY"][:12]))

    def test_random_days_never_include_the_first(self):
        chooser = random.Random(1)
        for _ in range(30):
            (_, day), = trial.random_picks(DAYS, [("INFY", Decimal("0.01"))], chooser)
            self.assertIn(day, (SECOND, THIRD))


if __name__ == "__main__":
    unittest.main()
