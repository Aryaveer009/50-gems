"""Is trend_filter's result (docs/idea-batch.md) down to the number of days chosen? Prints no prices.

    .venv/bin/python tools/check_trend_filter.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db

Holds every member equally while their average is above its own N-day average, else cash. Falls are measured
day by day, so they are deeper than the month-end falls of tools/try_idea_batch.py.
"""

import sys
from datetime import date
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))

import try_idea_batch as batch  # noqa: E402

SWITCH_COST = 0.0015


def market(history: Path, older: Path):
    """[(day, the members' average change that day)], and the running level before each day."""
    members_on, _, daily = batch.load(history, older)
    where = {s: {row[0]: i for i, row in enumerate(rows)} for s, rows in daily.items()}
    calendar = sorted({row[0] for rows in daily.values() for row in rows})
    moves = []
    for a, b in zip(calendar, calendar[1:]):
        found = []
        for s in members_on(max(a, date(2022, 1, 1))):
            i = where.get(s, {}).get(a)
            if i is not None and i + 1 < len(daily[s]) and daily[s][i + 1][0] == b and not batch.jumped(daily[s], i + 1, i + 1):
                found.append(daily[s][i + 1][4] / daily[s][i][4] - 1)
        moves.append((b, mean(found) if found else 0.0))
    levels = [1.0]
    for _, move in moves:
        levels.append(levels[-1] * (1 + move))
    return moves, levels


def run(moves, levels, length: int, delay: int, first: int, last: int) -> str:
    """length 0 means just hold. delay is how many days late the switch is made."""
    level = peak = 1.0
    worst, inside, switches, days, months = 0.0, False, 0, 0, {}
    for k, (day, move) in enumerate(moves):
        seen = k - delay
        if not first <= day.year <= last or seen + 1 < length:
            continue
        want = not length or levels[seen] > mean(levels[seen - length + 1:seen + 1])
        gain = move if want else 0.0
        if length and want != inside:
            gain -= SWITCH_COST
            switches += 1
        inside = want
        level *= 1 + gain
        peak = max(peak, level)
        worst = min(worst, level / peak - 1)
        months[day.year, day.month] = (1 + months.get((day.year, day.month), 0)) * (1 + gain) - 1
        days += 1
    years = days / 248
    return (f"{100 * (level ** (1 / years) - 1):+5.1f}% a year, worst fall {100 * worst:4.0f}%, months up "
            f"{100 * mean(v > 0 for v in months.values()):.0f}%, {switches / years:4.1f} switches a year")


def main(arguments) -> int:
    if len(arguments) != 2:
        print("Use: check_trend_filter.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db")
        return 2
    moves, levels = market(Path(arguments[0]), Path(arguments[1]))
    for first, last in ((2017, 2021), (2022, 2023)):
        print(f"--- {first}-{last}")
        print(f"  just hold           {run(moves, levels, 0, 0, first, last)}")
        for length in (20, 50, 100, 150, 200):
            for delay in (0, 1):
                print(f"  average {length:3} delay {delay}  {run(moves, levels, length, delay, first, last)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
