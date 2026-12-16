"""One command for a whole collection day. Made-up times; nothing goes online and nothing sleeps."""

import contextlib
import http.client
import io
import tempfile
import unittest
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

try:  # skip only when the two libraries are missing, never because our own code is broken
    import google.protobuf
    import websockets
except ImportError:
    collect_day = None
else:
    from gems import collect_day

from gems.bar_store import BarStore
from gems.bars import Bar
from gems.one_collector import collecting, only_one
from tests.test_risk_engine import at
from tests.test_upstox_feed import KEY, message

SHARES = "# my test shares\nSAMPLE=NSE_EQ|MADEUP000001\n\nOTHER=NSE_EQ|MADEUP000002\n"


@unittest.skipUnless(collect_day, "needs protobuf and websockets")
class Day(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "watch.txt").write_text(SHARES, encoding="utf-8")
        self.calls, self.slept, self.alerts = [], [], []

    def run_day(self, start, **replace):
        self.now = at(start)

        def sleep(seconds):
            self.slept.append(seconds)
            self.now += timedelta(seconds=seconds)

        def collect(names, fetch, should_stop):
            self.calls.append(("collect", self.now.strftime("%H:%M:%S"), sorted(names.values())))
            self.assertFalse(should_stop())
            self.now = at(f"{self.now:%Y-%m-%d}T15:09:59+05:30")
            self.assertFalse(should_stop())
            self.now += timedelta(seconds=1)
            self.assertTrue(should_stop())
            print("saved something")

        parts = {
            "collect": collect,
            "check": lambda arguments: self.calls.append(("check", arguments)),
            "report": lambda symbols: self.calls.append(("report", symbols)),
            "connect": lambda: "a made-up connection",
            "keep_awake": lambda: self.calls.append(("awake",)),
            "closed_days": lambda fetch: {},
            "alert": self.alerts.append,
        }
        parts.update(replace)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = collect_day.main([], self.folder, lambda: self.now, sleep, **parts)
        return code, out.getvalue()

    def saved_today(self, day="2027-01-04"):
        price = Decimal(100)
        BarStore(self.folder / "prices.db").save(
            Bar("SAMPLE", at(f"{day}T10:00:00+05:30"), price, price, price, price, 1))

    def names(self):
        return [call[0] for call in self.calls]

    def test_it_waits_for_ten_past_nine_then_collects_checks_and_counts(self):
        code, _ = self.run_day("2027-01-04T08:58:30+05:30")
        self.assertEqual(code, 0)
        self.assertEqual(self.names(), ["awake", "collect", "check", "report"])
        self.assertEqual(self.calls[1], ("collect", "09:10:00", ["OTHER", "SAMPLE"]))
        self.assertLessEqual(max(self.slept), 60)  # short naps, so Ctrl+C is quick
        self.assertEqual(self.calls[2][1], ["SAMPLE=NSE_EQ|MADEUP000001", "OTHER=NSE_EQ|MADEUP000002"])
        self.assertEqual(self.calls[3][1], ["SAMPLE", "OTHER"])

    def test_starting_late_still_collects_and_says_the_day_cannot_be_clean(self):
        code, text = self.run_day("2027-01-04T11:00:00+05:30")
        self.assertEqual((code, self.slept), (0, []))
        self.assertEqual(self.names()[1], "collect")
        self.assertIn("cannot be a clean day", text)

    def test_starting_on_time_gives_no_warning(self):
        _, text = self.run_day("2027-01-04T09:10:00+05:30")
        self.assertNotIn("cannot be a clean day", text)

    def test_after_the_day_is_over_it_only_checks_and_counts(self):
        self.saved_today()
        code, _ = self.run_day("2027-01-04T15:10:00+05:30")
        self.assertEqual((code, self.names()), (0, ["check", "report"]))

    def test_started_the_evening_before_it_waits_for_the_next_morning(self):
        code, text = self.run_day("2027-01-04T20:00:00+05:30")
        self.assertEqual((code, self.names()), (0, ["awake", "collect", "check", "report"]))
        self.assertEqual(self.calls[1][1], "09:10:00")
        self.assertEqual(self.now.date().isoformat(), "2027-01-05")
        self.assertIn("2027-01-05", text)
        self.assertNotIn("cannot be a clean day", text)

    def test_started_on_friday_evening_or_at_the_weekend_it_waits_for_monday(self):
        for start in ("2027-01-08T18:00:00+05:30", "2027-01-09T09:00:00+05:30",
                      "2027-01-10T23:00:00+05:30"):
            with self.subTest(start):
                self.calls.clear()
                self.run_day(start)
                self.assertEqual((self.names()[1], self.now.date().isoformat()),
                                 ("collect", "2027-01-11"))

    def test_waiting_for_the_next_day_skips_a_holiday(self):
        closed = {at("2027-01-05T00:00:00+05:30").date(): "Made-up Day"}
        self.run_day("2027-01-04T20:00:00+05:30", closed_days=lambda fetch: closed)
        self.assertEqual(self.now.date().isoformat(), "2027-01-06")

    def test_a_crash_is_told_and_written_down(self):
        def crash(names, fetch, should_stop):
            raise RuntimeError("cannot open wss://x?code=SECRETCODE")

        code, text = self.run_day("2027-01-04T09:10:00+05:30", collect=crash)
        self.assertEqual(code, 1)
        self.assertIn("RuntimeError", self.alerts[0])
        kept = (self.folder / "collect-2027-01-04.log").read_text(encoding="utf-8")
        self.assertIn("RuntimeError", kept)
        for words in (text, kept, self.alerts[0]):
            self.assertNotIn("SECRETCODE", words)

    def test_a_crash_while_checking_afterwards_is_told_too(self):
        def crash(arguments):
            raise ValueError("odd data")

        code, _ = self.run_day("2027-01-04T09:10:00+05:30", check=crash)
        self.assertEqual(code, 1)
        self.assertIn("ValueError", self.alerts[-1])

    def test_a_holiday_reply_cut_off_half_way_does_not_stop_the_day(self):
        def cut_off(fetch):
            raise http.client.IncompleteRead(b"half")

        code, _ = self.run_day("2027-01-04T09:10:00+05:30", closed_days=cut_off)
        self.assertEqual((code, self.names()), (0, ["awake", "collect", "check", "report"]))

    def test_no_share_list_is_explained_and_nothing_starts(self):
        def never():
            raise AssertionError("the key was read")

        for content in (None, "", "# only a note\n", "SAMPLE\n"):
            with self.subTest(content):
                watch = self.folder / "watch.txt"
                watch.unlink(missing_ok=True)
                if content is not None:
                    watch.write_text(content, encoding="utf-8")
                code, text = self.run_day("2027-01-04T09:00:00+05:30", connect=never)
                self.assertEqual((code, self.calls), (2, []))
                self.assertIn("watch.txt", text)

    def test_a_bad_share_list_is_notified(self):
        (self.folder / "watch.txt").write_text("a typo", encoding="utf-8")
        code, _ = self.run_day("2027-01-04T09:00:00+05:30")
        self.assertEqual((code, len(self.alerts)), (2, 1))
        self.assertIn("watch.txt", self.alerts[0])

    def test_a_second_collector_stops_at_once(self):
        with only_one(self.folder):
            code, text = self.run_day("2027-01-04T09:00:00+05:30")
        self.assertEqual((code, self.calls), (1, []))
        self.assertIn("already running", text)
        self.assertEqual(self.run_day("2027-01-04T09:00:00+05:30")[0], 0)  # free again afterwards
        self.assertFalse(collecting(self.folder))

    def test_a_missing_key_stops_before_any_waiting(self):
        def no_key():
            raise collect_day.PriceError("No token found.")

        code, text = self.run_day("2027-01-04T08:00:00+05:30", connect=no_key)
        self.assertEqual((code, self.slept, self.calls), (1, [], []))
        self.assertIn("No token found", text)

    def test_a_refused_key_stops_without_checking(self):
        def refused(names, fetch, should_stop):
            raise collect_day.AuthError("Upstox refused the token (HTTP 401).")

        code, text = self.run_day("2027-01-04T09:10:00+05:30", collect=refused)
        self.assertEqual((code, self.names()), (1, ["awake"]))
        self.assertIn("refused", text)

    def test_ctrl_c_stops_cleanly_without_checking(self):
        def interrupted(names, fetch, should_stop):
            raise KeyboardInterrupt

        code, text = self.run_day("2027-01-04T09:10:00+05:30", collect=interrupted)
        self.assertEqual((code, self.names()), (1, ["awake"]))
        self.assertIn("stopped", text)

    def test_everything_printed_is_also_kept_in_a_file_for_the_day(self):
        _, text = self.run_day("2027-01-04T09:10:00+05:30")
        kept = (self.folder / "collect-2027-01-04.log").read_text(encoding="utf-8")
        self.assertIn("saved something", kept)
        self.assertIn("saved something", text)
        self.run_day("2027-01-04T09:10:00+05:30")  # a second start adds to it
        again = (self.folder / "collect-2027-01-04.log").read_text(encoding="utf-8")
        self.assertEqual(again.count("saved something"), 2)

    def test_a_market_holiday_is_skipped_and_said(self):
        closed = {at("2027-01-04T00:00:00+05:30").date(): "Made-up Day"}
        code, text = self.run_day("2027-01-04T08:00:00+05:30", closed_days=lambda fetch: closed)
        self.assertEqual((code, self.calls, self.slept), (0, [], []))
        self.assertIn("market holiday: Made-up Day", text)
        self.assertEqual(len(self.alerts), 1)

    def test_an_unreadable_holiday_list_does_not_stop_the_day(self):
        def broken(fetch):
            raise collect_day.PriceError("Upstox answered HTTP 500")

        code, text = self.run_day("2027-01-04T09:10:00+05:30", closed_days=broken)
        self.assertEqual((code, self.names()), (0, ["awake", "collect", "check", "report"]))
        self.assertIn("could not read the holiday list", text)

    def test_a_refused_key_at_the_holiday_list_stops_and_alerts(self):
        def refused(fetch):
            raise collect_day.AuthError("Upstox refused the token (HTTP 401).")

        code, _ = self.run_day("2027-01-04T09:10:00+05:30", closed_days=refused)
        self.assertEqual((code, self.calls), (1, []))
        self.assertIn("refused", self.alerts[0])

    def test_you_are_told_when_it_cannot_start(self):
        def no_key():
            raise collect_day.PriceError("No token found.")

        self.run_day("2027-01-04T08:00:00+05:30", connect=no_key)
        self.assertEqual(len(self.alerts), 1)
        self.assertIn("No token found", self.alerts[0])

    def test_you_are_told_how_the_day_ended(self):
        for result, words in ((0, "bars match Upstox"), (1, "check the log")):
            with self.subTest(result):
                self.alerts.clear()
                self.run_day("2027-01-04T15:10:00+05:30", check=lambda shares, r=result: r)
                self.assertEqual(len(self.alerts), 1)
                self.assertIn(words, self.alerts[0])

    def test_a_wrong_command_is_refused(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(collect_day.main(["extra"], self.folder), 2)


@unittest.skipUnless(collect_day, "needs protobuf and websockets")
class Trouble(unittest.TestCase):
    def setUp(self):
        self.alerts = []
        self.watch = collect_day.Watchdog(self.alerts.append, at("2027-01-04T09:15:00+05:30"),
                                          at("2027-01-04T15:00:00+05:30"))

    def look(self, clock):
        with contextlib.redirect_stdout(io.StringIO()):
            self.watch.look(at(f"2027-01-04T{clock}+05:30"))

    def test_no_bar_for_twelve_minutes_is_reported_once(self):
        for clock in ("09:00:00", "09:15:00", "09:26:59"):
            self.look(clock)
        self.assertEqual(self.alerts, [])
        self.look("09:27:01")
        self.look("09:40:00")
        self.assertEqual(len(self.alerts), 1)

    def test_bars_arriving_keep_it_quiet_and_a_new_gap_is_reported_again(self):
        self.watch.saved(at("2027-01-04T09:20:02+05:30"))
        self.look("09:31:00")
        self.assertEqual(self.alerts, [])
        self.look("09:33:00")
        self.watch.saved(at("2027-01-04T09:35:02+05:30"))
        self.look("09:48:00")
        self.assertEqual(len(self.alerts), 2)

    def test_after_the_last_bar_silence_is_normal(self):
        self.watch.saved(at("2027-01-04T15:05:02+05:30"))
        self.look("15:09:59")
        self.look("18:00:00")
        self.assertEqual(self.alerts, [])

    def test_the_real_collecting_is_watched(self):
        self.collect_silently("09:10")

    def test_a_late_start_is_not_alarmed_at_once(self):
        first_alarm = self.collect_silently("11:00")
        self.assertGreater(first_alarm, at("2027-01-04T11:12:00+05:30"))
        self.assertLess(first_alarm, at("2027-01-04T11:15:00+05:30"))

    def test_saved_bars_keep_the_alarm_quiet_until_they_stop(self):
        first_alarm = self.collect_silently("09:10", prices_until="09:45")
        self.assertGreater(first_alarm, at("2027-01-04T09:52:00+05:30"))  # not 12 min after 09:15

    def collect_silently(self, start, prices_until=None):
        """Runs the real collecting. Prices come until `prices_until`, then nothing. Returns when
        the "no bar" alarm was raised."""
        now = [at(f"2027-01-04T{start}:00+05:30")]
        raised = []

        def alert(message):
            self.alerts.append(message)
            if "No bar saved" in message:
                raised.append(now[0])

        class Silent:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def send(self, data):
                pass

            def recv(self, timeout=None):
                now[0] += timedelta(seconds=30)
                opened = at("2027-01-04T09:15:00+05:30")
                if prices_until and opened <= now[0] < at(f"2027-01-04T{prices_until}:00+05:30"):
                    return message((now[0], 100.0, 1), key=KEY)
                raise TimeoutError

        for name, value in (("websocket_connect", lambda url: Silent()),
                            ("authorized_url", lambda fetch: "wss://made-up.upstox.com/x")):
            self.addCleanup(setattr, collect_day.upstox_feed, name,
                            getattr(collect_day.upstox_feed, name))
            setattr(collect_day.upstox_feed, name, value)

        def sleep(seconds):
            now[0] += timedelta(seconds=seconds)

        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            (Path(folder) / "watch.txt").write_text(SHARES, encoding="utf-8")
            collect_day.main([], Path(folder), lambda: now[0], sleep, connect=lambda: "made up",
                             keep_awake=lambda: None, closed_days=lambda fetch: {},
                             alert=alert, check=lambda shares: 1,
                             report=lambda symbols: 0)
        self.assertEqual(len(raised), 1)
        return raised[0]

    def test_a_mac_notification_passes_the_words_as_words_not_as_a_command(self):
        command = collect_day.notify_command("darwin", 'a "quoted" message')
        self.assertEqual((command[0], command[-2:]), ("osascript", ["50 GEMS", 'a "quoted" message']))
        self.assertNotIn("quoted", " ".join(command[:-1]))
        self.assertIsNone(collect_day.notify_command("win32", "x"))


@unittest.skipUnless(collect_day, "needs protobuf and websockets")
class Awake(unittest.TestCase):
    def test_only_a_mac_is_asked_to_stay_awake_and_only_while_we_run(self):
        self.assertEqual(collect_day.awake_command("darwin", 123), ["caffeinate", "-i", "-w", "123"])
        self.assertIsNone(collect_day.awake_command("win32", 123))


if __name__ == "__main__":
    unittest.main()
