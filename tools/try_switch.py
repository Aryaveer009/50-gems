"""The Nifty fund / gold fund switch in docs/nifty-gold-switch.md. Read-only download, private use. Prints no prices.

    .venv/bin/python tools/try_switch.py download data/funds-daily.db
    .venv/bin/python tools/try_switch.py check data/funds-daily.db [data/daily-2016-2021.db]
    .venv/bin/python tools/try_switch.py test data/funds-daily.db
"""

import json
import sqlite3
import sys
from datetime import date
from pathlib import Path
from statistics import mean
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from try_idea_batch import delivery_cost  # noqa: E402

FUNDS = {"NIFTYBEES": "NSE_EQ|INF204KB14I2", "GOLDBEES": "NSE_EQ|INF204KB17I5"}
# Upstox gives at most ten years of daily prices in one request.
WINDOWS = (("2005-01-01", "2014-12-31"), ("2015-01-01", "2024-12-31"), ("2025-01-01", "2026-12-28"))
CHANGE_COST = delivery_cost(100000, 100000) / 100000
LOCKED_FROM = date(2024, 1, 1)


def download(out: Path) -> int:
    from gems.upstox_connect import named_fetch
    from gems.upstox_prices import BASE_URL, PriceError, RateLimiter, load_token
    if out.exists():
        print(f"Not started: {out.name} already exists.")
        return 2
    fetch, limiter = named_fetch(load_token()), RateLimiter()
    rows, failed = [], []
    for name, key in FUNDS.items():
        for first, last in WINDOWS:
            limiter.wait()
            try:
                got = json.loads(fetch(f"{BASE_URL}/{quote(key, safe='')}/days/1/{last}/{first}"))["data"]["candles"]
                rows += [(name, row[0][:10], float(row[1]), float(row[4])) for row in got]
            except (PriceError, ValueError, KeyError, TypeError) as error:
                failed.append(f"{name} {first[:4]}: {type(error).__name__}: {error}"[:120])
    database = sqlite3.connect(out)
    database.execute("CREATE TABLE daily (symbol TEXT, day TEXT, open REAL, close REAL, PRIMARY KEY (symbol, day))")
    database.executemany("INSERT OR REPLACE INTO daily VALUES (?,?,?,?)", rows)
    database.commit()
    for name, count, first, last in database.execute(
            "SELECT symbol, count(*), min(day), max(day) FROM daily GROUP BY symbol ORDER BY symbol"):
        print(f"{name}: {count} days, {first} to {last}")
    database.close()
    for line in failed:
        print("failed", line)
    return 1 if failed else 0


def read(path: Path) -> dict:
    """{fund: {day: (open, close)}}"""
    database = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    out = {}
    for symbol, day, opening, close in database.execute("SELECT * FROM daily ORDER BY symbol, day"):
        out.setdefault(symbol, {})[date.fromisoformat(day)] = (opening, close)
    database.close()
    return out


def check(path: Path, shares: Path | None) -> int:
    """Looks for breaks (splits, bad prints), and that each fund behaves like what it says it is."""
    funds = read(path)
    for name, days in funds.items():
        order = sorted(days)
        big = [(b, 100 * (days[b][1] / days[a][1] - 1)) for a, b in zip(order, order[1:])
               if abs(days[b][1] / days[a][1] - 1) > 0.08]
        odd_open = sum(abs(days[b][0] / days[a][1] - 1) > 0.05 for a, b in zip(order, order[1:]))
        gap = max((b - a).days for a, b in zip(order, order[1:]))
        print(f"{name}: {len(big)} day moves over 8%, {odd_open} opens over 5% from the day before, "
              f"longest gap {gap} days")
        for day, move in big[:12]:
            print(f"    {day}: {move:+.0f}%")
    if shares:
        database = sqlite3.connect(f"file:{shares}?mode=ro", uri=True)
        moves, last = {}, {}
        for symbol, day, close in database.execute("SELECT symbol, day, close FROM daily ORDER BY symbol, day"):
            if symbol in last and abs(close / last[symbol] - 1) < 0.2:
                moves.setdefault(date.fromisoformat(day), []).append(close / last[symbol] - 1)
            last[symbol] = close
        database.close()
        for name, days in funds.items():
            order = sorted(days)
            pairs = [(days[b][1] / days[a][1] - 1, mean(moves[b])) for a, b in zip(order, order[1:]) if b in moves]
            x, y = [p[0] for p in pairs], [p[1] for p in pairs]
            mx, my = mean(x), mean(y)
            link = sum((a - mx) * (b - my) for a, b in pairs) / (
                sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)) ** 0.5
            print(f"{name}: moves with the Nifty shares {link:+.2f} (1 is together, 0 is unrelated), {len(pairs)} days")
    return 0


def stretches(days: list) -> list[list]:
    """The days, cut where more than a month is missing."""
    out = [days[:1]]
    for a, b in zip(days, days[1:]):
        if (b - a).days > 31:
            out.append([])
        out[-1].append(b)
    return out


