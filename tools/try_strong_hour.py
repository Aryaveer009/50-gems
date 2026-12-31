"""Try strong_first_hour on 2022 and 2023 only. The pass checks are in docs/strong-hour.md.

    .venv/bin/python tools/try_strong_hour.py data/history-YYYY-MM-DD.db

It reads through research_data.py, so the judged years are never read. It places no order.
Upstox prices are for private use: never share the file or what is read from it.
"""

import multiprocessing
import random
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path

from research_data import learning_days  # also puts src on the path
from strong_hour import FIRST_HOUR_BARS, TIME_LIMIT, _to_tick, evaluate

from gems.bars import INDIA
from gems.history_test import Result, low_end, run, upstox_intraday_costs, verdict
from gems.risk_limits import load_limits
from gems.run_history_test import LISTS, read_sectors
from gems.strategies.breakout import SELL_EVERYTHING_AT, TARGET_IN_STOP_DISTANCES
from gems.trade_idea import TradeIdea

RUNS = 20
SEED = 1
_DAYS: dict = {}  # filled before the workers start, so each one shares it


def stop_distances(days, results: Sequence[Result]) -> list[tuple[str, Decimal]]:
    """(share, stop distance as a part of the buy price) for each real trade."""
    found = []
    for result in results:
        idea = evaluate(days[result.day][result.symbol][:FIRST_HOUR_BARS])
        found.append((result.symbol, (idea.buy_price - idea.stop_price) / idea.buy_price))
    return found


def random_picks(days, trades: Sequence[tuple[str, Decimal]], chooser: random.Random) -> dict:
    """{(share, day): stop distance}: one random day for each real trade. The first day only ranks."""
    usable = sorted(days)[1:]
    return {(symbol, chooser.choice([d for d in usable if symbol in days[d]])): distance
            for symbol, distance in trades}


def random_rule(picks: dict, own_low: bool):
    """The strategy for one random run. own_low puts the stop at that day's first-hour low instead."""

    def strategy(bars):
        if len(bars) != FIRST_HOUR_BARS:
            return None
        last = bars[-1]
        distance = picks.get((last.symbol, last.end.astimezone(INDIA).date()))
        if distance is None:
            return None
        buy = last.close
        low = min(bar.low for bar in bars) if own_low else buy * (1 - distance)
        stop = _to_tick(low, ROUND_FLOOR)
        if not 0 < stop < buy:
            return None
        created = last.end.astimezone(INDIA)
        return TradeIdea(
            idea_id=f"random:{last.symbol}:{created.isoformat()}", symbol=last.symbol, strategy="random",
            buy_price=buy, stop_price=stop,
            target_price=_to_tick(buy + TARGET_IN_STOP_DISTANCES * (buy - stop), ROUND_CEILING),
            created_at=created,
            expires_at=min(created + TIME_LIMIT, datetime.combine(created.date(), SELL_EVERYTHING_AT, INDIA)),
            reasons=("random buying, for comparison",))

    return strategy


def play(job):
    """One run over the saved days. job = (slippage, picks or None, own_low)."""
    slippage, picks, own_low = job
    strategy = evaluate if picks is None else random_rule(picks, own_low)
    sectors = read_sectors(LISTS / "sectors.txt")
    return run(_DAYS, sectors, load_limits(), upstox_intraday_costs(Decimal(slippage)), strategy)


def average(results: Sequence[Result]) -> float:
    return float(sum(r.r for r in results) / len(results)) if results else 0.0


def report(days, results, wider, matched: list[float], own_low: list[float]) -> str:
    decision = verdict(results, matched, wider)
    lines = [f"strong_first_hour on {min(days)} to {max(days)} ({len(days)} days). A trial, not the judged test.",
             f"Trades: {len(results)}. Average after costs: {average(results):.4f} R. "
             f"Low end of the 95% range: {low_end(results):.4f} R.",
             f"At 0.10% slippage: {len(wider)} trades, average {average(wider):.4f} R."]
    for year in sorted({r.day.year for r in results}):
        part = [r for r in results if r.day.year == year]
        lines.append(f"{year}: {len(part)} trades, average {average(part):.4f} R.")
    ends = {reason: sum(r.exit_reason == reason for r in results) for reason in {r.exit_reason for r in results}}
    lines.append("How trades ended: " + ", ".join(f"{name} {count}" for name, count in sorted(ends.items())) + ".")
    for name, runs in (("same stop distance", matched), ("stop at its own hour's low", own_low)):
        lines.append(f"Random buying, {name}: average of {len(runs)} runs {sum(runs) / len(runs):.4f} R, "
                     f"the rule beat {sum(average(results) > value for value in runs)}.")
    lines += [f"  {'PASS' if ok else 'FAIL'}  {name.replace('2 years', 'both years')}"
              for name, ok in decision["checks"].items()]
    lines.append("Trial " + ("PASSED." if decision["passed"] else "FAILED."))
    return "\n".join(lines) + "\n"


def main(arguments: Sequence[str]) -> int:
    if len(arguments) != 1:
        print("Use: try_strong_hour.py data/history-YYYY-MM-DD.db")
        return 2
    try:
        _DAYS.update(learning_days(Path(arguments[0])))
    except ValueError as error:
        print(error)
        return 2
    if len(_DAYS) < 2:
        print("Fewer than 2 complete learning days in this file.")
        return 1
    missing = sorted({s for d in _DAYS.values() for s in d} - set(read_sectors(LISTS / "sectors.txt")))
    if missing:
        print(f"Not started: no sector for {', '.join(missing)}.")
        return 2

    results = play(("0.05", None, False))
    print(f"Real rule done: {len(results)} trades. Now the comparisons.", flush=True)
    if not results:
        print("No trades, so there is nothing to compare. Trial FAILED.")
        return 0
    trades = stop_distances(_DAYS, results)
    chooser = random.Random(SEED)
    picks = [random_picks(_DAYS, trades, chooser) for _ in range(RUNS)]
    jobs = [("0.10", None, False)] + [("0.05", p, False) for p in picks] + [("0.05", p, True) for p in picks]
    # "fork" lets the workers share the prices already read.
    with ProcessPoolExecutor(max_workers=6, mp_context=multiprocessing.get_context("fork")) as pool:
        made = []
        for number, one in enumerate(pool.map(play, jobs), 1):
            made.append(one)
            print(f"{number} of {len(jobs)} comparison runs done", flush=True)
    wider, matched, own_low = made[0], made[1:RUNS + 1], made[RUNS + 1:]
    text = report(_DAYS, results, wider, [average(r) for r in matched], [average(r) for r in own_low])
    out = Path(arguments[0]).with_name("strong-hour-trial.txt")
    out.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
