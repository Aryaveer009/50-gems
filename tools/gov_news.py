"""Saves public notices from the Government, the Reserve Bank and SEBI, from their own free RSS feeds.

    .venv/bin/python tools/gov_news.py           (fetch, save, show counts)

tools/news_fetch.py runs this too. Nothing about you or your shares is sent. The notices are not judged
good or bad. Ones that mention taxes, rates and the like are marked, and a simple word list says which
industry one may touch. Word lists miss things and catch wrong ones.
The Government's feed gives no dates and only its latest 20, so some can be missed between fetches.
"""

import re
import sqlite3
import sys
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable
from contextlib import closing
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gems.bars import INDIA  # noqa: E402
from gems.kill_switch import data_folder  # noqa: E402

FEEDS = {
    "Government": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3&reg=3",
    "Reserve Bank": "https://www.rbi.org.in/pressreleases_rss.xml",
    "SEBI": "https://www.sebi.gov.in/sebirss.xml",
}
MOST_BYTES = 3_000_000
WATCH = re.compile(r"\b(tax(es|ation)?|gst|duty|duties|tariffs?|cess|repo rate|interest rates?|monetary policy|"
                   r"inflation|bans?|banned|subsidy|subsidies)\b", re.IGNORECASE)

CHANGE = re.compile(WATCH.pattern + r"|\b(amendment|rules|regulations|directions|policy|scheme|price|import|export|"
                    r"licen[cs]e)\b", re.IGNORECASE)
# By the sector names in config/nifty50/sectors.txt.
INDUSTRY = {
    "Financial Services": r"banks?|banking|nbfc|loans?|lending|repo rate|monetary policy|credit",
    "IT": r"software|information technology|it services|h-1b|visas?",
    "FMCG": r"tobacco|cigarettes?|fmcg|packaged food",
    "Automobile": r"automobiles?|vehicles?|cars|auto sector|electric mobility",
    "Oil Gas and Consumable Fuels": r"crude|petroleum|petrol|diesel|natural gas|refiner(y|ies)|windfall",
    "Healthcare": r"pharma(ceuticals?)?|drugs?|medicines?",
    "Telecommunication": r"telecom(munications?)?|spectrum|5g",
    "Construction": r"infrastructure|construction|highways?|capital expenditure",
}


def may_touch(title: str, sector: str | None) -> bool:
    """Does a notice about some change use this industry's words?"""
    words = INDUSTRY.get(sector or "")
    return bool(words and CHANGE.search(title) and re.search(rf"\b({words})\b", title, re.IGNORECASE))


def seen(path: Path) -> list[tuple[str, str, datetime]]:
    """Every saved notice as (source, title, when first seen)."""
    if not path.exists():
        return []
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'public'").fetchone():
            return []
        rows = db.execute("SELECT source, title, seen_at FROM public ORDER BY rowid").fetchall()
    return [(source, title, datetime.fromisoformat(when)) for source, title, when in rows]


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "50-gems"}), timeout=20) as reply:
        return reply.read(MOST_BYTES)


def _plain(text: str) -> str:
    """Words from outside: no control characters, no line breaks."""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def parse(raw: bytes) -> list[tuple[str, str, str]]:
    """(link, title, date as the feed writes it) for each notice that has a web link and a title."""
    raw = raw.strip().removeprefix(b"\xef\xbb\xbf")
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise ValueError("the feed holds something a feed should not")
    rows = []
    for item in ET.fromstring(raw).iter("item"):
        link, title = _plain(item.findtext("link") or ""), _plain(item.findtext("title") or "")
        if title and link.startswith(("https://", "http://")):
            rows.append((link, title, _plain(item.findtext("pubDate") or "")))
    return rows


def update(path: Path, get: Callable[[str], bytes] = get,
           clock: Callable[[], datetime] = lambda: datetime.now(INDIA)) -> list[str]:
    """Fetches every feed and keeps each notice once. One feed failing does not stop the others."""
    lines = []
    for source, url in FEEDS.items():
        try:
            rows = parse(get(url))
        except (OSError, ValueError, ET.ParseError) as error:
            lines.append(f"  {source:<13} could not be read ({type(error).__name__})")
            continue
        seen = clock().isoformat()
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS public (link TEXT PRIMARY KEY, source TEXT, title TEXT, "
                       "published TEXT, seen_at TEXT)")
            before = db.total_changes
            db.executemany("INSERT OR IGNORE INTO public VALUES (?, ?, ?, ?, ?)",
                           [(link, source, title, published, seen) for link, title, published in rows])
            new = db.total_changes - before
        lines.append(f"  {source:<13} {len(rows)} notices, {new} new")
    return lines


def read(path: Path, most: int = 60) -> list[dict]:
    """Saved notices, the ones seen last first; marked ones are flagged. Looking creates nothing."""
    if not path.exists():
        return []
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'public'").fetchone():
            return []
        rows = db.execute("SELECT source, title, published, link FROM public ORDER BY seen_at DESC, rowid "
                          "LIMIT ?", (most,)).fetchall()
    return [{"read this": "tax or rates" if WATCH.search(title) else "", "from": source, "notice": title,
             "date": published, "link": link} for source, title, published, link in rows]


if __name__ == "__main__":
    print("Public notices:")
    print("\n".join(update(data_folder() / "news.db")))
