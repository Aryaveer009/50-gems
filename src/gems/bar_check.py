"""Checks today's collected bars against Upstox's own 5-minute candles.

For the first live tests of upstox_feed.py: are the bars we build right? It reads Upstox's
candles for the current day only, so it never touches the history the test is judged on.
Volume is not compared: the live stream we use does not carry all of it.

    .venv/bin/python src/gems/bar_check.py "SHARE=NSE_EQ|INSTRUMENT_CODE" ...

Use the same shares as for upstox_feed.py. It saves nothing.
"""

import http.client
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gems.bar_store import BarStore
from gems.bars import INDIA, Bar
from gems.kill_switch import data_folder
from gems.risk_limits import RiskLimits, load_limits
from gems.upstox_connect import named_fetch
from gems.upstox_feed import parse_shares
from gems.upstox_prices import (
    BASE_URL, AuthError, PriceError, RateLimiter, load_token, parse_candles,
)


@dataclass
class Result:
    matched: int
    missing: list[str]  # times Upstox has a bar and we do not
    extra: list[str]  # times we have a bar and Upstox does not
    different: list[str]

    @property
    def clean(self) -> bool:
        return bool(self.matched) and not (self.missing or self.extra or self.different)


def intraday_url(instrument_key: str) -> str:
    return f"{BASE_URL}/intraday/{quote(instrument_key, safe='')}/minutes/5"


def compare(ours: Sequence[Bar], theirs: Sequence[Bar], now: datetime,
            limits: RiskLimits) -> Result:
    """Only today's finished bars, from the open to the bar that starts at the sell time."""
    today = now.astimezone(INDIA).date()

    def usable(bars):
        return {b.start.astimezone(INDIA): b for b in bars
                if b.start.astimezone(INDIA).date() == today and b.end <= now
                and limits.market_opens_at <= b.start.astimezone(INDIA).time()
                <= limits.sell_everything_at}

    mine, upstox = usable(ours), usable(theirs)
    result = Result(0, [], [], [])
    for start in sorted(mine.keys() | upstox.keys()):
        clock = f"{start:%H:%M}"
        if start not in mine:
            result.missing.append(clock)
        elif start not in upstox:
            result.extra.append(clock)
        else:
            wrong = [f"{clock} {name} ours {getattr(mine[start], name):.2f}, "
                     f"Upstox {getattr(upstox[start], name):.2f}"
                     for name in ("open", "high", "low", "close")
                     if getattr(mine[start], name) != getattr(upstox[start], name)]
            result.different += wrong
            result.matched += not wrong
    return result


def _report(symbol: str, result: Result) -> None:
    total = result.matched + len(result.missing) + len(result.extra) + len(
        {line[:5] for line in result.different})
    if not total:
        print(f"{symbol}: no finished bars to compare yet")
        return
    print(f"{symbol}: {result.matched} of {total} bars match")
    for title, items in (("missing from ours", result.missing), ("only in ours", result.extra),
                         ("different", result.different)):
        if items:
            more = f" and {len(items) - 5} more" if len(items) > 5 else ""
            print(f"  {title}: {'; '.join(items[:5])}{more}")


def main(arguments: list[str], path: Path | None = None,
         connect: Callable[[], Callable[[str], str]] = lambda: named_fetch(load_token()),
         clock: Callable[[], datetime] = lambda: datetime.now(INDIA)) -> int:
    try:
        names = parse_shares(arguments)
    except ValueError as error:
        print(f'{error}\nUse: bar_check.py "NAME=NSE_EQ|CODE" ...  (keep the quotes)')
        return 2
    path = path or data_folder() / "prices.db"
    if not path.exists():
        print("No prices have been collected yet.")
        return 1
    store, limits, limiter, clean = BarStore(path), load_limits(), RateLimiter(), True
    try:
        fetch = connect()
        for key, symbol in names.items():
            limiter.wait()
            try:
                theirs, dropped = parse_candles(symbol, fetch(intraday_url(key)))
            except AuthError:
                raise
            except (PriceError, http.client.HTTPException) as error:
                reason = error if isinstance(error, PriceError) else "the reply was cut off"
                print(f"{symbol}: could not check: {reason}")
                clean = False
                continue
            now = clock()
            result = compare(store.day(symbol, now.astimezone(INDIA).date()), theirs, now, limits)
            _report(symbol, result)
            if dropped:
                print(f"  {len(dropped)} unusable rows from Upstox")
            clean = clean and result.clean and not dropped
    except PriceError as error:  # no token, or Upstox refused it
        print(error)
        return 1
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
