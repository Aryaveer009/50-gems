"""tools/control_room.py, on made-up prices and headlines only."""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import control_room  # noqa: E402
import news_fetch  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402
from gems.store import Store  # noqa: E402

OPENING = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)


def bars(count, price="4321.55"):
    price = Decimal(price)
    return [Bar("SAMPLE", OPENING + i * BAR_LENGTH, price, price, price, price, volume=1000) for i in range(count)]


class ControlRoom(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        (self.folder / "watch.txt").write_text("# made up\nSAMPLE=NSE_EQ|X\n", encoding="utf-8")
        self.store = BarStore(self.folder / "prices.db")

    def save(self, rows):
        for bar in rows:
            self.store.save(bar)

    def test_it_counts_missing_bars(self):
        self.save(bars(3))
        lines = control_room.collection(self.folder, OPENING + 5 * BAR_LENGTH + timedelta(minutes=1))
        self.assertIn("MISSING: SAMPLE 2", lines[0])
        lines = control_room.collection(self.folder, OPENING + 3 * BAR_LENGTH + timedelta(minutes=1))
        self.assertIn("None missing", lines[0])

    def test_the_brief_holds_no_price_and_no_headline(self):
        self.save(bars(20))
        row = ("https://example.com/x", "SAMPLE", "Made-up headline wording", "", OPENING.isoformat())
        news_fetch.save(self.folder / "news.db", [row], OPENING)
        now = OPENING + 20 * BAR_LENGTH + timedelta(minutes=1)
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(control_room.main([], self.folder, lambda: now), 0)
        text = out.getvalue()
        self.assertNotIn("4321", text)
        self.assertNotIn("Made-up headline", text)
        for name in ("1 News", "5 Signals", "10 Journal", "DECISIONS", "PRACTICE TRADING"):
            self.assertIn(name, text)
        self.assertEqual((self.folder / "brief-2027-01-04.txt").read_text(encoding="utf-8"), text)

    def test_practice_trades_are_shown_without_prices(self):
        Store(self.folder / "practice.db").record_trade(
            {"idea_id": "1", "day": "2027-01-04", "symbol": "SAMPLE", "strategy": "breakout", "shares": 2,
             "bought": "8643.10", "sold": "8700.00", "exit_reason": "target", "r_after_costs": "0.500"})
        trades = control_room.practice_trades(self.folder)
        self.assertEqual(trades[0]["share"], "SAMPLE")
        self.assertNotIn("8643", str(trades))

    def test_looking_at_an_empty_folder_creates_nothing(self):
        with tempfile.TemporaryDirectory() as empty:
            folder = Path(empty)
            control_room.collection(folder, OPENING)
            control_room.news(folder, OPENING)
            control_room.practice(folder)
            control_room.team(folder, OPENING)
            self.assertEqual(os.listdir(folder), [])

    def test_it_reads_the_strategy_list(self):
        registry = self.folder / "registry.md"
        registry.write_text("| Name | Candles | Code | Where it stands | Versions tried |\n|---|---|---|---|---|\n"
                            "| `made_up` | 5 min | none | **Failed** a look | 1 |\n", encoding="utf-8")
        self.assertEqual(control_room.research(registry)[0]["where it stands"], "Failed a look")


if __name__ == "__main__":
    unittest.main()
