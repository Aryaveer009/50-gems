"""Says which days of collected prices are complete, for Gate 1's "10 clean days".

A day is clean when every watched share has every 5-minute bar from the time the
market opens through the bar that starts at the time everything must be sold (the
15:00 bar, which ends at 15:05). Selling at 15:00 needs a price then, and the history
test rules ask for every bar up to 15:05. It cannot tell whether a saved bar itself
missed some prices.

    python src/gems/collection_report.py SHARE1 SHARE2 ...
"""

import sys
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gems.bar_store import BarStore
from gems.bars import BAR_LENGTH, INDIA
from gems.kill_switch import data_folder
from gems.risk_limits import RiskLimits, load_limits

CLEAN_DAYS_NEEDED = 10


def expected_starts(day: date, limits: RiskLimits) -> list[datetime]:
    start = datetime.combine(day, limits.market_opens_at, INDIA)
    end = datetime.combine(day, limits.sell_everything_at, INDIA)
    starts = []
    while start <= end:  # the bar that starts at the sell time counts
        starts.append(start)
        start += BAR_LENGTH
    return starts


def missing_bars(store: BarStore, symbols: Sequence[str], day: date,
                 limits: RiskLimits) -> dict[str, list[datetime]]:
    """Share to the bar times it lacks. Empty means the day is clean."""
    if not symbols:
        raise ValueError("name the shares that should have been collected")
    expected = expected_starts(day, limits)
    missing = {}
    for symbol in symbols:
        saved = {bar.start for bar in store.day(symbol, day)}
        gaps = [start for start in expected if start not in saved]
        if gaps:
            missing[symbol] = gaps
    return missing


def main(symbols: list[str], path: Path | None = None) -> int:
    if not symbols:
        print("Name the shares that should have been collected, separated by spaces.")
        return 2
    path = path or data_folder() / "prices.db"
    if not path.exists():
        print("No prices have been collected yet.")
        return 1
    store, limits, clean = BarStore(path), load_limits(), 0
    for day in store.days():
        if day.weekday() >= 5:
            continue
        missing = missing_bars(store, symbols, day, limits)
        if not missing:
            clean += 1
            print(f"{day}  clean")
        for symbol, gaps in missing.items():
            print(f"{day}  {symbol}: {len(gaps)} bars missing, first at {gaps[0]:%H:%M}")
    print(f"Clean days: {clean} of the {CLEAN_DAYS_NEEDED} needed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
