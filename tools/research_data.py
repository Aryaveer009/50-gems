"""The downloaded history as research may see it: 2022 and 2023 only.

The download holds the judged years too (2024 to 2026). Anything that compares or designs strategies
must read through this file, so those years stay unseen (docs/history-test-rules.md). The history test
itself does not use it.

    .venv/bin/python tools/research_data.py data/history-YYYY-MM-DD.db    (says what research can see)

Upstox prices are for private use: never share the file or what is read from it.
"""

import sqlite3
import sys
from collections.abc import Sequence
from contextlib import closing
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import Bar  # noqa: E402
from gems.run_history_test import LISTS, load_days, read_members  # noqa: E402

LEARN_FIRST, LEARN_LAST = date(2022, 1, 1), date(2023, 12, 31)


class LearningStore:
    """A saved history that answers only for the learning years."""

    def __init__(self, path: Path):
        path = Path(path)
        if not path.is_file():
            raise ValueError(f"there is no saved history at {path}")
        self._store = BarStore(path)

    def symbols(self) -> list[str]:
        """Shares with at least one bar in the learning years. A later share is not even named."""
        with closing(sqlite3.connect(self._store.path)) as database:
            rows = database.execute(
                "SELECT DISTINCT symbol FROM bars WHERE substr(start, 1, 10) BETWEEN ? AND ? ORDER BY 1",
                (LEARN_FIRST.isoformat(), LEARN_LAST.isoformat())).fetchall()
        return [row[0] for row in rows]

    def days(self) -> list[date]:
        return [day for day in self._store.days() if LEARN_FIRST <= day <= LEARN_LAST]

    def day(self, symbol: str, day: date) -> list[Bar]:
        """One share's bars for one learning day. Asking for any other day is an error, not an empty answer."""
        if not LEARN_FIRST <= day <= LEARN_LAST:
            raise ValueError(f"research may only read {LEARN_FIRST} to {LEARN_LAST}, not {day}")
        return self._store.day(symbol, day)


def learning_days(path: Path, members_on=None) -> dict[date, dict[str, list[Bar]]]:
    """{day: {share: bars}} for the learning years, left out by the same rules as the history test."""
    members_on = members_on or read_members(LISTS / "members.txt")
    return load_days(LearningStore(path), members_on)[0]


def main(arguments: Sequence[str]) -> int:
    if len(arguments) != 1:
        print("Use: research_data.py data/history-YYYY-MM-DD.db")
        return 2
    try:
        days = learning_days(Path(arguments[0]))
    except ValueError as error:
        print(error)
        return 2
    if not days:
        print("No complete learning days in this file.")
        return 1
    print(f"Research can see {len(days)} days, {min(days)} to {max(days)}, "
          f"{sum(len(shares) for shares in days.values())} share-days. 2024 onwards stays unseen.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
