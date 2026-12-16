"""One command for a whole collection day: wait, collect, stop, check the bars, count clean days.

Start it before 09:10 India time and leave the computer on. Started after a day is over (with
nothing saved that day) or at a weekend, it waits for the next market day. It begins at
09:10, stops at 15:10, compares the bars with Upstox's own and says how many clean days there
are. It only reads prices; there is no order code here.

    .venv/bin/python src/gems/collect_day.py

The shares are listed in data/watch.txt, one "NAME=NSE_EQ|CODE" on each line (# starts a note).
Everything printed is also kept in data/collect-DATE.log. Stop early with Ctrl+C.
It skips market holidays, and on a Mac it shows a notification if it cannot start, if no bar is
saved for 12 minutes while the market is open, and when the day is over.
"""

import contextlib
import http.client
import os
import subprocess
import sys
import time
import traceback
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gems import bar_check, collection_report, upstox_feed
from gems.bar_store import BarStore
from gems.bars import INDIA
from gems.kill_switch import data_folder
from gems.one_collector import only_one
from gems.risk_limits import load_limits
from gems.upstox_connect import named_fetch
from gems.upstox_holidays import HOLIDAYS_URL, UPSTOX, parse_holidays
from gems.upstox_prices import AuthError, PriceError, load_token

BEFORE_OPEN = timedelta(minutes=5)  # start listening this long before the market opens
AFTER_SELL_TIME = timedelta(minutes=10)  # the last bar needed ends 5 minutes after the sell time
LONGEST_NAP = 60  # seconds, so Ctrl+C is answered quickly
QUIET_TOO_LONG = timedelta(minutes=12)  # a bar is due every 5 minutes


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


def notify_command(platform: str, message: str) -> list[str] | None:
    """A Mac notification. The words are handed over as data, never as part of the script."""
    if platform != "darwin":
        return None
    return ["osascript", "-e", "on run argv",
            "-e", "display notification (item 2 of argv) with title (item 1 of argv)",
            "-e", "end run", "50 GEMS", message]


def _notify(message: str) -> None:
    command = notify_command(sys.platform, message)
    if command:
        try:
            subprocess.run(command, check=False, capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass  # the message is also on the screen and in the log


class Watchdog:
    """Says so when bars stop being saved while the market is open. Once per gap."""

    def __init__(self, alert: Callable[[str], None], opens: datetime, last_due: datetime):
        self.alert = alert
        self.opens = opens
        self.last_due = last_due  # the start of the last bar wanted
        self.last_saved = opens
        self.told = False

    def saved(self, now: datetime) -> None:
        self.last_saved, self.told = max(now, self.opens), False

    def look(self, now: datetime) -> None:
        if self.last_saved >= self.last_due or self.told:
            return
        if now - self.last_saved > QUIET_TOO_LONG:
            self.told = True
            message = "No bar saved for 12 minutes. Check the internet and the Terminal window."
            print(message)
            self.alert(message)


class _WatchedStore(BarStore):
    """The bar store, telling the watchdog each time something is saved."""

    def __init__(self, path: Path, watchdog: Watchdog, clock: Callable[[], datetime]):
        super().__init__(path)
        self.watchdog, self.clock = watchdog, clock

    def save(self, bar) -> None:
        super().save(bar)
        self.watchdog.saved(self.clock())


def _next_weekday(day: date) -> date:
    day += timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _day_to_collect(folder: Path, now: datetime) -> date:
    """Today, unless today is over with nothing saved, or is a weekend: then the next weekday."""
    today = now.astimezone(INDIA).date()
    if today.weekday() >= 5:
        return _next_weekday(today)
    stops = datetime.combine(today, load_limits().sell_everything_at, INDIA) + AFTER_SELL_TIME
    prices = folder / "prices.db"
    if now < stops or (prices.exists() and today in BarStore(prices).days()):
        return today
    return _next_weekday(today)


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
         keep_awake: Callable[[], None] = _keep_awake, closed_days: Callable | None = None,
         alert: Callable[[str], None] = _notify) -> int:
    if arguments:
        print("This takes no words. List the shares in data/watch.txt.")
        return 2
    folder = folder or data_folder()
    try:
        watch = read_watch(folder / "watch.txt")
    except ValueError as error:
        print(error)
        alert("Collection did not start: check the share list in data/watch.txt.")
        return 2
    folder.mkdir(parents=True, exist_ok=True)
    day = _day_to_collect(folder, clock())
    with only_one(folder) as free, \
            open(folder / f"collect-{day}.log", "a", encoding="utf-8") as log, \
            contextlib.redirect_stdout(_Both(sys.stdout, log)):
        if not free:
            print("A collection is already running, so this one stops. "
                  f"Its messages are in data/collect-{day}.log.")
            return 1
        try:
            return _day(watch, folder, day, clock, sleep, collect, check, report, connect,
                        keep_awake, closed_days, alert)
        except Exception as error:  # anything else: never stop without saying so
            where = traceback.extract_tb(error.__traceback__)[-1]
            # The kind and the place only: the words could hold a private address.
            message = f"Collection stopped unexpectedly: {type(error).__name__}"
            print(f"{message} ({Path(where.filename).name} line {where.lineno})")
            alert(message)
            return 1


