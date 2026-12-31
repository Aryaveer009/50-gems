"""Does picking the recent winners work? The rule is in docs/pick-recent-winners.md. Prints no prices.

    .venv/bin/python tools/try_picking.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db
"""

import random
import sys
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))

import try_idea_batch as batch  # noqa: E402

PICKS, PER_RULE, LEAST_TRADES, LEAST_FACTOR, DRAWS = 7, 2, 20, 1.2, 1000
RECENT, LONGER = timedelta(days=30), timedelta(days=90)

# A trade is (day bought, share of the order made before costs, after costs). A setup is (rule, share).


def same_day_setups(days) -> dict:
    """Every idea on every share, each on its own: no limit on how many at once."""
    setups: dict[tuple, list] = {}
    for idea in batch.SAME_DAY:
        for day in sorted(days):
            taken = set()
            for entry, _, share, stop, target in sorted(idea(days[day])):
                if share in taken or entry > batch.LAST_BAR:
                    continue
                played = batch.play(days[day][share][0], entry, stop, target)
                result = played and batch.trade(*played, stop, batch.intraday_cost)
                if result:
                    taken.add(share)
                    setups.setdefault((idea.__name__, share), []).append((day, result[1], result[2]))
    return setups


def several_day_setups(daily, where, calendar, members) -> dict:
    setups: dict[tuple, list] = {}
    shares = sorted({share for day in calendar for share in members(day)})
    for name, rule, held, weekly, bounce in batch.SEVERAL_DAYS:
        for share in shares:
            made = batch.run_several(rule, held, weekly, bounce, daily, where, calendar,
                                     lambda day, share=share: {share} & members(day))
            if made:
                setups[name, share] = [(day, result[1], result[2]) for day, _, _, _, result in made]
    return setups


def pick(setups: dict, before: date) -> list[tuple]:
    """The setups chosen on trades bought before `before`, best of the last 90 days first."""
    ranked = []
    for setup, trades in setups.items():
        past = [t for t in trades if t[0] < before]
        if len(past) < LEAST_TRADES:
            continue
        recent = sum(t[2] for t in past if t[0] >= before - RECENT)
        longer = sum(t[2] for t in past if t[0] >= before - LONGER)
        won, lost = sum(t[2] for t in past if t[2] > 0), -sum(t[2] for t in past if t[2] < 0)
        if recent > 0 and longer > 0 and won >= LEAST_FACTOR * lost:
            ranked.append((-longer, setup))
    chosen, shares, rules = [], set(), {}
    for _, (rule, share) in sorted(ranked):
        if share not in shares and rules.get(rule, 0) < PER_RULE:
            chosen.append((rule, share))
            shares.add(share)
            rules[rule] = rules.get(rule, 0) + 1
        if len(chosen) == PICKS:
            break
    return chosen


def months(first: date, last: date) -> list[date]:
    out, day = [], first.replace(day=1)
    while day <= last:
        out.append(day)
        day = (day + timedelta(days=32)).replace(day=1)
    return out


def walk(setups: dict, starts: list[date], gap: timedelta, seed: int = 1) -> dict:
    """Pick at each month's start and trade the month. Also 1,000 runs of picking at random."""
    chooser = random.Random(seed)
    picked_on, after, by_month, random_runs, chosen_months = [], [], [], [[] for _ in range(DRAWS)], 0
    for start in starts:
        end = (start + timedelta(days=32)).replace(day=1)
        known = start - gap
        chosen = pick(setups, known)
        if not chosen:
            continue
        ahead = {s: [t for t in trades if start <= t[0] < end] for s, trades in setups.items()}
        month = [t for s in chosen for t in ahead[s]]
        picked_on += [t for s in chosen for t in setups[s] if known - LONGER <= t[0] < known]
        after += month
        chosen_months += 1
        if month:
            by_month.append(sum(t[2] for t in month))
        pool = [s for s, trades in setups.items() if sum(t[0] < known for t in trades) >= LEAST_TRADES]
        for run in random_runs:
            run += [t for s in chooser.sample(pool, min(len(chosen), len(pool))) for t in ahead[s]]
    return {"months": chosen_months, "picked_on": picked_on, "after": after, "by_month": by_month,
            "random": [mean(t[2] for t in run) for run in random_runs if run]}


def show(name: str, found: dict) -> None:
    if not found["after"]:
        print(f"{name}: nothing was ever picked")
        return
    percent = lambda trades, column: 100 * mean(t[column] for t in trades)
    result = mean(t[2] for t in found["after"])
    beaten = 100 * mean(result > other for other in found["random"])
    print(f"{name}: {found['months']} months of picks, {len(found['after'])} trades after picking")
    print(f"  in the 90 days they were picked on: {percent(found['picked_on'], 1):+.2f}% a trade before costs, "
          f"{percent(found['picked_on'], 2):+.2f}% after")
    print(f"  in the month after:                 {percent(found['after'], 1):+.2f}% a trade before costs, "
          f"{percent(found['after'], 2):+.2f}% after")
    print(f"  picked at random instead:           {100 * mean(found['random']):+.2f}% a trade after costs")
    print(f"  months that made money: {sum(v > 0 for v in found['by_month'])} of {len(found['by_month'])}. "
          f"Beat {beaten:.0f} in 100 random picks -> {'WORKS' if result > 0 and beaten >= 95 else 'does not work'}")


def main(arguments) -> int:
    if len(arguments) != 2:
        print("Use: try_picking.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db")
        return 2
    members_on, bars, daily = batch.load(Path(arguments[0]), Path(arguments[1]))
    known = batch.context(bars, daily)
    days = {day: {s: (b, known[day, s]) for s, b in shares.items() if (day, s) in known}
            for day, shares in bars.items()}
    days = {d: v for d, v in days.items() if v}
    where = {s: {row[0]: i for i, row in enumerate(rows)} for s, rows in daily.items()}
    calendar = sorted({row[0] for rows in daily.values() for row in rows})
    early = set(members_on(date(2022, 1, 1)))
    members = lambda day: early if day.year < 2022 else set(members_on(day))

    same = same_day_setups(days)
    show(f"SAME DAY, 2022-2023 ({len(same)} setups)", walk(same, months(date(2022, 4, 1), date(2023, 12, 1)),
                                                          timedelta()))
    for label, first, last, start in (("2022-2023", date(2022, 1, 1), date(2023, 12, 31), date(2022, 4, 1)),
                                      ("2016-2021", date(2016, 1, 1), date(2021, 12, 31), date(2017, 1, 1))):
        several = several_day_setups(daily, where, [d for d in calendar if first <= d <= last], members)
        show(f"SEVERAL DAYS, {label} ({len(several)} setups)",
             walk(several, months(start, last), timedelta(days=14)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
