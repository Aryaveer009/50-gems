"""Runs the breakout strategy on MADE-UP prices and prints what it says.

    python3.11 tools/demo_breakout.py
"""

import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gems.bars import BAR_LENGTH, INDIA, Bar  # noqa: E402
from gems.strategies.breakout import LOOKBACK, evaluate  # noqa: E402


def made_up_bars() -> list[Bar]:
    """A quiet hour, then one bar that breaks upwards. Not a real share or price."""
    start = datetime(2027, 1, 4, 9, 15, tzinfo=INDIA)
    rows = [("100.00", "100.40", "99.60", "100.00")] * (LOOKBACK + 1)
    rows.append(("100.00", "101.00", "99.90", "100.90"))
    return [
        Bar("SAMPLE", start + i * BAR_LENGTH, *map(Decimal, row), volume=1000)
        for i, row in enumerate(rows)
    ]


def main() -> None:
    print("MADE-UP PRICES. Not a real share. Not advice.")
    bars = made_up_bars()
    for count in range(1, len(bars) + 1):
        idea = evaluate(bars[:count])  # only what was known at that moment
        if idea:
            print(f"{idea.created_at:%H:%M}  {idea.symbol}  buy {idea.buy_price}  "
                  f"stop {idea.stop_price}  target {idea.target_price}  "
                  f"sell by {idea.expires_at:%H:%M}")
            print(f"       why: {idea.reasons[0]}")


if __name__ == "__main__":
    main()
