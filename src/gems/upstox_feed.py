"""Collects live prices from Upstox into 5-minute bars. It only reads prices.

It uses the read-only Analytics Token from `~/.gems/upstox_token`. The token is sent to
api.upstox.com only, to ask for a one-time address; the price stream is opened with that
address and carries no token. Nothing here can buy or sell: it saves bars and nothing else.
Upstox allows private use of its prices only, so never share the saved file.

    .venv/bin/python src/gems/upstox_feed.py "SHARE=NSE_EQ|INSTRUMENT_CODE" ...

Stop it with Ctrl+C. It saves to data/prices.db, which collection_report.py reads.
"""

import http.client
import json
import math
import sqlite3
import sys
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from datetime import time as clock_time
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.protobuf.message import DecodeError
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect as websocket_connect

from gems.bar_store import BarStore
from gems.bars import INDIA, Bar
from gems.kill_switch import data_folder
from gems.price_feed import PriceFeed, Tick
from gems.risk_limits import RiskLimits, load_limits
from gems.upstox_connect import named_fetch
from gems.upstox_prices import AuthError, PriceError, load_token
from gems.upstox_proto import MarketDataFeed_pb2 as proto

AUTHORIZE_BASE = "https://api.upstox.com/v3/feed"
AUTHORIZE_URL = AUTHORIZE_BASE + "/market-data-feed/authorize"
MARKET_CLOSES = clock_time(15, 30)  # India time
SILENCE_LIMIT = timedelta(seconds=60)  # in market hours, this long with no message means trouble
# Wait this long after a bar ends before closing it by this computer's clock, so its last prices
# are not lost to a slow network or a fast clock. Nothing trades on these bars, so waiting is free.
LATE_GRACE = timedelta(seconds=15)
LONGEST_WAIT = 60  # seconds between tries to connect again
AHEAD_LIMIT = timedelta(seconds=60)  # a price dated further ahead than this is wrong, or our clock is


def authorized_url(fetch: Callable[[str], str]) -> str:
    """Ask Upstox for the one-time address of the price stream. The address is never printed."""
    try:
        reply = json.loads(fetch(AUTHORIZE_URL))
        uri = reply["data"]["authorized_redirect_uri"] if reply["status"] == "success" else None
        parts = urlsplit(uri)
        safe = parts.scheme == "wss" and (parts.hostname or "").endswith(".upstox.com")
    except http.client.HTTPException:
        raise PriceError("the reply from Upstox was cut off") from None
    except (ValueError, KeyError, TypeError, AttributeError):
        safe = False
    if not safe:
        raise PriceError("Upstox did not give a safe address for the price stream")
    return uri


def subscribe_message(keys: list[str]) -> bytes:
    """Upstox wants this as binary. "ltpc" means last price only, the lightest kind."""
    return json.dumps({"guid": uuid.uuid4().hex, "method": "sub",
                       "data": {"mode": "ltpc", "instrumentKeys": keys}}).encode()


def decode(raw: bytes):
    return proto.FeedResponse.FromString(raw)


def _last_trade(feed):
    kind = feed.WhichOneof("FeedUnion")
    if kind == "ltpc":
        return feed.ltpc
    if kind == "firstLevelWithGreeks":
        return feed.firstLevelWithGreeks.ltpc
    if kind == "fullFeed":
        inner = feed.fullFeed.WhichOneof("FullFeedUnion")
        return getattr(feed.fullFeed, inner).ltpc if inner else None
    return None


def ticks_from(response, names: dict[str, str], seen: dict) -> list[Tick]:
    """The new trades in one message. A missing price or time gives nothing: never guess.

    `seen` remembers each share's last trade, because Upstox can send the same one again.
    """
    ticks = []
    for key, feed in response.feeds.items():
        symbol, last = names.get(key), _last_trade(feed)
        if symbol is None or last is None:
            continue
        if not (math.isfinite(last.ltp) and last.ltp > 0 and last.ltt > 0):
            continue
        trade = (last.ltt, last.ltp, last.ltq)
        if seen.get(symbol) == trade:
            continue
        seen[symbol] = trade
        try:  # one unusable price is skipped, it must not stop the day
            ticks.append(Tick(symbol, Decimal(f"{last.ltp:.2f}"),
                              datetime.fromtimestamp(last.ltt / 1000, INDIA), max(last.ltq, 0)))
        except (ValueError, OverflowError, OSError):
            print(f"skipped an unusable price for {symbol}")
    return ticks


