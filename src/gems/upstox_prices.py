"""Downloads past 5-minute prices from Upstox and saves only complete days.

This is for the history test (docs/history-test-rules.md). It is not the live price feed.
Upstox lets us use its prices for our own private use only: never share the saved file.

What it does for each share:
- asks for 28 days at a time (Upstox allows one month at most for 5-minute bars);
- keeps a day only if the share has every 5-minute bar from the one that starts at 09:15 to the one that
  starts at 15:00, which ends at 15:05 (rules, section 7);
  a day with any bar missing is left out whole and counted in the report;
- warns about a price jump overnight that looks like an unadjusted split or bonus.

It cannot tell a market holiday from a day Upstox simply sent nothing for. A day with no bars at
all is not counted as left out. Compare shares day by day before trusting the data.

Nothing here downloads anything by itself. The token is read from the `.gems` folder in your
home folder and is sent only to Upstox. It is never printed or stored in the project.
"""

import json
import os
import time
import urllib.error
import urllib.request
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, time as clock, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote

from gems.bar_store import BarStore
from gems.bars import BAR_LENGTH, INDIA, Bar

BASE_URL = "https://api.upstox.com/v3/historical-candle"
WINDOW_DAYS = 28  # Upstox allows "1 month" for 5-minute bars. 28 days is safely inside it.
FIRST_BAR = clock(9, 15)
LAST_REQUIRED_BAR = clock(15, 0)  # starts at 15:00 and ends at 15:05. Selling at 15:00 needs a price then.
JUMP_LIMITS = (Decimal("0.88"), Decimal("1.14"))  # a bigger overnight move is flagged (a 1-for-4 bonus is 0.80)
# Upstox's limits: 50 a second, 500 a minute, 2,000 in 30 minutes. We stay just under each.
RATE_LIMITS = ((45, 1), (450, 60), (1800, 30 * 60))


class PriceError(Exception):
    """Upstox sent something we cannot use. The message never holds the token."""


class AuthError(PriceError):
    """Upstox refused the token. Stop everything: every other request will fail the same way."""


def secrets_folder() -> Path:
    """Where keys and tokens live. Never the project folder."""
    return Path(os.environ.get("GEMS_SECRETS_DIR") or Path.home() / ".gems")


def load_token(folder: Path | None = None) -> str:
    path = (folder or secrets_folder()) / "upstox_token"
    try:
        mode = path.stat().st_mode
    except OSError:
        mode = None  # a missing file is reported below
    if mode is not None and os.name != "nt" and mode & 0o077:
        raise PriceError(f"Other users can read {path}. Run:  chmod 600 {path}")
    try:
        token = path.read_text().strip()
    except OSError:
        raise PriceError(f"No token found. Save it in the file {path} (and nowhere else).") from None
    if not token:
        raise PriceError(f"The token file {path} is empty.")
    return token


def request_url(instrument_key: str, first: date, last: date) -> str:
    """Upstox wants the last day before the first day, and the key's '|' written as %7C."""
    return f"{BASE_URL}/{quote(instrument_key, safe='')}/minutes/5/{last.isoformat()}/{first.isoformat()}"


def windows(first: date, last: date, length: int = WINDOW_DAYS) -> list[tuple[date, date]]:
    """Cut first..last into runs of whole days that do not overlap."""
    if last < first:
        raise ValueError("the last day must not be before the first day")
    cuts, start = [], first
    while start <= last:
        end = min(start + timedelta(days=length - 1), last)
        cuts.append((start, end))
        start = end + timedelta(days=1)
    return cuts


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """Python would copy the Authorization header onto a redirect to another site. Refuse every redirect."""

    def redirect_request(self, *args, **kwargs):
        return None


_NO_REDIRECTS = urllib.request.build_opener(_NoRedirects)


