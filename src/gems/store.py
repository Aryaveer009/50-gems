"""Saves what order handling needs to remember, in one SQLite file.

If the file is damaged, loading raises, so nothing starts trading on a guess.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._run("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        self._run("CREATE TABLE IF NOT EXISTS finished_trades"
                  " (idea_id TEXT PRIMARY KEY, body TEXT NOT NULL)")

    def _run(self, sql: str, values: tuple = ()) -> list:
        with closing(sqlite3.connect(self.path)) as database:
            with database:  # all or nothing: a crash never leaves half a save
                return database.execute(sql, values).fetchall()

    def save(self, state: dict) -> None:
        self._run("INSERT OR REPLACE INTO state (id, body) VALUES (1, ?)", (json.dumps(state),))

    def load(self) -> dict | None:
        rows = self._run("SELECT body FROM state WHERE id = 1")
        return json.loads(rows[0][0]) if rows else None

    def record_trade(self, trade: dict) -> None:
        """Kept for good. The first copy stays, so a restart cannot count a trade twice."""
        self._run("INSERT OR IGNORE INTO finished_trades (idea_id, body) VALUES (?, ?)",
                  (trade["idea_id"], json.dumps(trade)))

    def finished_trades(self) -> list[dict]:
        """Oldest first."""
        rows = self._run("SELECT body FROM finished_trades ORDER BY rowid")
        return [json.loads(row[0]) for row in rows]
