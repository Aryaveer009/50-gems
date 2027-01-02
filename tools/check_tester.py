"""Tests the idea tester itself, where the right answer is already known. Prints no prices.

    .venv/bin/python tools/check_tester.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db

1. Fake prices with a planted 1% edge: the tester must find about 1% before costs.
2. Fake random prices: the same buys must find about nothing, and so must our real rules.
3. Looking ahead: change everything after a buy, on the real prices. The rule must still say buy.
   A rule that cheats on purpose must be caught, or the check itself is broken.
"""

import random
import sys
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, stdev

sys.path.insert(0, str(Path(__file__).resolve().parent))

import try_idea_batch as batch  # noqa: E402

BARS = batch.LAST_BAR + 1


def fake(shares: int = 30, days: int = 500, seed: int = 1):
    """Random-walk prices in the shape batch.load gives: nothing in them can be predicted."""
    chance = random.Random(seed)
    calendar, day = [], date(2030, 1, 1)
    while len(calendar) < days:
        if day.weekday() < 5:
            calendar.append(day)
        day += timedelta(days=1)
    bars, daily = {d: {} for d in calendar}, {}
    for n in range(shares):
        name, price = f"FAKE{n}", 1000.0
        for d in calendar:
            price *= 1 + chance.gauss(0, 0.01)
            o, h, l, c, v = [], [], [], [], []
            for _ in range(BARS):
                o.append(price)
                price *= 1 + chance.gauss(0, 0.002)
                c.append(price)
                h.append(max(o[-1], price) * (1 + abs(chance.gauss(0, 0.001))))
                l.append(min(o[-1], price) * (1 - abs(chance.gauss(0, 0.001))))
                v.append(chance.lognormvariate(8, 0.8))
            bars[d][name] = (o, h, l, c, v)
            daily.setdefault(name, []).append((d, o[0], max(h), min(l), c[-1], sum(v)))
    return calendar, bars, daily


def with_context(bars, daily):
    known = batch.context(bars, daily)
    days = {d: {s: (b, known[d, s]) for s, b in shares.items() if (d, s) in known} for d, shares in bars.items()}
    return {d: v for d, v in days.items() if v}


def flagged(day):
    """Buys the marked shares after the first hour."""
    for s, (b, k) in day.items():
        if k.get("flag"):
            yield 12, 0, s, b[0][12] * 0.97, None


def cheat(day):
    """Buys only what will end the day higher: impossible in real life."""
    for s, ((o, h, l, c, v), k) in day.items():
        if c[-1] > o[12]:
            yield 12, 0, s, o[12] * 0.97, None


def planted(days, edge: float, seed: int = 2):
    """Marks two shares a day, and lifts their prices by `edge` after the buy."""
    chance, out = random.Random(seed), {}
    for d, shares in days.items():
        marked = set(chance.sample(sorted(shares), min(2, len(shares))))
        out[d] = {}
        for s, (b, k) in shares.items():
            if s in marked:
                b = tuple([x * (1 + edge) if i > 12 and n < 4 else x for i, x in enumerate(column)]
                          for n, column in enumerate(b))
                k = {**k, "flag": True}
            out[d][s] = (b, k)
    return out


def measure(made) -> tuple[int, float, float, float]:
    """(trades, % before costs, its likely error, % after costs)."""
    gross = [100 * m[-1][1] for m in made]
    return len(gross), mean(gross), 2 * stdev(gross) / len(gross) ** 0.5, 100 * mean(m[-1][2] for m in made)


def scrambled(day, entry: int, chance):
    """The same day up to the buy. The buy bar keeps only its open; all after it is made up."""
    out = {}
    for s, (b, k) in day.items():
        columns = [list(column) for column in b]
        for i in range(entry, BARS):
            factor = chance.uniform(0.9, 1.1)
            for n in range(1 if i == entry else 0, 5):
                columns[n][i] *= factor
        out[s] = (tuple(columns), k)
    return out


def looks_ahead(rule, days, most: int = 200, seed: int = 3) -> tuple[int, int]:
    """(buys checked, buys that vanished or changed when the future was changed)."""
    chance = random.Random(seed)
    signals = [(d, signal) for d in sorted(days) for signal in rule(days[d])]
    signals = chance.sample(signals, min(most, len(signals)))
    bad = 0
    for d, (entry, _, share, stop, target) in signals:
        again = {(e, s, st, t) for e, _, s, st, t in rule(scrambled(days[d], entry, chance))}
        bad += (entry, share, stop, target) not in again
    return len(signals), bad