def run(funds: dict, length: int, other: str | None = "GOLDBEES", cost: float = CHANGE_COST):
    """[(day, change in value)] and the days changed. The choice uses closes up to the day before, and is
    made at this day's close."""
    nifty = funds["NIFTYBEES"]
    both = sorted(set(nifty) & set(funds[other])) if other else sorted(nifty)
    out, changes = [], []
    for order in stretches(both):
        closes, held = [nifty[d][1] for d in order], None
        for i in range(length, len(order)):
            day, before = order[i], order[i - 1]
            want = "NIFTYBEES" if closes[i - 1] > mean(closes[i - length:i]) else other
            value = funds[held][day][1] / funds[held][before][1] if held else 1.0
            if want != held:
                value *= 1 - (cost if other else cost / 2)
                changes.append(day)
                held = want
            out.append((day, value - 1))
    return out, changes


def steady(funds: dict, weights: dict, days: list) -> list:
    """Holding over the given days, set back to the weights each new year."""
    both = stretches(sorted(set.intersection(*(set(funds[n]) for n in FUNDS))))
    wanted, out = set(days), []
    for order in both:
        parts = dict(weights)
        for before, day in zip(order, order[1:]):
            if day not in wanted:
                continue
            if day.year != before.year:
                total = sum(parts.values())
                parts = {n: total * w for n, w in weights.items()}
            old = sum(parts.values())
            parts = {n: v * funds[n][day][1] / funds[n][before][1] for n, v in parts.items()}
            out.append((day, sum(parts.values()) / old - 1))
    return out


def measure(moves: list) -> tuple[float, float]:
    """(% a year, worst fall %)."""
    level = peak = 1.0
    worst = 0.0
    for _, move in moves:
        level *= 1 + move
        peak = max(peak, level)
        worst = min(worst, level / peak - 1)
    years = len(moves) / 248  # market days in a year; missing years do not count
    return 100 * (level ** (1 / years) - 1), 100 * worst


def score(moves: list) -> float:
    a_year, worst = measure(moves)
    return a_year / abs(worst) if worst else 0.0


def compare(funds: dict) -> dict:
    """{name: [(day, change)]}, all over the same days: those the longest version can do."""
    days = [d for d, _ in run(funds, 250)[0]]
    wanted = set(days)
    same = lambda moves: [m for m in moves if m[0] in wanted]
    switch, changes = run(funds, 200)
    table = {"switch to gold": same(switch),
             "hold Nifty fund": steady(funds, {"NIFTYBEES": 1.0}, days),
             "hold gold fund": steady(funds, {"GOLDBEES": 1.0}, days),
             "half of each": steady(funds, {"NIFTYBEES": 0.5, "GOLDBEES": 0.5}, days),
             "switch to cash": same(run(funds, 200, None)[0])}
    for length in (100, 150, 250):
        table[f"{length}-day switch"] = same(run(funds, length)[0])
    return table, [d for d in changes if d in wanted]


def test(path: Path) -> int:
    funds = read(path)
    table, changes = compare(funds)
    verdicts, neighbours = [], 0
    for label, wanted in (("to the end of 2023", lambda d: d < LOCKED_FROM), ("2024 to now", lambda d: d >= LOCKED_FROM)):
        part = {name: [m for m in moves if wanted(m[0])] for name, moves in table.items()}
        first, last = part["switch to gold"][0][0], part["switch to gold"][-1][0]
        count = sum(wanted(d) for d in changes)
        print(f"\n{label.upper()}: {first} to {last}, {count} changes "
              f"({count / (len(part['switch to gold']) / 248):.1f} a year)")
        for name, moves in part.items():
            a_year, worst = measure(moves)
            print(f"  {name:18} {a_year:+6.1f}% a year, worst fall {worst:4.0f}%, return for each unit of fall "
                  f"{score(moves):.2f}")
        bar = max(score(part["hold Nifty fund"]), score(part["half of each"]))
        verdicts.append(score(part["switch to gold"]) > bar)
        if first < LOCKED_FROM:
            neighbours = sum(score(part[f"{n}-day switch"]) > bar for n in (100, 150, 250))
    print(f"\nBeats both: first period {'yes' if verdicts[0] else 'no'}, 2024 on {'yes' if verdicts[1] else 'no'}, "
          f"nearby versions {neighbours} of 3 -> {'PASS' if all(verdicts) and neighbours >= 2 else 'fail'}")
    return 0


def main(arguments) -> int:
    if len(arguments) >= 2 and arguments[0] == "download":
        return download(Path(arguments[1]))
    if len(arguments) >= 2 and arguments[0] == "check":
        return check(Path(arguments[1]), Path(arguments[2]) if len(arguments) > 2 else None)
    if len(arguments) == 2 and arguments[0] == "test":
        return test(Path(arguments[1]))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
