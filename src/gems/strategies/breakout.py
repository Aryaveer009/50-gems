"""Breakout: the price closes above its recent high. See docs/breakout.md.

It only suggests. It never decides how many shares and never places an order.
It gives no expected gain, because nothing has been tested yet.
"""

from collections.abc import Sequence
from datetime import datetime, time, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from gems.bars import BAR_LENGTH, INDIA, Bar
from gems.trade_idea import TradeIdea

# Fixed before any real price is tested. Changing them later spoils the history test.
LOOKBACK = 12  # bars, which is one hour
STOP_IN_RANGES = Decimal("1.5")
TARGET_IN_STOP_DISTANCES = Decimal("2")
TIME_LIMIT = timedelta(minutes=90)
SELL_EVERYTHING_AT = time(15, 0)  # India time
TICK = Decimal("0.05")  # smallest price step used for stop and target


def _to_tick(price: Decimal, rounding: str) -> Decimal:
    return (price / TICK).to_integral_value(rounding=rounding) * TICK


def evaluate(bars: Sequence[Bar]) -> TradeIdea | None:
    """Look at completed bars, oldest first. The last one is the bar that just ended.

    Returns None when there is no fresh breakout, or when bars are missing.
    """
    if len(bars) < LOOKBACK + 2:
        return None
    window = bars[-(LOOKBACK + 2):]
    if len({bar.symbol for bar in window}) != 1:
        raise ValueError("all bars must be for the same share")
    if any(later.start - earlier.start != BAR_LENGTH for earlier, later in zip(window, window[1:])):
        return None  # a gap, a repeat, wrong order or a new day: information is missing

    *history, previous, last = window
    before_last = window[1:-1]
    level = max(bar.high for bar in before_last)
    if last.close <= level:
        return None
    if previous.close > max(bar.high for bar in history):
        return None  # it had already broken out on the bar before

    return idea_from(
        before_last, last,
        f"Closed at {last.close}, above the highest price of the last {LOOKBACK} bars ({level})")


def idea_from(before_last: Sequence[Bar], last: Bar, reason: str,
              time_limit: timedelta = TIME_LIMIT) -> TradeIdea | None:
    """Buy at the last close, with stop and target set from the bars before it.

    The history test also uses this for random buying, so both exit the same way.
    """
    created = last.end.astimezone(INDIA)
    close_of_day = datetime.combine(created.date(), SELL_EVERYTHING_AT, INDIA)
    if created >= close_of_day:
        return None

    average_range = sum(bar.high - bar.low for bar in before_last) / len(before_last)
    if average_range <= 0:
        return None
    buy = last.close
    stop = _to_tick(buy - STOP_IN_RANGES * average_range, ROUND_FLOOR)
    if stop <= 0:
        return None
    target = _to_tick(buy + TARGET_IN_STOP_DISTANCES * (buy - stop), ROUND_CEILING)

    return TradeIdea(
        idea_id=f"breakout:{last.symbol}:{last.start.astimezone(INDIA).isoformat()}",
        symbol=last.symbol,
        strategy="breakout",
        buy_price=buy,
        stop_price=stop,
        target_price=target,
        created_at=created,
        expires_at=min(created + time_limit, close_of_day),
        reasons=(reason,),
    )
