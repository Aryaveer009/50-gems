"""Shows when each strategy idea would have spoken up on one collected day. Practice only, not advice.

    .venv/bin/python tools/idea_scan.py              (the last day collected)
    .venv/bin/python tools/idea_scan.py 2026-12-23

The eight ideas besides the breakout are written down in docs/request-half-a-strategies.md. None of them, and not the
breakout either, has been shown to make money. It only reads the saved bars and places no order.
Do not change a setting because of what it shows: that spoils any later test.
"""

import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402
from gems.kill_switch import data_folder  # noqa: E402
from gems.strategies.breakout import LOOKBACK, evaluate, idea_from  # noqa: E402
from gems.trade_idea import TradeIdea  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from indicators import bollinger, ema  # noqa: E402

FIRST_BAR = time(9, 15)
LAST_BAR_ENDS = time(15, 5)  # a day with bars up to here is whole enough to take its high from
ABOVE_AVERAGE_BARS = 6  # vwap_pullback
VOLUME_TIMES = 2  # morning_high
DROP_IN_RANGES = 2  # dip_bounce
RISE_IN_RANGES = 3  # momentum
STRONGEST = 3  # relative_strength
COMPARE_AT_LEAST = 6
FAST, SLOW = 9, 21  # ma_cross
BAND_BARS, BAND_WIDTH = 20, 2.0  # zscore_reversion


def whole_from_open(bars: Sequence[Bar]) -> list[Bar]:
    """The bars from 09:15 up to the first missing one. Nothing after a gap can be trusted."""
    whole: list[Bar] = []
    for bar in bars:
        if whole:
            if bar.start - whole[-1].start != BAR_LENGTH:
                break
        elif bar.start.astimezone(INDIA).time() != FIRST_BAR:
            break
        whole.append(bar)
    return whole


def average_prices(bars: Sequence[Bar]) -> list[Decimal]:
    """After each bar, the average price paid so far today, weighted by volume."""
    paid, shares, result = Decimal(0), 0, []
    for bar in bars:
        paid += (bar.high + bar.low + bar.close) / 3 * bar.volume
        shares += bar.volume
        result.append(paid / shares if shares else bar.close)
    return result


def _ready(bars: Sequence[Bar]) -> bool:
    return len(bars) > LOOKBACK and len(whole_from_open(bars)) == len(bars)


def _idea(name: str, bars: Sequence[Bar], reason: str) -> TradeIdea | None:
    """The breakout's own buy, stop, target and time limit, under this idea's name."""
    idea = idea_from(bars[-LOOKBACK - 1:-1], bars[-1], reason)
    if idea is None:
        return None
    return replace(idea, strategy=name, idea_id=idea.idea_id.replace("breakout:", f"{name}:", 1))


def vwap_pullback(bars: Sequence[Bar]) -> TradeIdea | None:
    if not _ready(bars):
        return None
    averages = average_prices(bars)
    before = range(len(bars) - 1 - ABOVE_AVERAGE_BARS, len(bars) - 1)
    last, average = bars[-1], averages[-1]
    if any(bars[i].close <= averages[i] for i in before):
        return None
    if bars[-2].low <= averages[-2]:
        return None  # it had already touched on the bar before
    if not (last.low <= average < last.close and last.close > last.open):
        return None
    return _idea("vwap_pullback", bars, "Came back to the day's average price and closed above it")


def morning_high(bars: Sequence[Bar]) -> TradeIdea | None:
    if not _ready(bars):
        return None
    level = max(bar.high for bar in bars[:LOOKBACK])
    last = bars[-1]
    if last.close <= level or any(bar.close > level for bar in bars[LOOKBACK:-1]):
        return None  # not above it, or not the first time
    usual = sum(bar.volume for bar in bars[-LOOKBACK - 1:-1])
    if last.volume * LOOKBACK < VOLUME_TIMES * usual or not last.volume:
        return None
    return _idea("morning_high", bars, "First close above the first hour's high, on heavy trading")


def dip_bounce(bars: Sequence[Bar]) -> TradeIdea | None:
    if not _ready(bars):
        return None
    previous, last = bars[-2], bars[-1]
    usual_range = sum(bar.high - bar.low for bar in bars[-LOOKBACK - 1:-1]) / LOOKBACK
    far_below = average_prices(bars[:-1])[-1] - DROP_IN_RANGES * usual_range
    if previous.low > far_below or last.close <= previous.high:
        return None
    return _idea("dip_bounce", bars, "Bounced after falling far below the day's average price")


