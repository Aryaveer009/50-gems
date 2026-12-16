"""Keeps collected bars in an SQLite file. Git ignores it: price data is never shared."""

import sqlite3
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from gems.bars import INDIA, Bar


class BarStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._run("CREATE TABLE IF NOT EXISTS bars (symbol TEXT, start TEXT, open TEXT, high TEXT,"
                  " low TEXT, close TEXT, volume INTEGER, PRIMARY KEY (symbol, start))")

    def _run(self, sql: str, values: tuple = ()) -> list:
        with closing(sqlite3.connect(self.path)) as database:
            with database:
                return database.execute(sql, values).fetchall()

    def save(self, bar: Bar) -> None:
        """The first copy of a bar is kept. It is never overwritten."""
        self._run("INSERT OR IGNORE INTO bars VALUES (?, ?, ?, ?, ?, ?, ?)", (
            bar.symbol, bar.start.astimezone(INDIA).isoformat(), str(bar.open), str(bar.high),
            str(bar.low), str(bar.close), bar.volume))

    def symbols(self) -> list[str]:
        """Every share with at least one saved bar, in name order."""
        return [row[0] for row in self._run("SELECT DISTINCT symbol FROM bars ORDER BY 1")]

    def days(self) -> list[date]:
        """Every day with at least one saved bar, oldest first."""
        rows = self._run("SELECT DISTINCT substr(start, 1, 10) FROM bars ORDER BY 1")
        return [date.fromisoformat(row[0]) for row in rows]

    def day(self, symbol: str, day: date) -> list[Bar]:
        """One share's bars for one day in India, oldest first."""
        rows = self._run(
            "SELECT symbol, start, open, high, low, close, volume FROM bars"
            " WHERE symbol = ? AND start LIKE ? ORDER BY start", (symbol, f"{day.isoformat()}%"))
        return [
            Bar(row[0], datetime.fromisoformat(row[1]), *map(Decimal, row[2:6]), row[6])
            for row in rows
        ]
