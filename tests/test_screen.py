"""The made-up stories end as they say, and the screen opens."""

import importlib.util
import os
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from gems.demo import STORIES, Demo

SCREEN = Path(__file__).resolve().parents[1] / "src" / "gems" / "screen.py"


def play(story):
    demo = Demo(story)
    while not demo.done:
        demo.step()
    return demo.view()


class Stories(unittest.TestCase):
    def test_every_story_ends_as_it_says(self):
        expected = {
            "Price reaches the target": ("Sold. Why: target.", Decimal("475.20")),
            "Price falls to the stop": ("Sold. Why: stop.", Decimal("-237.60")),
            "Price jumps past the stop": ("Sold. Why: stop.", Decimal("-574.20")),
            "Price never comes down to our buy": ("Nothing was bought. The unfilled buy was cancelled.", None),
            "Time limit runs out": ("Sold. Why: time limit.", Decimal("138.60")),
            "Blocked: price data is old": ("No order was sent.", None),
            "Blocked: the idea is too old": ("No order was sent.", None),
            "Blocked: no expected gain (what the strategy really gives)": ("No order was sent.", None),
        }
        self.assertEqual(set(expected), set(STORIES))
        for story, (status, result) in expected.items():
            with self.subTest(story):
                view = play(story)
                self.assertEqual((view["status"], view["result"]), (status, result))
                self.assertEqual(view["held"], 0)

    def test_each_blocked_story_is_blocked_for_its_own_reason(self):
        for story, words in (
            ("Blocked: price data is old", "stale"),
            ("Blocked: the idea is too old", "seconds old"),
            ("Blocked: no expected gain (what the strategy really gives)", "expected gain"),
        ):
            with self.subTest(story):
                reasons = Demo(story).decision.reasons
                self.assertEqual(len(reasons), 1, reasons)
                self.assertIn(words, reasons[0])

    def test_the_chart_shows_where_the_bot_bought_and_sold(self):
        demo = Demo("Price reaches the target")
        self.assertEqual((demo.chart()["prices"], demo.chart()["fills"]), ([], []))
        while not demo.done:
            demo.step()
        data = demo.chart()
        self.assertEqual(len(data["bars"]), 14)
        self.assertEqual(
            [(f["side"], f["shares"], f["price"], f"{f['time']:%H:%M:%S}") for f in data["fills"]],
            [("Bought", 198, Decimal("100.90"), "10:25:01"),
             ("Sold", 198, Decimal("103.30"), "10:35:05")])
        self.assertEqual(len(data["prices"]), demo.steps_taken)
        self.assertEqual(dict(data["levels"]), {
            "Target": Decimal("103.30"), "Buy at": Decimal("100.90"), "Stop": Decimal("99.70")})

    def test_a_blocked_idea_shows_no_trade(self):
        self.assertEqual(Demo("Blocked: price data is old").chart()["fills"], [])

    def test_an_emergency_sale_appears_on_the_chart(self):
        demo = Demo("Price reaches the target")
        demo.step()
        demo.emergency_stop(sell_everything=True)
        demo.step()
        self.assertEqual([f["side"] for f in demo.chart()["fills"]], ["Bought", "Sold"])

    def test_the_idea_comes_from_the_strategy(self):
        self.assertEqual(Demo("Price reaches the target").idea.strategy, "breakout")


@unittest.skipUnless(importlib.util.find_spec("altair"), "altair is not installed")
class Chart(unittest.TestCase):
    def test_times_are_shown_as_india_clock_time(self):
        from gems.chart import price_chart

        demo = Demo("Price reaches the target")
        demo.step()
        drawn = str(price_chart(demo.chart()).to_dict())
        self.assertIn("2027-01-04T09:15:40Z", drawn)  # first candle
        self.assertIn("2027-01-04T10:25:01Z", drawn)  # the buy
        self.assertIn("Bought 198", drawn)
        self.assertNotIn("Sold", drawn)


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "streamlit is not installed")
class Screen(unittest.TestCase):
    def setUp(self):
        # A throwaway data folder, so tests never touch the real kill switch.
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        patch = mock.patch.dict(os.environ, {"GEMS_DATA_DIR": folder.name})
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_stop_buttons(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(SCREEN), default_timeout=60).run()
        app.button[0].click().run()  # buy is filled
        app.button(key="sell_all").click().run()
        self.assertIn("sell everything", app.error[0].value)
        while not app.button[0].disabled:
            app.button[0].click().run()
        self.assertEqual(app.info[0].value, "Sold. Why: stop everything.")
        self.assertEqual((self.data / "kill_switch.txt").read_text().strip(), "sell everything")

        app.button[1].click().run()  # start again: the switch is still on
        self.assertEqual(app.info[0].value, "No order was sent.")
        self.assertFalse([b for b in app.button if "release" in b.label.lower()])
        self.assertFalse(app.exception)

    def test_click_through_a_trade(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(SCREEN), default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertIn("SAMPLE DATA", app.warning[0].value)
        self.assertIn("waiting", app.info[0].value)

        app.button[0].click().run()
        self.assertEqual(app.info[0].value, "Holding 198 shares.")
        while not app.button[0].disabled:
            app.button[0].click().run()
        self.assertEqual(app.info[0].value, "Sold. Why: target.")

        app.button[1].click().run()  # start again
        self.assertIn("waiting", app.info[0].value)

        app.selectbox[0].select("Blocked: price data is old").run()
        self.assertIn("stale", app.error[0].value)
        self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
