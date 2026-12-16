"""Checks that a collection day can work, before the day. Run it any time, market open or not.

It checks the share list and the key, asks Upstox for its holiday list, opens the live price
stream and listens for a few seconds. It only reads; it saves nothing and cannot trade.

    .venv/bin/python src/gems/check_setup.py
"""

import http.client
import sys
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.protobuf.message import DecodeError
from websockets.exceptions import WebSocketException

from gems import upstox_feed
from gems.bars import INDIA
from gems.collect_day import read_watch
from gems.kill_switch import data_folder
from gems.risk_limits import RiskLimits, load_limits
from gems.upstox_connect import named_fetch
from gems.upstox_holidays import HOLIDAYS_URL, UPSTOX, parse_holidays
from gems.upstox_prices import AuthError, PriceError, load_token
from gems.upstox_proto import MarketDataFeed_pb2 as proto

LISTEN_FOR = timedelta(seconds=15)


def next_market_day(now: datetime, closed: dict[date, str], limits: RiskLimits) -> date:
    """Today if there is still time to trade today, else the next open weekday."""
    india = now.astimezone(INDIA)
    day = india.date()
    if india.time() >= limits.sell_everything_at:
        day += timedelta(days=1)
    while day.weekday() >= 5 or day in closed:
        day += timedelta(days=1)
    return day


def _holiday_check(fetch: Callable[[str], str], now: datetime, limits: RiskLimits) -> None:
    try:
        closed, special = parse_holidays(fetch(HOLIDAYS_URL))
    except AuthError:
        raise
    except (PriceError, http.client.HTTPException) as error:
        print(f"WARN could not read the holiday list: {type(error).__name__}")
        return
    today = now.astimezone(INDIA).date()
    if today in closed:
        print(f"WARN today is a market holiday: {closed[today]}")
    day = next_market_day(now, closed, limits)
    print(f"OK   next market day: {day} ({day:%A})")
    if day in special:
        print(f"WARN special market hours on {day}: {special[day]}")


def _listen(socket, names: dict[str, str], clock: Callable[[], datetime]):
    """Waits briefly for the market status and a price for each share."""
    status, heard, priced, deadline = None, False, set(), clock() + LISTEN_FOR
    while clock() < deadline and not (status is not None and priced >= set(names.values())):
        try:
            raw = socket.recv(timeout=1)
        except TimeoutError:
            continue
        if isinstance(raw, str):
            continue  # not the usual format
        heard = True
        response = upstox_feed.decode(raw)
        if "NSE_EQ" in response.marketInfo.segmentStatus:
            status = response.marketInfo.segmentStatus["NSE_EQ"]
        priced |= {tick.symbol for tick in upstox_feed.ticks_from(response, names, {})}
    return heard, status, priced


def _stream_check(fetch, open_socket, names: dict[str, str], clock) -> bool:
    try:
        with open_socket(upstox_feed.authorized_url(fetch)) as socket:
            socket.send(upstox_feed.subscribe_message(list(names)))
            heard, status, priced = _listen(socket, names, clock)
    except AuthError:
        raise
    except PriceError as error:
        print(f"FAIL the price stream: {error}")
        return False
    except (OSError, WebSocketException, DecodeError, ValueError) as error:
        print(f"FAIL the price stream: {type(error).__name__}")  # the text could hold the address
        return False
    if not heard:
        print("FAIL no message from the price stream")
        return False
    print("OK   the price stream opened")
    if status is None:
        print("WARN no market status came")
    elif status in proto.MarketStatus.values():
        print(f"OK   NSE shares market: {proto.MarketStatus.Name(status)}")
    else:
        print(f"WARN NSE shares market: a status this program does not know ({status})")
    print(f"OK   a price came for {len(priced)} of {len(names)} shares")
    missing = [name for name in names.values() if name not in priced]
    if missing:
        print(f"WARN no price came for: {', '.join(missing)} (check the codes in watch.txt)")
    return True


def main(arguments: list[str], folder: Path | None = None,
         clock: Callable[[], datetime] = lambda: datetime.now(INDIA), *,
         connect: Callable | None = None, open_socket: Callable | None = None) -> int:
    if arguments:
        print("This takes no words.")
        return 2
    folder = folder or data_folder()
    connect = connect or (lambda: named_fetch(load_token(), base_url=UPSTOX))
    open_socket = open_socket or upstox_feed.websocket_connect
    try:
        names = upstox_feed.parse_shares(read_watch(folder / "watch.txt"))
        print(f"OK   watch list: {len(names)} shares")
        fetch = connect()
        print("OK   key file is there and private")
        limits = load_limits()
        _holiday_check(fetch, clock(), limits)
        ready = _stream_check(fetch, open_socket, names, clock)
    except (PriceError, ValueError) as error:  # no key, a refused key or a bad share list
        print(f"FAIL {error}")
        return 1
    print("Ready for a collection day." if ready else "Not ready yet: see FAIL above.")
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
