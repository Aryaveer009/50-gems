"""Saves Upstox's news about the watched shares. Upstox keeps only 7 days, so run it daily.

    .venv/bin/python tools/news_fetch.py           (fetch, save, show counts)
    .venv/bin/python tools/news_fetch.py --show    (also print the headlines, newest first)

It only reads, with the same read-only token as the price collector, and saves to data/news.db,
which git ignores. The headlines are for your own use: do not put them on GitHub or pass them on.
It does not judge whether news is good or bad yet.

A real run also saves public notices (tools/gov_news.py) and company figures (tools/company_fetch.py).
"""

import json
import sqlite3
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gems import upstox_feed  # noqa: E402
from gems.bars import INDIA  # noqa: E402
from gems.collect_day import read_watch  # noqa: E402
from gems.kill_switch import data_folder  # noqa: E402
from gems.upstox_connect import named_fetch  # noqa: E402
from gems.upstox_prices import PriceError, load_token  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company_fetch  # noqa: E402
import gov_news  # noqa: E402

BASE = "https://api.upstox.com/v2"
PER_CALL = 30  # Upstox's limit on shares in one request
MOST_PAGES = 100  # and on pages


def parse_page(text: str, names: Mapping[str, str]) -> tuple[list[tuple], int, int]:
    """One reply: rows (link, share, headline, summary, published), items skipped, pages in all."""
    try:
        reply = json.loads(text)
        data = reply["data"]
        pages = int(reply["metadata"]["page"]["total_pages"])
        items = [(names[key], item) for key, found in data.items() if key in names for item in found]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise PriceError("Upstox's news reply was not in the expected form") from None
    rows, skipped = [], 0
    for share, item in items:
        try:
            link, heading = item["article_link"], item["heading"]
            published = datetime.fromtimestamp(item["published_time"] / 1000, INDIA)
            if not (isinstance(link, str) and link and isinstance(heading, str) and heading):
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            skipped += 1
            continue
        rows.append((link, share, heading, str(item.get("summary") or ""), published.isoformat()))
    return rows, skipped, pages


def fetch_news(fetch: Callable[[str], str], names: Mapping[str, str]) -> tuple[list[tuple], int]:
    keys, rows, skipped = list(names), [], 0
    for start in range(0, len(keys), PER_CALL):
        page, pages = 1, 1
        while page <= min(pages, MOST_PAGES):
            query = urlencode({"category": "instrument_keys", "page_number": page, "page_size": 100,
                               "instrument_keys": ",".join(keys[start:start + PER_CALL])})
            found, bad, pages = parse_page(fetch(f"{BASE}/news?{query}"), names)
            rows += found
            skipped += bad
            page += 1
    return rows, skipped


def save(path: Path, rows: Sequence[tuple], seen_at: datetime) -> int:
    """Keeps each item once, with the first time we saw it. Says how many were new."""
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS news (link TEXT, symbol TEXT, heading TEXT, "
                   "summary TEXT, published_at TEXT, seen_at TEXT, PRIMARY KEY (link, symbol))")
        before = db.total_changes
        db.executemany("INSERT OR IGNORE INTO news VALUES (?, ?, ?, ?, ?, ?)",
                       [(*row, seen_at.isoformat()) for row in rows])
        return db.total_changes - before


def _plain(text: str) -> str:
    """Words from outside must not be able to control the terminal."""
    return "".join(character if character.isprintable() else " " for character in text)


def _share_news(arguments: Sequence[str], folder: Path | None = None, fetch: Callable[[str], str] | None = None,
         clock: Callable[[], datetime] = lambda: datetime.now(INDIA)) -> int:
    if [word for word in arguments if word != "--show"]:
        print("The only word this takes is --show.")
        return 2
    folder = folder or data_folder()
    try:
        names = upstox_feed.parse_shares(read_watch(folder / "watch.txt"))
        fetch = fetch or named_fetch(load_token(), base_url=BASE)
        rows, skipped = fetch_news(fetch, names)
    except (ValueError, PriceError) as error:
        print(error)
        return 1
    new = save(folder / "news.db", rows, clock())
    print(f"News from the last 7 days: {len({row[0] for row in rows})} articles, {new} new entries saved.")
    for share in names.values():
        print(f"  {share:<12} {sum(row[1] == share for row in rows)}")
    if skipped:
        print(f"{skipped} entries were unreadable and skipped.")
    if "--show" in arguments:
        for _, share, heading, _, published in sorted(rows, key=lambda row: row[4], reverse=True):
            print(f"{datetime.fromisoformat(published):%d %b %H:%M}  {share:<12} {_plain(heading)}")
    return 0


def main(arguments: Sequence[str], folder: Path | None = None, fetch: Callable[[str], str] | None = None,
         clock: Callable[[], datetime] = lambda: datetime.now(INDIA),
         public: Callable[[str], bytes] | None = None,
         company: Callable[[Path], list[str]] | None = None) -> int:
    """The shares' news, then the public notices and company figures. Tests that give their own `fetch` stay off the internet."""
    folder = folder or data_folder()
    public = public or (gov_news.get if fetch is None else None)
    company = company or (company_fetch.update if fetch is None else None)
    code = _share_news(arguments, folder, fetch, clock)
    if public and code != 2:
        print("Public notices:")
        print("\n".join(gov_news.update(folder / "news.db", public, clock)))
    if company and code != 2:
        print("Company figures:")
        print("\n".join(company(folder)))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
