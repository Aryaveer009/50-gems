"""tools/indicators.py against examples worked out by hand."""

import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import indicators  # noqa: E402

from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402

OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)


def rising(count):
    """Each bar is 2 wide and 1 higher than the one before, closing at its middle."""
    return [Bar("SAMPLE", OPENING + i * BAR_LENGTH, Decimal(100 + i), Decimal(101 + i), Decimal(99 + i),
                Decimal(100 + i), 1000) for i in range(count)]


class Indicators(unittest.TestCase):
    def test_averages(self):
        self.assertEqual(indicators.sma([1, 2, 3, 4, 5], 3), 4)
        self.assertEqual(indicators.ema([1, 2, 3, 4, 5], 3), 4)  # starts at 2, then 3, then 4
        self.assertIsNone(indicators.ema([1, 2], 3))

    def test_rsi(self):
        self.assertEqual(indicators.rsi(list(range(20))), 100)
        self.assertEqual(indicators.rsi(list(range(20, 0, -1))), 0)
        self.assertEqual(indicators.rsi([5.0] * 20), 50)
        self.assertAlmostEqual(indicators.rsi([1, 2, 1], 2), 50)

    def test_macd_of_a_steady_rise(self):
        line, signal = indicators.macd([float(i) for i in range(40)])
        self.assertAlmostEqual(line, 7.0)  # a 12 EMA lags 5.5, a 26 EMA 12.5
        self.assertAlmostEqual(signal, 7.0)
        self.assertIsNone(indicators.macd([1.0] * 33))

    def test_bollinger(self):
        self.assertEqual(indicators.bollinger([2, 4, 4, 4, 5, 5, 7, 9], 8), (1, 5, 9))

    def test_range_trend_and_position(self):
        bars = rising(40)
        self.assertAlmostEqual(indicators.atr(bars), 2.0)
        self.assertAlmostEqual(indicators.adx(bars), 100.0)
        self.assertAlmostEqual(indicators.stochastic(bars), (139 - 125) / (140 - 125) * 100)
        self.assertEqual(indicators.donchian(bars), (118.0, 139.0))

    def test_words_only_when_there_are_enough_bars(self):
        self.assertIn("not enough bars", indicators.readings(rising(5)))
        line = indicators.readings(rising(40))
        for part in ("RSI 100", "MACD", "9 EMA above 21 EMA", "Bollinger", "ADX 100", "20-bar"):
            self.assertIn(part, line)


if __name__ == "__main__":
    unittest.main()
