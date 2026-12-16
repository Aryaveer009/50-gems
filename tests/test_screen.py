"""The made-up stories end as they say, and the screen opens."""

import importlib.util
import os
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest import mock

from gems.chart import LIBRARY, TRADE, chart_payload, price_chart
from gems.demo import STORIES, Demo

SCREEN = Path(__file__).resolve().parents[1] / "src" / "gems" / "screen.py"


def wall(clock):
    """The number the chart uses for a clock time on the made-up day."""
    return int(datetime.fromisoformat(f"2027-01-04T{clock}:00+00:00").timestamp())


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

    def test_the_figures_beside_the_chart(self):
        view = Demo("Price reaches the target").view()
        self.assertEqual((view["shares"], view["at_risk"], view["could_gain"]),
                         (198, Decimal("237.60"), Decimal("475.20")))
        self.assertEqual(view["reward_to_risk"], 2)
        self.assertEqual(view["stage"], "Waiting to fill")
        self.assertEqual(view["ticker"]["open"], Decimal("100.00"))

    def test_the_stage_and_the_story_of_what_happened(self):
        for story, stage, last_words in (
            ("Price reaches the target", "Closed", "Why: target."),
            ("Price never comes down to our buy", "Not filled", "cancelled."),
            ("Blocked: price data is old", "Blocked", "no order was sent."),
        ):
            with self.subTest(story):
                demo = Demo(story)
                demo.run_to_end()
                view = demo.view()
                self.assertEqual(view["stage"], stage)
                self.assertTrue(view["events"][-1][1].endswith(last_words), view["events"])
        self.assertEqual(Demo("Blocked: price data is old").view()["at_risk"], 0)

    def test_the_idea_comes_from_the_strategy(self):
        self.assertEqual(Demo("Price reaches the target").idea.strategy, "breakout")


class Chart(unittest.TestCase):
    def test_times_are_shown_as_india_clock_time(self):
        demo = Demo("Price reaches the target")
        demo.step()
        drawn = chart_payload(demo.chart())
        self.assertEqual(drawn["candles"][0]["time"], wall("09:15"))
        self.assertEqual(drawn["markers"], [{"time": wall("10:25"), "color": TRADE, "position": "belowBar",
                                             "shape": "arrowUp", "text": "Bought 198"}])

    def test_prices_after_the_idea_build_their_own_candles(self):
        demo = Demo("Price reaches the target")
        demo.run_to_end()
        drawn = chart_payload(demo.chart())
        after = [c for c in drawn["candles"] if c["time"] >= wall("10:25") and "open" in c]
        self.assertEqual([(c["time"], c["open"], c["close"]) for c in after],
                         [(wall("10:25"), 100.9, 100.9), (wall("10:30"), 102.1, 102.1),
                          (wall("10:35"), 103.3, 103.3)])
        self.assertEqual([m["text"] for m in drawn["markers"]], ["Bought 198", "Sold 198"])
        self.assertEqual(drawn["markers"][1]["time"], wall("10:35"))
        times = [c["time"] for c in drawn["candles"]]
        self.assertEqual(times, sorted(set(times)))  # the chart refuses repeats and wrong order

    def test_a_line_traces_the_price_after_the_idea(self):
        demo = Demo("Price reaches the target")
        self.assertEqual(chart_payload(demo.chart())["path"], [])  # nothing has happened yet
        demo.run_to_end()
        self.assertEqual(chart_payload(demo.chart())["path"], [
            {"time": wall(clock), "value": value}
            for clock, value in (("10:20", 100.9), ("10:25", 100.9), ("10:30", 102.1), ("10:35", 103.3))])

    def test_a_candle_that_did_not_move_is_grey(self):
        candles = chart_payload(Demo("Price reaches the target").chart())["candles"]
        flat = [c for c in candles if "open" in c and c["close"] == c["open"]]
        self.assertTrue(flat)
        self.assertTrue(all(c["color"] == c["wickColor"] == "#898781" for c in flat))
        self.assertFalse(any("color" in c for c in candles if "open" in c and c not in flat))

    def test_the_gain_and_risk_areas_start_at_the_idea(self):
        drawn = chart_payload(Demo("Price reaches the target").chart())
        self.assertEqual((drawn["buy"], drawn["gain"][0]), (100.9, {"time": wall("10:25"), "value": 103.3}))
        self.assertEqual(drawn["risk"][0], {"time": wall("10:25"), "value": 99.7})
        self.assertEqual([(line["title"], line["price"]) for line in drawn["lines"]],
                         [("Target", 103.3), ("Buy", 100.9), ("Stop", 99.7)])
        self.assertGreater(drawn["gain"][-1]["time"], wall("10:35"))  # room after the story

    def test_the_page_carries_its_own_library_and_keeps_the_credit(self):
        page = price_chart(Demo("Price reaches the target").chart())
        self.assertIn("TradingView Lightweight Charts", page)
        self.assertIn("attributionLogo: true", page)
        self.assertNotIn("<script src", page)  # nothing is fetched from the internet
        for name in ("LICENSE", "NOTICE"):
            self.assertTrue((LIBRARY.parent / name).is_file(), name)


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
        app.button(key="next").click().run()  # buy is filled
        app.button(key="sell_all").click().run()
        self.assertIn("sell everything", app.error[0].value)
        while not app.button(key="next").disabled:
            app.button(key="next").click().run()
        self.assertEqual(app.info[0].value, "Sold. Why: stop everything.")
        self.assertEqual((self.data / "kill_switch.txt").read_text().strip(), "sell everything")

        app.button(key="again").click().run()  # start again: the switch is still on
        self.assertEqual(app.info[0].value, "No order was sent.")
        self.assertFalse([b for b in app.button if "release" in b.label.lower()])
        self.assertFalse(app.exception)

    def test_click_through_a_trade(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(SCREEN), default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertIn("SAMPLE DATA", app.warning[0].value)
        self.assertIn("waiting", app.info[0].value)

        app.button(key="next").click().run()
        self.assertEqual(app.info[0].value, "Holding 198 shares.")
        while not app.button(key="next").disabled:
            app.button(key="next").click().run()
        self.assertEqual(app.info[0].value, "Sold. Why: target.")

        app.button(key="again").click().run()  # start again
        self.assertIn("waiting", app.info[0].value)

        app.button(key="end").click().run()
        self.assertEqual(app.info[0].value, "Sold. Why: target.")

        app.selectbox[0].select("Blocked: price data is old").run()
        self.assertIn("stale", app.error[0].value)
        self.assertFalse(app.exception)

        app.selectbox[0].select("Price falls to the stop").run()
        app.button(key="next").click().run()
        app.radio(key="page").set_value("Market").run()
        app.radio(key="page").set_value("Practice").run()
        self.assertEqual((app.selectbox[0].value, app.info[0].value),
                         ("Price falls to the stop", "Holding 198 shares."))


if __name__ == "__main__":
    unittest.main()
