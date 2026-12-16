"""Lets only one collection run at a time on a data folder. It needs nothing installed."""

import contextlib
import sqlite3
from collections.abc import Iterator
from pathlib import Path


@contextlib.contextmanager
def only_one(folder: Path) -> Iterator[bool]:
    """True if this program now holds the folder, False if another one does.

    The lock is let go when the program ends, also if it is stopped or crashes.
    """
    database = sqlite3.connect(Path(folder) / "collect.lock", timeout=0, isolation_level=None)
    try:
        try:
            database.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:  # locked: another program holds it
            held = False
        else:
            held = True
        yield held
    finally:
        database.close()


def collecting(folder: Path) -> bool:
    """Is a collection running on this folder now? Looking creates nothing."""
    if not (Path(folder) / "collect.lock").exists():
        return False
    with only_one(folder) as free:
        return not free
