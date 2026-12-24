"""All prices here are made up."""

import unittest
from datetime import datetime, timedelta
from decimal import Decimal

from gems.bars import BAR_LENGTH, INDIA, Bar
from gems.strategies.breakout_15m import candles, evaluate

OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)
QUIET = ("100.00", "100.40", "99.60", "100.00")
UP = ("100.00", "101.00", "99.90", "100.90")


def day(rows, start=OPENING):
    return [Bar("SAMPLE", start + i * BAR_LENGTH, *map(Decimal, row), volume=1000) for i, row in enumerate(rows)]


SIGNAL = [QUIET] * 17 + [UP]  # the sixth candle breaks out and ends at 10:45


class CandleTest(unittest.TestCase):
    def test_three_bars_make_one_candle(self):
        first, = candles(day([("100", "101", "99", "100.5"), ("100.5", "103", "100", "102"),
                              ("102", "102.5", "98", "99")]))
        self.assertEqual((first.open, first.high, first.low, first.close, first.volume),
                         (Decimal("100"), Decimal("103"), Decimal("98"), Decimal("99"), 3000))

    def test_a_candle_with_a_bar_missing_is_left_out(self):
        bars = day([QUIET] * 9)
        del bars[4]
        self.assertEqual([c.start for c in candles(bars)], [OPENING, OPENING + 6 * BAR_LENGTH])


class BreakoutTest(unittest.TestCase):
    def test_prices_and_times(self):
        idea = evaluate(day(SIGNAL))
        # average candle range 0.80, so the stop is 1.20 below and the target 2.40 above
        self.assertEqual((idea.buy_price, idea.stop_price, idea.target_price),
                         (Decimal("100.90"), Decimal("99.70"), Decimal("103.30")))
        self.assertEqual(idea.created_at, OPENING + timedelta(minutes=90))
        self.assertEqual(idea.expires_at, datetime(2027, 1, 4, 15, 0, tzinfo=INDIA))

    def test_nothing_until_the_candle_ends(self):
        self.assertIsNone(evaluate(day([QUIET] * 15 + [UP, UP])))

    def test_only_the_first_candle_counts(self):
        higher = ("100.90", "102.00", "100.80", "101.90")
        self.assertIsNone(evaluate(day(SIGNAL + [higher] * 3)))

    def test_a_gap_gives_nothing(self):
        bars = day([QUIET] + SIGNAL)
        del bars[6]
        self.assertIsNone(evaluate(bars))

    def test_too_few_candles_give_nothing(self):
        self.assertIsNone(evaluate(day([QUIET] * 14 + [UP])))


if __name__ == "__main__":
    unittest.main()
