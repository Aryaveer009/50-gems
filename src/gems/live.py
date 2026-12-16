"""One practice session: prices in, bars saved, strategy asked, orders looked after.

Whatever delivers prices calls on_tick() for each one and on_time() about once a
second, so bars finish and time limits act even when no price arrives.
"""

from collections.abc import Callable, Mapping
from datetime import datetime, timedelta

from gems.bar_store import BarStore
from gems.bars import INDIA, Bar
from gems.execution import Execution
from gems.price_feed import PriceFeed, Tick
from gems.risk_engine import Decision
from gems.strategies.breakout import evaluate
from gems.trade_idea import TradeIdea

# Wait this long after a bar ends before closing it by the clock, so its last prices can arrive.
# Kept short: a strategy's idea is refused after 60 seconds, and a price is stale after 10.
LAST_PRICE_WAIT = timedelta(seconds=3)


class PracticeSession:
    def __init__(self, feed: PriceFeed, bars: BarStore, execution: Execution,
                 sectors: Mapping[str, str], strategy: Callable = evaluate):
        self.feed = feed
        self.bars = bars
        self.execution = execution
        self.sectors = sectors  # symbol to sector; an unknown share is blocked
        self.strategy = strategy
        self.decisions: list[tuple[TradeIdea, Decision]] = []

    def on_tick(self, tick: Tick, now: datetime) -> None:
        finished = self.feed.add(tick)
        if self.feed.listening_since is None:
            return
        # Orders first, so a stop is not kept waiting while the strategy thinks.
        # A price that arrived late is not the current price, however recent it is.
        newest = self.feed.latest.get(tick.symbol) is tick
        if newest and self.feed.fresh(tick.symbol, now):
            self.execution.on_price(tick.symbol, tick.price, now)
        for bar in finished:
            self._bar_finished(bar, now)

    def on_time(self, now: datetime) -> None:
        self.execution.sync(now)
        for bar in self.feed.close_due(now - LAST_PRICE_WAIT):
            self._bar_finished(bar, now)

    def _bar_finished(self, bar: Bar, now: datetime) -> None:
        if bar.start.astimezone(INDIA).time() < self.execution.limits.market_opens_at:
            return  # before the market opens: not a normal trading bar
        self.bars.save(bar)
        idea = self.strategy(self.bars.day(bar.symbol, bar.start.astimezone(INDIA).date()))
        if idea is None:
            return
        decision = self.execution.submit(
            idea, self.sectors.get(bar.symbol), now, self.feed.fresh(bar.symbol, now))
        self.decisions.append((idea, decision))
