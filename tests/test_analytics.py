"""tools/analytics.py, on made-up prices only."""

import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import analytics as a  # noqa: E402
import web_api  # noqa: E402

FIRST = date(2030, 1, 1)


def rows(closes, volume=100):
    return [((FIRST + timedelta(days=i)).isoformat(), float(c), volume) for i, c in enumerate(closes)]


def wave(count=300, size=0.01, start=100.0):
    out = [start]
    for i in range(count - 1):
        out.append(out[-1] * (1 + (size if i % 3 else -size * 1.5)))
    return out


def saved(folder, series):
    with closing(sqlite3.connect(folder / "daily-recent.db")) as db, db:
        db.execute("CREATE TABLE daily (symbol TEXT, day TEXT, close REAL, volume INTEGER, PRIMARY KEY (symbol, day))")
        db.executemany("INSERT INTO daily VALUES (?,?,?,?)",
                       [(s, *row) for s, found in series.items() for row in found])


class Figures(unittest.TestCase):
    def test_changes_falls_and_distance_from_the_high(self):
        found = a.stats(rows([100] * 230 + [110] * 1 + [95] * 30), {})
        self.assertAlmostEqual(found["month"], 0.0)
        self.assertAlmostEqual(found["year"], -0.05)
        self.assertIsNone(found["beta"])
        self.assertAlmostEqual(found["fromHigh"], 95 / 110 - 1)

    def test_a_split_is_not_counted_as_a_fall(self):
        closes = [100.0] * 200 + [10.0] * 100
        found = a.stats(rows(closes), {})
        self.assertIsNone(found["year"])
        self.assertEqual(found["fall"], 0.0)

    def test_a_share_that_moves_twice_as_much_has_beta_two(self):
        market = a.moves(rows(wave(size=0.01)))
        twice = [100.0]
        for move in market.values():
            twice.append(twice[-1] * (1 + 2 * move))
        found = a.stats(rows(twice), market)
        self.assertAlmostEqual(found["beta"], 2.0, places=2)
        self.assertAlmostEqual(a.together(market, a.moves(rows(twice))), 1.0, places=6)

    def test_too_little_data_says_nothing(self):
        found = a.stats(rows([100, 101, 102]), {})
        self.assertTrue(all(value is None for value in found.values()))
        self.assertIsNone(a.together({1: 0.1}, {1: 0.1}))


class Extra(unittest.TestCase):
    def test_risk_numbers_of_a_steady_wave(self):
        found = a.risk(rows(wave()), a.moves(rows(wave())))
        self.assertLess(found["badDay"], 0.02)
        self.assertGreaterEqual(found["worstDays"], found["badDay"])
        self.assertAlmostEqual(found["alpha"], 0.0, places=6)
        self.assertIsNone(a.risk(rows([100, 101]), {}))

    def test_swing_ranges_hold_the_present(self):
        for found in a.cones(rows(wave())):
            self.assertLessEqual(found["low"], found["now"] + 1e-12)
            self.assertGreaterEqual(found["high"] + 1e-12, found["now"])

    def test_a_share_that_starts_to_run_is_ahead_and_gaining(self):
        closes = [100.0] * 180 + [100 * 1.01 ** i for i in range(1, 21)]
        series = {"NIFTYBEES": rows([100.0] * 200), "UP": rows(closes)}
        last = a.rotation(series, ["UP", "NIFTYBEES"])[0]["tail"][-1]
        self.assertGreater(last["strength"], 100)
        self.assertGreater(last["momentum"], 100)

    def test_the_risk_parts_add_to_one_and_the_wilder_share_brings_more(self):
        moving = {s: a.moves(rows(wave(size=size))) for s, size in (("CALM", 0.005), ("WILD", 0.03))}
        found = a.risk_parts(moving, ["CALM", "WILD"])
        self.assertEqual(found[0]["symbol"], "WILD")
        self.assertAlmostEqual(sum(p["part"] for p in found), 1.0)


class Page(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "watch.txt").write_text("RELIANCE=NSE_EQ|A\nTCS=NSE_EQ|B\n")
        saved(self.folder, {"RELIANCE": rows(wave()), "TCS": rows(wave(size=0.02)),
                            "NIFTYBEES": rows(wave(size=0.005)), "GOLDBEES": rows(wave(size=0.007))})

    def test_the_whole_answer(self):
        body = a.snapshot(self.folder)
        self.assertTrue(body["recent"])
        self.assertEqual([r["symbol"] for r in body["shares"]], ["RELIANCE", "TCS"])
        self.assertEqual(body["correlation"]["names"], ["RELIANCE", "TCS", "NIFTYBEES", "GOLDBEES"])
        self.assertEqual(body["basket"]["shares"], 2)
        json.dumps(body, allow_nan=False)

    def test_one_company_and_the_addresses(self):
        now = datetime(2031, 1, 1, tzinfo=a.INDIA)
        body = web_api.answer(self.folder, "/api/company", {"symbol": "TCS"}, now)
        self.assertEqual([line["name"] for line in body["compare"]], ["TCS", "NIFTYBEES", "GOLDBEES"])
        self.assertEqual(body["compare"][0]["points"][0]["value"], 100.0)
        for share in ("NOPE", "../etc", ""):
            with self.assertRaises(web_api.NotFound):
                web_api.answer(self.folder, "/api/company", {"symbol": share}, now)
        self.assertEqual(len(web_api.answer(self.folder, "/api/analytics", {}, now)["shares"]), 2)

    def test_no_prices_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(a.snapshot(Path(empty))["shares"], [])

    def test_the_download_saves_only_what_came(self):
        def fetch(url):
            if "BAD" in url:
                return "{}"
            return json.dumps({"data": {"candles": [["2030-05-01T00:00:00+05:30", 1, 2, 0.5, 1.5, 9]]}})

        (self.folder / "daily-recent.db").unlink()
        lines = a.download(self.folder, fetch, date(2030, 6, 1), {"A": "NSE_EQ|A", "B": "NSE_EQ|BAD"})
        self.assertEqual(lines, ["Saved 1 share-days for 1 of 2.", "Could not be read: B"])
        self.assertEqual(a.load(self.folder)[0]["A"], [("2030-05-01", 1.5, 9)])


if __name__ == "__main__":
    unittest.main()
