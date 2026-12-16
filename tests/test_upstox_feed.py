"""The live price connection. Every message, key and price here is made up; nothing goes online."""

import contextlib
import http.client
import io
import json
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

try:  # skip only when the two libraries are missing, never because our own code is broken
    import google.protobuf
    import websockets
except ImportError:
    upstox_feed = proto = None
else:
    from gems import upstox_feed
    from gems.upstox_proto import MarketDataFeed_pb2 as proto

from gems.bar_store import BarStore
from gems.bars import INDIA
from gems.upstox_prices import AuthError, PriceError
from tests.test_risk_engine import LIMITS, at

KEY = "NSE_EQ|MADEUP000001"
NAMES = {KEY: "SAMPLE"}
MONDAY = date(2027, 1, 4)


def millis(moment):
    return int(moment.timestamp() * 1000)


def message(*prices, key=KEY):
    """A live message with (time, price, quantity) entries for one share, last one wins."""
    response = proto.FeedResponse(type=proto.live_feed)
    for moment, price, quantity in prices:
        ltpc = response.feeds[key].ltpc
        ltpc.ltp, ltpc.ltt, ltpc.ltq = price, millis(moment), quantity
    return response.SerializeToString()


class FakeSocket:
    """Plays a list of steps. Each is (time, bytes or None for silence, or an exception)."""

    def __init__(self, steps, clock):
        self.steps, self.clock, self.sent = list(steps), clock, []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def send(self, data):
        self.sent.append(data)

    def recv(self, timeout=None):
        if not self.steps:
            self.clock.stop = True
            raise TimeoutError
        moment, item = self.steps.pop(0)
        self.clock.now = moment
        if isinstance(item, BaseException):
            raise item
        if item is None:
            raise TimeoutError
        return item


class Clock:
    def __init__(self, start):
        self.now, self.stop, self.slept = start, False, []

    def __call__(self):
        return self.now


@unittest.skipUnless(upstox_feed, "needs protobuf and websockets")
class Messages(unittest.TestCase):
    def test_the_subscription_is_binary_and_asks_only_for_last_prices(self):
        sent = upstox_feed.subscribe_message([KEY])
        self.assertIsInstance(sent, bytes)
        body = json.loads(sent)
        self.assertEqual((body["method"], body["data"]["mode"], body["data"]["instrumentKeys"]),
                         ("sub", "ltpc", [KEY]))

    def test_a_price_becomes_a_tick_in_india_time(self):
        when = at("2027-01-04T09:20:01+05:30")
        (tick,) = upstox_feed.ticks_from(upstox_feed.decode(message((when, 101.05, 7))), NAMES, {})
        self.assertEqual((tick.symbol, tick.price, tick.quantity), ("SAMPLE", Decimal("101.05"), 7))
        self.assertEqual(tick.time, when)
        self.assertEqual(tick.time.utcoffset(), timedelta(hours=5, minutes=30))

    def test_the_other_message_shapes_work_too(self):
        when = at("2027-01-04T09:20:01+05:30")
        response = proto.FeedResponse()
        full = response.feeds[KEY].fullFeed.marketFF.ltpc
        full.ltp, full.ltt, full.ltq = 50.5, millis(when), 2
        response.feeds["NSE_EQ|MADEUP000002"].firstLevelWithGreeks.ltpc.ltp = 9.0
        response.feeds["NSE_EQ|MADEUP000002"].firstLevelWithGreeks.ltpc.ltt = millis(when)
        names = {**NAMES, "NSE_EQ|MADEUP000002": "OTHER"}
        ticks = upstox_feed.ticks_from(response, names, {})
        self.assertEqual({(t.symbol, t.price) for t in ticks},
                         {("SAMPLE", Decimal("50.50")), ("OTHER", Decimal("9.00"))})

    def test_nothing_is_made_up_from_a_missing_price_time_or_unknown_share(self):
        when = at("2027-01-04T09:20:01+05:30")
        for raw in (message((when, 0.0, 1)), message((when, -1.0, 1)),
                    message((when, 100.0, 1), key="NSE_EQ|SOMEONEELSE")):
            self.assertEqual(upstox_feed.ticks_from(upstox_feed.decode(raw), NAMES, {}), [])
        no_time = proto.FeedResponse()
        no_time.feeds[KEY].ltpc.ltp = 100.0
        self.assertEqual(upstox_feed.ticks_from(no_time, NAMES, {}), [])
        self.assertEqual(upstox_feed.ticks_from(proto.FeedResponse(type=proto.market_info), NAMES, {}), [])

    def test_one_unusable_price_is_skipped_and_the_rest_are_kept(self):
        when = at("2027-01-04T09:20:01+05:30")
        names = {**NAMES, "NSE_EQ|MADEUP000002": "OTHER"}
        for price, stamp in ((0.001, millis(when)), (100.0, 10**18)):
            with self.subTest(price=price, stamp=stamp):
                response = proto.FeedResponse()
                bad = response.feeds[KEY].ltpc
                bad.ltp, bad.ltt = price, stamp
                good = response.feeds["NSE_EQ|MADEUP000002"].ltpc
                good.ltp, good.ltt = 50.0, millis(when)
                with contextlib.redirect_stdout(io.StringIO()):
                    ticks = upstox_feed.ticks_from(response, names, {})
                self.assertEqual([t.symbol for t in ticks], ["OTHER"])

    def test_a_repeated_trade_is_counted_once(self):
        when, seen = at("2027-01-04T09:20:01+05:30"), {}
        first = upstox_feed.decode(message((when, 100.0, 5)))
        self.assertEqual(len(upstox_feed.ticks_from(first, NAMES, seen)), 1)
        self.assertEqual(upstox_feed.ticks_from(first, NAMES, seen), [])
        later = upstox_feed.decode(message((when + timedelta(seconds=1), 100.0, 5)))
        self.assertEqual(len(upstox_feed.ticks_from(later, NAMES, seen)), 1)


