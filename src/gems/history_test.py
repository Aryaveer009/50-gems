"""The history test: replays past 5-minute bars through the real trading code.

The strategy, risk engine and order handling are the ones used for practice
trading. See docs/history-test-rules.md. It does not download any prices, and it
has only been run on made-up ones.
"""

import math
import random
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from gems.bars import INDIA, Bar
from gems.execution import Execution
from gems.practice_broker import PracticeBroker
from gems.risk_limits import RiskLimits
from gems.strategies.breakout import idea_from
from gems.strategies.breakout_15m import LOOKBACK, TIME_LIMIT, candles, evaluate

CAPITAL = Decimal(100000)  # a fresh account of this size every day
Days = Mapping[date, Mapping[str, Sequence[Bar]]]  # day, then share, then its bars in order


@dataclass(frozen=True)
class Costs:
    """No defaults on purpose: read the real numbers from the broker's charges page."""

    brokerage_pct: Decimal  # of each order's value
    brokerage_max: Decimal  # most rupees of brokerage on one order
    gst_on_brokerage_pct: Decimal
    buy_pct: Decimal  # other taxes and fees on the value bought
    sell_pct: Decimal  # other taxes and fees on the value sold
    slippage_pct: Decimal  # worse price than seen, on each buy and sell

    def of(self, value: Decimal, side: str) -> Decimal:
        brokerage = min(value * self.brokerage_pct / 100, self.brokerage_max)
        brokerage += brokerage * self.gst_on_brokerage_pct / 100
        other = self.buy_pct if side == "buy" else self.sell_pct
        return brokerage + value * (other + self.slippage_pct) / 100


def upstox_intraday_costs(slippage_pct: Decimal) -> Costs:
    """Upstox's charges for NSE equity bought and sold the same day.

    Read on https://upstox.com/brokerage-charges/ on 16 December 2026 (Half B, checked again by Half A).
    These are today's rates, used for every year of the history. Check the page again on the day of the run.
    Brokerage is 20 rupees or 0.1% of the order, whichever is lower. Percent of the order value:

      buy:  stamp duty 0.003 + NSE 0.00307 + SEBI 0.0001 + IPFT 0.0001 = 0.00627, plus 18% GST on all but
            the stamp duty (0.0005886), is 0.0068586, written as 0.0069.
      sell: STT 0.025 + the same fees 0.00327 + the same GST 0.0005886 is 0.0288586, written as 0.0289.

    The page gives two figures for IPFT, 0.0001% and a thousand times less. The bigger one is used.
    Intraday has no demat charge. Both rates are rounded up by less than 0.0001%, so costs are very
    slightly overstated, far below the slippage.
    """
    return Costs(brokerage_pct=Decimal("0.1"), brokerage_max=Decimal(20), gst_on_brokerage_pct=Decimal(18),
                 buy_pct=Decimal("0.0069"), sell_pct=Decimal("0.0289"), slippage_pct=Decimal(slippage_pct))


@dataclass(frozen=True)
class Result:
    day: date
    symbol: str
    asked_at: str  # India time the idea was made, such as 10:25
    r: Decimal  # profit after costs, in units of the amount risked
    exit_reason: str


def _play_bars(execution: Execution, bars: Sequence[tuple[str, Bar]]) -> None:
    """Show order handling the prices of the bars that share one start time.

    All shares move through the five minutes together, so time never runs
    backwards. Stop is tried before target.
    """

    def price(symbol: str, value: Decimal, bar: Bar, seconds: int) -> None:
        execution.on_price(symbol, value, bar.start + timedelta(seconds=seconds))

    def open_trades(symbol: str):
        return [t for t in execution.trades.values() if t.idea.symbol == symbol and not t.closed]

    # Twice: the first price can trigger a sale, the second fills it at that price.
    for seconds in (1, 2):
        for symbol, bar in bars:
            price(symbol, bar.open, bar, seconds)
    for symbol, bar in bars:
        for trade in open_trades(symbol):
            if bar.low <= trade.idea.stop_price < bar.open:
                price(symbol, trade.idea.stop_price, bar, 61)
    for seconds in (62, 63):
        for symbol, bar in bars:
            for trade in open_trades(symbol):
                if bar.high >= trade.idea.target_price:
                    price(symbol, trade.idea.target_price, bar, seconds)
    for symbol, bar in bars:
        price(symbol, bar.close, bar, 299)


