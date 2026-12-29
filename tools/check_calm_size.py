"""Is calm_size's pass (docs/steady-batch.md) down to the numbers chosen? Prints no prices.

    .venv/bin/python tools/check_calm_size.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db

Tries the rule with nearby aims and windows. "beats" means it earned more for each 1% of worst fall than
both holding and half holding did in those years.
"""

import sys
from pathlib import Path
from statistics import pstdev

sys.path.insert(0, str(Path(__file__).resolve().parent))

import try_steady_batch as steady  # noqa: E402


def rule(market, aim: float, window: int):
    def part(m, n, now):
        if n and steady.week(m.days[n]) == steady.week(m.days[n - 1]):
            return now
        if n <= window:
            return 0.0
        swing = pstdev([m.level[i] / m.level[i - 1] - 1 for i in range(n - window + 1, n + 1)]) * 248 ** 0.5
        wanted = min(1.0, aim / swing) if swing else 0.0
        return wanted if abs(wanted - now) >= 0.1 or wanted == 1.0 else now
    return steady.fund(market, part)


def main(arguments) -> int:
    if len(arguments) != 2:
        print("Use: check_calm_size.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db")
        return 2
    market = steady.Market(Path(arguments[0]), Path(arguments[1]))
    for first, last in ((2017, 2021), (2022, 2023)):
        bar = max(steady.measure(steady.play(market, w(market), first, last))["for_each_fall"]
                  for w in (steady.hold, steady.half))
        print(f"--- {first}-{last}: to beat {bar:.2f}")
        for aim in (0.08, 0.10, 0.12, 0.15):
            for window in (10, 20, 40, 60):
                m = steady.measure(steady.play(market, rule(market, aim, window), first, last))
                print(f"  aim {aim * 100:2.0f}% window {window:2}: {100 * m['a_year']:+5.1f}% a year, worst fall "
                      f"{100 * m['worst']:4.0f}%, months up {100 * m['months_up']:.0f}%, per fall "
                      f"{m['for_each_fall']:.2f} {'beats' if m['for_each_fall'] > bar else 'no'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