@unittest.skipUnless(upstox_feed, "needs protobuf and websockets")
class Address(unittest.TestCase):
    def reply(self, uri, status="success"):
        return lambda url: json.dumps({"status": status, "data": {"authorized_redirect_uri": uri}})

    def test_the_address_comes_from_upstox_over_a_safe_connection(self):
        asked = []

        def fetch(url):
            asked.append(url)
            return self.reply("wss://feed.upstox.com/x?code=ONE-TIME")(url)

        self.assertEqual(upstox_feed.authorized_url(fetch), "wss://feed.upstox.com/x?code=ONE-TIME")
        self.assertEqual(asked, ["https://api.upstox.com/v3/feed/market-data-feed/authorize"])

    def test_any_other_address_is_refused_without_repeating_it(self):
        for uri in ("ws://feed.upstox.com/x?code=ONE-TIME", "wss://evil.example/x?code=ONE-TIME",
                    "wss://upstox.com.evil.example/x?code=ONE-TIME",
                    "https://feed.upstox.com/x?code=ONE-TIME", "", None):
            with self.subTest(uri):
                with self.assertRaises(PriceError) as caught:
                    upstox_feed.authorized_url(self.reply(uri))
                self.assertNotIn("ONE-TIME", str(caught.exception))

    def test_a_reply_cut_off_half_way_is_an_ordinary_failure(self):
        def cut_off(url):
            raise http.client.IncompleteRead(b"half")

        with self.assertRaises(PriceError):
            upstox_feed.authorized_url(cut_off)

    def test_a_reply_that_is_not_success_is_refused(self):
        with self.assertRaises(PriceError):
            upstox_feed.authorized_url(self.reply("wss://feed.upstox.com/x", status="error"))
        with self.assertRaises(PriceError):
            upstox_feed.authorized_url(lambda url: "not json")