def http_fetch(token: str, opener=_NO_REDIRECTS.open, base_url: str = BASE_URL) -> Callable[[str], str]:
    """The real connection. It sends the token to the URL it is given and to nowhere else.
    A redirect is an error: the token is never sent on to another address."""
    def fetch(url: str) -> str:
        if not url.startswith(base_url + "/"):
            raise PriceError("refusing to send the token anywhere but Upstox")
        request = urllib.request.Request(url, headers={
            "Accept": "application/json", "Authorization": f"Bearer {token}"})
        try:
            with opener(request, timeout=30) as reply:
                return reply.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            error.close()
            if error.code in (401, 403):
                raise AuthError(f"Upstox refused the token (HTTP {error.code}). "
                                "It may have expired or the account may not be active.") from None
            raise PriceError(f"Upstox answered HTTP {error.code}") from None
        except (urllib.error.URLError, OSError) as error:
            raise PriceError(f"could not reach Upstox: {type(error).__name__}") from None
    return fetch


class RateLimiter:
    """Waits when we are about to go over Upstox's request limits."""

    def __init__(self, limits=RATE_LIMITS, clock_now: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.limits, self.now, self.sleep = limits, clock_now, sleep
        self.sent: deque[float] = deque()

    def wait(self) -> None:
        longest = max(seconds for _, seconds in self.limits)
        while True:
            now = self.now()
            while self.sent and now - self.sent[0] >= longest:
                self.sent.popleft()
            delay = 0.0
            for count, seconds in self.limits:
                recent = [t for t in self.sent if now - t < seconds]
                if len(recent) >= count:
                    delay = max(delay, recent[-count] + seconds - now)
            if delay <= 0:
                self.sent.append(now)
                return
            self.sleep(delay)


def parse_candles(symbol: str, text: str) -> tuple[list[Bar], list[str]]:
    """Turns Upstox's reply into bars, oldest first, and a list of rows it had to drop.

    A dropped row is a missing bar, so its day will be left out. Order in the reply does not matter."""
    try:
        reply = json.loads(text, parse_float=Decimal)
    except ValueError:
        raise PriceError("the reply was not valid JSON") from None
    if not isinstance(reply, dict) or reply.get("status") != "success":
        status = reply.get("status") if isinstance(reply, dict) else None
        raise PriceError(f"Upstox did not report success (status: {str(status)[:40]!r})")
    data = reply.get("data")
    rows = data.get("candles") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise PriceError("the reply has no list of candles")
    bars, dropped, seen = [], [], set()
    for number, row in enumerate(rows, start=1):
        try:
            bar = _bar(symbol, row)
        except (ValueError, TypeError, ArithmeticError) as error:
            dropped.append(f"row {number}: {error}")
            continue
        if bar.start in seen:
            raise PriceError(f"{bar.start.isoformat()} appears twice in one reply")
        seen.add(bar.start)
        bars.append(bar)
    return sorted(bars, key=lambda bar: bar.start), dropped


def _bar(symbol: str, row) -> Bar:
    if not isinstance(row, list) or len(row) < 6:
        raise ValueError("a candle needs a time and five numbers")
    if not isinstance(row[0], str):
        raise ValueError("the time is not text")
    start = datetime.fromisoformat(row[0])
    if start.utcoffset() is None:
        raise ValueError(f"{row[0]} has no time zone")
    start = start.astimezone(INDIA)
    if start.minute % 5 or start.second or start.microsecond:
        raise ValueError(f"{row[0]} does not start on a 5-minute mark")
    numbers = row[1:6]
    if any(isinstance(n, bool) or not isinstance(n, (int, Decimal)) for n in numbers):
        raise ValueError("a price or volume is not a number")
    volume = numbers[4]
    if volume != int(volume):
        raise ValueError("volume is not a whole number")
    return Bar(symbol, start, *(Decimal(n) for n in numbers[:4]), int(volume))


def required_starts(day: date) -> list[datetime]:
    """Every bar that must exist for the day to count: starting 09:15 up to and including the one starting 15:00."""
    start, last = (datetime.combine(day, t, INDIA) for t in (FIRST_BAR, LAST_REQUIRED_BAR))
    starts = []
    while start <= last:
        starts.append(start)
        start += BAR_LENGTH
    return starts


def split_days(bars: Iterable[Bar]) -> tuple[dict[date, list[Bar]], dict[date, list[datetime]]]:
    """Complete days, and for each incomplete day the bar times it lacks. Days with no bars at all
    appear in neither: we cannot tell a holiday from a gap."""
    by_day: dict[date, list[Bar]] = {}
    for bar in bars:
        by_day.setdefault(bar.start.astimezone(INDIA).date(), []).append(bar)
    complete, left_out = {}, {}
    for day, day_bars in sorted(by_day.items()):
        have = {bar.start for bar in day_bars}
        gaps = [start for start in required_starts(day) if start not in have]
        if gaps:
            left_out[day] = gaps
        else:
            complete[day] = day_bars
    return complete, left_out


def price_jumps(days: dict[date, list[Bar]]) -> list[str]:
    """Overnight moves big enough to suggest prices that were not adjusted for a split or bonus."""
    notes, previous = [], None
    for day in sorted(days):
        bars = sorted(days[day], key=lambda bar: bar.start)
        if previous is not None:
            ratio = bars[0].open / previous[1]
            if not JUMP_LIMITS[0] <= ratio <= JUMP_LIMITS[1]:
                notes.append(f"{day}: opened at {bars[0].open} after closing at {previous[1]} on {previous[0]}")
        previous = (day, bars[-1].close)
    return notes


@dataclass
class ShareReport:
    symbol: str
    days_saved: list[date] = field(default_factory=list)
    left_out: dict[date, list[datetime]] = field(default_factory=dict)
    dropped_rows: list[str] = field(default_factory=list)
    failed_windows: list[str] = field(default_factory=list)
    jumps: list[str] = field(default_factory=list)

    def summary(self) -> str:
        lines = [f"{self.symbol}: {len(self.days_saved)} complete days saved, "
                 f"{len(self.left_out)} left out for missing bars"]
        if self.dropped_rows:
            lines.append(f"  {len(self.dropped_rows)} unusable rows dropped")
        if self.failed_windows:
            lines.append(f"  {len(self.failed_windows)} requests failed: " + "; ".join(self.failed_windows[:3]))
        if self.jumps:
            lines.append(f"  {len(self.jumps)} overnight jumps to check (possible unadjusted split or bonus)")
        return "\n".join(lines)


def load_share(symbol: str, instrument_key: str, first: date, last: date,
               fetch: Callable[[str], str], store: BarStore,
               limiter: RateLimiter | None = None) -> ShareReport:
    """Fetch, check and save one share. An AuthError stops it. Any other failed request is
    reported, and the days in it are simply missing."""
    limiter = limiter or RateLimiter()
    report, kept = ShareReport(symbol), {}
    for window_first, window_last in windows(first, last):
        limiter.wait()
        try:
            bars, dropped = parse_candles(symbol, fetch(request_url(instrument_key, window_first, window_last)))
        except AuthError:
            raise
        except PriceError as error:
            report.failed_windows.append(f"{window_first} to {window_last}: {error}")
            continue
        report.dropped_rows += [f"{window_first} to {window_last}, {row}" for row in dropped]
        inside = [bar for bar in bars if window_first <= bar.start.date() <= window_last]
        if len(inside) != len(bars):
            report.dropped_rows.append(f"{window_first} to {window_last}: "
                                       f"{len(bars) - len(inside)} bars outside the days asked for")
        complete, left_out = split_days(inside)
        for day_bars in complete.values():
            for bar in day_bars:
                store.save(bar)
        kept.update(complete)
        report.left_out.update(left_out)
    report.days_saved = sorted(kept)
    report.jumps = price_jumps(kept)
    return report
