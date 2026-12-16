"""The check to run before a collection day. Made-up replies and messages; nothing goes online."""

import contextlib
import http.client
import io
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

try:  # skip only when the two libraries are missing, never because our own code is broken
    import google.protobuf
    import websockets
except ImportError:
    check_setup = None
else:
    from gems import check_setup
    from gems.upstox_proto import MarketDataFeed_pb2 as proto

from tests.test_risk_engine import at

SHARES = "SAMPLE=NSE_EQ|MADEUP000001\nOTHER=NSE_EQ|MADEUP000002\n"
KEYS = ("NSE_EQ|MADEUP000001", "NSE_EQ|MADEUP000002")


def status_message(status="NORMAL_CLOSE"):
    response = proto.FeedResponse(type=proto.market_info)
    response.marketInfo.segmentStatus["NSE_EQ"] = proto.MarketStatus.Value(status)
    return response.SerializeToString()


def snapshot(*keys):
    response = proto.FeedResponse(type=proto.initial_feed)
    for key in keys:
        ltpc = response.feeds[key].ltpc
        ltpc.ltp, ltpc.ltt = 100.0, 1798537500000
    return response.SerializeToString()


def holidays(*rows):
    return json.dumps({"status": "success", "data": [
        {"date": day, "description": name, "holiday_type": kind, "closed_exchanges": closed}
        for day, name, kind, closed in rows]})


