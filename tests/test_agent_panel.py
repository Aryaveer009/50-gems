"""The agent panel in tools/agent_panel.py, on made-up prices only."""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import agent_panel  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402

OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)


def day(symbol, step, count=14, volume=1000):
    """A share that moves by `step` each bar: rising, falling or flat."""
    bars = []
    for i in range(count):
        opened = Decimal(100) + Decimal(step) * i
        closed = opened + Decimal(step)
        bars.append(Bar(symbol, OPENING + i * BAR_LENGTH, opened, max(opened, closed) + Decimal("0.2"),
                        min(opened, closed) - Decimal("0.2"), closed, volume))
    return bars


def at(count):
    return OPENING + count * BAR_LENGTH


GROUP = {"UP1": "0.50", "UP2": "0.30", "FLAT1": "0", "FLAT2": "0", "DOWN1": "-0.30", "DOWN2": "-0.50"}


def group(count=14):
    return {symbol: day(symbol, step, count) for symbol, step in GROUP.items()}


class AgentTest(unittest.TestCase):
    def test_each_agent_does_its_own_job(self):
        shares = group()
        self.assertEqual(agent_panel.chart_agent(shares)["UP1"][0], 1)
        self.assertEqual(agent_panel.chart_agent(shares)["DOWN1"][0], -1)
        self.assertEqual(agent_panel.volume_agent(shares)["UP1"][0], 1)
        self.assertEqual(agent_panel.volume_agent(shares)["FLAT1"][0], 0)
        self.assertEqual(agent_panel.strength_agent(shares)["UP2"][0], 1)
        self.assertEqual(agent_panel.strength_agent(shares)["DOWN2"][0], -1)
        self.assertEqual(agent_panel.market_agent(shares)["UP1"][0], 0)

    def test_the_market_agent_sees_a_rising_group(self):
        shares = {name: day(name, "0.30") for name in ("A", "B", "C")}
        self.assertEqual({vote for vote, _ in agent_panel.market_agent(shares).values()}, {1})

    def test_votes_add_up_to_a_view(self):
        calls = {call.symbol: call for call in agent_panel.panel(group(), at(14))}
        self.assertEqual(calls["UP1"].view, "BULLISH")
        self.assertEqual(calls["DOWN1"].view, "BEARISH")
        self.assertEqual(calls["FLAT1"].view, "NO VIEW")


class UsableTest(unittest.TestCase):
    def test_later_bars_are_not_seen(self):
        shares = agent_panel.usable(group(30), at(14))
        self.assertEqual(len(shares["UP1"]), 14)

    def test_a_missing_bar_leaves_the_share_out(self):
        bars = group()
        del bars["UP1"][5]
        self.assertNotIn("UP1", agent_panel.usable(bars, at(14)))

    def test_nobody_has_a_view_too_early(self):
        self.assertEqual(agent_panel.usable(group(12), at(12)), {})


class MainTest(unittest.TestCase):
    def run_main(self, arguments, count=14, now=None, extra=()):
        with tempfile.TemporaryDirectory() as folder:
            store = BarStore(Path(folder) / "prices.db")
            for bars in group(count).values():
                for bar in bars:
                    store.save(bar)
            for bar in extra:
                store.save(bar)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(agent_panel.main(arguments, Path(folder), lambda: now or at(count)), 0)
        return out.getvalue()

    def test_old_bars_are_marked(self):
        self.assertIn("THESE BARS ARE OLD", self.run_main([], now=at(14) + timedelta(minutes=30)))
        self.assertNotIn("THESE BARS ARE OLD", self.run_main([]))

    def test_one_extra_late_bar_leaves_no_share_out(self):
        out = self.run_main([], count=70, extra=day("UP1", "0.50", 71)[-1:])
        self.assertIn("bars up to 15:05", out)
        self.assertNotIn("Left out", out)

    def test_score_compares_calls_with_the_end_of_the_day(self):
        out = self.run_main(["score"], count=70)
        self.assertIn("Days used: 1", out)
        self.assertIn("bullish calls that ended higher: 2 of 2", out)
        self.assertIn("bearish calls that ended lower:  2 of 2", out)

    def test_an_unfinished_day_is_not_scored(self):
        self.assertIn("Days used: 0", self.run_main(["score"], count=30))


if __name__ == "__main__":
    unittest.main()
