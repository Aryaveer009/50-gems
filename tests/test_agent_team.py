"""The ten agents in tools/agent_team.py, on made-up prices and headlines only."""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import agent_team  # noqa: E402
import news_fetch  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402
from gems.kill_switch import KillSwitch  # noqa: E402

OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)
QUIET = ("100.00", "100.40", "99.60", "100.00")
UP = ("100.00", "101.00", "99.90", "100.90")  # breaks out on the 14th bar
SIGNAL_TIME = OPENING + 14 * BAR_LENGTH


def day(rows, start=OPENING):
    return [Bar("SAMPLE", start + i * BAR_LENGTH, *map(Decimal, row), volume=1000) for i, row in enumerate(rows)]


class TeamTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.store = BarStore(self.folder / "prices.db")

    def save(self, rows, start=OPENING):
        for bar in day(rows, start):
            self.store.save(bar)

    def headline(self, text, seen=OPENING):
        row = ("https://example.com/x", "SAMPLE", text, "", OPENING.isoformat())
        news_fetch.save(self.folder / "news.db", [row], seen)

    def run_team(self, *arguments, now=SIGNAL_TIME, sectors=None):
        with redirect_stdout(io.StringIO()) as out:
            code = agent_team.main(list(arguments), self.folder, lambda: now,
                                   {"SAMPLE": "IT"} if sectors is None else sectors)
        self.assertEqual(code, 0, out.getvalue())
        return out.getvalue()

    def test_all_ten_report_and_a_signal_is_only_a_paper_candidate(self):
        self.save([QUIET] * 13 + [UP])
        out = self.run_team("SAMPLE")
        for name in ("1 news", "2 screening", "3 events", "4 technical", "5 signals", "6 validation",
                     "7 bull", "8 bear", "9 risk", "10 journal"):
            self.assertIn(name, out)
        self.assertIn("DECISION: PAPER_CANDIDATE", out)
        self.assertIn("INSUFFICIENT_EVIDENCE", out)
        self.assertNotIn("APPROVED", out.replace("Not approved", ""))

    def test_without_an_entry_idea_we_wait(self):
        self.save([QUIET] * 14)
        self.assertIn("DECISION: WAIT_FOR_CONFIRMATION", self.run_team("SAMPLE"))

    def test_bad_news_rejects_even_with_a_signal(self):
        self.save([QUIET] * 13 + [UP])
        self.headline("Made-up probe into fraud")
        self.assertIn("DECISION: REJECTED. the news sounds bad", self.run_team("SAMPLE"))

    def test_news_seen_later_is_not_used(self):
        self.save([QUIET] * 13 + [UP])
        self.headline("Made-up probe into fraud", seen=SIGNAL_TIME + timedelta(hours=1))
        self.assertIn("no headlines", self.run_team("SAMPLE"))

    def test_the_kill_switch_vetoes(self):
        self.save([QUIET] * 13 + [UP])
        KillSwitch(self.folder / "kill_switch.txt").engage()
        self.assertIn("DECISION: RISK_VETO. the kill switch is on", self.run_team("SAMPLE"))

    def test_an_unknown_sector_vetoes(self):
        self.save([QUIET] * 13 + [UP])
        self.assertIn("RISK_VETO", self.run_team("SAMPLE", sectors={}))

    def test_a_missing_bar_or_old_bars_give_no_decision(self):
        self.save([QUIET] * 13 + [UP])
        old = self.run_team("SAMPLE", now=SIGNAL_TIME + timedelta(minutes=30))
        self.assertIn("INSUFFICIENT_DATA. the bars are old", old)
        later = OPENING + timedelta(days=1)
        for bar in day([QUIET] * 14, later)[1:]:
            self.store.save(bar)
        self.assertIn("a bar is missing", self.run_team("SAMPLE", now=later + 14 * BAR_LENGTH))

    def test_only_live_calls_are_saved_and_reviewed(self):
        self.save([QUIET] * 13 + [UP] + [("101.00", "101.60", "100.80", "101.50")] * 56)
        self.run_team("10:25", now=SIGNAL_TIME + timedelta(days=3))
        self.assertIn("No live calls", self.run_team("review"))
        self.assertIn("saved this call", self.run_team("SAMPLE", "10:25"))
        self.assertIn("PAPER_CANDIDATE        1 of 1", self.run_team("review"))

    def test_the_summary_lists_each_share(self):
        self.save([QUIET] * 13 + [UP])
        self.assertIn("PAPER_CANDIDATE", self.run_team())


class Leaning(unittest.TestCase):
    def test_votes_first_then_the_move_since_the_open(self):
        from types import SimpleNamespace
        votes = {"AAA": (1, 1, 1), "BBB": (0, 1, 0), "CCC": (0, 1, 0), "DDD": (0, 0, 0), "EEE": (-1, -1, 0)}
        closes = {"AAA": 101, "BBB": 102, "CCC": 103, "DDD": 110, "EEE": 99}
        world = SimpleNamespace(shares={s: [SimpleNamespace(open=100, close=c)] for s, c in closes.items()})
        judged = {name: {s: SimpleNamespace(vote=v[i]) for s, v in votes.items()}
                  for i, name in enumerate(("news", "technical", "screen"))}
        self.assertEqual(agent_team.leaning(world, judged), (["AAA", "CCC", "BBB"], ["EEE"]))


if __name__ == "__main__":
    unittest.main()
