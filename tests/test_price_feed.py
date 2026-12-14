"""Bars from live prices, and freshness. All prices are made up."""

import tempfile
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from gems.bar_store import BarStore
from gems.bars import INDIA
from gems.price_feed import PriceFeed, Tick

D = Decimal


def at(clock):
    return datetime.fromisoformat(f"2027-01-04T{clock}+05:30")


def tick(clock, price, quantity=10, symbol="SAMPLE"):
    return Tick(symbol, D(price), at(clock), quantity)


class Bars(unittest.TestCase):
    def setUp(self):
        self.feed = PriceFeed(10)
        self.feed.connected(at("09:15:00"))

    def add(self, *ticks):
        return [bar for t in ticks for bar in self.feed.add(t)]

    def test_one_bar_from_several_prices(self):
        done = self.add(tick("09:15:01", "100"), tick("09:16:00", "101"),
                        tick("09:17:00", "99"), tick("09:19:59", "100.50"),
                        tick("09:20:00", "102"))
        (bar,) = done
        self.assertEqual((bar.start, bar.open, bar.high, bar.low, bar.close, bar.volume),
                         (at("09:15:00"), D(100), D(101), D(99), D("100.50"), 40))

    def test_bar_finishes_on_the_clock_without_a_new_price(self):
        self.add(tick("09:15:01", "100"))
        self.assertEqual(self.feed.close_due(at("09:19:59")), [])
        self.assertEqual(len(self.feed.close_due(at("09:20:00"))), 1)
        self.assertEqual(self.feed.close_due(at("09:20:01")), [])

    def test_prices_out_of_order_keep_the_right_open_and_close(self):
        self.add(tick("09:16:00", "101"), tick("09:15:10", "100"), tick("09:15:30", "103"))
        (bar,) = self.feed.close_due(at("09:20:00"))
        self.assertEqual((bar.open, bar.high, bar.close), (D(100), D(103), D(101)))

    def test_a_late_price_does_not_change_a_finished_bar(self):
        self.add(tick("09:15:01", "100"))
        self.feed.close_due(at("09:20:00"))
        self.assertEqual(self.add(tick("09:19:59", "500")), [])
        self.assertEqual(self.feed.late_prices, 1)
        self.assertEqual(self.feed.close_due(at("09:25:00")), [])

    def test_quiet_five_minutes_makes_no_bar(self):
        done = self.add(tick("09:15:01", "100"), tick("09:25:01", "101"))
        done += self.feed.close_due(at("09:30:00"))
        self.assertEqual([b.start for b in done], [at("09:15:00"), at("09:25:00")])

    def test_joining_part_way_through_skips_that_bar(self):
        self.feed.connected(at("09:17:00"))
        self.add(tick("09:17:01", "100"), tick("09:19:00", "101"))
        self.assertEqual(self.feed.close_due(at("09:20:00")), [])
        self.add(tick("09:20:01", "101"))
        self.assertEqual(len(self.feed.close_due(at("09:25:00"))), 1)

    def test_a_lost_connection_throws_away_the_unfinished_bar(self):
        self.add(tick("09:15:01", "100"))
        self.feed.disconnected()
        self.assertEqual(self.add(tick("09:16:00", "100")), [])
        self.feed.connected(at("09:17:00"))
        self.add(tick("09:17:01", "100"))
        self.assertEqual(self.feed.close_due(at("09:25:00")), [])

    def test_shares_are_kept_apart(self):
        self.add(tick("09:15:01", "100"), tick("09:15:02", "50", symbol="OTHER"))
        bars = self.feed.close_due(at("09:20:00"))
        self.assertEqual(sorted((b.symbol, b.close) for b in bars),
                         [("OTHER", D(50)), ("SAMPLE", D(100))])

    def test_nonsense_is_refused(self):
        for price in ("0", "-1", "NaN", "Infinity"):
            with self.subTest(price), self.assertRaises(ValueError):
                tick("09:15:01", price)
        with self.assertRaises(ValueError):
            Tick("SAMPLE", D(1), datetime(2027, 1, 4, 9, 15))
        with self.assertRaises(ValueError):
            tick("09:15:01", "1", quantity=-1)


class Freshness(unittest.TestCase):
    def setUp(self):
        self.feed = PriceFeed(10)
        self.feed.connected(at("09:15:00"))
        self.feed.add(tick("09:15:05", "100"))

    def test_fresh_for_ten_seconds(self):
        self.assertTrue(self.feed.fresh("SAMPLE", at("09:15:15")))
        self.assertFalse(self.feed.fresh("SAMPLE", at("09:15:16")))

    def test_an_older_price_arriving_late_does_not_count_as_newest(self):
        self.feed.add(tick("09:15:01", "90"))
        self.assertEqual(self.feed.latest["SAMPLE"].price, D(100))

    def test_never_fresh_without_a_price_or_a_connection(self):
        self.assertFalse(self.feed.fresh("OTHER", at("09:15:05")))
        self.feed.disconnected()
        self.assertFalse(self.feed.fresh("SAMPLE", at("09:15:05")))

    def test_after_reconnecting_an_old_price_is_not_reused(self):
        self.feed.disconnected()
        self.feed.connected(at("09:15:06"))
        self.assertFalse(self.feed.fresh("SAMPLE", at("09:15:07")))

    def test_a_price_far_in_the_future_is_not_fresh(self):
        self.assertFalse(self.feed.fresh("SAMPLE", at("09:14:00")))


class Stored(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "prices.db"

    def bar(self, start, price):
        feed = PriceFeed(10)
        feed.connected(start)
        feed.add(Tick("SAMPLE", D(price), start, 5))
        return feed.close_due(start + timedelta(minutes=5))[0]

    def test_saved_bars_come_back_in_order_for_one_day(self):
        store = BarStore(self.path)
        later, earlier = self.bar(at("09:20:00"), "101"), self.bar(at("09:15:00"), "100")
        other_day = self.bar(datetime(2027, 1, 5, 9, 15, tzinfo=INDIA), "90")
        for bar in (later, earlier, other_day):
            store.save(bar)
        self.assertEqual(BarStore(self.path).day("SAMPLE", at("09:15:00").date()), [earlier, later])
        self.assertEqual(store.day("OTHER", at("09:15:00").date()), [])

    def test_a_bar_is_never_overwritten(self):
        store = BarStore(self.path)
        store.save(self.bar(at("09:15:00"), "100"))
        store.save(self.bar(at("09:15:00"), "999"))
        self.assertEqual(store.day("SAMPLE", at("09:15:00").date())[0].close, D(100))


if __name__ == "__main__":
    unittest.main()
