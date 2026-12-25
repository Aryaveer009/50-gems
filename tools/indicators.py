"""The usual technical indicators, worked out from one day's 5-minute bars.

Conventions: an EMA starts at the plain average of its first `period` values, with alpha = 2/(period+1).
RSI, ATR and ADX use Wilder's smoothing (alpha = 1/period), also started at a plain average.
Every function returns None while there are not yet enough bars. The periods are the usual ones and have
not been tested or tuned.
"""

from collections.abc import Sequence
from statistics import fmean, pstdev

from gems.bars import Bar


def sma(values: Sequence[float], period: int) -> float | None:
    return fmean(values[-period:]) if len(values) >= period else None


def _smoothed(values: Sequence[float], period: int, alpha: float) -> list[float]:
    if len(values) < period:
        return []
    result = [fmean(values[:period])]
    for value in values[period:]:
        result.append(result[-1] + alpha * (value - result[-1]))
    return result


def ema(values: Sequence[float], period: int) -> float | None:
    series = _smoothed(values, period, 2 / (period + 1))
    return series[-1] if series else None


def rsi(closes: Sequence[float], period: int = 14) -> float | None:
    changes = [later - earlier for earlier, later in zip(closes, closes[1:])]
    gains = _smoothed([max(c, 0.0) for c in changes], period, 1 / period)
    losses = _smoothed([max(-c, 0.0) for c in changes], period, 1 / period)
    if not gains:
        return None
    if not losses[-1]:
        return 100.0 if gains[-1] else 50.0
    return 100 - 100 / (1 + gains[-1] / losses[-1])


def macd(closes: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[float, float] | None:
    """(MACD, its signal line)."""
    quick, slow_line = _smoothed(closes, fast, 2 / (fast + 1)), _smoothed(closes, slow, 2 / (slow + 1))
    if not slow_line:
        return None
    line = [q - s for q, s in zip(quick[slow - fast:], slow_line)]
    smooth = _smoothed(line, signal, 2 / (signal + 1))
    return (line[-1], smooth[-1]) if smooth else None


def bollinger(closes: Sequence[float], period: int = 20, width: float = 2.0) -> tuple[float, float, float] | None:
    """(lower, middle, upper)."""
    if len(closes) < period:
        return None
    middle, spread = fmean(closes[-period:]), width * pstdev(closes[-period:])
    return middle - spread, middle, middle + spread


def _true_ranges(bars: Sequence[Bar]) -> list[float]:
    return [float(max(b.high - b.low, abs(b.high - a.close), abs(b.low - a.close)))
            for a, b in zip(bars, bars[1:])]


def atr(bars: Sequence[Bar], period: int = 14) -> float | None:
    series = _smoothed(_true_ranges(bars), period, 1 / period)
    return series[-1] if series else None


def adx(bars: Sequence[Bar], period: int = 14) -> float | None:
    """How strong a trend is, 0 to 100, whichever its direction."""
    up = [float(b.high - a.high) for a, b in zip(bars, bars[1:])]
    down = [float(a.low - b.low) for a, b in zip(bars, bars[1:])]
    plus = _smoothed([u if u > d and u > 0 else 0.0 for u, d in zip(up, down)], period, 1 / period)
    minus = _smoothed([d if d > u and d > 0 else 0.0 for u, d in zip(up, down)], period, 1 / period)
    ranges = _smoothed(_true_ranges(bars), period, 1 / period)
    strength = []
    for p, m, r in zip(plus, minus, ranges):
        total = p + m
        strength.append(100 * abs(p - m) / total if r and total else 0.0)
    series = _smoothed(strength, period, 1 / period)
    return series[-1] if series else None


def stochastic(bars: Sequence[Bar], period: int = 14) -> float | None:
    """Where the close sits between the low (0) and high (100) of the last `period` bars."""
    if len(bars) < period:
        return None
    low = min(b.low for b in bars[-period:])
    high = max(b.high for b in bars[-period:])
    return float((bars[-1].close - low) / (high - low) * 100) if high > low else 50.0


def donchian(bars: Sequence[Bar], period: int = 20) -> tuple[float, float] | None:
    """(lowest low, highest high) of the `period` bars before the last one."""
    if len(bars) <= period:
        return None
    window = bars[-period - 1:-1]
    return float(min(b.low for b in window)), float(max(b.high for b in window))


def readings(bars: Sequence[Bar]) -> str:
    """One line in words and plain numbers, with no prices in it. Shown as evidence, never voted on."""
    closes = [float(b.close) for b in bars]
    found = []
    strength = rsi(closes)
    if strength is not None:
        found.append(f"RSI {strength:.0f}")
    lines = macd(closes)
    if lines:
        found.append(f"MACD {'above' if lines[0] > lines[1] else 'below'} its signal")
    fast, slow = ema(closes, 9), ema(closes, 21)
    if fast is not None and slow is not None:
        found.append(f"9 EMA {'above' if fast > slow else 'below'} 21 EMA")
    bands = bollinger(closes)
    if bands:
        where = "above the upper" if closes[-1] > bands[2] else "below the lower" if closes[-1] < bands[0] else "inside the"
        found.append(f"{where} Bollinger band{'s' if where == 'inside the' else ''}")
    trend = adx(bars)
    if trend is not None:
        found.append(f"ADX {trend:.0f}")
    position = stochastic(bars)
    if position is not None:
        found.append(f"stochastic {position:.0f}")
    swing = atr(bars)
    if swing is not None:
        found.append(f"ATR {swing / closes[-1] * 100:.2f}% of price")
    channel = donchian(bars)
    if channel:
        found.append("above the 20-bar high" if closes[-1] > channel[1]
                     else "below the 20-bar low" if closes[-1] < channel[0] else "inside the 20-bar range")
    return ", ".join(found) if found else "not enough bars yet for the indicators"
