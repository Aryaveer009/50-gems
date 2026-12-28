"""Strong first hour: buy at 10:15 a share that rose strongly and stayed strong. See docs/strong-hour.md.

An idea only. It has not been tested on real prices and is not shown to make money. It places no order.
"""

import sys
from collections.abc import Sequence
from datetime import datetime, time, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402
from gems.strategies.breakout import SELL_EVERYTHING_AT, TARGET_IN_STOP_DISTANCES, TICK  # noqa: E402
from gems.trade_idea import TradeIdea  # noqa: E402

# Written down before any test. Changing one is a new version: raise the count in docs/strategy_registry.md.
FIRST_HOUR_BARS = 12  # 09:15 to 10:15
RISE_PCT = Decimal("1")  # from the day's open to the 10:15 close
TOP_PART = Decimal("0.25")  # the close is in the top quarter of the hour's range
TIME_LIMIT = timedelta(minutes=270)  # the longest config/risk.yaml allows, so it ends at 14:45


def _to_tick(price: Decimal, rounding: str) -> Decimal:
    return (price / TICK).to_integral_value(rounding=rounding) * TICK


def evaluate(bars: Sequence[Bar]) -> TradeIdea | None:
    """Look at one share's completed bars of one day. It speaks only once, on the bar ending at 10:15."""
    if len(bars) != FIRST_HOUR_BARS:
        return None
    if len({bar.symbol for bar in bars}) != 1:
        raise ValueError("all bars must be for the same share")
    if bars[0].start.astimezone(INDIA).time() != time(9, 15):
        return None
    if any(later.start - earlier.start != BAR_LENGTH for earlier, later in zip(bars, bars[1:])):
        return None  # a gap: information is missing

    last = bars[-1]
    buy, opened = last.close, bars[0].open
    high, low = max(bar.high for bar in bars), min(bar.low for bar in bars)
    if buy < opened * (1 + RISE_PCT / 100) or buy < high - TOP_PART * (high - low):
        return None
    stop = _to_tick(low, ROUND_FLOOR)
    if stop <= 0:
        return None

    created = last.end.astimezone(INDIA)
    return TradeIdea(
        idea_id=f"strong_first_hour:{last.symbol}:{last.start.astimezone(INDIA).isoformat()}",
        symbol=last.symbol,
        strategy="strong_first_hour",
        buy_price=buy,
        stop_price=stop,
        target_price=_to_tick(buy + TARGET_IN_STOP_DISTANCES * (buy - stop), ROUND_CEILING),
        created_at=created,
        expires_at=min(created + TIME_LIMIT, datetime.combine(created.date(), SELL_EVERYTHING_AT, INDIA)),
        reasons=(f"Rose at least {RISE_PCT}% in the first hour and closed near its high",),
    )
