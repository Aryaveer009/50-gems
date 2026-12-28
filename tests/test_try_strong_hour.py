"""All prices here are made up."""

import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import try_strong_hour  # noqa: E402

from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402
from gems.history_test import upstox_intraday_costs  # noqa: E402
from gems.risk_limits import load_limits  # noqa: E402

DAYS = [date(2022, 1, 3), date(2022, 1, 4), date(2022, 1, 5), date(2022, 1, 6)]
SECTORS = {"MADEUP": "Test"}


def session(day, strong):
    """70 bars. Quiet around 100; on a strong day the 10:10 bar closes at 101.40 and the price stays there."""
    first = datetime.combine(day, time(9, 15), INDIA)
    bars = []
    for i in range(70):
        row = ("100.00", "100.40", "99.60", "100.00")
        if strong and i == 11:
            row = ("100.00", "101.50", "100.00", "101.40")
        elif strong and i > 11:
            row = ("101.40", "101.60", "101.20", "101.40")
        bars.append(Bar("MADEUP", first + i * BAR_LENGTH, *map(Decimal, row), volume=100000))
    return bars


def history():
    return {day: {"MADEUP": session(day, strong=day == DAYS[1])} for day in DAYS}


class TryStrongHourTest(unittest.TestCase):
    def test_the_stop_distance_is_noted_and_used_for_random_buying(self):
        days, limits, costs = history(), load_limits(), upstox_intraday_costs("0.05")
        distances = {}
        real = try_strong_hour.run(days, SECTORS, limits, costs, try_strong_hour.recording(distances))
        self.assertEqual([(r.day, r.asked_at, r.exit_reason) for r in real], [(DAYS[1], "10:15", "time limit")])
        self.assertEqual(distances, {(DAYS[1], "MADEUP"): Decimal("1.80") / Decimal("101.40")})
        others = try_strong_hour.random_buying(days, real, distances, SECTORS, limits, costs, runs=3)
        # A quiet day's low is only 0.4% below the price. With the copied 1.8% stop, costs stay small in R.
        self.assertEqual(len(others), 3)
        self.assertTrue(all(-0.5 < average < 0 for average in others), others)

    def test_one_trade_cannot_pass(self):
        text = try_strong_hour.judge(history(), SECTORS, load_limits(), runs=2, say=lambda words: None)
        self.assertIn("FAIL  at least 200 trades", text)
        self.assertIn("FAILED on the learning years", text)

    def test_a_quiet_history_has_nothing_to_judge(self):
        days = {day: {"MADEUP": session(day, strong=False)} for day in DAYS}
        self.assertIn("no trades", try_strong_hour.judge(days, SECTORS, load_limits(), say=lambda words: None))

    def test_a_result_is_never_overwritten_and_nothing_is_created_without_a_file(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "history.db"
            with redirect_stdout(StringIO()):
                self.assertEqual(try_strong_hour.main([str(database)]), 2)
            self.assertEqual(list(Path(folder).iterdir()), [])
            (Path(folder) / "history-strong-hour-result.txt").write_text("old", encoding="utf-8")
            with redirect_stdout(StringIO()):
                self.assertEqual(try_strong_hour.main([str(database)]), 2)


if __name__ == "__main__":
    unittest.main()
