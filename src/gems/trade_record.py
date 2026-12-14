"""Reads the lasting record of finished practice trades.

Money shown is before broker charges and taxes, because the real rates are not
written down yet.

    python src/gems/trade_record.py
"""

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gems.kill_switch import data_folder
from gems.store import Store


def profit(trade: dict) -> Decimal:
    return Decimal(trade["sold"]) - Decimal(trade["bought"])


def main(path: Path | None = None) -> int:
    path = path or data_folder() / "practice.db"
    trades = Store(path).finished_trades() if path.exists() else []
    if not trades:
        print("No finished practice trades yet.")
        return 0
    for t in trades:
        print(f"{t['day']}  {t['symbol']}  {t['shares']} shares  {profit(t):+.2f}  {t['exit_reason']}")
    total = sum(profit(t) for t in trades)
    days = len({t["day"] for t in trades})
    won = sum(profit(t) > 0 for t in trades)
    print(f"{len(trades)} trades on {days} days, {won} made money. "
          f"Total {total:+.2f} rupees BEFORE charges.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
