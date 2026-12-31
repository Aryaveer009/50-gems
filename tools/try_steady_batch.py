"""A first look at the rules in docs/steady-batch.md. Prints no prices.

    .venv/bin/python tools/try_steady_batch.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db
"""

import sys
from datetime import date
from pathlib import Path
from statistics import mean, pstdev

sys.path.insert(0, str(Path(__file__).resolve().parent))

import try_idea_batch as batch  # noqa: E402

FUND_COST = 0.0015
SHARE_COST = batch.delivery_cost(10000, 10000) / 2 / 10000  # each rupee bought or sold


class Market:
    def __init__(self, history: Path, older: Path):
        members_on, _, self.daily = batch.load(history, older)
        self.where = {s: {row[0]: i for i, row in enumerate(rows)} for s, rows in self.daily.items()}
        self.days = sorted({row[0] for rows in self.daily.values() for row in rows})
        self.members = [members_on(max(day, date(2022, 1, 1))) for day in self.days]
        self.moves = [{}]  # for each day, {share: change since the day before}
        for n in range(1, len(self.days)):
            found = {}
            for s in self.members[n - 1]:
                i = self.where.get(s, {}).get(self.days[n])
                if i and self.daily[s][i - 1][0] == self.days[n - 1] and not batch.jumped(self.daily[s], i, i):
                    found[s] = self.daily[s][i][4] / self.daily[s][i - 1][4] - 1
            self.moves.append(found)
        self.level = [1.0]
        for found in self.moves[1:]:
            self.level.append(self.level[-1] * (1 + (mean(found.values()) if found else 0.0)))

    def above(self, n: int, length: int) -> bool:
        return n + 1 >= length and self.level[n] > mean(self.level[n - length + 1:n + 1])

    def swing(self, n: int) -> float:
        changes = [self.level[i] / self.level[i - 1] - 1 for i in range(max(1, n - 19), n + 1)]
        return pstdev(changes) * 248 ** 0.5 if len(changes) >= 20 else 0.0

    def ten(self, n: int, kind: str) -> list[str]:
        score = {}
        for s in self.members[n]:
            i = self.where.get(s, {}).get(self.days[n])
            if i is None or i < 126 or batch.jumped(self.daily[s], i - 125, i):
                continue
            rows = self.daily[s]
            if kind == "calm":
                score[s] = pstdev([rows[k][4] / rows[k - 1][4] - 1 for k in range(i - 59, i + 1)])
            else:
                score[s] = -rows[i][4] / rows[i - 126][4]
        return sorted(score, key=score.get)[:10]


def week(day):
    return day.isocalendar()[:2]


# Each rule returns, for every day's close, the part of the money wanted in each holding.
# "*" stands for every member equally.

def fund(market, part):
    wanted, now = [], 0.0
    for n in range(len(market.days)):
        now = part(market, n, now)
        wanted.append({"*": now})
    return wanted


def hold(market):
    return fund(market, lambda m, n, now: 1.0)


def half(market):
    return fund(market, lambda m, n, now: 0.5)


def trend_100(market):
    return fund(market, lambda m, n, now: 1.0 if m.above(n, 100) else 0.0)


def vote(m, n):
    return sum(m.above(n, length) for length in (50, 100, 200)) / 3


def trend_vote(market):
    return fund(market, lambda m, n, now: vote(m, n))


def calm(m, n, now):
    if n and week(m.days[n]) == week(m.days[n - 1]):
        return now
    swing = m.swing(n)
    wanted = min(1.0, 0.10 / swing) if swing else 0.0
    return wanted if abs(wanted - now) >= 0.1 or wanted == 1.0 else now


def calm_size(market):
    return fund(market, calm)


def vote_and_calm(market):
    sizes = [x["*"] for x in calm_size(market)]
    return [{"*": vote(market, n) * sizes[n]} for n in range(len(market.days))]


def ten_shares(market, kind):
    wanted, chosen = [], []
    for n in range(len(market.days)):
        if not chosen or market.days[n].month != market.days[n - 1].month:
            chosen = market.ten(n, kind)
        wanted.append({s: 0.1 for s in chosen} if len(chosen) == 10 and market.above(n, 100) else {})
    return wanted


def calm_ten(market):
    return ten_shares(market, "calm")


def winners_ten(market):
    return ten_shares(market, "winners")


RULES = [hold, half, trend_100, trend_vote, calm_size, vote_and_calm, calm_ten, winners_ten]


def play(market, wanted, first: int, last: int):
    """[(day, change in the account)] for the years first to last."""
    out, held = [], {}
    for n in range(2, len(market.days)):
        day = market.days[n]
        if not first <= day.year <= last:
            continue
        target = wanted[n - 2]  # decided two closes ago, made at yesterday's close
        cost = sum(abs(target.get(s, 0.0) - held.get(s, 0.0)) * (FUND_COST if s == "*" else SHARE_COST)
                   for s in set(target) | set(held))
        held = target
        everyone = mean(market.moves[n].values()) if market.moves[n] else 0.0
        gain = sum(part * (everyone if s == "*" else market.moves[n].get(s, 0.0)) for s, part in held.items())
        out.append((day, gain - cost))
    return out


def measure(changes):
    level = peak = 1.0
    worst, months, years, ends = 0.0, {}, {}, []
    for day, gain in changes:
        level *= 1 + gain
        peak = max(peak, level)
        worst = min(worst, level / peak - 1)
        key = (day.year, day.month)
        months[key] = (1 + months.get(key, 0.0)) * (1 + gain) - 1
        years[day.year] = (1 + years.get(day.year, 0.0)) * (1 + gain) - 1
        ends.append(level)
    a_year = level ** (248 / len(changes)) - 1
    twelve = [b > a for a, b in zip(ends, ends[248:])]
    return {"a_year": a_year, "worst": worst, "months_up": mean(v > 0 for v in months.values()),
            "worst_month": min(months.values()), "worst_year": min(years.values()),
            "twelve": mean(twelve) if twelve else None,
            "for_each_fall": a_year / -worst if worst else 0.0}


def main(arguments) -> int:
    if len(arguments) != 2:
        print("Use: try_steady_batch.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db")
        return 2
    market = Market(Path(arguments[0]), Path(arguments[1]))
    wanted = {rule.__name__: rule(market) for rule in RULES}
    passed = {name: True for name in wanted}
    for first, last in ((2017, 2021), (2022, 2023)):
        print(f"--- {first}-{last}")
        found = {name: measure(play(market, w, first, last)) for name, w in wanted.items()}
        bar = max(found["hold"]["for_each_fall"], found["half"]["for_each_fall"])
        for name, m in found.items():
            passed[name] &= m["a_year"] > 0 and m["for_each_fall"] > bar
            twelve = f"{100 * m['twelve']:.0f}%" if m["twelve"] is not None else "-"
            print(f"  {name:14} {100 * m['a_year']:+5.1f}% a year, worst fall {100 * m['worst']:4.0f}%, "
                  f"worst year {100 * m['worst_year']:+4.0f}%, worst month {100 * m['worst_month']:4.0f}%, "
                  f"months up {100 * m['months_up']:.0f}%, 12-month spans up {twelve}, "
                  f"earned per fall {m['for_each_fall']:.2f}")
    for name in wanted:
        if name not in ("hold", "half"):
            print(f"  {name:14} -> {'PASS' if passed[name] else 'fail'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
