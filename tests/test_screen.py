"""The made-up stories end as they say, and the screen opens."""

import importlib.util
import unittest
from decimal import Decimal
from pathlib import Path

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
            "Price reaches the target": ("Sold. Why: target.", Decimal(498)),
            "Price falls to the stop": ("Sold. Why: stop.", Decimal(-249)),
            "Price jumps past the stop": ("Sold. Why: stop.", Decimal(-498)),
            "Price never comes down to our buy": ("Nothing was bought. The unfilled buy was cancelled.", None),
            "Time limit runs out": ("Sold. Why: time limit.", Decimal(166)),
            "Blocked: price data is old": ("No order was sent.", None),
        }
        self.assertEqual(set(expected), set(STORIES))
        for story, (status, result) in expected.items():
            with self.subTest(story):
                view = play(story)
                self.assertEqual((view["status"], view["result"]), (status, result))
                self.assertEqual(view["held"], 0)


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "streamlit is not installed")
class Screen(unittest.TestCase):
    def test_click_through_a_trade(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(SCREEN), default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertIn("SAMPLE DATA", app.warning[0].value)
        self.assertIn("waiting", app.info[0].value)

        app.button[0].click().run()
        self.assertEqual(app.info[0].value, "Holding 166 shares.")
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
