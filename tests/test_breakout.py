import unittest
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal

from gems.bars import BAR_LENGTH, INDIA, Bar
from gems.strategies.breakout import LOOKBACK, evaluate

OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)
QUIET = ("100.00", "100.40", "99.60", "100.00")
UP = ("100.00", "101.00", "99.90", "100.90")


def bar(index, row, start=OPENING, symbol="SAMPLE"):
    return Bar(symbol, start + index * BAR_LENGTH, *map(Decimal, row), volume=1000)


def day(last=UP, quiet=LOOKBACK + 1, start=OPENING):
    return [bar(i, QUIET, start) for i in range(quiet)] + [bar(quiet, last, start)]


class BreakoutTest(unittest.TestCase):
    def test_breakout_gives_the_planned_prices(self):
        idea = evaluate(day())
        # average range 0.80, so the stop is 1.20 below and the target 2.40 above
        self.assertEqual(idea.buy_price, Decimal("100.90"))
        self.assertEqual(idea.stop_price, Decimal("99.70"))
        self.assertEqual(idea.target_price, Decimal("103.30"))
        self.assertEqual(idea.created_at, OPENING + (LOOKBACK + 2) * BAR_LENGTH)
        self.assertEqual(idea.expires_at, idea.created_at + timedelta(minutes=90))
        self.assertIsNone(idea.expected_r_after_costs)

    def test_same_bars_give_the_same_id(self):
        self.assertEqual(evaluate(day()).idea_id, evaluate(day()).idea_id)

    def test_quiet_market_gives_nothing(self):
        self.assertIsNone(evaluate(day(last=QUIET)))

    def test_touching_the_level_is_not_enough(self):
        self.assertIsNone(evaluate(day(last=("100.00", "100.40", "99.60", "100.40"))))

    def test_only_the_first_breakout_bar_counts(self):
        bars = day()
        bars.append(bar(len(bars), ("100.90", "101.80", "100.80", "101.70")))
        self.assertIsNone(evaluate(bars))

    def test_too_few_bars(self):
        self.assertIsNone(evaluate(day(quiet=LOOKBACK)))

    def test_missing_bar_gives_nothing(self):
        bars = day(quiet=LOOKBACK + 2)
        del bars[5]
        self.assertIsNone(evaluate(bars))

    def test_yesterdays_bars_are_not_used(self):
        yesterday = day(start=OPENING - timedelta(days=1))[:-1]
        self.assertIsNone(evaluate(yesterday + [bar(0, UP)]))

    def test_no_new_idea_from_15_00(self):
        start = datetime(2027, 1, 4, 15, 0, tzinfo=INDIA) - (LOOKBACK + 2) * BAR_LENGTH
        self.assertIsNone(evaluate(day(start=start)))

    def test_time_limit_never_passes_15_00(self):
        start = datetime(2027, 1, 4, 14, 30, tzinfo=INDIA) - (LOOKBACK + 2) * BAR_LENGTH
        idea = evaluate(day(start=start))
        self.assertEqual(idea.expires_at, datetime(2027, 1, 4, 15, 0, tzinfo=INDIA))

    def test_flat_prices_give_nothing(self):
        flat = ("100.00", "100.00", "100.00", "100.00")
        bars = [bar(i, flat) for i in range(LOOKBACK + 1)] + [bar(LOOKBACK + 1, UP)]
        self.assertIsNone(evaluate(bars))

    def test_very_small_range_still_has_reward_twice_the_risk(self):
        tiny = ("100.00", "100.02", "99.98", "100.00")
        bars = [bar(i, tiny) for i in range(LOOKBACK + 1)]
        bars.append(bar(LOOKBACK + 1, ("100.00", "100.03", "100.00", "100.03")))
        idea = evaluate(bars)
        self.assertLess(idea.stop_price, idea.buy_price)
        self.assertGreaterEqual(idea.target_price - idea.buy_price,
                                2 * (idea.buy_price - idea.stop_price))

    def test_two_shares_mixed_up_is_an_error(self):
        bars = day()
        bars[3] = replace(bars[3], symbol="OTHER")
        with self.assertRaises(ValueError):
            evaluate(bars)

    def test_impossible_bar_is_refused(self):
        with self.assertRaises(ValueError):
            bar(0, ("100.00", "99.00", "99.60", "100.00"))


if __name__ == "__main__":
    unittest.main()
