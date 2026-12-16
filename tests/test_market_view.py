"""The Market page: collected prices on the screen. Every price here is made up."""

import importlib.util
import os
import tempfile
import unittest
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


class Drawing(unittest.TestCase):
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
        app.radio[0].set_value("Market").run()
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
        self.assertEqual(app.selectbox[0].options, ["SAMPLE"])


if __name__ == "__main__":
    unittest.main()
