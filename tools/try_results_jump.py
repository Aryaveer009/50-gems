"""The stand-in rule in docs/results-day-idea.md: buy after a big jump in results season. Prints no prices.

    .venv/bin/python tools/try_results_jump.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db
"""

import sys
from datetime import date
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))

import try_idea_batch as batch  # noqa: E402

JUMP, VOLUME, HELD, RANDOM_RUNS = 0.03, 2.0, 20, 1000


def in_season(day: date) -> bool:
    """The weeks in which companies have to file their results."""
    return (day.month in (1, 4, 7, 10)
            or (day.month in (2, 8, 11) and day.day <= 14)
            or (day.month == 5 and day.day <= 30))


def jump_rule(jump: float = JUMP, wanted=in_season):
    """A rule for batch.run_several: looks only at rows up to and including i."""
    def rule(rows, i):
        day, close = rows[i][0], rows[i][4]
        change = close / rows[i - 1][4] - 1
        if change >= jump and wanted(day) and rows[i][5] >= VOLUME * mean(r[5] for r in rows[i - 20:i]):
            return -change, 2 * batch.adr(rows, i), None
    return rule


def market_change(daily, where, members, entry: date, out: date) -> float:
    """What the average share made from the open of `entry` to the close of `out`."""
    moves = []
    for share in members(entry):
        i, j = where.get(share, {}).get(entry), where.get(share, {}).get(out)
        if i is not None and j is not None and not batch.jumped(daily[share], i, j):
            moves.append(daily[share][j][4] / daily[share][i][1] - 1)
    return mean(moves)


def run(daily, where, calendar, members, jump=JUMP, held=HELD, wanted=in_season):
    """(the trades, for each the change of the average share over the same days)."""
    made = batch.run_several(jump_rule(jump, wanted), held, False, False, daily, where, calendar, members)
    market = []
    for entry, share, part, _, _ in made:
        rows, start = daily[share], where[share][entry]
        sold = batch.hold(rows, start, rows[start][1] * part, None, held, False)
        market.append(market_change(daily, where, members, entry, rows[sold[0]][0]))
    return made, market


def measure(made, market) -> dict:
    """Averages for one trade, in percent."""
    net = 100 * mean(m[-1][2] for m in made)
    other = 100 * mean(market)
    return {"n": len(made), "won": 100 * mean(m[-1][2] > 0 for m in made), "gross": 100 * mean(m[-1][1] for m in made),
            "net": net, "market": other, "over": net - other}


def line(name: str, found: dict) -> str:
    return (f"{name}: {found['n']:3} trades, won {found['won']:.0f}%, a trade {found['gross']:+.2f}% before costs "
            f"{found['net']:+.2f}% after; the average share {found['market']:+.2f}% -> {found['over']:+.2f}% more")


def main(arguments) -> int:
    if len(arguments) != 2:
        print("Use: try_results_jump.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db")
        return 2
    members_on, _, daily = batch.load(Path(arguments[0]), Path(arguments[1]))
    where = {s: {row[0]: i for i, row in enumerate(rows)} for s, rows in daily.items()}
    calendar = sorted({row[0] for rows in daily.values() for row in rows})
    early = set(members_on(date(2022, 1, 1)))
    members = lambda day: early if day.year < 2022 else set(members_on(day))
    periods = (("2016-2021", [d for d in calendar if d.year < 2022]),
               ("2022-2023", [d for d in calendar if 2022 <= d.year <= 2023]))
    batch.RUNS = RANDOM_RUNS

    print("THE RULE")
    passed, total = [], 0
    for label, days in periods:
        made, market = run(daily, where, days, members)
        found = measure(made, market)
        total += found["n"]
        random_runs = batch.random_several(made, HELD, False, daily, days[0], days[-1])
        beaten = 100 * mean(mean(m[-1][3] for m in made) > x for x in random_runs)
        print("  " + line(label, found) + f"; beat {beaten:.0f} in 100 random")
        passed.append(found["net"] > 0 and found["over"] > 0 and beaten >= 95)
    verdict = all(passed) and total >= 100
    print(f"  passed: 2016-2021 {'yes' if passed[0] else 'no'}, 2022-2023 {'yes' if passed[1] else 'no'}, "
          f"{total} trades in all -> {'PASS' if verdict else 'fail'}")

    print("\nTO SHOW ONLY, not part of the mark")
    for name, changes in (("outside results season", {"wanted": lambda d: not in_season(d)}),
                          ("2% jump", {"jump": 0.02}), ("4% jump", {"jump": 0.04}),
                          ("held 10 days", {"held": 10}), ("held 40 days", {"held": 40})):
        for label, days in periods:
            made, market = run(daily, where, days, members, **changes)
            print("  " + line(f"{name:23} {label}", measure(made, market)) if made else f"  {name} {label}: no trades")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
