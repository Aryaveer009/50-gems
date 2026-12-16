"""One command for a whole collection day. Made-up times; nothing goes online and nothing sleeps."""

import contextlib
import io
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

try:  # skip only when the two libraries are missing, never because our own code is broken
    import google.protobuf
    import websockets
except ImportError:
    collect_day = None
else:
    from gems import collect_day

from tests.test_risk_engine import at

SHARES = "# my test shares\nSAMPLE=NSE_EQ|MADEUP000001\n\nOTHER=NSE_EQ|MADEUP000002\n"


@unittest.skipUnless(collect_day, "needs protobuf and websockets")
class Day(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "watch.txt").write_text(SHARES, encoding="utf-8")
        self.calls, self.slept = [], []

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
        }
        parts.update(replace)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = collect_day.main([], self.folder, lambda: self.now, sleep, **parts)
        return code, out.getvalue()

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
        code, _ = self.run_day("2027-01-04T15:10:00+05:30")
        self.assertEqual((code, self.names()), (0, ["check", "report"]))

    def test_a_weekend_does_nothing_and_never_reads_the_key(self):
        def never():
            raise AssertionError("the key was read")

        code, text = self.run_day("2027-01-09T09:00:00+05:30", connect=never)
        self.assertEqual((code, self.calls), (0, []))
        self.assertIn("weekend", text)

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

    def test_a_wrong_command_is_refused(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(collect_day.main(["extra"], self.folder), 2)


@unittest.skipUnless(collect_day, "needs protobuf and websockets")
class Awake(unittest.TestCase):
    def test_only_a_mac_is_asked_to_stay_awake_and_only_while_we_run(self):
        self.assertEqual(collect_day.awake_command("darwin", 123), ["caffeinate", "-i", "-w", "123"])
        self.assertIsNone(collect_day.awake_command("win32", 123))


if __name__ == "__main__":
    unittest.main()
