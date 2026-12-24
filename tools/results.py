"""How every algorithm would have done on the saved days, with the history test's own fills and charges.

    .venv/bin/python tools/results.py

Only days and shares with every bar from 09:15 to 15:05 are used, and the first such day only ranks the
shares. This is not the history test. A few days prove nothing, and picking the best of eight on a few days
mostly picks the luckiest one.

Sharpe and Sortino are per trade, not yearly. The losing-streak test draws trades at random from the ones
seen, many times over. It can only be as good as those trades, and it says nothing about whether an idea works.
"""

import random
import sys
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from statistics import fmean, stdev

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from agent_panel import LAST_BAR_ENDS  # noqa: E402
from idea_scan import IDEAS, group_strategy, whole_from_open  # noqa: E402

from gems import history_test  # noqa: E402
from gems.bar_store import BarStore  # noqa: E402
from gems.bars import INDIA  # noqa: E402
from gems.kill_switch import data_folder  # noqa: E402
from gems.risk_limits import load_limits  # noqa: E402
from gems.run_history_test import read_sectors  # noqa: E402

ENOUGH_TRADES = 200
STRESS_NEEDS = 10  # with fewer trades than this the losing-streak test is not shown
NEXT_TRADES, DRAWS = 100, 2000
ZERO = Decimal(0)
FREE = history_test.Costs(ZERO, ZERO, ZERO, ZERO, ZERO, ZERO)


def complete_days(store: BarStore) -> dict:
    days = {}
    for day in store.days():
        whole = {share: whole_from_open(store.day(share, day)) for share in store.symbols()}
        complete = {share: bars for share, bars in whole.items()
                    if bars and bars[-1].end.astimezone(INDIA).time() >= LAST_BAR_ENDS}
        if complete:
            days[day] = complete
    return days


def worst_drop(results: Sequence[float]) -> float:
    """The biggest fall from a high point of the running total."""
    total = peak = drop = 0.0
    for r in results:
        total += r
        peak = max(peak, total)
        drop = max(drop, peak - total)
    return drop


def longest_losing_streak(results: Sequence[float]) -> int:
    longest = now = 0
    for r in results:
        now = 0 if r > 0 else now + 1
        longest = max(longest, now)
    return longest


def stress(results: Sequence[float], trades: int = NEXT_TRADES, draws: int = DRAWS, seed: int = 1) -> dict | None:
    """Over the next `trades` trades: the usual and the 1-in-20 bad drop and losing streak (Monte Carlo)."""
    if len(results) < STRESS_NEEDS:
        return None
    pick = random.Random(seed)  # the same answer every time
    drops, streaks = [], []
    for _ in range(draws):
        run = pick.choices(results, k=trades)
        drops.append(worst_drop(run))
        streaks.append(longest_losing_streak(run))
    drops.sort()
    streaks.sort()
    middle, bad = draws // 2, draws * 19 // 20
    return {"usual_drop": drops[middle], "bad_drop": drops[bad], "bad_streak": streaks[bad]}


def measures(trades: Sequence) -> dict:
    """In R, the amount risked on a trade."""
    results = [float(t.r) for t in sorted(trades, key=lambda t: (t.day, t.asked_at))]
    won, lost = [r for r in results if r > 0], [r for r in results if r <= 0]
    average = fmean(results) if results else 0.0
    spread = stdev(results) if len(results) > 1 else 0.0
    downside = fmean(min(r, 0.0) ** 2 for r in results) ** 0.5 if results else 0.0
    verdict = "FAIL" if len(results) >= ENOUGH_TRADES and average <= 0 else "TOO FEW"
    return {"trades": len(results), "won": len(won) / len(results) if results else 0.0, "average": average,
            "average_win": sum(won) / len(won) if won else 0.0,
            "average_loss": sum(lost) / len(lost) if lost else 0.0,
            "profit_factor": sum(won) / -sum(lost) if sum(lost) else None, "worst_drop": worst_drop(results),
            "sharpe": average / spread if spread else None, "sortino": average / downside if downside else None,
            "losing_streak": longest_losing_streak(results), "results": results,
            "verdict": "NEEDS THE HISTORY TEST" if len(results) >= ENOUGH_TRADES and average > 0 else verdict}


def compare(folder: Path, sectors: dict | None = None) -> list[dict]:
    """One row for each algorithm."""
    if not (folder / "prices.db").exists():
        return []
    days = complete_days(BarStore(folder / "prices.db"))
    if len(days) < 2:
        return []
    sectors = sectors if sectors is not None else read_sectors(ROOT / "config" / "nifty50" / "sectors.txt")
    limits = load_limits()
    charges = history_test.upstox_intraday_costs(Decimal("0.05"))
    rows = []
    for name, rule in {**IDEAS, "relative_strength": group_strategy(days)}.items():
        after = measures(history_test.run(days, sectors, limits, charges, rule))
        before = measures(history_test.run(days, sectors, limits, FREE, rule))
        rows.append({"algorithm": name, "days": len(days) - 1, "before_costs": before["average"], **after})
    return rows


def table(rows: Sequence[dict]) -> list[str]:
    if not rows:
        return ["Not enough complete saved days yet."]
    lines = [f"Practice results on {rows[0]['days']} saved days. R is the amount risked on one trade.",
             f"{'algorithm':<19}{'trades':>6}{'won':>6}{'before':>8}{'after':>8}{'avg win':>9}{'avg loss':>9}"
             f"{'p.factor':>9}{'worst drop':>11}  verdict"]
    for row in rows:
        factor = "-" if row["profit_factor"] is None else f"{row['profit_factor']:.2f}"
        lines.append(f"{row['algorithm']:<19}{row['trades']:>6}{row['won']:>6.0%}{row['before_costs']:>+8.2f}"
                     f"{row['average']:>+8.2f}{row['average_win']:>+9.2f}{row['average_loss']:>+9.2f}"
                     f"{factor:>9}{row['worst_drop']:>11.1f}  {row['verdict']}")
    lines.append("'before' and 'after' are the average trade before and after costs. A few days prove nothing.")

    def number(value, places=2):
        return "-" if value is None else f"{value:.{places}f}"

    lines += ["", f"More scores, after costs. 'next {NEXT_TRADES}' is a 1-in-20 bad case, drawn from the trades above.",
              f"{'algorithm':<19}{'sharpe':>8}{'sortino':>9}{'losses in a row':>17}"
              f"{'next ' + str(NEXT_TRADES) + ': drop':>16}{'in a row':>10}"]
    for row in rows:
        bad = stress(row["results"])
        lines.append(f"{row['algorithm']:<19}{number(row['sharpe']):>8}{number(row['sortino']):>9}"
                     f"{row['losing_streak']:>17}{number(bad and bad['bad_drop'], 0):>16}"
                     f"{number(bad and bad['bad_streak'], 0):>10}")
    lines.append(f"'-' means fewer than {STRESS_NEEDS} trades. These say nothing about whether an idea works.")
    return lines


def curves(rows: Sequence[dict]) -> list[dict]:
    """The running total of each algorithm, trade by trade, for a chart."""
    points = []
    for row in rows:
        total = 0.0
        for number, r in enumerate(row["results"], 1):
            total += r
            points.append({"trade": number, "algorithm": row["algorithm"], "total R": round(total, 2)})
    return points


if __name__ == "__main__":
    print("\n".join(table(compare(data_folder()))))
