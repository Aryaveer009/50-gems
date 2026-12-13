"""Turns a live price feed into 5-minute bars, and says when prices are too old.

No broker is connected here. Whatever delivers prices calls connected(), add(),
close_due() and disconnected(). A bar is only made if we were listening for all
of its five minutes: a bar with a piece missing is thrown away, never guessed.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from gems.bars import BAR_LENGTH, INDIA, Bar


@dataclass(frozen=True)
class Tick:
    """One trade price from the feed."""

    symbol: str
    price: Decimal
    time: datetime  # the exchange's time for this price
    quantity: int = 0  # shares traded at this price

    def __post_init__(self):
        if not isinstance(self.symbol, str) or not self.symbol.strip():
            raise ValueError("a price needs a symbol")
        if not isinstance(self.price, Decimal) or not self.price.is_finite() or self.price <= 0:
            raise ValueError(f"not a usable price: {self.price!r}")
        if self.time.utcoffset() is None:
            raise ValueError("a price's time must include a time zone")
        if type(self.quantity) is not int or self.quantity < 0:
            raise ValueError("quantity must be a whole number, zero or more")


def bar_start(moment: datetime) -> datetime:
    moment = moment.astimezone(INDIA)
    return moment.replace(minute=moment.minute - moment.minute % 5, second=0, microsecond=0)


@dataclass
class _Building:
    start: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    first: datetime
    last: datetime

    def include(self, tick: Tick) -> None:
        self.high = max(self.high, tick.price)
        self.low = min(self.low, tick.price)
        self.volume += tick.quantity
        if tick.time < self.first:  # prices can arrive out of order
            self.open, self.first = tick.price, tick.time
        if tick.time >= self.last:
            self.close, self.last = tick.price, tick.time


class PriceFeed:
    def __init__(self, oldest_price_seconds: int):
        self.oldest = timedelta(seconds=oldest_price_seconds)
        self.listening_since: datetime | None = None
        self.latest: dict[str, Tick] = {}
        self.late_prices = 0  # arrived after their bar was finished
        self._building: dict[str, _Building] = {}
        self._finished_until: dict[str, datetime] = {}

    def connected(self, now: datetime) -> None:
        self.listening_since = now

    def disconnected(self) -> None:
        """Whatever we were building now has a hole in it."""
        self.listening_since = None
        self._building.clear()
        self.latest.clear()

    def fresh(self, symbol: str, now: datetime) -> bool:
        tick = self.latest.get(symbol)
        if self.listening_since is None or tick is None:
            return False
        # A price "from the future" means a clock is wrong, so that is not fresh either.
        return abs(now - tick.time) <= self.oldest

    def add(self, tick: Tick) -> list[Bar]:
        """Take one price. Returns any bar this price shows to be finished."""
        if self.listening_since is None:
            return []
        start = bar_start(tick.time)
        current = self._building.get(tick.symbol)
        done_until = self._finished_until.get(tick.symbol)
        if (done_until and start < done_until) or (current and start < current.start):
            self.late_prices += 1
            return []
        latest = self.latest.get(tick.symbol)
        if latest is None or tick.time >= latest.time:
            self.latest[tick.symbol] = tick

        finished = []
        if current and start > current.start:
            finished = self._finish(tick.symbol)
            current = None
        if current:
            current.include(tick)
        elif start >= self.listening_since:  # else we missed the start of this bar
            self._building[tick.symbol] = _Building(
                start, tick.price, tick.price, tick.price, tick.price,
                tick.quantity, tick.time, tick.time)
        return finished

    def close_due(self, now: datetime) -> list[Bar]:
        """Finish bars whose five minutes are over, even if no newer price came."""
        due = [s for s, b in self._building.items() if now >= b.start + BAR_LENGTH]
        return [bar for symbol in due for bar in self._finish(symbol)]

    def _finish(self, symbol: str) -> list[Bar]:
        b = self._building.pop(symbol)
        self._finished_until[symbol] = b.start + BAR_LENGTH
        return [Bar(symbol, b.start, b.open, b.high, b.low, b.close, b.volume)]
