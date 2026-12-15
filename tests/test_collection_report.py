"""Which collected days are complete. All prices are made up."""

import contextlib
import io
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from gems import collection_report
from gems.bar_store import BarStore
from gems.bars import Bar
from gems.collection_report import expected_starts, missing_bars
from gems.risk_limits import load_limits

LIMITS = load_limits()
MONDAY, TUESDAY, SATURDAY = date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 9)


class Report(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "prices.db"
        self.store = BarStore(self.path)

    def save(self, day, symbol="SAMPLE", leave_out=()):
        for start in expected_starts(day, LIMITS):
            if f"{start:%H:%M}" not in leave_out:
                self.store.save(Bar(symbol, start, *[Decimal(100)] * 4, volume=1))

    def run_command(self, *symbols):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = collection_report.main(list(symbols), self.path)
        return code, out.getvalue()

    def test_a_full_day_includes_the_bar_that_ends_after_the_sell_time(self):
        # The history test rules want every bar up to 15:05, and selling at 15:00 needs a price.
        starts = expected_starts(MONDAY, LIMITS)
        self.assertEqual((len(starts), f"{starts[0]:%H:%M}", f"{starts[-1]:%H:%M}"),
                         (70, "09:15", "15:00"))
        self.save(MONDAY)
        self.assertEqual(missing_bars(self.store, ["SAMPLE"], MONDAY, LIMITS), {})

    def test_one_missing_bar_spoils_the_day(self):
        for gap in ("09:15", "12:00", "14:55", "15:00"):
            with self.subTest(gap):
                self.setUp()
                self.save(MONDAY, leave_out=(gap,))
                missing = missing_bars(self.store, ["SAMPLE"], MONDAY, LIMITS)
                self.assertEqual([f"{m:%H:%M}" for m in missing["SAMPLE"]], [gap])

    def test_every_watched_share_must_be_there(self):
        self.save(MONDAY)
        missing = missing_bars(self.store, ["SAMPLE", "OTHER"], MONDAY, LIMITS)
        self.assertEqual((list(missing), len(missing["OTHER"])), (["OTHER"], 70))

    def test_an_empty_watch_list_is_never_called_clean(self):
        with self.assertRaises(ValueError):
            missing_bars(self.store, [], MONDAY, LIMITS)
        self.assertEqual(self.run_command()[0], 2)

    def test_the_command_counts_only_clean_weekdays(self):
        self.save(MONDAY)
        self.save(TUESDAY, leave_out=("10:00", "10:05"))
        self.save(SATURDAY)
        code, text = self.run_command("SAMPLE")
        self.assertEqual(code, 0)
        self.assertIn("2027-01-04  clean", text)
        self.assertIn("2027-01-05  SAMPLE: 2 bars missing, first at 10:00", text)
        self.assertNotIn("2027-01-09", text)
        self.assertIn("Clean days: 1 of the 10 needed.", text)

    def test_nothing_collected_creates_nothing(self):
        other = self.path.parent / "none.db"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(collection_report.main(["SAMPLE"], other), 1)
        self.assertFalse(other.exists())


if __name__ == "__main__":
    unittest.main()
