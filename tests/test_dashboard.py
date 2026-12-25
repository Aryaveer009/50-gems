"""The page in tools/dashboard.py opens, on made-up data only."""

import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

from gems.bar_store import BarStore
from gems.store import Store

from tests.test_history_test import session

PAGE = str(Path(__file__).resolve().parents[1] / "tools" / "dashboard.py")


class Dashboard(unittest.TestCase):
    def open_page(self, folder):
        with mock.patch.dict(os.environ, {"GEMS_DATA_DIR": folder}):
            app = AppTest.from_file(PAGE, default_timeout=30).run()
        self.assertEqual(list(app.exception), [])
        return app

    def test_it_opens_with_nothing_saved_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.open_page(folder)
            self.assertIn("Practice only", app.warning[0].value)
            self.assertEqual(os.listdir(folder), [])

    def test_it_shows_a_saved_day(self):
        with tempfile.TemporaryDirectory() as folder:
            store = BarStore(Path(folder) / "prices.db")
            for bar in session(date(2027, 1, 4)):
                store.save(bar)
            app = self.open_page(folder)
            self.assertGreaterEqual(len(app.dataframe), 1)
            self.assertFalse((Path(folder) / "journal.db").exists())


    def test_the_stop_button_turns_the_stop_on_and_offers_no_release(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.open_page(folder)
            switch = Path(folder) / "kill_switch.txt"
            self.assertFalse(switch.exists())
            with mock.patch.dict(os.environ, {"GEMS_DATA_DIR": folder}):
                app.button[0].click().run()
            self.assertEqual(switch.read_text(encoding="utf-8").strip(), "sell everything")
            self.assertIn("EMERGENCY STOP IS ON", app.error[0].value)
            self.assertEqual([b.label for b in app.button], [])

    def test_it_charts_recorded_practice_trades(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / "practice.db")
            for number, result in enumerate(("2.0", "-1.0")):
                store.record_trade({"idea_id": str(number), "r_after_costs": result})
            app = self.open_page(folder)
            self.assertEqual([(m.label, m.value) for m in app.metric], [("Biggest drop", "1.0 R")])


if __name__ == "__main__":
    unittest.main()
