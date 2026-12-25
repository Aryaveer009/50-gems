"""tools/practice_day.py, on made-up prices only."""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import practice_day  # noqa: E402

from gems import upstox_feed  # noqa: E402
from gems.bar_store import BarStore  # noqa: E402
from gems.bars import Bar  # noqa: E402
from gems.price_feed import Tick  # noqa: E402
from gems.risk_limits import load_limits  # noqa: E402

from tests.test_price_feed import at  # noqa: E402

QUIET = ("100.00", "100.40", "99.60", "100.00")
UP = ("100.00", "101.00", "99.90", "100.90")


class Practice(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.collector = upstox_feed.Collector(BarStore(self.folder / "prices.db"), load_limits())
        session = practice_day.make_session(self.folder, {"SAMPLE": "MADE-UP SECTOR"})
        self.both = practice_day.WithPractice(self.collector, session, self.folder / "practice-days.txt")
        self.out = io.StringIO()
        silence = redirect_stdout(self.out)
        silence.__enter__()
        self.addCleanup(silence.__exit__, None, None, None)
        self.both.on_connected(at("09:15:00"))

    def price(self, value, moment):
        self.both.on_tick(Tick("SAMPLE", Decimal(value), moment, 10), moment)
        self.both.on_time(moment)

    def breakout(self):
        """13 quiet bars and one that breaks out, four prices to a bar."""
        for index, (opening, high, low, close) in enumerate([QUIET] * 13 + [UP]):
            start = at("09:15:00") + index * timedelta(minutes=5)
            for seconds, value in ((1, opening), (60, high), (120, low), (299, close)):
                self.price(value, start + timedelta(seconds=seconds))
        self.both.on_time(at("10:25:04"))

    def sell_at_target(self):
        for moment in ("10:25:05", "10:25:30", "10:25:31"):
            self.price("100.90" if moment == "10:25:05" else "103.30", at(moment))

    def test_a_live_breakout_becomes_a_recorded_practice_trade(self):
        self.breakout()
        self.sell_at_target()
        (trade,) = practice_day.Store(self.folder / "practice.db").finished_trades()
        self.assertEqual((trade["symbol"], trade["exit_reason"]), ("SAMPLE", "target"))
        # a target is 2 R before costs, so after costs it must be less
        self.assertTrue(Decimal(1) < Decimal(trade["r_after_costs"]) < Decimal(2), trade["r_after_costs"])
        self.assertIn("Practice days: 1 of the 60 needed. Trades: 1 of 200.", practice_day.review(self.folder))
        self.assertIn("practice: idea for SAMPLE at 10:25, buying", self.out.getvalue())

    def test_the_collected_prices_are_the_collectors_own(self):
        self.breakout()
        collected = BarStore(self.folder / "prices.db")
        alone = upstox_feed.Collector(BarStore(self.folder / "alone.db"), load_limits())
        alone.on_connected(at("09:15:00"))
        for index, row in enumerate([QUIET] * 13 + [UP]):
            start = at("09:15:00") + index * timedelta(minutes=5)
            for seconds, value in zip((1, 60, 120, 299), row):
                moment = start + timedelta(seconds=seconds)
                alone.on_tick(Tick("SAMPLE", Decimal(value), moment, 10), moment)
        alone.on_time(at("10:25:04"))
        day = at("09:15:00").date()
        self.assertEqual(collected.day("SAMPLE", day), BarStore(self.folder / "alone.db").day("SAMPLE", day))

    def test_a_practice_fault_never_stops_the_collecting(self):
        self.both.session.on_tick = mock.Mock(side_effect=RuntimeError("made-up fault"))
        self.breakout()
        self.both.on_time(at("10:25:20"))
        self.assertFalse(self.both.on)
        self.assertEqual(len(BarStore(self.folder / "prices.db").day("SAMPLE", at("09:15:00").date())), 14)
        self.assertEqual(self.out.getvalue().count("practice stopped for today: RuntimeError"), 1)

    def test_no_session_means_plain_collecting(self):
        with mock.patch.object(practice_day, "make_session", side_effect=OSError):
            self.assertIs(practice_day.follow(self.collector, self.folder), self.collector)


class WholeDay(unittest.TestCase):
    """The real collect_day, with a made-up price stream in place of Upstox."""

    def test_a_day_collects_and_trades_on_paper(self):
        moments = [(at("09:15:00") + index * timedelta(minutes=5) + timedelta(seconds=seconds), value)
                   for index, row in enumerate([QUIET] * 13 + [UP])
                   for seconds, value in zip((1, 60, 120, 299), row)]
        moments += [(at("10:25:04"), None), (at("10:25:05"), "100.90"),
                    (at("10:25:30"), "103.30"), (at("10:25:31"), "103.30")]
        now = [at("09:12:00")]

        class Socket:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def send(self, message):
                pass

            def recv(self, timeout):
                if not moments:
                    now[0] = at("15:10:01")
                    return None
                now[0], value = moments.pop(0)
                if value is None:
                    return None
                return [Tick("RELIANCE", Decimal(value), now[0], 10)]

        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()) as out, \
                mock.patch.object(upstox_feed, "websocket_connect", lambda url: Socket()), \
                mock.patch.object(upstox_feed, "authorized_url", lambda fetch: "made-up"), \
                mock.patch.object(upstox_feed, "decode", lambda raw: raw), \
                mock.patch.object(upstox_feed, "ticks_from", lambda raw, names, seen: raw):
            folder = Path(folder)
            (folder / "watch.txt").write_text("RELIANCE=NSE_EQ|INE002A01018\n", encoding="utf-8")
            code = practice_day.main(
                [], folder, clock=lambda: now[0], sleep=lambda seconds: now.__setitem__(0, at("09:15:00")),
                connect=lambda: None, closed_days=lambda fetch: {}, keep_awake=lambda: None,
                check=lambda shares: 0, report=lambda symbols: 0, alert=lambda message: None)
            self.assertEqual(code, 0, out.getvalue())
            self.assertIn("practice trading is on", out.getvalue())
            self.assertEqual(len(BarStore(folder / "prices.db").day("RELIANCE", at("09:15:00").date())), 15)
            (trade,) = practice_day.Store(folder / "practice.db").finished_trades()
            self.assertEqual(trade["exit_reason"], "target")


