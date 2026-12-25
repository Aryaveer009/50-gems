"""tools/results.py, on made-up prices only."""

import sys
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import results  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.history_test import Result  # noqa: E402

from tests.test_history_test import session  # noqa: E402


class Measures(unittest.TestCase):
    def test_worked_by_hand(self):
        trades = [Result(date(2027, 1, 4) + timedelta(days=i), "AAA", "10:25", Decimal(r), "x")
                  for i, r in enumerate(("2", "-1", "-1", "2"))]
        got = results.measures(trades)
        self.assertEqual((got["trades"], got["won"], got["average"], got["profit_factor"], got["worst_drop"]),
                         (4, 0.5, 0.5, 2.0, 2.0))
        self.assertEqual((got["average_win"], got["average_loss"], got["verdict"]), (2.0, -1.0, "TOO FEW"))

    def test_many_losing_trades_fail(self):
        trades = [Result(date(2027, 1, 4), "AAA", "10:25", Decimal(-1), "stop")] * 200
        self.assertEqual(results.measures(trades)["verdict"], "FAIL")


class Scores(unittest.TestCase):
    def test_drop_streak_and_ratios_by_hand(self):
        self.assertEqual(results.worst_drop([2.0, -1.0, -1.0, 2.0]), 2.0)
        self.assertEqual(results.longest_losing_streak([1.0, -1.0, 0.0, -1.0, 1.0, -1.0]), 3)
        trades = [Result(date(2027, 1, 4) + timedelta(days=i), "AAA", "10:25", Decimal(r), "x")
                  for i, r in enumerate(("2", "-1", "-1", "2"))]
        got = results.measures(trades)
        self.assertAlmostEqual(got["sharpe"], 0.5 / 3 ** 0.5)  # spread of the four is the square root of 3
        self.assertAlmostEqual(got["sortino"], 0.5 / 0.5 ** 0.5)
        self.assertEqual(got["losing_streak"], 2)

    def test_stress_needs_enough_trades_and_repeats(self):
        self.assertIsNone(results.stress([-1.0] * 9))
        every_loss = results.stress([-1.0] * 10, trades=20, draws=50)
        self.assertEqual((every_loss["bad_drop"], every_loss["bad_streak"]), (20.0, 20))
        mixed = [2.0, -1.0] * 10
        self.assertEqual(results.stress(mixed, draws=100), results.stress(mixed, draws=100))

    def test_the_chart_is_a_running_total(self):
        self.assertEqual([p["total R"] for p in results.curves([{"algorithm": "a", "results": [1.0, -2.0]}])],
                         [1.0, -1.0])


class Compare(unittest.TestCase):
    def test_every_algorithm_gets_a_row_and_costs_lower_it(self):
        with tempfile.TemporaryDirectory() as folder:
            store = BarStore(Path(folder) / "prices.db")
            after = (("100.90", "101.00", "100.80", "101.00"), ("101.00", "103.50", "100.90", "101.00"))
            for bar in session(date(2027, 1, 4), breakout=False) + session(date(2027, 1, 5), after):
                store.save(bar)
            rows = results.compare(Path(folder), {"AAA": "one"})
        by_name = {row["algorithm"]: row for row in rows}
        self.assertEqual(set(by_name), {"breakout", "vwap_pullback", "morning_high", "dip_bounce", "momentum",
                                        "ma_cross", "zscore_reversion", "relative_strength", "yesterdays_high"})
        breakout = by_name["breakout"]
        self.assertEqual(breakout["trades"], 1)
        self.assertLess(breakout["average"], breakout["before_costs"])
        self.assertIn("breakout", "\n".join(results.table(rows)))

    def test_nothing_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(results.table(results.compare(Path(folder))), ["Not enough complete saved days yet."])


if __name__ == "__main__":
    unittest.main()