def main(arguments) -> int:
    if len(arguments) != 2:
        print("Use: check_tester.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db")
        return 2
    calendar, bars, daily = fake()
    days = with_context(bars, daily)
    ok = True

    cost = 100 * batch.intraday_cost(20000, 20000) / 20000
    print(f"A same-day trade costs {cost:.2f}% here.")
    for label, edge in (("planted 1% edge", 0.01), ("random prices  ", 0.0)):
        n, gross, error, net = measure(batch.run_same_day(flagged, planted(days, edge)))
        good = abs(gross - 100 * edge) <= max(error, 0.15) and net < gross
        ok &= good
        print(f"  {label}: {n} trades, {gross:+.2f}% before costs (+/- {error:.2f}), {net:+.2f}% after "
              f"-> {'right' if good else 'WRONG'}")

    print("\nOur same-day rules on random prices (should find nothing before costs):")
    for rule in batch.SAME_DAY:
        made = batch.run_same_day(rule, days)
        if len(made) < 30:
            print(f"  {rule.__name__:18} too few fake trades to say ({len(made)})")
            continue
        n, gross, error, _ = measure(made)
        good = gross <= error
        ok &= good
        print(f"  {rule.__name__:18} {n:5} trades {gross:+.2f}% (+/- {error:.2f}) -> {'right' if good else 'LOOK'}")

    print("\nOur several-day rules on random prices:")
    everyone = lambda day: set(daily)
    for name, rule, held, weekly, bounce in batch.SEVERAL_DAYS:
        made = batch.run_several(rule, held, weekly, bounce, daily,
                                 {s: {r[0]: i for i, r in enumerate(rows)} for s, rows in daily.items()},
                                 calendar, everyone)
        n, gross, error, _ = measure(made)
        good = gross <= error
        ok &= good
        print(f"  {name:18} {n:5} trades {gross:+.2f}% (+/- {error:.2f}) -> {'right' if good else 'LOOK'}")

    members_on, real_bars, real_daily = batch.load(Path(arguments[0]), Path(arguments[1]))
    real = with_context(real_bars, real_daily)
    checked, bad = looks_ahead(cheat, real)
    caught = bad > 0
    ok &= caught
    print(f"\nLooking ahead, on real prices. The cheating rule: {bad} of {checked} buys changed -> "
          f"{'caught' if caught else 'NOT CAUGHT'}")
    for rule in batch.SAME_DAY:
        checked, bad = looks_ahead(rule, real)
        ok &= bad == 0
        print(f"  {rule.__name__:18} {checked:4} buys checked, {bad} changed")
    for name, rule, *_ in batch.SEVERAL_DAYS:
        checked = bad = 0
        for rows in real_daily.values():
            for i in range(25, len(rows), 7):
                checked += 1
                bad += rule(rows, i) != rule(rows[:i + 1], i)
        ok &= bad == 0
        print(f"  {name:18} {checked:4} days checked, {bad} changed")

    print("\nTrades left out because of a 20% overnight jump while held (kept here, to see if it matters):")
    where = {s: {r[0]: i for i, r in enumerate(rows)} for s, rows in real_daily.items()}
    real_calendar = sorted({r[0] for rows in real_daily.values() for r in rows})
    early = members_on(date(2022, 1, 1))
    members = lambda day: early if day.year < 2022 else members_on(day)
    normal = batch.jumped
    for name, rule, held, weekly, bounce in batch.SEVERAL_DAYS:
        got = []
        for jump_check in (normal, lambda *_: False):
            batch.jumped = jump_check
            got.append(batch.run_several(rule, held, weekly, bounce, real_daily, where, real_calendar, members))
        batch.jumped = normal
        print(f"  {name:18} {len(got[1]) - len(got[0]):+4} trades; before costs {measure(got[0])[1]:+.2f}% "
              f"becomes {measure(got[1])[1]:+.2f}%")

    print(f"\nThe tester {'passed' if ok else 'has something to LOOK at'}.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
