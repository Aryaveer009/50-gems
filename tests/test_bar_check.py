"""Checking our collected bars against Upstox's. Every price and key is made up; nothing goes online."""

import contextlib
import http.client
import io
import json
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

try:  # skip only when the two libraries are missing, never because our own code is broken
    import google.protobuf
    import websockets
except ImportError:
    bar_check = None
else:
    from gems import bar_check

from gems.bar_store import BarStore
from gems.bars import Bar
from tests.test_risk_engine import LIMITS, at

ARGUMENT = "SAMPLE=NSE_EQ|MADEUP000001"
TODAY = date(2027, 1, 4)


def bar(clock, open_="100.00", high="101.00", low="99.00", close="100.50", symbol="SAMPLE"):
    return Bar(symbol, at(f"2027-01-04T{clock}:00+05:30"), Decimal(open_), Decimal(high),
               Decimal(low), Decimal(close), 10)


def reply(*bars):
    rows = [[b.start.isoformat(), float(b.open), float(b.high), float(b.low), float(b.close),
             999, 0] for b in bars]
    return json.dumps({"status": "success", "data": {"candles": list(reversed(rows))}})


@unittest.skipUnless(bar_check, "needs protobuf and websockets")
class Compare(unittest.TestCase):
    def compare(self, ours, theirs, now="2027-01-04T16:00:00+05:30"):
        return bar_check.compare(ours, theirs, at(now), LIMITS)

    def test_the_same_bars_match_and_volume_is_not_compared(self):
        ours = [bar("09:15"), bar("09:20")]
        theirs = [Bar(b.symbol, b.start, b.open, b.high, b.low, b.close, 5000) for b in ours]
        result = self.compare(ours, theirs)
        self.assertEqual((result.matched, result.missing, result.different, result.extra),
                         (2, [], [], []))
        self.assertTrue(result.clean)

    def test_a_different_price_is_named(self):
        result = self.compare([bar("09:15", high="101.00")], [bar("09:15", high="101.20")])
        self.assertEqual(result.matched, 0)
        self.assertEqual(result.different, ["09:15 high ours 101.00, Upstox 101.20"])
        self.assertFalse(result.clean)

    def test_each_of_the_four_prices_is_compared(self):
        for name in ("open_", "high", "low", "close"):
            changed = {"open_": "100.10", "high": "101.10", "low": "99.10", "close": "100.60"}[name]
            with self.subTest(name):
                self.assertFalse(self.compare([bar("09:15", **{name: changed})], [bar("09:15")]).clean)

    def test_a_bar_we_lack_and_a_bar_only_we_have(self):
        result = self.compare([bar("09:15"), bar("09:25")], [bar("09:15"), bar("09:20")])
        self.assertEqual((result.matched, result.missing, result.extra), (1, ["09:20"], ["09:25"]))
        self.assertFalse(result.clean)

    def test_only_finished_bars_of_today_in_trading_hours_count(self):
        yesterday = Bar("SAMPLE", at("2027-01-01T10:00:00+05:30"), *[Decimal(100)] * 4, volume=1)
        theirs = [bar("09:10"), bar("09:15"), bar("15:00"), bar("15:05"), yesterday]
        ours = [bar("09:15"), bar("15:00")]
        result = self.compare(ours, theirs)
        self.assertEqual((result.matched, result.missing, result.extra), (2, [], []))
        still_forming = self.compare([bar("09:15")], [bar("09:15"), bar("09:20")],
                                     now="2027-01-04T09:23:00+05:30")
        self.assertEqual((still_forming.matched, still_forming.missing), (1, []))

    def test_one_problem_of_any_kind_spoils_an_otherwise_good_day(self):
        good = [bar("09:15")]
        cases = {
            "missing": (good, good + [bar("09:20")]),
            "extra": (good + [bar("09:20")], good),
            "different": (good + [bar("09:20", high="102.00")], good + [bar("09:20")]),
        }
        for name, (ours, theirs) in cases.items():
            with self.subTest(name):
                result = self.compare(ours, theirs)
                self.assertEqual(result.matched, 1)
                self.assertFalse(result.clean)

    def test_nothing_to_compare_is_not_clean(self):
        self.assertFalse(self.compare([], []).clean)


@unittest.skipUnless(bar_check, "needs protobuf and websockets")
class Command(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "prices.db"
        self.asked = []

    def save(self, *bars):
        store = BarStore(self.path)
        for one in bars:
            store.save(one)

    def run_command(self, fetch, arguments=(ARGUMENT,)):
        def recording(url):
            self.asked.append(url)
            return fetch(url)

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = bar_check.main(list(arguments), self.path, lambda: recording,
                                  lambda: at("2027-01-04T16:00:00+05:30"))
        return code, out.getvalue()

    def test_a_clean_day(self):
        self.save(bar("09:15"))
        code, text = self.run_command(lambda url: reply(bar("09:15")))
        self.assertEqual(code, 0)
        self.assertIn("SAMPLE: 1 of 1 bars match", text)
        self.assertEqual(self.asked, ["https://api.upstox.com/v3/historical-candle/intraday/"
                                      "NSE_EQ%7CMADEUP000001/minutes/5"])

    def test_problems_give_a_different_exit_code_and_say_what(self):
        self.save(bar("09:15", close="100.00"))
        code, text = self.run_command(lambda url: reply(bar("09:15"), bar("09:20")))
        self.assertEqual(code, 1)
        self.assertIn("missing from ours: 09:20", text)
        self.assertIn("09:15 close ours 100.00, Upstox 100.50", text)

    def test_a_failed_request_is_reported_and_the_others_still_checked(self):
        self.save(bar("09:15", symbol="OTHER"))

        def fetch(url):
            if "MADEUP000001" in url:
                raise bar_check.PriceError("Upstox answered HTTP 500")
            return reply(bar("09:15", symbol="OTHER"))

        code, text = self.run_command(fetch, (ARGUMENT, "OTHER=NSE_EQ|MADEUP000002"))
        self.assertEqual(code, 1)
        self.assertIn("SAMPLE: could not check", text)
        self.assertIn("OTHER: 1 of 1 bars match", text)

    def test_a_reply_cut_off_half_way_is_reported_and_the_others_still_checked(self):
        self.save(bar("09:15", symbol="OTHER"))

        def fetch(url):
            if "MADEUP000001" in url:
                raise http.client.IncompleteRead(b"half")
            return reply(bar("09:15", symbol="OTHER"))

        code, text = self.run_command(fetch, (ARGUMENT, "OTHER=NSE_EQ|MADEUP000002"))
        self.assertEqual(code, 1)
        self.assertIn("SAMPLE: could not check", text)
        self.assertIn("OTHER: 1 of 1 bars match", text)

    def test_a_refused_key_stops_at_once(self):
        self.save(bar("09:15"))

        def refused(url):
            raise bar_check.AuthError("Upstox refused the token (HTTP 401).")

        code, text = self.run_command(refused, (ARGUMENT, "OTHER=NSE_EQ|MADEUP000002"))
        self.assertEqual((code, len(self.asked)), (1, 1))
        self.assertIn("refused the token", text)

    def test_wrong_arguments_or_no_saved_prices_never_read_the_key(self):
        def never():
            raise AssertionError("the key was read")

        for arguments, expected in (([], 2), (["nonsense"], 2), ([ARGUMENT], 1)):
            with self.subTest(arguments), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bar_check.main(arguments, self.path, never), expected)
        self.assertFalse(self.path.exists())  # checking does not create an empty store


if __name__ == "__main__":
    unittest.main()
