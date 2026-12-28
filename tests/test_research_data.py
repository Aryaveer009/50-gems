import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from decimal import Decimal
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import research_data  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import Bar  # noqa: E402
from gems.upstox_prices import required_starts  # noqa: E402

FIRST, LAST = date(2022, 1, 3), date(2023, 12, 29)
BEFORE, AFTER = date(2021, 12, 31), date(2024, 1, 1)


def members(day):
    return {"OLD", "NEW"}


class ResearchDataTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "history.db"
        store = BarStore(self.path)
        for symbol, day in [("OLD", BEFORE), ("OLD", FIRST), ("OLD", LAST), ("OLD", AFTER), ("NEW", AFTER)]:
            for start in required_starts(day):
                price = Decimal(100)
                store.save(Bar(symbol, start, price, price, price, price, 1))

    def test_only_the_learning_days_are_listed(self):
        self.assertEqual(research_data.LearningStore(self.path).days(), [FIRST, LAST])

    def test_a_share_seen_only_later_is_not_named(self):
        self.assertEqual(research_data.LearningStore(self.path).symbols(), ["OLD"])

    def test_asking_for_a_judged_or_earlier_day_is_refused(self):
        store = research_data.LearningStore(self.path)
        for day in (BEFORE, AFTER):
            with self.assertRaises(ValueError):
                store.day("OLD", day)
        self.assertEqual(len(store.day("OLD", LAST)), len(required_starts(LAST)))

    def test_loading_gives_nothing_outside_the_learning_years(self):
        days = research_data.learning_days(self.path, members)
        self.assertEqual(sorted(days), [FIRST, LAST])
        self.assertEqual([sorted(shares) for shares in days.values()], [["OLD"], ["OLD"]])

    def test_a_missing_file_is_refused_and_not_created(self):
        missing = self.path.with_name("nothing.db")
        with redirect_stdout(StringIO()):
            self.assertEqual(research_data.main([str(missing)]), 2)
        self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
