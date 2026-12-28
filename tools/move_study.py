"""How far do NIFTY 50 shares move, compared with what a trade costs? 2022 and 2023 only.

No strategy is tested and nothing is ordered. It reads through research_data.py, so the judged years
(2024 onwards) are never read. See docs/move-study.md.

    .venv/bin/python tools/move_study.py data/history-YYYY-MM-DD.db

Upstox prices are for private use: never share the file or what is read from it.
"""

import sys
from collections.abc import Sequence
from datetime import time
from decimal import Decimal
from pathlib import Path
from statistics import mean, median

from research_data import learning_days  # also puts src on the path

from gems.bars import INDIA, Bar
from gems.history_test import upstox_intraday_costs

ORDER = 20000  # rupees: the largest position our limits allow on 1,00,000
SLIPPAGE_PCT = "0.05"  # on each buy and sell
LAST_BAR = time(14, 55)  # the bar that ends at 15:00
SAME_DAY = ("1 hour", "10:15 to 15:00")
DAYS_HELD = {"1 day": 1, "5 days": 5, "20 days": 20}


def same_day_cost() -> float:
    """Buying and selling ORDER rupees on one day, as a share of the order."""
    costs = upstox_intraday_costs(SLIPPAGE_PCT)
    return float(costs.of(Decimal(ORDER), "buy") + costs.of(Decimal(ORDER), "sell")) / ORDER


def overnight_cost() -> float:
    """The same, sold on a later day. Upstox delivery charges, read on 26 December 2026.

    Brokerage 20 rupees an order, STT 0.1% each way, stamp duty 0.015% on the buy, NSE 0.00307%, SEBI
    0.0001% and IPFT 0.0001% each way, demat 20 rupees on the sale, GST 18% on brokerage, NSE, IPFT and demat.
    """
    brokerage = 20 * 2
    stt = ORDER * 0.001 * 2
    stamp = ORDER * 0.00015
    exchange = ORDER * (0.0000307 + 0.000001) * 2  # NSE and IPFT
    sebi = ORDER * 0.000001 * 2
    demat = 20
    gst = 0.18 * (brokerage + exchange + demat)
    slippage = ORDER * float(SLIPPAGE_PCT) / 100 * 2
    return (brokerage + stt + stamp + exchange + sebi + demat + gst + slippage) / ORDER


def moves(days: dict[object, dict[str, Sequence[Bar]]]) -> dict[str, list[float]]:
    """{how long held: price changes as a share of the buy price}, one for each share and start."""
    table = [{symbol: {b.start.astimezone(INDIA).time(): float(b.close) for b in bars}
              for symbol, bars in days[day].items()} for day in sorted(days)]
    found: dict[str, list[float]] = {name: [] for name in (*SAME_DAY, *DAYS_HELD)}
    for index, shares in enumerate(table):
        for symbol, close in shares.items():
            for hour in (10, 11, 12, 13):
                found["1 hour"].append(close[time(hour + 1, 10)] / close[time(hour, 10)] - 1)
            found["10:15 to 15:00"].append(close[LAST_BAR] / close[time(10, 10)] - 1)
            for name, ahead in DAYS_HELD.items():
                if index + ahead < len(table) and symbol in table[index + ahead]:
                    found[name].append(table[index + ahead][symbol][LAST_BAR] / close[LAST_BAR] - 1)
    return found


def right_needed(cost: float, average_move: float) -> float:
    """How often the direction must be right to break even, if a win or a loss is the average move.

    Above 1 means no rate of being right is enough.
    """
    return 0.5 + cost / (2 * average_move)


def main(arguments: Sequence[str]) -> int:
    if len(arguments) != 1:
        print("Use: move_study.py data/history-YYYY-MM-DD.db")
        return 2
    try:
        days = learning_days(Path(arguments[0]))
    except ValueError as error:
        print(error)
        return 2
    if not days:
        print("No complete learning days in this file.")
        return 1
    same_day, overnight = same_day_cost(), overnight_cost()
    print(f"Days {min(days)} to {max(days)} ({len(days)}). Cost of a {ORDER} rupee trade: same day "
          f"{same_day:.3%}, held overnight {overnight:.3%}.")
    print("held for | samples | typical move | average move | cost | right needed out of 10")
    for name, values in moves(days).items():
        if not values:
            continue
        sizes = [abs(value) for value in values]
        cost = same_day if name in SAME_DAY else overnight
        print(f"{name} | {len(sizes)} | {median(sizes):.2%} | {mean(sizes):.2%} | {cost:.2%} | "
              f"{right_needed(cost, mean(sizes)) * 10:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
