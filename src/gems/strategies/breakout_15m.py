"""Breakout on 15-minute candles, built from the saved 5-minute bars. See docs/breakout.md.

The same rule as breakout.py: the price closes above its high of the last hour. Longer candles move
further, so the cost of a trade is a smaller part of the amount risked. Nothing here is tested on
real prices yet. It only suggests and never places an order.
"""

from collections.abc import Sequence
from datetime import timedelta

from gems.bars import BAR_LENGTH, INDIA, Bar
from gems.strategies.breakout import idea_from
from gems.trade_idea import TradeIdea

# Fixed before any history is downloaded, from cost arithmetic only. Changing them later spoils the test.
MINUTES = 15
PER_CANDLE = 3  # 5-minute bars
LOOKBACK = 4  # candles, which is one hour, as before
TIME_LIMIT = timedelta(minutes=270)  # 18 candles, as before, and never past 15:00


def candles(bars: Sequence[Bar]) -> list[Bar]:
    """The whole 15-minute candles (09:15, 09:30 and so on) in one share's bars, oldest first.

    A candle with a 5-minute bar missing is left out. A candle's `start` is its first bar's, and
    only its prices and volume are used.
    """
    made = []
    for index, first in enumerate(bars):
        if first.start.astimezone(INDIA).minute % MINUTES:
            continue
        three = bars[index:index + PER_CANDLE]
        if len(three) < PER_CANDLE or any(b.start - a.start != BAR_LENGTH for a, b in zip(three, three[1:])):
            continue
        made.append(Bar(first.symbol, first.start, first.open, max(b.high for b in three),
                        min(b.low for b in three), three[-1].close, sum(b.volume for b in three)))
    return made


def evaluate(bars: Sequence[Bar]) -> TradeIdea | None:
    """Look at completed 5-minute bars, oldest first. It only speaks when a 15-minute candle has just ended.

    Returns None when there is no fresh breakout, or when bars are missing.
    """
    needed = (LOOKBACK + 2) * PER_CANDLE
    if len(bars) < needed or bars[-1].end.astimezone(INDIA).minute % MINUTES:
        return None
    window = bars[-needed:]
    if len({bar.symbol for bar in window}) != 1:
        raise ValueError("all bars must be for the same share")
    if any(later.start - earlier.start != BAR_LENGTH for earlier, later in zip(window, window[1:])):
        return None  # a gap, a repeat, wrong order or a new day: information is missing

    *history, previous, last = candles(window)
    before_last = [*history[1:], previous]
    level = max(candle.high for candle in before_last)
    if last.close <= level:
        return None
    if previous.close > max(candle.high for candle in history):
        return None  # it had already broken out on the candle before

    # The last 5-minute bar ends, and closes, where the candle does.
    return idea_from(
        before_last, bars[-1],
        f"Closed at {last.close}, above the highest price of the last hour ({level}) on {MINUTES}-minute candles",
        TIME_LIMIT)
