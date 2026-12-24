"""The page in tools/dashboard.py opens, on made-up data only."""

import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

from gems.bar_store import BarStore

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


if __name__ == "__main__":
    unittest.main()
