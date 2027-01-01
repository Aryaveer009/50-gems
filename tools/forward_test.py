"""Writes down what calm_size would hold BEFORE the outcome is known (docs/forward-test.md).

    .venv/bin/python tools/forward_test.py          write down this week's decision
    .venv/bin/python tools/forward_test.py check    download and check only, write nothing
    .venv/bin/python tools/forward_test.py score    what the recorded decisions would have done

Downloads daily prices with your read-only Upstox key and keeps none of them. The record holds dates and the
part of the money put in, never a price. It places no orders.
"""

import csv
import json
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import try_idea_batch as batch  # noqa: E402
import try_steady_batch as steady  # noqa: E402

from gems.bars import INDIA  # noqa: E402
from gems.download_history import read_shares  # noqa: E402
from gems.run_history_test import LISTS, read_members  # noqa: E402
from gems.upstox_connect import named_fetch  # noqa: E402
from gems.upstox_prices import BASE_URL, PriceError, RateLimiter, load_token  # noqa: E402

RECORD = ROOT / "docs" / "forward-test-record.csv"
FIELDS = ["decided", "written", "part_in"]
FIRST = date(2026, 1, 1)  # only to start the rule off; no result before the first record is ever judged
PRICES_READY = time(16, 0)  # today's close is not trusted before this
DEADLINE = time(15, 30)  # on the next weekday: the moment the decision would be acted on


class Record(NamedTuple):
    decided: date
    written: str
    part_in: float


class Refused(Exception):
    """Nothing is written. The message says why."""


class Recent(steady.Market):
    """The tester's own Market, fed daily prices only."""

    def __init__(self, daily: dict, members_on):
        load, batch.load = batch.load, lambda *_: (members_on, None, daily)
        try:
            super().__init__(None, None)
        finally:
            batch.load = load


def download(fetch, shares: dict, last: date, limiter) -> tuple[dict, list[str]]:
    """({share: [(day, open, high, low, close, volume)]}, what failed)"""
    daily, failed = {}, []
    for name, key in shares.items():
        limiter.wait()
        try:
            text = fetch(f"{BASE_URL}/{quote(key, safe='')}/days/1/{last.isoformat()}/{FIRST.isoformat()}")
            rows = sorted((date.fromisoformat(row[0][:10]), *map(float, row[1:5]), int(row[5]))
                          for row in json.loads(text)["data"]["candles"])
        except (PriceError, ValueError, KeyError, TypeError, IndexError) as error:
            failed.append(f"{name}: {type(error).__name__}: {error}"[:120])
            continue
        if rows:
            daily[name] = rows
    return daily, failed


def read_record(path: Path) -> list[Record]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as file:
        return [Record(date.fromisoformat(row["decided"]), row["written"], float(row["part_in"]))
                for row in csv.DictReader(file)]


def add_record(path: Path, record: Record) -> None:
    """Adds one line at the end. Earlier lines are never rewritten."""
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        if new:
            writer.writerow(FIELDS)
        writer.writerow([record.decided.isoformat(), record.written, f"{record.part_in:.4f}"])


def deadline(day: date) -> datetime:
    day += timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return datetime.combine(day, DEADLINE, INDIA)


def decide(market, records: list[Record], now: datetime) -> Record:
    """The decision made at the close of this week's first trading day."""
    this_week = [n for n, day in enumerate(market.days) if steady.week(day) == steady.week(now.date())]
    if not this_week:
        raise Refused("No close from this week yet. Run it on the morning after the week's first trading day.")
    n = this_week[0]
    day = market.days[n]
    if any(steady.week(r.decided) == steady.week(day) for r in records):
        raise Refused("This week's decision is already written down.")
    if day == now.date() and now.time() < PRICES_READY:
        raise Refused("Today's close is not final yet. Run it tomorrow morning.")
    if now > deadline(day):
        raise Refused(f"Too late for this week: the decision had to be written before "
                      f"{deadline(day):%a %d %b %H:%M}. Nothing is filled in afterwards.")
    missing = sorted(s for s in market.members[n] if day not in market.where.get(s, {}))
    if missing:
        raise Refused(f"No close on {day} for: {', '.join(missing)}. Try again later.")
    if n < 20 or any(len(market.moves[i]) < 45 for i in range(n - 19, n + 1)):
        raise Refused("Fewer than 45 shares on one of the last 20 days. Information is missing.")
    before = records[-1].part_in if records else steady.calm_size(market)[n - 1]["*"]
    return Record(day, now.isoformat(timespec="minutes"), steady.calm(market, n, before))


def score(market, records: list[Record]) -> dict:
    """{name: (days, total change, worst fall)} from the recorded decisions only, with the tester's costs."""
    if not records or records[0].decided not in market.days:
        return {}
    start = market.days.index(records[0].decided)
    view = SimpleNamespace(days=market.days[start:], moves=market.moves[start:])
    recorded, held, waiting = [], 0.0, list(records)
    for day in view.days:
        while waiting and waiting[0].decided <= day:
            held = waiting.pop(0).part_in
        recorded.append({"*": held})  # a missed week keeps what was already held
    found = {}
    for name, wanted in (("calm_size", recorded), ("hold", [{"*": 1.0}] * len(view.days)),
                         ("half", [{"*": 0.5}] * len(view.days))):
        level = peak = 1.0
        worst = 0.0
        changes = steady.play(view, wanted, records[0].decided.year, date.max.year)
        for _, gain in changes:
            level *= 1 + gain
            peak = max(peak, level)
            worst = min(worst, level / peak - 1)
        if changes:
            found[name] = (len(changes), level - 1, worst)
    return found


def main(arguments, fetch=None, now: datetime | None = None, record: Path = RECORD) -> int:
    if arguments not in ([], ["check"], ["score"]):
        print("Use: forward_test.py [check|score]")
        return 2
    now = now or datetime.now(INDIA)
    try:
        fetch = fetch or named_fetch(load_token())
    except PriceError as error:
        print(f"Not started: {error}")
        return 1
    shares = read_shares(ROOT / "config" / "nifty50" / "codes.txt")
    daily, failed = download(fetch, shares, now.date(), RateLimiter())
    print(f"Got daily prices for {len(daily)} of {len(shares)} shares.")
    for line in failed[:5]:
        print("failed", line)
    if not daily:
        return 1
    market = Recent(daily, read_members(LISTS / "members.txt"))
    print(f"Latest close: {market.days[-1]}.")
    records = read_record(record)
    if arguments == ["score"]:
        found = score(market, records)
        if not found:
            print("Nothing to score yet.")
        for name, (days, total, worst) in found.items():
            print(f"  {name:10} {100 * total:+6.2f}% over {days} days, worst fall {100 * worst:6.2f}%")
        if found:
            print("Too short to show anything under a year, and a year would not prove skill.")
        return 0
    try:
        decision = decide(market, records, now)
    except Refused as why:
        print(why)
        return 1
    share = f"{100 * decision.part_in:.0f}% of the money in, from the close of {decision.decided}"
    if arguments == ["check"]:
        print(f"Ready. It would write: {share}. Nothing was written.")
        return 0
    add_record(record, decision)
    print(f"Written down: {share}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