def run_day(day: date, bars: Mapping[str, Sequence[Bar]], ranked: Sequence[str],
            sectors: Mapping[str, str], limits: RiskLimits, costs: Costs,
            strategy: Callable = evaluate) -> list[Result]:
    execution = Execution(PracticeBroker(), limits, CAPITAL)
    by_start = {symbol: {bar.start: bar for bar in bars.get(symbol, ())} for symbol in ranked}
    seen = {symbol: [] for symbol in ranked}
    asked = {}  # idea id to the time it was made
    for start in sorted({s for times in by_start.values() for s in times}):
        now_bars = [(s, by_start[s][start]) for s in ranked if start in by_start[s]]
        _play_bars(execution, now_bars)
        for symbol, bar in now_bars:
            seen[symbol].append(bar)
        for symbol, bar in now_bars:  # in ranked order, after every share's bar has ended
            idea = strategy(seen[symbol])
            if idea is None:
                continue
            # The one check switched off: there is no expected gain until this test gives one.
            idea = replace(idea, expected_r_after_costs=limits.min_expected_r_after_costs)
            if execution.submit(idea, sectors.get(symbol), bar.end, True).approved:
                asked[idea.idea_id] = bar.end.astimezone(INDIA).strftime("%H:%M")

    results = []
    for idea_id, trade in execution.trades.items():
        if not trade.closed or execution.held(trade):
            raise ValueError(f"{day} {trade.idea.symbol}: still held at the end. Bars are missing.")
        buy = execution.orders[trade.buy_id]
        if not buy.filled:
            continue
        sales = [execution.orders[i] for i in trade.stop_ids + trade.sell_ids
                 if i in execution.orders and execution.orders[i].filled]
        profit = sum(o.value for o in sales) - buy.value
        profit -= costs.of(buy.value, "buy") + sum(costs.of(o.value, "sell") for o in sales)
        risked = buy.filled * (trade.idea.buy_price - trade.idea.stop_price)
        results.append(Result(day, trade.idea.symbol, asked[idea_id], profit / risked,
                              trade.exit_reason))
    return results


def _money_traded(bars: Sequence[Bar]) -> Decimal:
    return sum((bar.close * bar.volume for bar in bars), Decimal(0))


def run(days: Days, sectors: Mapping[str, str], limits: RiskLimits, costs: Costs,
        strategy: Callable = evaluate) -> list[Result]:
    """Every day but the first, which is only used to rank the shares of the second."""
    results = []
    ordered = sorted(days)
    for yesterday, today in zip(ordered, ordered[1:]):
        ranked = sorted(days[today],
                        key=lambda s: (-_money_traded(days[yesterday].get(s, ())), s))
        results += run_day(today, days[today], ranked, sectors, limits, costs, strategy)
    return results


def random_buying_runs(days: Days, real: Sequence[Result], sectors: Mapping[str, str],
                       limits: RiskLimits, costs: Costs, runs: int = 20, seed: int = 1) -> list[float]:
    """Average R of each run of buying the same shares at the same times of day, on random days.

    One number per run. A run that makes no trade counts as 0 R."""
    chooser = random.Random(seed)
    usable = sorted(days)[1:]
    averages, trades = [], 0
    for _ in range(runs):
        picks = set()
        for result in real:
            options = [d for d in usable if result.symbol in days[d]]
            picks.add((result.symbol, chooser.choice(options), result.asked_at))

        def strategy(bars):
            last = bars[-1]
            end = last.end.astimezone(INDIA)
            if (last.symbol, end.date(), end.strftime("%H:%M")) not in picks:
                return None
            before = candles(bars)[-(LOOKBACK + 1):-1]
            if len(before) < LOOKBACK:
                return None
            return idea_from(before, last, "random buying, for comparison", TIME_LIMIT)

        made = run(days, sectors, limits, costs, strategy)
        trades += len(made)
        averages.append(_average(made))
    if not trades:
        raise ValueError("random buying made no trades, so there is nothing to compare with")
    return averages


def _average(results: Sequence[Result]) -> float:
    return float(sum(r.r for r in results) / len(results)) if results else 0.0


def low_end(results: Sequence[Result], samples: int = 2000, seed: int = 1) -> float:
    """Low end of the 95% range, found by resampling whole days."""
    chooser = random.Random(seed)
    by_day = {}
    for result in results:
        total, count = by_day.get(result.day, (0.0, 0))
        by_day[result.day] = (total + float(result.r), count + 1)
    totals = list(by_day.values())
    if not totals:
        return 0.0
    averages = []
    for _ in range(samples):
        picked = chooser.choices(totals, k=len(totals))
        averages.append(sum(t for t, _ in picked) / sum(c for _, c in picked))
    return sorted(averages)[int(samples * 0.025)]


def verdict(results: Sequence[Result], random_runs: Sequence[float], wider: Sequence[Result]) -> dict:
    """The six pass rules. All must be true.

    random_runs: the average R of each random-buying run. The strategy must beat at least 95% of them
    (19 of 20), not just their average.
    wider: the same test run again at twice the slippage (0.10%). Its average must still be above 0 R."""
    years = {r.day.year for r in results}
    good_years = sum(_average([r for r in results if r.day.year == y]) > 0 for y in years)
    average = _average(results)
    beaten = sum(average > run_average for run_average in random_runs)
    wider_average = _average(wider)
    checks = {
        "at least 200 trades": len(results) >= 200,
        "average above 0 R": average > 0,
        "low end of 95% range above 0 R": low_end(results) > 0,
        "better than at least 95% of random-buying runs":
            bool(results) and bool(random_runs) and beaten >= math.ceil(len(random_runs) * 0.95),
        "at least 2 years positive": good_years >= 2,
        "average above 0 R at 0.10% slippage": wider_average > 0,
    }
    return {"trades": len(results), "average_r": average, "random_runs_beaten": beaten,
            "random_runs": len(random_runs), "wider_trades": len(wider),
            "wider_average_r": wider_average, "checks": checks, "passed": all(checks.values())}
