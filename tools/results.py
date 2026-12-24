"""How every algorithm would have done on the saved days, with the history test's own fills and charges.

    .venv/bin/python tools/results.py

Only days and shares with every bar from 09:15 to 15:05 are used, and the first such day only ranks the
shares. This is not the history test. A few days prove nothing, and picking the best of six on a few days
mostly picks the luckiest one.
"""

import sys
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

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


def measures(trades: Sequence) -> dict:
    """In R, the amount risked on a trade."""
    results = [float(t.r) for t in sorted(trades, key=lambda t: (t.day, t.asked_at))]
    won, lost = [r for r in results if r > 0], [r for r in results if r <= 0]
    total = peak = drop = 0.0
    for r in results:
        total += r
        peak = max(peak, total)
        drop = max(drop, peak - total)
    average = total / len(results) if results else 0.0
    verdict = "FAIL" if len(results) >= ENOUGH_TRADES and average <= 0 else "TOO FEW"
    return {"trades": len(results), "won": len(won) / len(results) if results else 0.0, "average": average,
            "average_win": sum(won) / len(won) if won else 0.0,
            "average_loss": sum(lost) / len(lost) if lost else 0.0,
            "profit_factor": sum(won) / -sum(lost) if sum(lost) else None, "worst_drop": drop,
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
    return lines


if __name__ == "__main__":
    print("\n".join(table(compare(data_folder()))))
