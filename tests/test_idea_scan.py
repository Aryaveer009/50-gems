"""The strategy ideas in tools/idea_scan.py, on made-up prices only."""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import idea_scan  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402

OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)
QUIET = ("100.00", "100.40", "99.60", "100.00")


def day(*rows, volumes=None):
    volumes = volumes or [1000] * len(rows)
    return [Bar("SAMPLE", OPENING + i * BAR_LENGTH, *map(Decimal, row), volume=volume)
            for i, (row, volume) in enumerate(zip(rows, volumes))]


# A rising day, then one bar that dips to the average price and closes back up.
RISING = [(f"{p}.00", f"{p}.60", f"{p - 1}.80", f"{p}.50") for p in range(100, 113)]
TOUCH = ("112.00", "112.90", "105.00", "112.80")
# A sharp fall, then a close above the fallen bar's high.
FALL = ("99.00", "99.00", "97.00", "97.20")
BOUNCE = ("97.20", "99.50", "97.10", "99.40")
BREAK = ("100.00", "101.00", "99.90", "100.90")


class PullbackTest(unittest.TestCase):
    def test_first_touch_of_the_average_that_closes_up(self):
        idea = idea_scan.vwap_pullback(day(*RISING, TOUCH))
        self.assertEqual(idea.strategy, "vwap_pullback")
        self.assertEqual(idea.buy_price, Decimal("112.80"))
        self.assertTrue(idea.idea_id.startswith("vwap_pullback:SAMPLE:"))

    def test_no_touch_no_idea(self):
        self.assertIsNone(idea_scan.vwap_pullback(day(*RISING, ("112.00", "112.90", "111.90", "112.80"))))


class MorningHighTest(unittest.TestCase):
    def test_first_close_above_on_heavy_trading(self):
        bars = day(*[QUIET] * 12, BREAK, volumes=[1000] * 12 + [2000])
        self.assertEqual(idea_scan.morning_high(bars).strategy, "morning_high")

    def test_ordinary_trading_is_not_enough(self):
        bars = day(*[QUIET] * 12, BREAK, volumes=[1000] * 12 + [1999])
        self.assertIsNone(idea_scan.morning_high(bars))

    def test_only_the_first_time(self):
        bars = day(*[QUIET] * 12, BREAK, ("100.90", "101.50", "100.80", "101.40"),
                   volumes=[1000] * 12 + [3000, 9000])
        self.assertIsNone(idea_scan.morning_high(bars))


class DipBounceTest(unittest.TestCase):
    def test_close_above_the_fallen_bar(self):
        idea = idea_scan.dip_bounce(day(*[QUIET] * 12, FALL, BOUNCE))
        self.assertEqual(idea.strategy, "dip_bounce")

    def test_a_small_dip_is_not_enough(self):
        small = ("99.80", "99.90", "99.40", "99.50")
        self.assertIsNone(idea_scan.dip_bounce(day(*[QUIET] * 12, small, BREAK)))


SHARP_RISE = ("100.00", "103.00", "99.90", "102.90")


class MomentumTest(unittest.TestCase):
    def test_a_strong_rise_counts_once(self):
        bars = day(*[QUIET] * 12, SHARP_RISE)
        self.assertEqual(idea_scan.momentum(bars).strategy, "momentum")
        self.assertIsNone(idea_scan.momentum(day(*[QUIET] * 12, SHARP_RISE, ("102.90", "106.00", "102.80", "105.90"))))

    def test_a_small_rise_is_not_enough(self):
        self.assertIsNone(idea_scan.momentum(day(*[QUIET] * 12, BREAK)))


def shares(count, rows):
    """One share follows `rows`; the others stand still."""
    group = {"SAMPLE": day(*rows)}
    for number in range(count - 1):
        group[f"STILL{number}"] = [replace(bar, symbol=f"STILL{number}") for bar in day(*[QUIET] * len(rows))]
    return group


class RelativeStrengthTest(unittest.TestCase):
    def found(self, group, count=None):
        moves = idea_scan.moves_by_time(group)
        return idea_scan.relative_strength(group["SAMPLE"][:count], moves)

    def test_the_first_time_a_share_leads(self):
        rows = [QUIET] * 12 + [SHARP_RISE]
        self.assertEqual(self.found(shares(6, rows)).strategy, "relative_strength")
        self.assertIsNone(self.found(shares(6, rows + [("102.90", "103.20", "102.80", "103.00")])))

    def test_too_few_shares_to_compare(self):
        self.assertIsNone(self.found(shares(5, [QUIET] * 12 + [SHARP_RISE])))

    def test_later_bars_change_nothing(self):
        rows = [QUIET] * 12 + [SHARP_RISE] + [("102.90", "103.00", "90.00", "90.00")] * 3
        self.assertIsNotNone(self.found(shares(6, rows), 13))