class Collector:
    """Turns ticks into bars and saves the finished ones."""

    def __init__(self, store: BarStore, limits: RiskLimits):
        self.store = store
        self.limits = limits
        self.feed = PriceFeed(limits.oldest_price_seconds)
        self.warned_ahead: set[str] = set()

    def on_connected(self, now: datetime) -> None:
        self.feed.connected(now)

    def on_disconnected(self) -> None:
        self.feed.disconnected()  # a bar with a break in it is thrown away

    def on_tick(self, tick: Tick, now: datetime) -> None:
        if tick.time - now > AHEAD_LIMIT:  # keeping it would make every real price look late
            if tick.symbol not in self.warned_ahead:
                self.warned_ahead.add(tick.symbol)
                print(f"skipped a price for {tick.symbol} dated ahead: check this computer's clock")
            return
        self._keep(self.feed.add(tick))

    def on_time(self, now: datetime) -> None:
        self._keep(self.feed.close_due(now - LATE_GRACE))

    def _keep(self, bars: list[Bar]) -> None:
        for bar in bars:
            if bar.start.astimezone(INDIA).time() < self.limits.market_opens_at:
                continue  # before the market opens: not a normal trading bar
            when = f"{bar.start.astimezone(INDIA):%H:%M}"
            try:
                self.store.save(bar)
            except (sqlite3.Error, OSError) as error:  # a full disk or a locked file
                print(f"could not save {bar.symbol} {when}: {type(error).__name__}")
                continue  # that bar is lost; keep collecting the next ones
            print(f"saved {bar.symbol} {when} close {bar.close}")


def _quiet_too_long(now: datetime, heard: datetime, limits: RiskLimits) -> bool:
    """Silence only means trouble while the market is open, counted from the open at the earliest."""
    india = now.astimezone(INDIA)
    if india.weekday() >= 5 or not limits.market_opens_at <= india.time() < MARKET_CLOSES:
        return False
    opened = datetime.combine(india.date(), limits.market_opens_at, INDIA)
    return now - max(heard, opened) > SILENCE_LIMIT


def run_feed(open_url: Callable[[], str], connect: Callable, sink: Collector,
             names: dict[str, str], clock: Callable[[], datetime],
             sleep: Callable[[float], None], should_stop: Callable[[], bool]) -> None:
    """Listen until told to stop. Lost connections are retried, waiting longer each time.

    A refused token raises AuthError: trying again could not help.
    """
    wait, seen = 1, {}
    while not should_stop():
        try:
            with connect(open_url()) as socket:
                socket.send(subscribe_message(list(names)))
                heard = clock()
                sink.on_connected(heard)
                print("connected")
                while not should_stop():
                    try:
                        raw = socket.recv(timeout=1)
                    except TimeoutError:
                        raw = None
                    now = clock()
                    if isinstance(raw, str):  # not the usual format; never print what it says
                        print("Upstox sent a text message; ignored")
                    elif raw is not None:
                        heard, wait = now, 1
                        for tick in ticks_from(decode(raw), names, seen):
                            sink.on_tick(tick, now)
                    sink.on_time(now)
                    if _quiet_too_long(now, heard, sink.limits):
                        raise PriceError("no message for over a minute in market hours")
        except AuthError:
            raise
        except (PriceError, OSError, WebSocketException, DecodeError) as error:
            # Only the kind of error: a message could hold the one-time address.
            reason = str(error) if isinstance(error, PriceError) else type(error).__name__
            print(f"lost the connection: {reason}")
        finally:
            sink.on_disconnected()
        if should_stop():
            break
        sleep(wait)
        wait = min(wait * 2, LONGEST_WAIT)


def parse_shares(arguments: list[str]) -> dict[str, str]:
    """["NAME=NSE_EQ|CODE", ...] to {instrument key: name}."""
    names = {}
    for argument in arguments:
        symbol, _, key = argument.partition("=")
        segment, _, code = key.partition("|")
        if not (symbol.strip() and segment and code):
            raise ValueError(f"not NAME=SEGMENT|CODE: {argument!r}")
        names[key] = symbol.strip()
    if not names:
        raise ValueError("name at least one share")
    return names


def main(arguments: list[str]) -> int:
    try:
        names = parse_shares(arguments)
    except ValueError as error:
        print(f'{error}\nUse: upstox_feed.py "NAME=NSE_EQ|CODE" ...  (keep the quotes)')
        return 2
    try:
        fetch = named_fetch(load_token(), base_url=AUTHORIZE_BASE)
        print(f"Collecting {len(names)} shares. Read-only. Stop with Ctrl+C.")
        run_feed(lambda: authorized_url(fetch), websocket_connect,
                 Collector(BarStore(data_folder() / "prices.db"), load_limits()), names,
                 lambda: datetime.now(INDIA), time.sleep, lambda: False)
    except PriceError as error:  # no token, or Upstox refused it
        print(error)
        return 1
    except KeyboardInterrupt:
        print("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
