"""The Upstox price loader. Every price here is made up and no network is used."""

import io
import json
import tempfile
import unittest
import urllib.error
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from gems import upstox_prices as up
from gems.bar_store import BarStore
from gems.bars import INDIA

MONDAY, TUESDAY, WEDNESDAY = date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 6)
KEY = "NSE_EQ|INE000000000"


def day_rows(day, price=100, skip=(), until="15:25"):
    """Candle rows for one day, oldest first. Times in `skip` are left out."""
    rows, start = [], datetime.combine(day, up.FIRST_BAR, INDIA)
    while f"{start:%H:%M}" <= until:
        if f"{start:%H:%M}" not in skip:
            rows.append([start.isoformat(), price, price + 1, price - 1, price, 1000, 0])
        start += timedelta(minutes=5)
    return rows


def reply(rows):
    return json.dumps({"status": "success", "data": {"candles": rows}})


class FakeUpstox:
    """Answers each request from a table of day -> rows. Records what was asked."""

    def __init__(self, rows):
        self.rows, self.urls = rows, []

    def __call__(self, url):
        self.urls.append(url)
        last, first = url.rsplit("/", 2)[-2:]
        first, last = date.fromisoformat(first), date.fromisoformat(last)
        return reply([row for row in self.rows if first <= datetime.fromisoformat(row[0]).date() <= last])


class NoWait(up.RateLimiter):
    def wait(self):
        pass


class Url(unittest.TestCase):
    def test_last_day_comes_before_first_day_and_the_bar_is_encoded(self):
        self.assertEqual(
            up.request_url(KEY, date(2025, 1, 1), date(2025, 1, 28)),
            "https://api.upstox.com/v3/historical-candle/NSE_EQ%7CINE000000000/minutes/5/2025-01-28/2025-01-01")

    def test_windows_cover_every_day_once(self):
        cuts = up.windows(date(2022, 1, 1), date(2026, 11, 30))
        self.assertEqual(cuts[0][0], date(2022, 1, 1))
        self.assertEqual(cuts[-1][1], date(2026, 11, 30))
        for (_, end), (start, _) in zip(cuts, cuts[1:]):
            self.assertEqual(start, end + timedelta(days=1))
        self.assertTrue(all((end - start).days + 1 <= 28 for start, end in cuts))

    def test_one_day_is_one_window(self):
        self.assertEqual(up.windows(MONDAY, MONDAY), [(MONDAY, MONDAY)])
        with self.assertRaises(ValueError):
            up.windows(TUESDAY, MONDAY)


class Parse(unittest.TestCase):
    def test_prices_are_exact_and_whole_numbers_are_accepted(self):
        rows = [["2027-01-04T09:15:00+05:30", 53.1, 53.95, 51, 52.05, 2355, 0]]
        bars, dropped = up.parse_candles("ABC", reply(rows))
        self.assertEqual((bars[0].open, bars[0].low, bars[0].volume), (Decimal("53.1"), Decimal("51"), 2355))
        self.assertEqual(dropped, [])

    def test_order_in_the_reply_does_not_matter(self):
        rows = day_rows(MONDAY)[:3]
        bars, _ = up.parse_candles("ABC", reply(rows[::-1]))
        self.assertEqual([bar.start for bar in bars], sorted(bar.start for bar in bars))

    def test_not_success_or_not_json_is_an_error(self):
        for text in ("<html>", "[]", json.dumps({"status": "error"}),
                     json.dumps({"status": "success", "data": {}})):
            with self.assertRaises(up.PriceError):
                up.parse_candles("ABC", text)

    def test_unusable_rows_are_dropped_and_reported(self):
        good = day_rows(MONDAY)[0]
        bad = [["2027-01-04T09:20:00+05:30", 0, 1, 0, 1, 10, 0],           # zero price
               ["2027-01-04T09:27:00+05:30", 5, 6, 4, 5, 10, 0],           # not on a 5-minute mark
               ["2027-01-04T09:30:00+05:30", 5, 6, 4, "x", 10, 0],         # text for a price
               ["2027-01-04T09:35:00+05:30", 5, 6, 4, 5, 10.5, 0],         # half a share
               ["2027-01-04T09:40:00+05:30", 5, 6],                         # too short
               ["2027-01-04T09:45:00", 5, 6, 4, 5, 10, 0]]                  # no time zone
        bars, dropped = up.parse_candles("ABC", reply([good] + bad))
        self.assertEqual(len(bars), 1)
        self.assertEqual(len(dropped), len(bad))

    def test_same_time_twice_is_an_error(self):
        row = day_rows(MONDAY)[0]
        with self.assertRaises(up.PriceError):
            up.parse_candles("ABC", reply([row, row]))