@unittest.skipUnless(upstox_feed, "needs protobuf and websockets")
class Collecting(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = BarStore(Path(folder.name) / "prices.db")
        self.collector = upstox_feed.Collector(self.store, LIMITS)

    def run_feed(self, connections, start="2027-01-04T09:14:59+05:30", open_url=None):
        """`connections` is a list of step lists, one per connection."""
        clock, pending, sockets = Clock(at(start)), list(connections), []

        def connect(url):
            sockets.append(FakeSocket(pending.pop(0) if pending else [], clock))
            return sockets[-1]

        def sleep(seconds):
            clock.slept.append(seconds)
            if not pending:
                clock.stop = True

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            upstox_feed.run_feed(open_url or (lambda: "wss://feed.upstox.com/x?code=SECRETCODE"),
                                 connect, self.collector, NAMES, clock, sleep,
                                 lambda: clock.stop)
        self.assertNotIn("SECRETCODE", out.getvalue())
        return clock, sockets, out.getvalue()

    def step(self, clock_time, price=None, quantity=1):
        moment = at(f"2027-01-04T{clock_time}+05:30")
        return (moment, None if price is None else message((moment, price, quantity)))

    def bars(self):
        return [(f"{b.start:%H:%M}", b.open, b.high, b.low, b.close, b.volume)
                for b in self.store.day("SAMPLE", MONDAY)]

    def test_prices_become_a_saved_five_minute_bar(self):
        self.run_feed([[self.step("09:15:00", 100.0, 1), self.step("09:16:00", 102.0, 2),
                        self.step("09:19:59", 101.0, 3), self.step("09:20:16")]])
        self.assertEqual(self.bars(), [("09:15", Decimal("100.00"), Decimal("102.00"),
                                        Decimal("100.00"), Decimal("101.00"), 6)])

    def test_the_last_price_of_a_bar_is_kept_when_it_arrives_late(self):
        # Sent at 09:19:59, arriving 10 s after the bar ended (slow network, or a fast clock here).
        late = message((at("2027-01-04T09:19:59+05:30"), 101.0, 1))
        self.run_feed([[self.step("09:15:00", 100.0), self.step("09:19:30", 100.5), self.step("09:20:08"),
                        (at("2027-01-04T09:20:10+05:30"), late), self.step("09:20:16")]])
        self.assertEqual([(b[0], b[4]) for b in self.bars()], [("09:15", Decimal("101.00"))])

    def test_a_bar_with_a_break_in_it_is_thrown_away(self):
        clock, sockets, _ = self.run_feed([
            [self.step("09:15:00", 100.0), (at("2027-01-04T09:17:00+05:30"), OSError("gone"))],
            [self.step("09:18:00", 101.0), self.step("09:20:00", 102.0), self.step("09:25:16")],
        ])
        self.assertEqual([b[0] for b in self.bars()], ["09:20"])  # 09:15 had a hole in it
        self.assertEqual(len(sockets), 2)  # it connected again
        self.assertEqual(len(sockets[1].sent), 1)  # and subscribed again
        self.assertEqual(clock.slept[0], 1)

    def test_bars_from_before_the_market_opens_are_not_saved(self):
        self.run_feed([[self.step("09:10:00", 99.0), self.step("09:15:05", 100.0)]],
                      start="2027-01-04T09:09:59+05:30")
        self.assertEqual(self.bars(), [])

    def test_silence_while_the_market_is_open_means_connect_again(self):
        _, sockets, _ = self.run_feed([
            [self.step("10:00:00", 100.0), self.step("10:00:59"), self.step("10:01:01")],
            [self.step("10:01:05", 100.0)],
        ], start="2027-01-04T09:59:59+05:30")
        self.assertEqual(len(sockets), 2)

    def test_silence_outside_market_hours_is_normal(self):
        _, sockets, output = self.run_feed([[self.step("20:05:00"), self.step("20:30:00")]],
                                           start="2027-01-04T20:00:00+05:30")
        self.assertEqual(len(sockets), 1)
        self.assertNotIn("lost", output)

    def test_waiting_grows_between_failed_tries(self):
        failing = [[(at("2027-01-04T10:00:00+05:30"), OSError("no"))] for _ in range(9)]
        clock, _, _ = self.run_feed(failing, start="2027-01-04T10:00:00+05:30")
        self.assertEqual(clock.slept, [1, 2, 4, 8, 16, 32, 60, 60, 60])

    def test_a_refused_key_stops_everything_instead_of_retrying(self):
        def refused():
            raise AuthError("Upstox refused the token (HTTP 401).")

        with self.assertRaises(AuthError):
            self.run_feed([[]], open_url=refused)

    def test_an_error_that_holds_the_one_time_address_is_not_printed(self):
        error = OSError("cannot open wss://feed.upstox.com/x?code=SECRETCODE")
        _, _, output = self.run_feed([[(at("2027-01-04T10:00:00+05:30"), error)]],
                                     start="2027-01-04T09:59:59+05:30")
        self.assertIn("lost the connection: OSError", output)  # run_feed checks the code is absent

    def test_a_text_message_is_ignored_not_a_crash(self):
        _, sockets, output = self.run_feed([[
            (at("2027-01-04T10:00:00+05:30"), "something went wrong: SECRETCODE"),
            self.step("10:00:05", 100.0), self.step("10:05:20")]], start="2027-01-04T09:59:59+05:30")
        self.assertIn("text message", output)

    def test_a_bar_that_cannot_be_saved_does_not_stop_collecting(self):
        real, failures = self.store.save, [sqlite3.OperationalError("database or disk is full")]

        def save(bar):
            if failures:
                raise failures.pop()
            real(bar)

        self.store.save = save
        _, sockets, output = self.run_feed([[
            self.step("09:15:00", 100.0), self.step("09:15:59", 100.0), self.step("09:16:58", 100.0),
            self.step("09:17:57", 100.0), self.step("09:18:56", 100.0), self.step("09:19:55", 100.0),
            self.step("09:20:30", 101.0), self.step("09:21:29", 101.0), self.step("09:22:28", 101.0),
            self.step("09:23:27", 101.0), self.step("09:24:26", 101.0), self.step("09:24:59", 101.0),
            self.step("09:25:20")]])
        self.assertIn("could not save", output)
        self.assertEqual([b[0] for b in self.bars()], ["09:20"])  # the one after the failure
        self.assertEqual(len(sockets), 1)

    def test_a_price_dated_far_ahead_does_not_block_the_share(self):
        ahead = message((at("2027-01-04T11:30:00+05:30"), 500.0, 1))
        _, _, output = self.run_feed([[
            (at("2027-01-04T09:15:00+05:30"), ahead), self.step("09:15:05", 100.0),
            self.step("09:16:00", 100.0), self.step("09:16:59", 100.0), self.step("09:17:58", 100.0),
            self.step("09:18:57", 100.0), self.step("09:19:56", 100.0), self.step("09:20:30")]])
        self.assertEqual([(b[0], b[2]) for b in self.bars()], [("09:15", Decimal("100.00"))])
        self.assertIn("clock", output)

    def test_a_broken_message_means_connect_again_not_a_crash(self):
        _, sockets, _ = self.run_feed([
            [(at("2027-01-04T10:00:00+05:30"), b"\xff\xff\xff\xff")], [self.step("10:00:05", 100.0)],
        ], start="2027-01-04T09:59:59+05:30")
        self.assertEqual(len(sockets), 2)


@unittest.skipUnless(upstox_feed, "needs protobuf and websockets")
class Command(unittest.TestCase):
    def test_shares_are_given_as_name_equals_key(self):
        self.assertEqual(upstox_feed.parse_shares(["SAMPLE=NSE_EQ|MADEUP000001"]), NAMES)
        for bad in ([], ["SAMPLE"], ["=NSE_EQ|X"], ["SAMPLE=nokey"], ["SAMPLE=NSE_EQ|"]):
            with self.subTest(bad), self.assertRaises(ValueError):
                upstox_feed.parse_shares(bad)

    def test_a_wrong_command_exits_before_reading_the_key(self):
        def never(*args):
            raise AssertionError("the key was read")

        real = upstox_feed.load_token
        upstox_feed.load_token = never
        self.addCleanup(setattr, upstox_feed, "load_token", real)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(upstox_feed.main(["nonsense"]), 2)

    def test_this_file_cannot_place_orders(self):
        source = Path(upstox_feed.__file__).read_text(encoding="utf-8")
        for word in ("gems.execution", "practice_broker", ".place(", "/order"):
            self.assertNotIn(word, source)


if __name__ == "__main__":
    unittest.main()
