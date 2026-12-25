"""Saves each watched company's yearly results and ratios from Upstox, for the company agent.

    .venv/bin/python tools/company_fetch.py       (fetch, save, show counts)

tools/news_fetch.py runs this too. It only reads, with the same read-only token, and saves to
data/company.db, which git ignores. Each day's answer is kept with the time it was first seen, so a look at
an earlier moment never uses figures that were not saved yet. The figures are for your own use.
"""

import json
import sqlite3
import sys
from collections.abc import Callable, Mapping
from contextlib import closing
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gems import upstox_feed  # noqa: E402
from gems.bars import INDIA  # noqa: E402
from gems.collect_day import read_watch  # noqa: E402
from gems.kill_switch import data_folder  # noqa: E402
from gems.upstox_connect import named_fetch  # noqa: E402
from gems.upstox_prices import PriceError, load_token  # noqa: E402

BASE = "https://api.upstox.com/v2"
SHOWN_RATIOS = ("P/E", "ROE", "ROCE")


def _data(fetch: Callable[[str], str], isin: str, name: str):
    reply = json.loads(fetch(f"{BASE}/fundamentals/{isin}/{name}"))
    if reply["status"] != "success":
        raise ValueError
    return reply["data"]


def facts_for(fetch: Callable[[str], str], isin: str) -> dict:
    """The few figures the agent uses. Anything missing or odd is left out, never guessed."""
    facts: dict = {}
    ratios = {r["name"]: (str(r["company_value"]), str(r["sector_value"]))
              for r in _data(fetch, isin, "key-ratios") if r.get("company_value") not in (None, "")}
    facts["ratios"] = {name: ratios[name] for name in SHOWN_RATIOS if name in ratios}
    lines = {c["category"]: c["history"] for c in _data(fetch, isin, "income-statement")["income_statement"]}
    for category, label in (("revenue", "revenue"), ("net_profit", "profit")):
        history = lines.get(category) or []  # newest first
        if len(history) >= 2 and history[0]["value"] is not None and history[1]["value"] is not None:
            facts["period"] = str(history[0]["period"])
            facts[f"{label}_change"] = str(history[0].get("change") or "")
            facts[f"{label}_rose"] = history[0]["value"] > history[1]["value"]
    latest = (_data(fetch, isin, "balance-sheet")["history"] or [{}])[0]
    owns, owes = latest.get("total_asset"), latest.get("total_liability")
    if owns and owes is not None and owns > 0:
        facts["owes_percent"] = round(owes * 100 / owns)
    return facts


def update(folder: Path, fetch: Callable[[str], str] | None = None,
           clock: Callable[[], datetime] = lambda: datetime.now(INDIA)) -> list[str]:
    """Fetches every watched company. One failing does not stop the others."""
    try:
        names: Mapping[str, str] = upstox_feed.parse_shares(read_watch(folder / "watch.txt"))
        fetch = fetch or named_fetch(load_token(), base_url=BASE)
    except (OSError, ValueError, PriceError) as error:
        return [f"  not fetched: {error}"]
    saved, failed = 0, []
    for key, share in names.items():
        try:
            facts = facts_for(fetch, key.split("|")[1])
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, PriceError):
            failed.append(share)
            continue
        now = clock()
        with closing(sqlite3.connect(folder / "company.db")) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS facts (symbol TEXT, day TEXT, seen_at TEXT, body TEXT, "
                       "PRIMARY KEY (symbol, day))")
            db.execute("INSERT OR IGNORE INTO facts VALUES (?, ?, ?, ?)",
                       (share, now.date().isoformat(), now.isoformat(), json.dumps(facts)))
        saved += 1
    lines = [f"  saved for {saved} of {len(names)} companies"]
    if failed:
        lines.append(f"  could not be read: {', '.join(failed)}")
    return lines


def read(path: Path, at: datetime) -> dict[str, dict]:
    """For each share, the newest figures that had been saved by `at`. Looking creates nothing."""
    if not path.exists():
        return {}
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'facts'").fetchone():
            return {}
        rows = db.execute("SELECT symbol, seen_at, body FROM facts ORDER BY rowid").fetchall()
    return {share: json.loads(body) for share, seen, body in rows if datetime.fromisoformat(seen) <= at}


if __name__ == "__main__":
    print("Company figures:")
    print("\n".join(update(data_folder())))