class Replay(unittest.TestCase):
    def save(self, folder, after):
        store = BarStore(folder / "prices.db")
        for index, row in enumerate([QUIET] * 13 + [UP, *after]):
            start = at("09:15:00") + index * timedelta(minutes=5)
            store.save(Bar("SAMPLE", start, *map(Decimal, row), volume=1000))

    def run_replay(self, after):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            self.save(folder, after)
            lines = practice_day.replay(folder, {"SAMPLE": "MADE-UP SECTOR"})
            self.assertFalse((folder / "practice.db").exists())
        return "\n".join(lines)

    def test_a_saved_day_is_traded(self):
        out = self.run_replay([("100.90", "103.50", "100.80", "103.40"), ("103.40", "103.50", "103.30", "103.40")])
        self.assertIn("Trades: 1. Made money: 1.", out)

    def test_a_bar_touching_stop_and_target_counts_as_the_stop(self):
        out = self.run_replay([("100.90", "104.00", "99.00", "100.00"), ("100.00", "100.10", "99.90", "100.00")])
        self.assertIn("Trades: 1. Made money: 0.", out)

    def test_no_buy_if_the_next_bar_opens_above_the_price(self):
        out = self.run_replay([("101.50", "103.50", "100.00", "103.00")])
        self.assertIn(": 0 trades", out)


class Start(unittest.TestCase):
    def test_it_runs_the_usual_collection_day_and_puts_the_feed_back(self):
        usual = upstox_feed.run_feed
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(practice_day.collect_day, "main", return_value=0) as day:
            self.assertEqual(practice_day.main([], Path(folder)), 0)
        day.assert_called_once()
        self.assertIs(upstox_feed.run_feed, usual)

    def test_review_with_nothing_yet(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIn("Practice days: 0", practice_day.review(Path(folder))[0])
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
