"""From single prices to a sold trade. All prices are made up, and so is the gain."""

import tempfile
import unittest
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from gems.bar_store import BarStore
from gems.execution import Execution
from gems.live import PracticeSession
from gems.practice_broker import PracticeBroker
from gems.price_feed import PriceFeed, Tick
from gems.risk_limits import load_limits
from gems.strategies.breakout import evaluate

from tests.test_price_feed import at

D = Decimal
QUIET = ("100.00", "100.40", "99.60", "100.00")
UP = ("100.00", "101.00", "99.90", "100.90")


def with_made_up_gain(bars):
    idea = evaluate(bars)
    return None if idea is None else replace(idea, expected_r_after_costs=D("0.20"))


class Session(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.start()

    def start(self, strategy=with_made_up_gain, sectors=None):
        limits = load_limits()
        self.broker = PracticeBroker()
        self.feed = PriceFeed(limits.oldest_price_seconds)
        self.session = PracticeSession(
            self.feed, BarStore(self.folder / "prices.db"),
            Execution(self.broker, limits, D(100000)),
            {"SAMPLE": "MADE-UP SECTOR"} if sectors is None else sectors, strategy)
        self.now = at("09:15:00")
        self.feed.connected(self.now)

    def price(self, value, moment):
        self.now = moment
        self.session.on_tick(Tick("SAMPLE", D(value), moment, 10), moment)

    def breakout(self, without_last_price=False):
        """13 quiet bars and one that breaks out, four prices to a bar."""
        rows = [QUIET] * 13 + [UP]
        for index, row in enumerate(rows):
            start = at("09:15:00") + index * timedelta(minutes=5)
            opening, high, low, close = row
            for seconds, value in ((1, opening), (60, high), (120, low), (299, close)):
                if without_last_price and index == len(rows) - 1 and seconds == 299:
                    return
                self.price(value, start + timedelta(seconds=seconds))

    def finish_bar(self):
        self.now = at("10:25:04")  # a few seconds after it ended
        self.session.on_time(self.now)

    def test_prices_become_a_trade_that_is_sold(self):
        self.breakout()
        self.assertEqual(self.broker.orders, {})  # the breakout bar is not finished yet
        self.finish_bar()
        ((idea, decision),) = self.session.decisions
        self.assertTrue(decision.approved, decision.reasons)
        self.assertEqual(idea.buy_price, D("100.90"))
        self.price("100.90", at("10:25:05"))
        self.price("103.30", at("10:25:30"))
        self.price("103.30", at("10:25:31"))
        trade = self.session.execution.trades[idea.idea_id]
        self.assertEqual((trade.closed, trade.exit_reason), (True, "target"))

    def test_the_last_price_of_a_bar_counts_when_it_arrives_a_little_late(self):
        self.breakout(without_last_price=True)
        self.session.on_time(at("10:25:01"))  # the bar has ended, its last price is on the way
        self.session.on_tick(Tick("SAMPLE", D("100.90"), at("10:24:59"), 10), at("10:25:02"))
        self.finish_bar()
        ((idea, decision),) = self.session.decisions
        self.assertEqual(idea.buy_price, D("100.90"))  # the real last price of the bar
        self.assertTrue(decision.approved, decision.reasons)

    def test_it_does_not_wait_long(self):
        self.breakout()
        self.session.on_time(at("10:25:03"))
        self.assertEqual(len(self.session.decisions), 1)

    def test_the_strategy_as_it_is_buys_nothing(self):
        self.start(strategy=evaluate)
        self.breakout()
        self.finish_bar()
        ((_, decision),) = self.session.decisions
        self.assertIn("expected gain", " ".join(decision.reasons))
        self.assertEqual(self.broker.orders, {})

    def test_prices_before_opening_make_no_bar(self):
        self.feed.connected(at("09:00:00"))
        self.price("100.00", at("09:05:01"))
        self.session.on_time(at("09:10:00"))
        self.assertEqual(self.session.bars.day("SAMPLE", at("09:05:00").date()), [])

    def test_stale_prices_block(self):
        self.breakout()
        self.session.on_time(at("10:25:30"))  # nothing has arrived for 31 seconds
        ((_, decision),) = self.session.decisions
        self.assertIn("stale", " ".join(decision.reasons))

    def test_a_break_in_the_feed_gives_no_idea(self):
        self.breakout()
        self.feed.disconnected()
        self.feed.connected(at("10:24:00"))
        self.finish_bar()
        self.assertEqual(self.session.decisions, [])

    def test_unknown_sector_blocks(self):
        self.start(sectors={})
        self.breakout()
        self.finish_bar()
        self.assertIn("sector", " ".join(self.session.decisions[0][1].reasons))

    def test_an_old_price_is_not_passed_to_the_orders(self):
        self.breakout()
        self.finish_bar()
        self.session.on_tick(Tick("SAMPLE", D("100.00"), at("10:25:02"), 1), at("10:25:40"))
        self.assertEqual([o.filled for o in self.broker.orders.values()], [0])

    def holding(self):
        """Bought, with the newest price at 10:25:30."""
        self.breakout()
        self.finish_bar()
        self.price("100.90", at("10:25:05"))
        self.price("101.00", at("10:25:30"))
        ((idea, _),) = self.session.decisions
        return self.session.execution.trades[idea.idea_id]

    def test_a_price_that_arrives_late_never_sells(self):
        # One from the target side and one from the stop side, both still under 10 seconds old.
        for value in ("103.30", "99.00"):
            with self.subTest(value):
                self.setUp()  # clean: no bars saved by the other case
                trade = self.holding()
                self.session.on_tick(Tick("SAMPLE", D(value), at("10:25:25"), 1), at("10:25:31"))
                self.assertIsNone(trade.exit_reason)
                self.assertEqual(self.session.execution.held(trade), 198)

    def test_a_late_price_from_the_last_bar_is_not_used(self):
        trade = self.holding()
        self.session.on_tick(Tick("SAMPLE", D("99.00"), at("10:24:59"), 1), at("10:25:31"))
        self.assertEqual(self.feed.late_prices, 1)
        self.assertEqual(self.session.execution.held(trade), 198)

    def test_the_clock_alone_cancels_an_unfilled_buy(self):
        self.breakout()
        self.finish_bar()
        self.session.on_time(self.now + timedelta(seconds=60))
        self.assertEqual([o.status for o in self.broker.orders.values()], ["cancelled"])


if __name__ == "__main__":
    unittest.main()
