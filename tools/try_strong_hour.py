"""Tries the "strong first hour" idea on 2022 and 2023 only. The checks are in docs/strong-hour.md.

    .venv/bin/python tools/try_strong_hour.py data/history-YYYY-MM-DD.db

It reads through research_data.py, so the judged years are never read. It places no order and never
goes to the internet. It can take a few hours: on a Mac start it with `caffeinate -i` in front.
The result is written beside the database and is never overwritten.

Upstox prices are for private use: never share the file or what is read from it.
"""

import random
import sys
from collections.abc import Mapping, Sequence
from decimal import ROUND_CEILING, ROUND_FLOOR
from pathlib import Path

from research_data import learning_days  # also puts src on the path

import strong_hour
from gems.bars import INDIA
from gems.history_test import Costs, Result, low_end, run, upstox_intraday_costs, verdict
from gems.risk_limits import RiskLimits, load_limits
from gems.run_history_test import LISTS, read_sectors
from gems.strategies.breakout import TARGET_IN_STOP_DISTANCES, TICK
from gems.trade_idea import TradeIdea

SLIPPAGE, WIDER_SLIPPAGE = "0.05", "0.10"  # percent, as in the history test


def recording(distances: dict):
    """The idea itself, noting how far below the buy each stop was, to copy onto the random buys."""

    def strategy(bars):
        idea = strong_hour.evaluate(bars)
        if idea is not None:
            day = idea.created_at.date()
            distances[(day, idea.symbol)] = (idea.buy_price - idea.stop_price) / idea.buy_price
        return idea

    return strategy


def random_buying(days, real: Sequence[Result], distances: Mapping, sectors: Mapping[str, str],
                  limits: RiskLimits, costs: Costs, runs: int = 20, seed: int = 1) -> list[float]:
    """Average R of each run of buying the same shares at 10:15 on random days, with the same exits:
    the stop as far below (as a share of the price), the same target and the same time limit."""
    chooser = random.Random(seed)
    usable = sorted(days)[1:]
    averages, trades = [], 0
    for _ in range(runs):
        picks = {}
        for result in real:
            options = [d for d in usable if result.symbol in days[d]]
            picks[(result.symbol, chooser.choice(options))] = distances[(result.day, result.symbol)]

        def strategy(bars):
            if len(bars) != strong_hour.FIRST_HOUR_BARS:
                return None
            last = bars[-1]
            created = last.end.astimezone(INDIA)
            distance = picks.get((last.symbol, created.date()))
            if distance is None:
                return None
            buy = last.close
            stop = (buy * (1 - distance) / TICK).to_integral_value(rounding=ROUND_FLOOR) * TICK
            target = ((buy + TARGET_IN_STOP_DISTANCES * (buy - stop)) / TICK).to_integral_value(
                rounding=ROUND_CEILING) * TICK
            if not 0 < stop < buy:
                return None
            return TradeIdea(
                idea_id=f"random:{last.symbol}:{created.isoformat()}", symbol=last.symbol,
                strategy="random buying", buy_price=buy, stop_price=stop, target_price=target,
                created_at=created, expires_at=created + strong_hour.TIME_LIMIT,
                reasons=("random buying, for comparison",))

        made = run(days, sectors, limits, costs, strategy)
        trades += len(made)
        averages.append(float(sum(r.r for r in made) / len(made)) if made else 0.0)
    if not trades:
        raise ValueError("random buying made no trades, so there is nothing to compare with")
    return averages


def judge(days, sectors: Mapping[str, str], limits: RiskLimits, runs: int = 20, say=print) -> str:
    """The whole try on these days, as text."""
    distances: dict = {}
    say("Running the idea at normal costs...")
    real = run(days, sectors, limits, upstox_intraday_costs(SLIPPAGE), recording(distances))
    if not real:
        return "The idea made no trades on these days, so there is nothing to judge.\n"
    say(f"{len(real)} trades. Running it again at double slippage...")
    wider = run(days, sectors, limits, upstox_intraday_costs(WIDER_SLIPPAGE), strong_hour.evaluate)
    say(f"Now {runs} runs of random buying. This is the slow part...")
    others = random_buying(days, real, distances, sectors, limits, upstox_intraday_costs(SLIPPAGE), runs)
    found = verdict(real, others, wider)

    lines = [f"Strong first hour, tried on {min(days)} to {max(days)}. One run. Practice only.", "",
             f"Trades: {found['trades']}.  Average R after costs: {found['average_r']:.4f}",
             f"Low end of the 95% range: {low_end(real):.4f}",
             f"At {WIDER_SLIPPAGE}% slippage: average {found['wider_average_r']:.4f} R",
             f"Random buying with the same exits: average {sum(others) / len(others):.4f} R. "
             f"The idea was better than {found['random_runs_beaten']} of {len(others)} runs."]
    lines += [f"  {'PASS' if ok else 'FAIL'}  {name}" for name, ok in found["checks"].items()]
    for year in sorted({r.day.year for r in real}):
        part = [r.r for r in real if r.day.year == year]
        lines.append(f"  {year}: {len(part)} trades, average {float(sum(part) / len(part)):.4f} R")
    lines += ["", ("PASSED on the learning years. That only earns judging on days after 26 December 2026."
                   if found["passed"] else "FAILED on the learning years. Do not take it further as it is.")]
    return "\n".join(lines) + "\n"


def main(arguments: Sequence[str]) -> int:
    if len(arguments) != 1:
        print("Use: try_strong_hour.py data/history-YYYY-MM-DD.db")
        return 2
    database = Path(arguments[0])
    result_file = database.with_name(f"{database.stem}-strong-hour-result.txt")
    if result_file.exists():
        print(f"Not started: {result_file.name} exists. This idea is tried once; a changed rule is a new try.")
        return 2
    try:
        days = learning_days(database)
    except ValueError as error:
        print(error)
        return 2
    if len(days) < 2:
        print("Not enough complete learning days in this file.")
        return 1
    text = judge(days, read_sectors(LISTS / "sectors.txt"), load_limits())
    result_file.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
