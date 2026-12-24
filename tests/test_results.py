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
                                        "relative_strength"})
        breakout = by_name["breakout"]
        self.assertEqual(breakout["trades"], 1)
        self.assertLess(breakout["average"], breakout["before_costs"])
        self.assertIn("breakout", "\n".join(results.table(rows)))

    def test_nothing_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(results.table(results.compare(Path(folder))), ["Not enough complete saved days yet."])


if __name__ == "__main__":
    unittest.main()
