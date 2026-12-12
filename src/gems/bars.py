"""A 5-minute price bar. Price collection makes these and strategies read them."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

# India has no daylight saving, so a fixed offset is exact and needs nothing installed.
INDIA = timezone(timedelta(hours=5, minutes=30))
BAR_LENGTH = timedelta(minutes=5)


@dataclass(frozen=True)
class Bar:
    symbol: str
    start: datetime  # when the five minutes began
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int

    def __post_init__(self):
        if not self.symbol:
            raise ValueError("a bar needs a symbol")
        if self.start.utcoffset() is None:
            raise ValueError("a bar's time must include a time zone")
        prices = (self.open, self.high, self.low, self.close)
        if not all(isinstance(p, Decimal) and p.is_finite() and p > 0 for p in prices):
            raise ValueError("prices must be Decimal numbers above zero")
        if not self.low <= min(self.open, self.close) <= max(self.open, self.close) <= self.high:
            raise ValueError("open and close must lie between low and high")
        if type(self.volume) is not int or self.volume < 0:
            raise ValueError("volume must be a whole number, zero or more")

    @property
    def end(self) -> datetime:
        return self.start + BAR_LENGTH
