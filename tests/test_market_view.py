"""The Market page: collected prices on the screen. Every price here is made up."""

import importlib.util
import os
import tempfile
import unittest
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest import mock

from gems import market_view
from gems.bar_store import BarStore
from gems.bars import Bar
from gems.chart import market_chart, market_payload
from gems.risk_limits import load_limits
from tests.test_risk_engine import at

SCREEN = Path(__file__).resolve().parents[1] / "src" / "gems" / "screen.py"
LIMITS = load_limits()


def bar(clock, close="101.00", symbol="SAMPLE", day="2027-01-04"):
    return Bar(symbol, at(f"{day}T{clock}:00+05:30"), Decimal("100.00"), Decimal("104.00"),
               Decimal("99.00"), Decimal(close), 5)


class Saved(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def save(self, *bars):
        store = BarStore(self.folder / "prices.db")
        for one in bars:
            store.save(one)


class Figures(Saved):
    def test_nothing_collected_yet(self):
        self.assertIsNone(market_view.collected(self.folder))
        self.assertFalse((self.folder / "prices.db").exists())  # looking does not create it

    def test_the_shares_and_days_that_were_collected(self):
        self.save(bar("09:15"), bar("09:15", symbol="OTHER"), bar("09:15", day="2027-01-05"))
        found = market_view.collected(self.folder)
        self.assertEqual(found.symbols, ["OTHER", "SAMPLE"])
        self.assertEqual([f"{d}" for d in found.days("SAMPLE")], ["2027-01-05", "2027-01-04"])

    def test_the_days_figures(self):
        self.save(bar("09:15", "101.00"), bar("09:20", "103.00"))
        day = market_view.collected(self.folder).day("SAMPLE", at("2027-01-04T10:00:00+05:30").date(), LIMITS)
        self.assertEqual((day.last, day.change, day.change_pct, day.high, day.low),
                         (Decimal("103.00"), Decimal("3.00"), Decimal("3"), Decimal("104.00"),
                          Decimal("99.00")))
        self.assertEqual((day.expected, day.missing, f"{day.until:%H:%M}"), (70, 68, "09:25"))

    def test_clean_days_need_every_share(self):
        from gems.collection_report import expected_starts

        for start in expected_starts(at("2027-01-04T10:00:00+05:30").date(), LIMITS):
            self.save(Bar("SAMPLE", start, *[Decimal(100)] * 4, volume=1))
        found = market_view.collected(self.folder)
        self.assertEqual(found.clean_days(["SAMPLE"], LIMITS), 1)
        self.save(bar("09:15", symbol="OTHER"))
        self.assertEqual(market_view.collected(self.folder).clean_days(["SAMPLE", "OTHER"], LIMITS), 0)


def slots(*clocks):
    return [at(f"2027-01-04T{clock}:00+05:30") for clock in clocks]


class Longer(unittest.TestCase):
    """Longer candles are added up from saved 5-minute bars. A hole is never filled."""

    def shaped(self, clock, open_, high, low, close):
        return Bar("SAMPLE", slots(clock)[0], *map(Decimal, (open_, high, low, close)), volume=1)

    def test_three_bars_make_one_15_minute_candle(self):
        bars = [self.shaped("09:15", "100", "103", "99", "101"),
                self.shaped("09:20", "101", "108", "100", "107"),
                self.shaped("09:25", "107", "107", "95", "96")]
        candles, times = market_view.combine(bars, slots("09:15", "09:20", "09:25"), 15)
        self.assertEqual([(f"{c.start:%H:%M}", c.open, c.high, c.low, c.close, c.volume) for c in candles],
                         [("09:15", 100, 108, 95, 96, 3)])
        self.assertEqual(times, slots("09:15"))

    def test_a_candle_with_a_bar_missing_inside_is_left_out(self):
        bars = [bar("09:15"), bar("09:25"), bar("09:30"), bar("09:35"), bar("09:40")]
        wanted = slots("09:15", "09:20", "09:25", "09:30", "09:35", "09:40")
        candles, times = market_view.combine(bars, wanted, 15)
        self.assertEqual([f"{c.start:%H:%M}" for c in candles], ["09:30"])
        self.assertEqual(times, slots("09:15", "09:30"))  # the gap keeps its place

    def test_the_newest_candle_may_still_be_building(self):
        bars = [bar("09:15"), bar("09:20"), bar("09:25"), bar("09:30", close="103.00")]
        candles, _ = market_view.combine(bars, slots("09:15", "09:20", "09:25", "09:30"), 15)
        self.assertEqual([(f"{c.start:%H:%M}", c.close) for c in candles],
                         [("09:15", Decimal("101.00")), ("09:30", Decimal("103.00"))])

    def test_hours_are_counted_from_the_open(self):
        bars = [bar(f"{h:02}:{m:02}") for h, m in ((9, 15), (10, 10), (10, 15))]
        wanted = [bars[0].start + timedelta(minutes=5 * i) for i in range(13)]
        _, times = market_view.combine(bars, wanted, 60)
        self.assertEqual([f"{t:%H:%M}" for t in times], ["09:15", "10:15"])

    def test_five_minutes_changes_nothing(self):
        bars, wanted = [bar("09:15"), bar("09:25")], slots("09:15", "09:20", "09:25")
        self.assertEqual(market_view.combine(bars, wanted, 5), (bars, wanted))

    def test_an_average_needs_every_candle_before_it(self):
        closes = ["100.00", "101.00", "102.00", None, "103.00", "104.00", "105.00"]
        times = slots("09:15", "09:20", "09:25", "09:30", "09:35", "09:40", "09:45")
        candles = [self.shaped(f"{t:%H:%M}", c, c, c, c) for t, c in zip(times, closes) if c]
        points = market_view.average(candles, times, 3)
        self.assertEqual([(f"{t:%H:%M}", value) for t, value in points],
                         [("09:25", Decimal(101)), ("09:45", Decimal(104))])


class Drawing(unittest.TestCase):
    def test_average_lines_are_drawn_and_named(self):
        drawn = market_payload("SAMPLE", [bar("09:15")], [], minutes=15,
                               lines=[("MA 9", [(slots("09:15")[0], Decimal("101.5"))])])
        self.assertEqual(drawn["label"], "SAMPLE  15 min")
        self.assertEqual(drawn["overlays"][0]["name"], "MA 9")
        self.assertEqual(drawn["overlays"][0]["points"][0]["value"], 101.5)

    def test_a_missing_bar_is_left_empty_never_filled_in(self):
        from gems.chart import clock_seconds

        times = [at(f"2027-01-04T09:{m}:00+05:30") for m in ("15", "20", "25")]
        drawn = market_payload("SAMPLE", [bar("09:15"), bar("09:25")], times)
        self.assertEqual([c["time"] for c in drawn["candles"]], [clock_seconds(t) for t in times])
        self.assertNotIn("open", drawn["candles"][1])
        self.assertEqual((drawn["lines"], drawn["markers"], drawn["gain"], drawn["path"]), ([], [], [], []))
        self.assertEqual(drawn["label"], "SAMPLE  5 min")

    def test_the_page_is_self_contained(self):
        page = market_chart("SAMPLE", [bar("09:15")], [])
        self.assertIn("attributionLogo: true", page)
        self.assertNotIn("<script src", page)


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "streamlit is not installed")
class Page(Saved):
    def open_market(self):
        from streamlit.testing.v1 import AppTest

        patch = mock.patch.dict(os.environ, {"GEMS_DATA_DIR": str(self.folder)})
        patch.start()
        self.addCleanup(patch.stop)
        app = AppTest.from_file(str(SCREEN), default_timeout=60).run()
        app.radio(key="page").set_value("Market").run()
        self.assertFalse(app.exception)
        return app

    def test_an_empty_page_says_how_to_start(self):
        app = self.open_market()
        self.assertIn("No prices collected yet", app.info[0].value)
        self.assertFalse(app.warning)  # the made-up data notice belongs to practice only

    def test_collected_prices_are_shown_and_marked_private(self):
        self.save(bar("09:15"), bar("09:20"))
        app = self.open_market()
        self.assertIn("private use", app.caption[0].value)
        self.assertEqual(app.selectbox[0].options, [f"{at('2027-01-04T10:00:00+05:30'):%a %d %b %Y}"])
        watch = app.radio(key="share")
        self.assertEqual(len(watch.options), 1)
        self.assertIn("SAMPLE", watch.options[0])
        self.assertIn("101.00", watch.options[0])
        app.radio(key="frame").set_value("15 min").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("SAMPLE · 15 min" in m.value for m in app.markdown))

    def test_clean_days_are_counted_for_the_watch_list(self):
        from gems.collection_report import expected_starts

        for day, symbols in (("2027-01-04", ("SAMPLE", "GONE")), ("2027-01-05", ("SAMPLE",))):
            for start in expected_starts(at(f"{day}T10:00:00+05:30").date(), LIMITS):
                self.save(*[Bar(s, start, *[Decimal(100)] * 4, volume=1) for s in symbols])
        (self.folder / "watch.txt").write_text("SAMPLE=NSE_EQ|MADEUP000001\n", encoding="utf-8")
        app = self.open_market()
        self.assertTrue(any("2 of 10" in m.value for m in app.markdown))

    def test_an_older_day_stays_chosen_when_a_new_day_starts(self):
        self.save(bar("09:15"), bar("09:15", day="2027-01-05"))
        app = self.open_market()
        app.selectbox[0].select_index(1).run()
        self.save(bar("09:15", day="2027-01-06"))
        app.run()
        self.assertEqual(f"{app.selectbox[0].value}", "2027-01-04")
        app.selectbox[0].select_index(0).run()  # back on the newest: it follows again
        self.save(bar("09:15", day="2027-01-07"))
        app.run()
        self.assertEqual(f"{app.selectbox[0].value}", "2027-01-07")

    def test_it_says_when_there_are_too_few_candles_for_an_average(self):
        self.save(bar("09:15"), bar("09:20"))
        app = self.open_market()
        app.radio(key="frame").set_value("1 hour").run()
        self.assertTrue(any("No moving averages here" in c.value for c in app.caption))


if __name__ == "__main__":
    unittest.main()