def _holidays(fetch, closed_days) -> dict:
    """Closed days and their names. A list we cannot read does not stop the day."""
    try:
        return closed_days(fetch)
    except AuthError:
        raise
    except (PriceError, http.client.HTTPException) as error:
        print(f"could not read the holiday list: {type(error).__name__}")
        return {}


def _day(watch, folder, day, clock, sleep, collect, check, report, connect, keep_awake,
         closed_days, alert) -> int:
    limits, names = load_limits(), upstox_feed.parse_shares(watch)
    prices = folder / "prices.db"

    def times(on):  # market open, and when to stop collecting
        return (datetime.combine(on, limits.market_opens_at, INDIA),
                datetime.combine(on, limits.sell_everything_at, INDIA) + AFTER_SELL_TIME)

    opens, stops = times(day)
    check = check or (lambda shares: bar_check.main(shares, prices))
    report = report or (lambda symbols: collection_report.main(symbols, prices))
    connect = connect or (lambda: named_fetch(load_token(), base_url=UPSTOX))
    closed_days = closed_days or (lambda fetch: parse_holidays(fetch(HOLIDAYS_URL))[0])

    def watched_collect(shares, fetch, should_stop):
        watchdog = Watchdog(alert, max(opens, clock()),  # a late start is not a silence
                            datetime.combine(day, limits.sell_everything_at, INDIA))

        def look_then_ask():
            watchdog.look(clock())
            return should_stop()

        upstox_feed.run_feed(
            lambda: upstox_feed.authorized_url(fetch), upstox_feed.websocket_connect,
            upstox_feed.Collector(_WatchedStore(prices, watchdog, clock), limits), shares,
            clock, sleep, look_then_ask)

    collect = collect or watched_collect

    if clock() < stops:
        try:
            fetch = connect()  # now, so a missing key is found before any waiting
            closed = _holidays(fetch, closed_days)
            today = clock().astimezone(INDIA).date()
            if day == today and day in closed:
                print(f"Today is a market holiday: {closed[day]}. Nothing to collect.")
                alert(f"Market holiday today: {closed[day]}. Nothing to collect.")
                return 0
            while day in closed:
                day = _next_weekday(day)
            opens, stops = times(day)
            keep_awake()
            if day != today:
                print(f"Nothing left to collect today. Waiting for {day}.")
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
            alert(f"Collection stopped: {error}")
            return 1
        except KeyboardInterrupt:
            print("stopped before the end of the day")
            return 1
    else:
        print("Today's collecting time is over. Checking what was saved.")
    matched = check(watch) == 0
    report(list(names.values()))
    alert("Collection day finished: bars match Upstox." if matched
          else "Collection day finished: check the log, the bars do not all match.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
