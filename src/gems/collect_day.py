"""One command for a whole collection day: wait, collect, stop, check the bars, count clean days.

Start it any time before 09:10 India time on a weekday and leave the computer on. It begins at
09:10, stops at 15:10, compares the bars with Upstox's own and says how many clean days there
are. It only reads prices; there is no order code here.

    .venv/bin/python src/gems/collect_day.py

The shares are listed in data/watch.txt, one "NAME=NSE_EQ|CODE" on each line (# starts a note).
Everything printed is also kept in data/collect-DATE.log. Stop early with Ctrl+C.
"""

import contextlib
import os
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gems import bar_check, collection_report, upstox_feed
from gems.bar_store import BarStore
from gems.bars import INDIA
from gems.kill_switch import data_folder
from gems.risk_limits import load_limits
from gems.upstox_prices import AuthError, PriceError, http_fetch, load_token

BEFORE_OPEN = timedelta(minutes=5)  # start listening this long before the market opens
AFTER_SELL_TIME = timedelta(minutes=10)  # the last bar needed ends 5 minutes after the sell time
LONGEST_NAP = 60  # seconds, so Ctrl+C is answered quickly


class _Both:
    """Writes to the screen and to the day's file at once."""

    def __init__(self, screen, file):
        self.screen, self.file = screen, file

    def write(self, text):
        self.screen.write(text)
        self.file.write(text)
        self.flush()  # so nothing is lost if the computer stops

    def flush(self):
        self.screen.flush()
        self.file.flush()


def read_watch(path: Path) -> list[str]:
    """The "NAME=CODE" lines, checked. Raises ValueError with what to do."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        lines = []
    arguments = [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]
    try:
        upstox_feed.parse_shares(arguments)
    except ValueError as error:
        raise ValueError(f"{error}\nList the shares in {path}, one NAME=NSE_EQ|CODE per line.") from None
    return arguments


def awake_command(platform: str, pid: int) -> list[str] | None:
    """A Mac goes to sleep and stops collecting, so ask it not to while we run."""
    return ["caffeinate", "-i", "-w", str(pid)] if platform == "darwin" else None


def _keep_awake() -> None:
    command = awake_command(sys.platform, os.getpid())
    if command:
        try:
            subprocess.Popen(command)  # ends by itself when this program ends
        except OSError:
            print("could not ask the computer to stay awake: keep it from sleeping yourself")


def main(arguments: list[str], folder: Path | None = None,
         clock: Callable[[], datetime] = lambda: datetime.now(INDIA),
         sleep: Callable[[float], None] = time.sleep, *,
         collect: Callable | None = None, check: Callable | None = None,
         report: Callable | None = None, connect: Callable | None = None,
         keep_awake: Callable[[], None] = _keep_awake) -> int:
    if arguments:
        print("This takes no words. List the shares in data/watch.txt.")
        return 2
    folder = folder or data_folder()
    today = clock().astimezone(INDIA).date()
    if today.weekday() >= 5:
        print("It is the weekend: nothing to collect.")
        return 0
    try:
        watch = read_watch(folder / "watch.txt")
    except ValueError as error:
        print(error)
        return 2
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / f"collect-{today}.log", "a", encoding="utf-8") as log, \
            contextlib.redirect_stdout(_Both(sys.stdout, log)):
        return _day(watch, folder, today, clock, sleep, collect, check, report, connect, keep_awake)


def _day(watch, folder, today, clock, sleep, collect, check, report, connect, keep_awake) -> int:
    limits, names = load_limits(), upstox_feed.parse_shares(watch)
    prices = folder / "prices.db"
    opens = datetime.combine(today, limits.market_opens_at, INDIA)
    stops = datetime.combine(today, limits.sell_everything_at, INDIA) + AFTER_SELL_TIME
    check = check or (lambda shares: bar_check.main(shares, prices))
    report = report or (lambda symbols: collection_report.main(symbols, prices))
    connect = connect or (lambda: http_fetch(load_token(), base_url=upstox_feed.AUTHORIZE_BASE))
    collect = collect or (lambda shares, fetch, should_stop: upstox_feed.run_feed(
        lambda: upstox_feed.authorized_url(fetch), upstox_feed.websocket_connect,
        upstox_feed.Collector(BarStore(prices), limits), shares, clock, sleep, should_stop))

    if clock() < stops:
        try:
            fetch = connect()  # now, so a missing key is found before any waiting
            keep_awake()
            if clock() > opens:
                print(f"Started after {opens:%H:%M}: the first bars are missing, "
                      "so today cannot be a clean day.")
            start = opens - BEFORE_OPEN
            if clock() < start:
                print(f"Waiting until {start:%H:%M} India time. Leave this running.")
            while clock() < start:
                sleep(min(LONGEST_NAP, (start - clock()).total_seconds()))
            collect(names, fetch, lambda: clock() >= stops)
        except PriceError as error:  # includes a refused key
            print(error)
            return 1
        except KeyboardInterrupt:
            print("stopped before the end of the day")
            return 1
    else:
        print("Today's collecting time is over. Checking what was saved.")
    check(watch)
    report(list(names.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