def _rose_strongly(bars: Sequence[Bar]) -> bool:
    usual_range = sum(bar.high - bar.low for bar in bars[-LOOKBACK - 1:-1]) / LOOKBACK
    rise = bars[-1].close - bars[-1 - LOOKBACK].close
    return usual_range > 0 and rise >= RISE_IN_RANGES * usual_range and bars[-1].close > bars[0].open


def momentum(bars: Sequence[Bar]) -> TradeIdea | None:
    if not _ready(bars) or not _rose_strongly(bars):
        return None
    if any(_rose_strongly(bars[:end]) for end in range(LOOKBACK + 1, len(bars))):
        return None  # not the first time today
    return _idea("momentum", bars, "Rose strongly over the last hour, for the first time today")


def moves_by_time(group: Mapping[str, Sequence[Bar]]) -> dict[datetime, dict[str, Decimal]]:
    """For each moment, how far every share with all its bars so far has moved since the open."""
    moves: dict[datetime, dict[str, Decimal]] = {}
    for symbol, bars in group.items():
        whole = whole_from_open(bars)
        for bar in whole:
            moves.setdefault(bar.end, {})[symbol] = bar.close / whole[0].open
    return moves


def relative_strength(bars: Sequence[Bar], moves: Mapping) -> TradeIdea | None:
    """`moves` comes from moves_by_time. Only the moments up to the last bar are looked at."""
    if not _ready(bars):
        return None

    def leads(end: datetime) -> bool:
        group = moves.get(end, {})
        mine = group.get(bars[-1].symbol)
        if len(group) < COMPARE_AT_LEAST or mine is None or mine <= 1:
            return False
        return sum(other > mine for other in group.values()) < STRONGEST

    if not leads(bars[-1].end) or any(leads(bar.end) for bar in bars[LOOKBACK:-1]):
        return None
    return _idea("relative_strength", bars, "One of the strongest of the watched shares since the open")


def group_strategy(days: Mapping) -> Callable:
    """relative_strength for the history test's code, which shows a strategy one share at a time.
    `days` is {day: {share: bars}}."""
    worked_out: dict = {}

    def strategy(bars):
        day = bars[-1].start.astimezone(INDIA).date()
        if day not in worked_out:
            worked_out[day] = moves_by_time(days[day])
        return relative_strength(bars, worked_out[day])

    return strategy


def _crossed_up(closes: Sequence[float]) -> bool:
    return (ema(closes[:-1], FAST) <= ema(closes[:-1], SLOW)) and ema(closes, FAST) > ema(closes, SLOW)


def ma_cross(bars: Sequence[Bar]) -> TradeIdea | None:
    if len(bars) <= SLOW or not _ready(bars):
        return None
    closes = [float(bar.close) for bar in bars]
    if not _crossed_up(closes) or any(_crossed_up(closes[:end]) for end in range(SLOW + 1, len(closes))):
        return None
    return _idea("ma_cross", bars, "The 9-bar average moved above the 21-bar average, first time today")


def _back_from_low(closes: Sequence[float]) -> bool:
    before, now = bollinger(closes[:-1], BAND_BARS, BAND_WIDTH), bollinger(closes, BAND_BARS, BAND_WIDTH)
    return closes[-2] < before[0] and closes[-1] > now[0]


def zscore_reversion(bars: Sequence[Bar]) -> TradeIdea | None:
    if len(bars) <= BAND_BARS or not _ready(bars):
        return None
    closes = [float(bar.close) for bar in bars]
    if not _back_from_low(closes) or any(_back_from_low(closes[:end])
                                         for end in range(BAND_BARS + 1, len(closes))):
        return None
    return _idea("zscore_reversion", bars, "Came back from an unusually low price, first time today")


def day_before_high(days: Mapping, day: date, symbol: str) -> Decimal | None:
    """The highest price of the previous weekday, or None if that day is not whole in `days`
    ({day: {share: bars}}). After a holiday or a lost day this says nothing rather than use an older day."""
    before = day - timedelta(days=3 if day.weekday() == 0 else 1)
    bars = whole_from_open(days.get(before, {}).get(symbol, ()))
    if not bars or bars[-1].end.astimezone(INDIA).time() < LAST_BAR_ENDS:
        return None
    return max(bar.high for bar in bars)