class Days(unittest.TestCase):
    def bars(self, *row_sets):
        return up.parse_candles("ABC", reply([row for rows in row_sets for row in rows]))[0]

    def test_a_day_needs_every_bar_from_0915_to_1505(self):
        starts = up.required_starts(MONDAY)
        self.assertEqual((f"{starts[0]:%H:%M}", f"{starts[-1]:%H:%M}", len(starts)), ("09:15", "15:05", 71))

    def test_complete_day_is_kept_even_with_later_bars(self):
        complete, left_out = up.split_days(self.bars(day_rows(MONDAY)))
        self.assertEqual((list(complete), left_out), ([MONDAY], {}))

    def test_one_missing_bar_leaves_the_whole_day_out(self):
        complete, left_out = up.split_days(self.bars(day_rows(MONDAY), day_rows(TUESDAY, skip=("11:00",))))
        self.assertEqual(list(complete), [MONDAY])
        self.assertEqual([f"{s:%H:%M}" for s in left_out[TUESDAY]], ["11:00"])

    def test_bars_missing_only_after_1505_do_not_matter(self):
        complete, left_out = up.split_days(self.bars(day_rows(MONDAY, until="15:05")))
        self.assertEqual((list(complete), left_out), ([MONDAY], {}))

    def test_a_short_day_is_left_out(self):
        complete, left_out = up.split_days(self.bars(day_rows(MONDAY, until="12:00")))
        self.assertEqual((complete, list(left_out)), ({}, [MONDAY]))


class Jumps(unittest.TestCase):
    def test_a_halved_price_is_flagged_and_a_small_move_is_not(self):
        rows = day_rows(MONDAY, price=100) + day_rows(TUESDAY, price=102) + day_rows(WEDNESDAY, price=51)
        days, _ = up.split_days(up.parse_candles("ABC", reply(rows))[0])
        notes = up.price_jumps(days)
        self.assertEqual(len(notes), 1)
        self.assertIn(str(WEDNESDAY), notes[0])