def closing(*closes):
    """A day whose bars close at these prices, each 0.40 above and below."""
    return day(*[(f"{c:.2f}", f"{c + 0.4:.2f}", f"{c - 0.4:.2f}", f"{c:.2f}") for c in closes])


class CrossTest(unittest.TestCase):
    FALL_THEN_RISE = [100 - i * 0.1 for i in range(25)] + [97.6 + i for i in range(1, 6)]

    def test_the_fast_average_passing_the_slow_counts_once(self):
        bars = closing(*self.FALL_THEN_RISE)
        found = [end for end in range(1, len(bars) + 1) if idea_scan.ma_cross(bars[:end])]
        self.assertEqual(len(found), 1, found)
        self.assertEqual(idea_scan.ma_cross(bars[:found[0]]).strategy, "ma_cross")

    def test_a_steady_fall_never_crosses(self):
        bars = closing(*[100 - i * 0.1 for i in range(40)])
        self.assertFalse(any(idea_scan.ma_cross(bars[:end]) for end in range(1, 41)))


class UnusualLowTest(unittest.TestCase):
    def test_a_drop_and_a_return(self):
        closes = [100.0, 100.2] * 12 + [97.0, 99.9]
        self.assertIsNone(idea_scan.zscore_reversion(closing(*closes[:-1])))
        self.assertEqual(idea_scan.zscore_reversion(closing(*closes)).strategy, "zscore_reversion")

    def test_an_ordinary_dip_is_not_enough(self):
        self.assertIsNone(idea_scan.zscore_reversion(closing(*[100.0, 100.2] * 12, 100.0, 100.2)))


class YesterdaysHighTest(unittest.TestCase):
    def test_the_first_close_above_it_counts_once(self):
        level = Decimal("100.60")
        bars = day(*[QUIET] * 12, BREAK)
        self.assertEqual(idea_scan.yesterdays_high(bars, level).strategy, "yesterdays_high")
        again = day(*[QUIET] * 12, BREAK, ("100.90", "102.00", "100.80", "101.90"))
        self.assertIsNone(idea_scan.yesterdays_high(again, level))

    def test_no_level_or_an_open_above_it_gives_nothing(self):
        bars = day(*[QUIET] * 12, BREAK)
        self.assertIsNone(idea_scan.yesterdays_high(bars, None))
        self.assertIsNone(idea_scan.yesterdays_high(bars, Decimal("99.00")))

    def test_only_the_previous_weekday_counts(self):
        whole = day(*[QUIET] * 70)
        monday = OPENING.date()
        self.assertEqual(monday.weekday(), 0)
        friday, thursday = monday - timedelta(days=3), monday - timedelta(days=4)
        self.assertEqual(idea_scan.day_before_high({friday: {"SAMPLE": whole}}, monday, "SAMPLE"), Decimal("100.40"))
        self.assertIsNone(idea_scan.day_before_high({thursday: {"SAMPLE": whole}}, monday, "SAMPLE"))
        self.assertIsNone(idea_scan.day_before_high({friday: {"SAMPLE": whole[:40]}}, monday, "SAMPLE"))


class GapTest(unittest.TestCase):
    def test_a_missing_bar_stops_every_new_idea(self):
        bars = day(*RISING, TOUCH)
        del bars[3]
        self.assertIsNone(idea_scan.vwap_pullback(bars))
        self.assertEqual(len(idea_scan.whole_from_open(bars)), 3)

    def test_a_late_start_is_not_looked_at(self):
        self.assertEqual(idea_scan.whole_from_open(day(*RISING)[1:]), [])


class ScanTest(unittest.TestCase):
    def test_prints_times_and_names_but_no_prices(self):
        with tempfile.TemporaryDirectory() as folder:
            store = BarStore(Path(folder) / "prices.db")
            for bar in day(*RISING, TOUCH):
                store.save(bar)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(idea_scan.main([], Path(folder)), 0)
        self.assertIn("vwap_pullback", out.getvalue())
        self.assertNotIn("112.80", out.getvalue())

    def test_no_file_is_made_when_nothing_was_collected(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            self.assertEqual(idea_scan.main([], Path(folder)), 1)
            self.assertFalse((Path(folder) / "prices.db").exists())


if __name__ == "__main__":
    unittest.main()
