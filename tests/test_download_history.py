"""The history download command, with a pretend Upstox. Every price is made up and nothing is downloaded."""

import contextlib
import io
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path

from gems import download_history as dh
from gems import upstox_prices as up
from gems.bar_store import BarStore
from tests.test_upstox_prices import FakeUpstox, MONDAY, NoWait, TUESDAY, WEDNESDAY, day_rows, reply

FIRST, LAST = date(2026, 1, 5), date(2026, 1, 7)
FILLED = "Write its commit ID here before fetching: `abc1234`"
BLANK = "Write its commit ID here before fetching: `________`"


def make_days(*days, skip=()):
    rows = []
    for day in days:
        rows += day_rows(day, skip=skip if day == days[-1] else ())
    return rows


class Setup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.shares = self.folder / "shares.txt"
        self.shares.write_text("# test\nAAA=NSE_EQ|INE000000001\nBBB=NSE_EQ|INE000000002\n")
        self.fetch = FakeUpstox(day_rows(date(2026, 1, 5)) + day_rows(date(2026, 1, 6)))
        self.today = date(2026, 12, 20)

    def run_main(self, arguments=None, **kwargs):
        arguments = arguments or [str(self.shares), "2026-01-05", "2026-01-07"]
        kwargs.setdefault("fetch", self.fetch)
        kwargs.setdefault("gate", lambda: None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = dh.main(arguments, folder=self.folder / "data", today=self.today,
                           limiter=NoWait(), **kwargs)
        return code, out.getvalue()


class Shares(Setup):
    def test_names_and_keys_are_read_and_notes_skipped(self):
        self.assertEqual(dh.read_shares(self.shares),
                         {"AAA": "NSE_EQ|INE000000001", "BBB": "NSE_EQ|INE000000002"})

    def test_a_bad_or_repeated_or_empty_list_is_refused(self):
        for text in ("AAA\n", "AAA=NSE_EQ\n", "AAA=NSE_EQ|X\nAAA=NSE_EQ|Y\n", "# nothing\n"):
            with self.subTest(text):
                self.shares.write_text(text)
                with self.assertRaises(ValueError):
                    dh.read_shares(self.shares)
        with self.assertRaises(ValueError):
            dh.read_shares(self.folder / "missing.txt")


class Dates(Setup):
    def test_only_the_days_the_rules_allow(self):
        self.assertIsNone(dh.check_days(date(2022, 1, 1), date(2026, 11, 30)))
        self.assertIn("before", dh.check_days(date(2021, 12, 31), date(2022, 1, 31)))
        self.assertIn("2026-11-30", dh.check_days(date(2026, 11, 1), date(2026, 12, 1)))
        self.assertIn("before the first", dh.check_days(date(2024, 2, 1), date(2024, 1, 1)))

    def test_nothing_is_fetched_for_days_outside_the_rules(self):
        code, said = self.run_main([str(self.shares), "2026-11-01", "2026-12-01"])
        self.assertEqual(code, 2)
        self.assertEqual(self.fetch.urls, [])
        self.assertFalse((self.folder / "data").exists())


class Gate(Setup):
    def rules(self, line):
        path = self.folder / "rules.md"
        path.write_text(f"## 2\n- The code at one saved version. {line}\n")
        return path

    def test_a_blank_commit_id_stops_it(self):
        message = dh.commit_gate(self.rules(BLANK), self.folder, git=lambda *a: 0)
        self.assertIn("not filled in", message)

    def test_a_commit_id_that_is_not_hex_stops_it(self):
        line = FILLED.replace("abc1234", "not-a-commit")
        self.assertIn("not filled in", dh.commit_gate(self.rules(line), self.folder, git=lambda *a: 0))

    def test_a_missing_line_stops_it(self):
        path = self.folder / "rules.md"
        path.write_text("nothing here\n")
        self.assertIn("cannot find", dh.commit_gate(path, self.folder, git=lambda *a: 0))

    def test_an_unknown_commit_stops_it(self):
        message = dh.commit_gate(self.rules(FILLED), self.folder, git=lambda p, *words: 1)
        self.assertIn("not in this project", message)

    def test_code_that_changed_since_the_commit_stops_it(self):
        asked = []

        def git(project, *words):
            asked.append(words)
            return 1 if words[0] == "diff" else 0

        message = dh.commit_gate(self.rules(FILLED), self.folder, git=git)
        self.assertIn("differ from commit abc1234", message)
        self.assertIn(("diff", "--quiet", "abc1234", "--", "src", "config"), asked)

    def test_a_filled_matching_commit_is_allowed(self):
        self.assertIsNone(dh.commit_gate(self.rules(FILLED), self.folder, git=lambda *a: 0))

    def test_a_new_file_never_added_to_git_stops_it(self):
        def git(*words):
            done = subprocess.run(["git", "-C", str(self.folder), "-c", "user.name=t", "-c", "user.email=t@t",
                                   *words], capture_output=True, text=True, check=True)
            return done.stdout.strip()

        git("init", "-q")
        (self.folder / "src").mkdir()
        (self.folder / "src" / "a.py").write_text("x = 1\n")
        git("add", "src")
        git("commit", "-q", "--no-gpg-sign", "-m", "one")
        rules = self.rules(FILLED.replace("abc1234", git("rev-parse", "HEAD")))
        self.assertIsNone(dh.commit_gate(rules, self.folder))
        (self.folder / "src" / "new.py").write_text("y = 2\n")
        self.assertIn("new file", dh.commit_gate(rules, self.folder))

    def test_the_real_rules_file_is_blocked_until_someone_fills_it_in(self):
        text = dh.RULES.read_text(encoding="utf-8")
        if dh.COMMIT_LINE.search(text).group(1).strip() == "________":
            self.assertIn("not filled in", dh.commit_gate(git=lambda *a: 0))

    def test_when_the_gate_says_no_nothing_is_fetched_or_written(self):
        code, said = self.run_main(gate=lambda: "the commit ID is not filled in yet")
        self.assertEqual(code, 2)
        self.assertIn("Not started", said)
        self.assertEqual(self.fetch.urls, [])
        self.assertFalse((self.folder / "data").exists())


class Download(Setup):
    def test_it_saves_complete_days_into_a_new_dated_file_and_writes_a_report(self):
        code, said = self.run_main()
        data = self.folder / "data"
        self.assertEqual(code, 0, said)
        store = BarStore(data / "history-2026-12-20.db")
        self.assertEqual(store.days(), [date(2026, 1, 5), date(2026, 1, 6)])
        report = (data / "history-2026-12-20-report.txt").read_text()
        self.assertIn("2 shares", report)
        self.assertIn("Complete share-days saved: 4. Left out for a missing bar: 0.", report)
        self.assertIn("[2/2]", said)

    def test_a_day_with_a_missing_bar_is_left_out_and_named_in_the_report(self):
        self.fetch = FakeUpstox(day_rows(date(2026, 1, 5)) + day_rows(date(2026, 1, 6), skip=("11:00",)))
        code, said = self.run_main()
        self.assertEqual(code, 0)
        report = (self.folder / "data" / "history-2026-12-20-report.txt").read_text()
        self.assertIn("left out 2026-01-06: 1 bars missing, first at 11:00", report)
        self.assertEqual(BarStore(self.folder / "data" / "history-2026-12-20.db").days(), [date(2026, 1, 5)])

    def test_a_price_jump_is_reported(self):
        self.fetch = FakeUpstox(day_rows(date(2026, 1, 5), price=100) + day_rows(date(2026, 1, 6), price=50))
        self.run_main()
        report = (self.folder / "data" / "history-2026-12-20-report.txt").read_text()
        self.assertIn("jump:", report)

    def test_it_never_writes_into_an_old_download(self):
        self.run_main()
        again = FakeUpstox(day_rows(date(2026, 1, 5), price=300))
        code, said = self.run_main(fetch=again)
        self.assertEqual((code, again.urls), (2, []))
        self.assertIn("already exists", said)
        self.assertEqual(BarStore(self.folder / "data" / "history-2026-12-20.db").day("AAA", date(2026, 1, 5))[0].open, 100)

    def test_a_refused_token_stops_it_and_says_the_file_is_unfinished(self):
        def refuse(url):
            raise up.AuthError("Upstox refused the token (HTTP 401).")

        code, said = self.run_main(fetch=refuse)
        self.assertEqual(code, 1)
        self.assertIn("unfinished", said)
        self.assertFalse((self.folder / "data" / "history-2026-12-20-report.txt").exists())

    def test_failed_requests_make_it_exit_with_a_warning(self):
        def flaky(url):
            raise up.PriceError("Upstox answered HTTP 500")

        code, said = self.run_main(fetch=flaky)
        self.assertEqual(code, 1)
        self.assertIn("Some requests failed", said)

    def test_a_missing_token_stops_it_before_any_file_is_made(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"GEMS_SECRETS_DIR": str(self.folder / "nokey")}):
            code, said = self.run_main(fetch=None)
        self.assertEqual(code, 1)
        self.assertIn("No token found", said)
        self.assertFalse((self.folder / "data").exists())

    def test_wrong_words_are_explained(self):
        code, said = self.run_main(["only-one"])
        self.assertEqual(code, 2)
        self.assertIn("Use:", said)
        code, said = self.run_main([str(self.shares), "not-a-date", "2026-01-07"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
