"""The newest price of each watched share, for the desk page. Read-only, and nothing is saved.

Uses the same read-only token as the collector and sends it to api.upstox.com only. Prices are for your
own use. It asks Upstox at most every few seconds, however often the page asks.
"""

import json
from collections.abc import Callable
from datetime import datetime, time
from pathlib import Path
from urllib.parse import urlencode

from gems import upstox_feed
from gems.bars import INDIA
from gems.collect_day import read_watch
from gems.upstox_connect import named_fetch
from gems.upstox_prices import PriceError, load_token

BASE = "https://api.upstox.com/v3"
OPEN_SECONDS, CLOSED_SECONDS = 3, 60  # how old an answer may be
EXCHANGE_OPEN, EXCHANGE_CLOSE = time(9, 15), time(15, 30)


def exchange_open(now: datetime) -> bool:
    """A guess from the clock: it does not know the holidays."""
    now = now.astimezone(INDIA)
    return now.weekday() < 5 and EXCHANGE_OPEN <= now.time() < EXCHANGE_CLOSE


def parse(text: str, names: dict[str, str]) -> dict[str, dict]:
    """{share: {last, prevClose}} from Upstox's reply."""
    try:
        data = json.loads(text)["data"]
        found = {}
        for item in data.values():
            share = names.get(item["instrument_token"])
            if share:
                found[share] = {"last": float(item["last_price"]), "prevClose": float(item["cp"])}
    except (ValueError, KeyError, TypeError, AttributeError):
        raise PriceError("Upstox's price reply was not in the expected form") from None
    return found


class LiveQuotes:
    def __init__(self, folder: Path, fetch: Callable[[str], str] | None = None):
        self.folder, self.fetch = Path(folder), fetch
        self.asked: float | None = None
        self.quotes: dict[str, dict] = {}
        self.error: str | None = None

    def __call__(self, now: datetime) -> dict:
        open_now = exchange_open(now)
        oldest = OPEN_SECONDS if open_now else CLOSED_SECONDS
        if self.asked is None or not 0 <= now.timestamp() - self.asked < oldest:
            self.asked = now.timestamp()
            try:
                names = upstox_feed.parse_shares(read_watch(self.folder / "watch.txt"))
                fetch = self.fetch or named_fetch(load_token(), base_url=BASE)
                url = f"{BASE}/market-quote/ltp?" + urlencode({"instrument_key": ",".join(names)})
                self.quotes, self.error = parse(fetch(url), names), None
            except (OSError, ValueError, PriceError) as error:  # keep the last prices, and say so
                self.error = str(error) if isinstance(error, PriceError) else "no watch list"
        return {"at": now.astimezone(INDIA).isoformat(timespec="seconds"), "marketOpen": open_now,
                "quotes": self.quotes, "error": self.error}
