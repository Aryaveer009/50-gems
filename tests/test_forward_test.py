"""All prices here are made up."""

import contextlib
import io
import json
import random
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import forward_test as forward  # noqa: E402

from gems.bars import INDIA  # noqa: E402

NAMES = [f"S{i:02}" for i in range(50)]
DAYS = [d for d in (date(2026, 10, 1) + timedelta(days=i) for i in range(110)) if d.weekday() < 5]
MONDAY = date(2027, 1, 4)


def members_on(_):
    return set(NAMES)


def made_up(last=date(2027, 1, 15), wild=0.02, names=NAMES):
    daily = {}
    for number, name in enumerate(names):
        rng, price, rows = random.Random(number % 3), 100.0, []
        for day in DAYS:
            before, price = price, price * (1 + rng.uniform(-wild, wild))
            if day <= last:
                rows.append((day, before, max(before, price), min(before, price), price, 1000))
        daily[name] = rows
    return daily


def at(day, hour, minute=0):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=INDIA)


class ForwardTest(unittest.TestCase):
    def setUp(self):
        self.market = forward.Recent(made_up(MONDAY), members_on)
        self.tuesday = at(MONDAY + timedelta(days=1), 9)

    def refused(self, now, records=(), market=None):
        with self.assertRaises(forward.Refused) as caught:
            forward.decide(market or self.market, list(records), now)
        return str(caught.exception)

    def test_writes_the_same_size_the_tester_would(self):
        found = forward.decide(self.market, [], self.tuesday)
        n = self.market.days.index(MONDAY)
        self.assertEqual(found.decided, MONDAY)
        self.assertEqual(found.part_in, forward.steady.calm_size(self.market)[n]["*"])
        self.assertTrue(0 < found.part_in <= 1)

    def test_starts_from_the_last_recorded_size(self):
        earlier = forward.Record(MONDAY - timedelta(days=7), "", 0.5)
        n = self.market.days.index(MONDAY)
        found = forward.decide(self.market, [earlier], self.tuesday)
        self.assertEqual(found.part_in, forward.steady.calm(self.market, n, 0.5))

    def test_never_writes_late_or_twice_or_early(self):
        self.assertIn("Too late", self.refused(at(MONDAY + timedelta(days=1), 15, 31)))
        self.assertIn("already", self.refused(self.tuesday, [forward.Record(MONDAY, "", 1.0)]))
        self.assertIn("not final", self.refused(at(MONDAY, 12)))
        last_week = forward.Recent(made_up(MONDAY - timedelta(days=1)), members_on)
        self.assertIn("No close from this week", self.refused(at(MONDAY, 12), market=last_week))

    def test_a_missing_share_stops_it(self):
        daily = made_up(MONDAY)
        daily["S07"].pop()
        self.assertIn("S07", self.refused(self.tuesday, market=forward.Recent(daily, members_on)))

    def test_friday_deadline_moves_over_the_weekend(self):
        self.assertEqual(forward.deadline(date(2027, 1, 8)), at(date(2027, 1, 11), 15, 30))

    def test_score_counts_only_from_the_day_after_acting(self):
        market = forward.Recent(made_up(), members_on)
        found = forward.score(market, [forward.Record(MONDAY, "", 1.0)])
        after = len([d for d in market.days if d > MONDAY + timedelta(days=1)])
        self.assertEqual(found["calm_size"][0], after)
        self.assertEqual(found["calm_size"], found["hold"])
        self.assertLess(abs(found["half"][1]), abs(found["hold"][1]))

    def test_score_uses_the_recorded_size_and_keeps_it_through_a_missed_week(self):
        market = forward.Recent(made_up(), members_on)
        half = forward.score(market, [forward.Record(MONDAY, "", 0.5)])
        self.assertEqual(half["calm_size"], half["half"])
        self.assertEqual(forward.score(market, [forward.Record(MONDAY, "", 0.0)])["calm_size"][1:], (0.0, 0.0))

    def test_score_matches_the_testers_own_play(self):
        market = forward.Recent(made_up(wild=0.06), members_on)
        wanted = forward.steady.calm_size(market)
        mondays = [d for d in market.days if d >= MONDAY and d.weekday() == 0]
        records = [forward.Record(d, "", wanted[market.days.index(d)]["*"]) for d in mondays]
        start = market.days.index(MONDAY)
        self.assertLess(records[0].part_in, 0.9)  # otherwise this would only test "all in"
        level = 1.0
        tester = forward.steady.play(market, wanted, 2027, 2027)
        for day, gain in tester:
            if day > market.days[start + 1]:
                level *= 1 + gain
        entry = forward.steady.FUND_COST * wanted[start]["*"]  # the forward test pays to get in once
        self.assertAlmostEqual(forward.score(market, records)["calm_size"][1], level - 1, delta=entry + 1e-9)

    def test_nothing_to_score_without_a_record(self):
        self.assertEqual(forward.score(self.market, []), {})

    def test_the_command_writes_once_and_keeps_no_prices(self):
        names = list(forward.read_shares(forward.ROOT / "config" / "nifty50" / "codes.txt").items())
        daily = made_up(MONDAY, names=[name for name, _ in names])
        by_key = {key: daily[name] for name, key in names}

        def fetch(url):
            key = unquote(url.split("/historical-candle/")[1].split("/")[0])
            return json.dumps({"data": {"candles": [[f"{r[0]}T00:00:00+05:30", *r[1:]] for r in by_key[key]]}})

        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as said:
            record = Path(folder) / "record.csv"
            self.assertEqual(forward.main(["check"], fetch, self.tuesday, record), 0)
            self.assertFalse(record.exists())
            self.assertEqual(forward.main([], fetch, self.tuesday, record), 0)
            self.assertEqual(forward.main([], fetch, self.tuesday, record), 1)
            lines = record.read_text().splitlines()
        self.assertEqual(lines[0], "decided,written,part_in")
        self.assertEqual(len(lines), 2)
        self.assertIn("already written down", said.getvalue())


if __name__ == "__main__":
    unittest.main()