def yesterdays_high(bars: Sequence[Bar], level: Decimal | None) -> TradeIdea | None:
    """`level` comes from day_before_high."""
    if level is None or not _ready(bars) or bars[0].open >= level:
        return None
    if bars[-1].close <= level or any(bar.close > level for bar in bars[:-1]):
        return None  # not above it, or not the first time
    return _idea("yesterdays_high", bars, "First close above yesterday's highest price")


def yesterday_strategy(days: Mapping) -> Callable:
    """yesterdays_high for code that shows a strategy only the day's bars of one share."""
    def strategy(bars):
        day = bars[-1].start.astimezone(INDIA).date()
        return yesterdays_high(bars, day_before_high(days, day, bars[-1].symbol))

    return strategy


IDEAS = {
    "breakout": evaluate,
    "vwap_pullback": vwap_pullback,
    "morning_high": morning_high,
    "dip_bounce": dip_bounce,
    "momentum": momentum,
    "ma_cross": ma_cross,
    "zscore_reversion": zscore_reversion,
}


# These two need more than one share's bars of today, so they are made from the saved days.
NEEDS_DAYS = {"relative_strength": group_strategy, "yesterdays_high": yesterday_strategy}


def rule_for(name: str, days: Mapping) -> Callable:
    """Any idea as a function of one share's bars so far. `days` is {day: {share: bars}}."""
    return IDEAS.get(name) or NEEDS_DAYS[name](days)


def signals(bars: Sequence[Bar], group: Mapping[str, Sequence[Bar]] | None = None,
            earlier: Mapping | None = None) -> list[TradeIdea]:
    """Every idea any strategy would have had, each seeing only the bars finished by then.
    With `group` (today's bars of all shares) relative_strength is included, and with `earlier`
    ({day: {share: bars}} of past days) yesterdays_high."""
    whole = whole_from_open(bars)
    strategies = list(IDEAS.values())
    if group:
        moves = moves_by_time(group)
        strategies.append(lambda seen: relative_strength(seen, moves))
    if earlier:
        strategies.append(yesterday_strategy(earlier))
    found = [strategy(whole[:end]) for end in range(1, len(whole) + 1) for strategy in strategies]
    return [idea for idea in found if idea is not None]


def main(arguments: Sequence[str], folder: Path | None = None) -> int:
    path = (folder or data_folder()) / "prices.db"
    if not path.exists():
        print("No prices have been collected yet.")
        return 1
    store = BarStore(path)
    days = store.days()
    try:
        day = date.fromisoformat(arguments[0]) if arguments else max(days, default=None)
    except ValueError:
        print("Write the day like 2026-12-23.")
        return 2
    if day not in days:
        print("No bars are saved for that day.")
        return 1

    print(f"{day}. PRACTICE ONLY, NOT ADVICE. No idea here has been shown to make money.")
    moves, found, short = {}, [], []
    group = {symbol: store.day(symbol, day) for symbol in store.symbols()}
    earlier = {past: {symbol: store.day(symbol, past) for symbol in store.symbols()} for past in days if past < day}
    for symbol, bars in group.items():
        if not bars:
            continue
        whole = whole_from_open(bars)
        if len(whole) < len(bars):
            after = f"after {whole[-1].end.astimezone(INDIA):%H:%M}" if whole else "at all"
            short.append(f"{symbol}: a bar is missing, so it is not looked at {after}")
        if whole:
            moves[symbol] = whole[-1].close / whole[0].open
        found += signals(bars, group, earlier)

    print("\nStrongest to weakest since the open (only what happened, not what comes next):")
    print("  " + (", ".join(sorted(moves, key=moves.get, reverse=True)) or "none"))
    print("\nWhen an idea spoke up (India time):")
    for idea in sorted(found, key=lambda idea: (idea.created_at, idea.symbol)):
        print(f"  {idea.created_at.astimezone(INDIA):%H:%M}  {idea.symbol:<12} {idea.strategy}")
    if not found:
        print("  none")
    for line in short:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
