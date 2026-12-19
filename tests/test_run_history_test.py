"""All prices here are made up. None of these numbers is a real result."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from gems.bar_store import BarStore
from gems.history_test import run, upstox_intraday_costs
from gems.risk_limits import load_limits
from gems.run_history_test import load_days, main, read_members, read_sectors, usable
from tests.test_history_test import ENTRY, session

PRIOR, TRADE, QUIET_DAY = date(2023, 12, 29), date(2024, 1, 2), date(2024, 1, 3)
MEMBERS = """# a comment
START AAA BBB
EFFECTIVE 2024-01-03 OUT BBB IN CCC   # a swap
"""


class Setup(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.lists = self.folder / "lists"
        self.lists.mkdir()
        (self.lists / "members.txt").write_text(MEMBERS)
        (self.lists / "sectors.txt").write_text("AAA=one\nBBB=two\nCCC=three\n")
        self.database = self.folder / "history-2027-01-01.db"
        self.store = BarStore(self.database)

    def fill(self, day, symbol="AAA", **options):
        for bar in session(day, symbol=symbol, **options):
            self.store.save(bar)

    def full(self):
        self.fill(PRIOR, breakout=False)
        self.fill(TRADE)
        self.fill(QUIET_DAY, breakout=False)

    def go(self, *words, gate=lambda: None):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([*words], gate=gate, lists=self.lists)
        return code, out.getvalue()


class Members(Setup):
    def test_a_swap_counts_from_the_open_of_its_effective_day(self):
        members_on = read_members(self.lists / "members.txt")
        self.assertEqual(members_on(date(2024, 1, 2)), {"AAA", "BBB"})
        self.assertEqual(members_on(date(2024, 1, 3)), {"AAA", "CCC"})

    def test_a_line_it_cannot_read_is_refused(self):
        (self.lists / "members.txt").write_text("START AAA\nEFFECTIVE 2024-01-03 OUT AAA\n")
        with self.assertRaises(ValueError):
            read_members(self.lists / "members.txt")

    def test_no_start_line_is_refused(self):
        (self.lists / "members.txt").write_text("# nothing\n")
        with self.assertRaises(ValueError):
            read_members(self.lists / "members.txt")

    def test_sectors(self):
        self.assertEqual(read_sectors(self.lists / "sectors.txt")["CCC"], "three")


class Jumps(unittest.TestCase):
    def test_yesterdays_price_level_does_not_change_todays_trades(self):
        """Why the rules leave no share out for an overnight price jump."""
        def trades(factor):
            yesterday = [replace(bar, open=bar.open * factor, high=bar.high * factor, low=bar.low * factor,
                                 close=bar.close * factor) for bar in session(PRIOR, breakout=False)]
            return run({PRIOR: {"AAA": yesterday}, TRADE: {"AAA": session(TRADE)}}, {"AAA": "one"},
                       load_limits(), upstox_intraday_costs(Decimal("0.05")))

        same = trades(1)
        self.assertEqual(len(same), 1)
        self.assertEqual(trades(5), same)
        self.assertEqual(trades(Decimal("0.2")), same)


class Loading(Setup):
    def test_a_share_with_a_missing_bar_is_left_out_for_that_day_only(self):
        for bar in session(TRADE, symbol="AAA"):
            self.store.save(bar)
        for bar in session(TRADE, symbol="BBB")[:-1]:  # a day has 70 bars; the one starting 15:00 is missing
            self.store.save(bar)
        days, left_out, _, _, never = load_days(self.store, read_members(self.lists / "members.txt"))
        self.assertEqual(sorted(days[TRADE]), ["AAA"])
        self.assertEqual(len(left_out), 1)
        self.assertIn("BBB", left_out[0])
        self.assertEqual(never, [])

    def test_a_member_with_no_bars_in_the_file_is_reported(self):
        self.fill(TRADE)
        _, _, _, _, never = load_days(self.store, read_members(self.lists / "members.txt"))
        self.assertEqual(never, ["BBB"])

    def test_usable_keeps_one_earlier_day_and_nothing_after_the_last_judged_day(self):
        days = {date(2023, 12, 28): 1, PRIOR: 2, TRADE: 3, date(2026, 12, 1): 4}
        self.assertEqual(list(usable(days, date(2024, 1, 1), date(2026, 11, 30))), [PRIOR, TRADE])


class Command(Setup):
    def test_run_is_refused_until_check_has_been_run(self):
        self.full()
        code, out = self.go("run", str(self.database))
        self.assertEqual(code, 2)
        self.assertIn("run `check` first", out)

    def test_check_shows_no_verdict(self):
        self.full()
        code, out = self.go("check", str(self.database))
        self.assertEqual(code, 0)
        self.assertNotIn("PASSED", out)
        self.assertNotIn("FAILED", out)
        self.assertTrue((self.folder / "history-2027-01-01-datacheck.txt").exists())

    def test_run_is_refused_when_the_commit_gate_says_no(self):
        self.full()
        self.go("check", str(self.database))
        code, out = self.go("run", str(self.database), gate=lambda: "the commit ID is not filled in yet")
        self.assertEqual(code, 2)
        self.assertIn("commit ID", out)

    def test_run_is_judged_once(self):
        self.full()
        self.go("check", str(self.database))
        code, out = self.go("run", str(self.database))
        self.assertEqual(code, 0, out)
        self.assertIn("Gate 1: FAILED", out)  # one trade is far under 200
        self.assertIn("at least 200 trades", out)
        code, out = self.go("run", str(self.database))
        self.assertEqual(code, 2)
        self.assertIn("judged once", out)

    def test_a_rerun_needs_a_bug_and_keeps_the_first_result(self):
        self.full()
        self.go("check", str(self.database))
        self.go("run", str(self.database))
        first = (self.folder / "history-2027-01-01-result.txt").read_text()
        code, out = self.go("run", str(self.database), "--rerun-for-bug")
        self.assertEqual(code, 2)
        code, out = self.go("run", str(self.database), "--rerun-for-bug", "the clock was wrong")
        self.assertEqual(code, 0, out)
        self.assertIn("RERUN 2, for a real bug: the clock was wrong", out)
        self.assertEqual((self.folder / "history-2027-01-01-result.txt").read_text(), first)
        self.assertTrue((self.folder / "history-2027-01-01-result-rerun2.txt").exists())

    def test_a_rerun_without_a_first_result_is_refused(self):
        self.full()
        self.go("check", str(self.database))
        code, out = self.go("run", str(self.database), "--rerun-for-bug", "the clock was wrong")
        self.assertEqual(code, 2)
        self.assertIn("Run it once first", out)
        self.assertEqual(list(self.folder.glob("*-result*.txt")), [])

    def test_a_missing_sector_stops_the_run(self):
        self.full()
        (self.lists / "sectors.txt").write_text("BBB=two\n")
        self.go("check", str(self.database))
        code, out = self.go("run", str(self.database))
        self.assertEqual(code, 2)
        self.assertIn("no sector for AAA", out)

    def test_days_before_the_judged_dates_are_not_run(self):
        self.fill(date(2023, 12, 27), breakout=False)
        self.fill(PRIOR)  # a breakout in 2023: learning only, no trade may come from it
        self.fill(TRADE, breakout=False)
        self.go("check", str(self.database))
        code, out = self.go("run", str(self.database))
        self.assertEqual(code, 0, out)
        self.assertIn("Trades: 0", out)

    def test_wrong_use_is_explained(self):
        code, out = self.go("run")
        self.assertEqual(code, 2)
        self.assertIn("Use:", out)


if __name__ == "__main__":
    unittest.main()
