"""What the Market page shows about the prices collected on this computer. It only reads."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from gems.bar_store import BarStore
from gems.bars import Bar
from gems.collection_report import expected_starts, missing_bars
from gems.risk_limits import RiskLimits


@dataclass
class Day:
    bars: list[Bar]
    times: list[datetime]  # every 5-minute start wanted so far, saved or not
    last: Decimal
    change: Decimal  # since the day's first saved price
    change_pct: Decimal
    high: Decimal
    low: Decimal
    until: datetime  # when the newest saved bar ended
    expected: int  # bars a complete day has
    missing: int


def combine(bars: list[Bar], times: list[datetime], minutes: int) -> tuple[list[Bar], list[datetime]]:
    """5-minute bars added up into longer candles, counted from the day's first wanted bar.

    A candle with a bar missing inside it is left out. Only the newest may still be building.
    """
    if minutes == 5 or not times:
        return bars, times
    opened, step = times[0], timedelta(minutes=minutes)
    start_of = lambda moment: opened + (moment - opened) // step * step
    have = {bar.start: bar for bar in bars}
    groups: dict[datetime, list[datetime]] = {}
    for moment in times:
        groups.setdefault(start_of(moment), []).append(moment)
    candles = []
    for start, wanted in groups.items():
        if all(moment in have for moment in wanted):
            parts = [have[moment] for moment in wanted]
            candles.append(Bar(parts[0].symbol, start, parts[0].open, max(p.high for p in parts),
                               min(p.low for p in parts), parts[-1].close, sum(p.volume for p in parts)))
    return candles, list(groups)


def average(candles: list[Bar], times: list[datetime], length: int) -> list[tuple[datetime, Decimal]]:
    """The mean close of the last `length` candles, only where none of them is missing."""
    have = {candle.start: candle.close for candle in candles}
    points = []
    for end in range(length, len(times) + 1):
        window = times[end - length:end]
        if all(moment in have for moment in window):
            points.append((window[-1], sum(have[moment] for moment in window) / length))
    return points


class Collected:
    def __init__(self, store: BarStore, symbols: list[str]):
        self.store = store
        self.symbols = symbols

    def days(self, symbol: str) -> list[date]:
        """Newest first."""
        return [day for day in reversed(self.store.days()) if self.store.day(symbol, day)]

    def day(self, symbol: str, day: date, limits: RiskLimits) -> Day:
        bars = self.store.day(symbol, day)
        expected = expected_starts(day, limits)
        have = {bar.start for bar in bars}
        newest = bars[-1].start
        change = bars[-1].close - bars[0].open
        return Day(
            bars=bars,
            times=[start for start in expected if start <= newest],
            last=bars[-1].close,
            change=change,
            change_pct=change * 100 / bars[0].open,
            high=max(bar.high for bar in bars),
            low=min(bar.low for bar in bars),
            until=bars[-1].end,
            expected=len(expected),
            missing=sum(start not in have for start in expected),
        )

    def clean_days(self, symbols: list[str], limits: RiskLimits) -> int:
        return sum(day.weekday() < 5 and not missing_bars(self.store, symbols, day, limits)
                   for day in self.store.days())


def collected(folder: Path) -> Collected | None:
    """None when nothing has been collected. Looking never creates the file."""
    path = folder / "prices.db"
    if not path.exists():
        return None
    store = BarStore(path)
    symbols = store.symbols()
    return Collected(store, symbols) if symbols else None
