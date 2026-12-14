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

    def _run(self, sql: str, values: tuple = ()):
        with closing(sqlite3.connect(self.path)) as database:
            with database:  # all or nothing: a crash never leaves half a save
                return database.execute(sql, values).fetchone()

    def save(self, state: dict) -> None:
        self._run("INSERT OR REPLACE INTO state (id, body) VALUES (1, ?)", (json.dumps(state),))

    def load(self) -> dict | None:
        row = self._run("SELECT body FROM state WHERE id = 1")
        return None if row is None else json.loads(row[0])