class Loading(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = BarStore(Path(folder.name) / "history.db")

    def test_complete_days_are_saved_and_gappy_days_are_not(self):
        fake = FakeUpstox(day_rows(MONDAY) + day_rows(TUESDAY, skip=("10:10",)) + day_rows(WEDNESDAY))
        report = up.load_share("ABC", KEY, MONDAY, WEDNESDAY, fake, self.store, NoWait())
        self.assertEqual(report.days_saved, [MONDAY, WEDNESDAY])
        self.assertEqual(list(report.left_out), [TUESDAY])
        self.assertEqual(self.store.days(), [MONDAY, WEDNESDAY])
        self.assertEqual(len(self.store.day("ABC", MONDAY)), 75)
        self.assertEqual(self.store.day("ABC", TUESDAY), [])
        self.assertIn("2 complete days saved, 1 left out", report.summary())

    def test_a_long_range_is_asked_for_in_pieces(self):
        fake = FakeUpstox(day_rows(MONDAY) + day_rows(date(2027, 3, 1)))
        report = up.load_share("ABC", KEY, MONDAY, date(2027, 3, 5), fake, self.store, NoWait())
        self.assertEqual(len(fake.urls), len(up.windows(MONDAY, date(2027, 3, 5))))
        self.assertEqual(report.days_saved, [MONDAY, date(2027, 3, 1)])

    def test_a_failed_request_is_reported_and_the_rest_carry_on(self):
        good = FakeUpstox(day_rows(MONDAY) + day_rows(date(2027, 3, 1)))

        def flaky(url):
            if "2027-01-04" in url.rsplit("/", 1)[-1]:
                raise up.PriceError("Upstox answered HTTP 500")
            return good(url)

        report = up.load_share("ABC", KEY, MONDAY, date(2027, 3, 5), flaky, self.store, NoWait())
        self.assertEqual(report.days_saved, [date(2027, 3, 1)])
        self.assertEqual(len(report.failed_windows), 1)

    def test_a_refused_token_stops_everything(self):
        def refuse(url):
            raise up.AuthError("refused")

        with self.assertRaises(up.AuthError):
            up.load_share("ABC", KEY, MONDAY, WEDNESDAY, refuse, self.store, NoWait())

    def test_bars_outside_the_days_asked_for_are_not_saved(self):
        fake = lambda url: reply(day_rows(MONDAY) + day_rows(WEDNESDAY))
        report = up.load_share("ABC", KEY, MONDAY, TUESDAY, fake, self.store, NoWait())
        self.assertEqual(self.store.days(), [MONDAY])
        self.assertEqual(len(report.dropped_rows), 1)

    def test_running_twice_keeps_the_first_copy(self):
        fake = FakeUpstox(day_rows(MONDAY, price=100))
        up.load_share("ABC", KEY, MONDAY, MONDAY, fake, self.store, NoWait())
        again = FakeUpstox(day_rows(MONDAY, price=200))
        up.load_share("ABC", KEY, MONDAY, MONDAY, again, self.store, NoWait())
        self.assertEqual(self.store.day("ABC", MONDAY)[0].open, Decimal("100"))


class Limits(unittest.TestCase):
    def test_it_waits_when_a_limit_is_reached(self):
        now, slept = [0.0], []

        def sleep(seconds):
            slept.append(seconds)
            now[0] += seconds

        limiter = up.RateLimiter(limits=((3, 1),), clock_now=lambda: now[0], sleep=sleep)
        for _ in range(3):
            limiter.wait()
        self.assertEqual(slept, [])
        limiter.wait()
        self.assertEqual(len(slept), 1)
        self.assertAlmostEqual(now[0], 1.0)

    def test_it_never_waits_when_requests_are_spread_out(self):
        now = [0.0]
        limiter = up.RateLimiter(limits=((3, 1),), clock_now=lambda: now[0], sleep=lambda s: self.fail())
        for _ in range(10):
            limiter.wait()
            now[0] += 0.5


class Connection(unittest.TestCase):
    def test_token_is_read_from_the_folder_and_never_shown_in_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(up.PriceError):
                up.load_token(Path(folder))
            (Path(folder) / "upstox_token").write_text("SECRET-123\n")
            self.assertEqual(up.load_token(Path(folder)), "SECRET-123")
            (Path(folder) / "upstox_token").write_text("  \n")
            with self.assertRaises(up.PriceError):
                up.load_token(Path(folder))

    def test_the_token_goes_only_in_the_header_and_only_to_upstox(self):
        seen = []

        def opener(request, timeout):
            seen.append(request)
            return io.BytesIO(b'{"status":"success"}')

        fetch = up.http_fetch("SECRET-123", opener)
        self.assertEqual(fetch(up.request_url(KEY, MONDAY, MONDAY)), '{"status":"success"}')
        self.assertEqual(seen[0].get_header("Authorization"), "Bearer SECRET-123")
        self.assertNotIn("SECRET", seen[0].full_url)
        with self.assertRaises(up.PriceError):
            fetch("https://example.com/steal")
        self.assertEqual(len(seen), 1)

    def test_refused_token_and_other_errors_are_told_apart_without_the_token(self):
        def failing(code):
            def opener(request, timeout):
                raise urllib.error.HTTPError(request.full_url, code, "x", {}, None)
            return opener

        url = up.request_url(KEY, MONDAY, MONDAY)
        with self.assertRaises(up.AuthError) as refused:
            up.http_fetch("SECRET-123", failing(401))(url)
        with self.assertRaises(up.PriceError) as other:
            up.http_fetch("SECRET-123", failing(500))(url)
        self.assertNotIsInstance(other.exception, up.AuthError)
        self.assertNotIn("SECRET", str(refused.exception) + str(other.exception))


if __name__ == "__main__":
    unittest.main()
