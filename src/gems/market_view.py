"""What the Market page shows about the prices collected on this computer. It only reads."""

from dataclasses import dataclass
from datetime import date, datetime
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