@unittest.skipUnless(check_setup, "needs protobuf and websockets")
class Check(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "watch.txt").write_text(SHARES, encoding="utf-8")
        self.asked, self.opened, self.sent = [], 0, []

    def run_check(self, messages=None, holiday_reply=None, now="2027-01-04T18:00:00+05:30",
                  fetch=None, connect=None):
        self.now = at(now)
        queue = [status_message(), snapshot(*KEYS)] if messages is None else list(messages)
        test = self

        def answer(url):
            self.asked.append(url)
            if "holidays" in url:
                return holiday_reply or holidays()
            return json.dumps({"status": "success", "data": {
                "authorized_redirect_uri": "wss://feed.upstox.com/x?code=SECRETCODE"}})

        class Socket:
            def __enter__(self):
                test.opened += 1
                return self

            def __exit__(self, *args):
                return False

            def send(self, data):
                test.sent.append(data)

            def recv(self, timeout=None):
                test.now += timedelta(seconds=1)
                if not queue:
                    raise TimeoutError
                item = queue.pop(0)
                if isinstance(item, BaseException):
                    raise item
                return item

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_setup.main([], self.folder, lambda: self.now,
                                    connect=connect or (lambda: fetch or answer),
                                    open_socket=lambda url: Socket())
        self.assertNotIn("SECRETCODE", out.getvalue())
        return code, out.getvalue()

    def test_everything_working(self):
        code, text = self.run_check()
        self.assertEqual(code, 0)
        for line in ("watch list: 2 shares", "key file", "NSE shares market: NORMAL_CLOSE",
                     "a price came for 2 of 2 shares", "Ready"):
            self.assertIn(line, text)
        self.assertNotIn("WARN", text)
        self.assertEqual(json.loads(self.sent[0])["data"]["instrumentKeys"], list(KEYS))

    def test_it_stops_listening_as_soon_as_it_has_everything(self):
        self.run_check([status_message(), snapshot(*KEYS)])
        self.assertLessEqual((self.now - at("2027-01-04T18:00:00+05:30")).total_seconds(), 2)

    def test_a_share_with_no_price_is_named(self):
        code, text = self.run_check([status_message(), snapshot(KEYS[0])])
        self.assertEqual(code, 0)
        self.assertIn("WARN no price came for: OTHER", text)

    def test_silence_is_a_failure_and_the_wait_is_short(self):
        code, text = self.run_check([])
        self.assertEqual(code, 1)
        self.assertIn("FAIL no message from the price stream", text)
        self.assertLessEqual((self.now - at("2027-01-04T18:00:00+05:30")).total_seconds(), 16)

    def test_a_bad_watch_list_stops_before_the_key_is_read(self):
        (self.folder / "watch.txt").write_text("SAMPLE\n", encoding="utf-8")

        def never():
            raise AssertionError("the key was read")

        code, text = self.run_check(connect=never)
        self.assertEqual((code, self.asked), (1, []))
        self.assertIn("FAIL", text)

    def test_a_missing_key_stops_at_once(self):
        def no_key():
            raise check_setup.PriceError("No token found.")

        code, text = self.run_check(connect=no_key)
        self.assertEqual((code, self.opened), (1, 0))
        self.assertIn("FAIL No token found.", text)

    def test_a_refused_key_stops_at_once(self):
        def refused(url):
            self.asked.append(url)
            raise check_setup.AuthError("Upstox refused the token (HTTP 401).")

        code, text = self.run_check(fetch=refused)
        self.assertEqual((code, self.opened, len(self.asked)), (1, 0, 1))  # no second try
        self.assertIn("refused the token", text)
        self.assertNotIn("WARN", text)

    def test_the_next_market_day_skips_holidays_and_weekends(self):
        reply = holidays(("2027-01-04", "Made-up Day", "TRADING_HOLIDAY", ["NSE", "BSE"]),
                         ("2027-01-05", "Other exchange only", "TRADING_HOLIDAY", ["MCX"]))
        code, text = self.run_check(holiday_reply=reply, now="2027-01-04T09:00:00+05:30")
        self.assertEqual(code, 0)
        self.assertIn("WARN today is a market holiday: Made-up Day", text)
        self.assertIn("next market day: 2027-01-05", text)
        _, after_friday = self.run_check(now="2027-01-08T18:00:00+05:30")
        self.assertIn("next market day: 2027-01-11", after_friday)

    def test_a_day_with_special_hours_is_pointed_out(self):
        reply = holidays(("2027-01-05", "Made-up evening session", "SPECIAL_TIMING", []))
        _, text = self.run_check(holiday_reply=reply)
        self.assertIn("WARN special market hours on 2027-01-05", text)

    def test_no_holiday_list_is_only_a_warning(self):
        real = json.dumps({"status": "success", "data": {
            "authorized_redirect_uri": "wss://feed.upstox.com/x"}})

        def fetch(url):
            if "holidays" in url:
                raise check_setup.PriceError("Upstox answered HTTP 500")
            return real

        code, text = self.run_check(fetch=fetch)
        self.assertEqual(code, 0)
        self.assertIn("WARN could not read the holiday list", text)

    def test_a_broken_connection_is_reported_without_its_address(self):
        error = OSError("cannot open wss://feed.upstox.com/x?code=SECRETCODE")
        code, text = self.run_check([error])
        self.assertEqual(code, 1)
        self.assertIn("FAIL the price stream: OSError", text)

    def test_a_market_status_we_do_not_know_is_only_a_warning(self):
        odd = proto.FeedResponse(type=proto.market_info)
        odd.marketInfo.segmentStatus["NSE_EQ"] = 9
        code, text = self.run_check([odd.SerializeToString(), snapshot(*KEYS)])
        self.assertEqual(code, 0)
        self.assertIn("WARN NSE shares market: a status this program does not know (9)", text)

    def test_a_text_message_is_skipped(self):
        code, text = self.run_check(["hello", status_message(), snapshot(*KEYS)])
        self.assertEqual(code, 0)
        self.assertIn("Ready", text)

    def test_a_reply_cut_off_half_way_is_handled(self):
        def fetch(url):
            raise http.client.IncompleteRead(b"half")

        code, text = self.run_check(fetch=fetch)
        self.assertEqual(code, 1)
        self.assertIn("WARN could not read the holiday list", text)
        self.assertIn("FAIL the price stream", text)

    def test_it_only_asks_upstox_for_the_two_things_it_needs(self):
        self.run_check()
        self.assertEqual(self.asked, ["https://api.upstox.com/v2/market/holidays",
                                      "https://api.upstox.com/v3/feed/market-data-feed/authorize"])


if __name__ == "__main__":
    unittest.main()
