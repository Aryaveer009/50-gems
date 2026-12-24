import tempfile
import unittest
from datetime import time, timedelta
from decimal import Decimal
from pathlib import Path

from gems.risk_limits import DEFAULT_PATH, load_limits
from gems.strategies import breakout, breakout_15m

REAL = DEFAULT_PATH.read_text(encoding="utf-8")


def load(text):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "risk.yaml"
        path.write_text(text, encoding="utf-8")
        return load_limits(path)


class RiskLimitsTest(unittest.TestCase):
    def test_the_shared_file_matches_the_plan(self):
        limits = load_limits()
        self.assertEqual(limits.risk_per_trade_pct, Decimal("0.25"))
        self.assertEqual(limits.max_position_pct, 20)
        self.assertEqual(limits.max_invested_pct, 80)
        self.assertEqual(limits.max_open_positions, 5)
        self.assertEqual(limits.max_sector_pct, 40)
        self.assertEqual(limits.daily_loss_stop_pct, 1)
        self.assertEqual(limits.max_losses_in_a_row, 3)
        self.assertEqual(limits.max_buys_per_day, 8)
        self.assertEqual(limits.max_drop_from_peak_pct, 8)
        self.assertEqual(limits.min_reward_to_risk, Decimal("1.5"))
        self.assertFalse(limits.live_trading_enabled)
        self.assertEqual(limits.min_expected_r_after_costs, Decimal("0.15"))
        self.assertEqual(limits.oldest_idea_seconds, 60)
        self.assertEqual(limits.oldest_price_seconds, 10)
        self.assertEqual(limits.market_opens_at, time(9, 15))
        self.assertEqual(limits.longest_idea_minutes, 270)
        self.assertEqual(limits.sell_everything_at, time(15, 0))

    def test_the_strategy_uses_the_same_times(self):
        limits = load_limits()
        self.assertEqual(breakout_15m.TIME_LIMIT, timedelta(minutes=limits.longest_idea_minutes))
        self.assertLessEqual(breakout.TIME_LIMIT, breakout_15m.TIME_LIMIT)
        self.assertEqual(breakout.SELL_EVERYTHING_AT, limits.sell_everything_at)

    def test_unsafe_switches_are_refused(self):
        for name, old, new in (
            ("stop_required", "true", "false"),
            ("borrowing_allowed", "false", "true"),
            ("short_selling_allowed", "false", "true"),
            ("live_trading_enabled", "false", "true"),
        ):
            with self.subTest(name), self.assertRaises(ValueError):
                load(REAL.replace(f"{name}: {old}", f"{name}: {new}"))

    def test_broken_files_are_refused(self):
        line = "max_position_pct: 20"
        for label, text in (
            ("missing", REAL.replace(line, "")),
            ("twice", REAL + "\nmax_position_pct: 20\n"),
            ("misspelt", REAL.replace("max_position_pct", "max_positon_pct")),
            ("empty value", REAL.replace(line, "max_position_pct:")),
            ("not a number", REAL.replace(line, "max_position_pct: lots")),
            ("infinity", REAL.replace(line, "max_position_pct: Infinity")),
            ("zero", REAL.replace(line, "max_position_pct: 0")),
            ("over 100", REAL.replace(line, "max_position_pct: 101")),
            ("half a buy", REAL.replace("max_buys_per_day: 8", "max_buys_per_day: 8.5")),
            ("no such time", REAL.replace("sell_everything_at: 15:00", "sell_everything_at: 25:00")),
            ("time written short", REAL.replace("sell_everything_at: 15:00", "sell_everything_at: 3pm")),
        ):
            with self.subTest(label), self.assertRaises(ValueError):
                load(text)


if __name__ == "__main__":
    unittest.main()
