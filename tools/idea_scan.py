"""Shows when each strategy idea would have spoken up on one collected day. Practice only, not advice.

    .venv/bin/python tools/idea_scan.py              (the last day collected)
    .venv/bin/python tools/idea_scan.py 2026-12-23

The three new ideas are written down in docs/request-half-a-strategies.md. None of them, and not the
breakout either, has been shown to make money. It only reads the saved bars and places no order.
Do not change a setting because of what it shows: that spoils any later test.
"""

import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, time
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402
from gems.kill_switch import data_folder  # noqa: E402
from gems.strategies.breakout import LOOKBACK, evaluate, idea_from  # noqa: E402
from gems.trade_idea import TradeIdea  # noqa: E402

FIRST_BAR = time(9, 15)
ABOVE_AVERAGE_BARS = 6  # vwap_pullback
VOLUME_TIMES = 2  # morning_high
DROP_IN_RANGES = 2  # dip_bounce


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


IDEAS = {
    "breakout": evaluate,
    "vwap_pullback": vwap_pullback,
    "morning_high": morning_high,
    "dip_bounce": dip_bounce,
}


def signals(bars: Sequence[Bar]) -> list[TradeIdea]:
    """Every idea any strategy would have had, each seeing only the bars finished by then."""
    whole = whole_from_open(bars)
    found = [strategy(whole[:end]) for end in range(1, len(whole) + 1) for strategy in IDEAS.values()]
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
    for symbol in store.symbols():
        bars = store.day(symbol, day)
        if not bars:
            continue
        whole = whole_from_open(bars)
        if len(whole) < len(bars):
            after = f"after {whole[-1].end.astimezone(INDIA):%H:%M}" if whole else "at all"
            short.append(f"{symbol}: a bar is missing, so it is not looked at {after}")
        if whole:
            moves[symbol] = whole[-1].close / whole[0].open
        found += signals(bars)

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
