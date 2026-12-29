"""A quick first look at the ideas in docs/idea-batch.md. Not the history test: a winner here proves nothing.

    .venv/bin/python tools/try_idea_batch.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db

Reads 2022 and 2023 (through tools/research_data.py) and daily prices of 2016 to 2021. Prints no prices.
"""

import math
import random
import sqlite3
import sys
from datetime import date
from pathlib import Path
from statistics import mean, median, pstdev

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from gems.bars import INDIA  # noqa: E402
from gems.history_test import upstox_intraday_costs  # noqa: E402
from gems.run_history_test import LISTS, read_members  # noqa: E402
from research_data import learning_days  # noqa: E402

CAPITAL, MOST_ORDER, MOST_RISK, PLACES, SLIP = 100000.0, 20000.0, 250.0, 5, 0.0005
LAST_BAR = 68  # the bar that ends at 15:00
RUNS = 20

_costs = upstox_intraday_costs("0.05")
BUY_PCT, SELL_PCT = float(_costs.buy_pct) / 100, float(_costs.sell_pct) / 100


def intraday_cost(bought: float, sold: float) -> float:
    def one(value, pct):
        return min(value * 0.001, 20.0) * 1.18 + value * (pct + SLIP)
    return one(bought, BUY_PCT) + one(sold, SELL_PCT)


def delivery_cost(bought: float, sold: float) -> float:
    """Sold on a later day: the same charges as tools/move_study.py overnight_cost."""
    both = bought + sold
    exchange, demat, brokerage = both * (0.0000307 + 0.000001), 20.0, 40.0
    return (brokerage + both * 0.001 + bought * 0.00015 + exchange + both * 0.000001 + demat
            + 0.18 * (brokerage + exchange + demat) + both * SLIP)


# ---------------------------------------------------------------- loading

def load(history: Path, older: Path):
    members_on = read_members(LISTS / "members.txt")
    bars = {}  # day -> share -> (opens, highs, lows, closes, volumes), one slot for each 5 minutes
    for day, shares in learning_days(history, members_on).items():
        for symbol, rows in shares.items():
            slots = {}
            for bar in rows:
                at = bar.start.astimezone(INDIA)
                slots[(at.hour * 60 + at.minute - 555) // 5] = bar
            if any(i not in slots for i in range(LAST_BAR + 1)):
                continue
            columns = [slots[i] for i in range(LAST_BAR + 1)]
            bars.setdefault(day, {})[symbol] = tuple(
                [float(getattr(b, name)) for b in columns] for name in ("open", "high", "low", "close", "volume"))
    daily = {}  # share -> list of (day, open, high, low, close, volume)
    database = sqlite3.connect(f"file:{older}?mode=ro", uri=True)
    for symbol, day, *rest in database.execute("SELECT * FROM daily WHERE day <= '2021-12-31' ORDER BY symbol, day"):
        daily.setdefault(symbol, []).append((date.fromisoformat(day), *rest))
    database.close()
    for day in sorted(bars):
        for symbol, (o, h, l, c, v) in bars[day].items():
            daily.setdefault(symbol, []).append((day, o[0], max(h), min(l), c[-1], sum(v)))
    return members_on, bars, daily


def jumped(rows, first: int, last: int) -> bool:
    """An overnight move of 20% or more between these rows: perhaps a split that was not adjusted."""
    return any(abs(rows[i][1] / rows[i - 1][4] - 1) >= 0.2 for i in range(max(first, 1), last + 1))


def context(bars, daily):
    """What is known before each share's day starts."""
    where = {s: {row[0]: i for i, row in enumerate(rows)} for s, rows in daily.items()}
    known, first_hour = {}, {}
    for day in sorted(bars):
        for symbol, (o, h, l, c, v) in bars[day].items():
            i = where[symbol][day]
            rows = daily[symbol]
            past_volume = first_hour.setdefault(symbol, [])
            if i >= 21 and not jumped(rows, i - 19, i):
                before = rows[i - 20:i]
                known[day, symbol] = {
                    "prev": before[-1][4], "yhigh": before[-1][2],
                    "adr": mean(r[2] - r[3] for r in before),
                    "hour_volume": mean(past_volume[-20:]) if len(past_volume) >= 20 else None,
                    "money": before[-1][4] * before[-1][5]}
            past_volume.append(sum(v[:12]))
    return known


# ---------------------------------------------------------------- same-day ideas
# Each takes the day's {share: (bars, known)} and returns (entry slot, rank, share, stop, target or None).
# A rule may look only at slots before its entry slot.

def vwap(o, h, l, c, v):
    total = volume = 0.0
    out = []
    for i in range(len(c)):
        total += (h[i] + l[i] + c[i]) / 3 * v[i]
        volume += v[i]
        out.append(total / volume if volume else c[i])
    return out


def gap_down_bounce(day):
    for s, ((o, h, l, c, v), k) in day.items():
        if o[0] <= k["prev"] * 0.99:
            yield 1, o[0] / k["prev"], s, o[1] - 0.5 * k["adr"], o[1] + k["adr"]


def gap_up_go(day):
    for s, ((o, h, l, c, v), k) in day.items():
        if o[0] >= k["prev"] * 1.01 and c[2] > o[0]:
            stop = min(l[:3])
            yield 3, -o[0] / k["prev"], s, stop, o[3] + 2 * (o[3] - stop)


def opening_range(day):
    for s, ((o, h, l, c, v), k) in day.items():
        top, stop = max(h[:6]), min(l[:6])
        for i in range(6, 33):
            if c[i] > top:
                yield i + 1, -k["money"], s, stop, None
                break


def vwap_pullback(day):
    for s, ((o, h, l, c, v), k) in day.items():
        average = vwap(o, h, l, c, v)
        for i in range(12, 57):
            if max(c[:i]) >= o[0] * 1.01 and l[i] <= average[i] < c[i]:
                yield i + 1, -k["money"], s, o[i + 1] - 0.5 * k["adr"], o[i + 1] + k["adr"]
                break


def changes(day, i):
    return {s: b[3][i] / k["prev"] - 1 for s, (b, k) in day.items()}


def fallen_alone(day):
    change = changes(day, 44)
    if change and median(change.values()) > -0.005:
        for s, ((o, h, l, c, v), k) in day.items():
            if change[s] <= -0.02:
                yield 45, change[s], s, o[45] - 0.5 * k["adr"], None


def pick(day, seen, entry, strongest=True, at_least=None):
    change = changes(day, seen)
    for s in sorted(change, key=change.get, reverse=strongest)[:PLACES]:
        if at_least is None or change[s] >= at_least:
            (o, h, l, c, v), k = day[s]
            yield entry, -change[s] if strongest else change[s], s, o[entry] - 0.5 * k["adr"], None


def noon_leaders(day):
    return pick(day, 32, 33)


def noon_losers(day):
    return pick(day, 44, 45, strongest=False)


def last_hour(day):
    return pick(day, 56, 57, at_least=0.01)


def yesterday_high(day):
    for s, ((o, h, l, c, v), k) in day.items():
        if o[0] > k["yhigh"]:
            continue
        for i in range(0, 57):
            if c[i] > k["yhigh"]:
                yield i + 1, -k["money"], s, o[i + 1] - 0.5 * k["adr"], o[i + 1] + k["adr"]
                break


def trend_day(day):
    for s, ((o, h, l, c, v), k) in day.items():
        if (k["hour_volume"] and c[11] > k["yhigh"] and c[11] > vwap(o, h, l, c, v)[11]
                and sum(v[:12]) >= 1.5 * k["hour_volume"]):
            yield 12, -sum(v[:12]) / k["hour_volume"], s, o[12] - 0.5 * k["adr"], None


def mostly_up(day, i):
    change = changes(day, i)
    return change and sum(x > 0 for x in change.values()) > 0.6 * len(change)


def breakout_filtered(day):
    for s, ((o, h, l, c, v), k) in day.items():
        candle = [(max(h[i:i + 3]), min(l[i:i + 3]), c[i + 2], sum(v[i:i + 3])) for i in range(0, 66, 3)]
        for n in range(4, 19):
            before = candle[n - 4:n]
            entry = 3 * n + 3
            if (candle[n][2] > max(x[0] for x in before) and candle[n][3] >= 2 * mean(x[3] for x in before)
                    and mostly_up(day, entry - 1)):
                yield entry, -k["money"], s, o[entry] - 1.5 * mean(x[0] - x[1] for x in before), None
                break


def first_hour_wide(day):
    if not mostly_up(day, 11):
        return
    for s, ((o, h, l, c, v), k) in day.items():
        high, low = max(h[:12]), min(l[:12])
        if c[11] >= o[0] * 1.01 and c[11] >= high - 0.25 * (high - low):
            yield 12, -c[11] / o[0], s, o[12] - k["adr"], None


SAME_DAY = [gap_down_bounce, gap_up_go, opening_range, vwap_pullback, fallen_alone, noon_leaders, noon_losers,
            last_hour, yesterday_high, trend_day, breakout_filtered, first_hour_wide]


def play(bars, entry: int, stop: float, target):
    """(buy price, sell price) from the entry slot, or None. The stop is counted before the target."""
    o, h, l, c, _ = bars
    buy = o[entry]
    if stop >= buy:
        return None
    for i in range(entry, LAST_BAR + 1):
        if l[i] <= stop:
            return buy, min(o[i], stop)
        if target and h[i] >= target:
            return buy, max(o[i], target)
    return buy, c[LAST_BAR]


def trade(buy: float, sell: float, stop: float, cost):
    """(rupees after costs, share of the order before costs, after costs, R) at the risk limit's size."""
    quantity = math.floor(min(MOST_ORDER, MOST_RISK / ((buy - stop) / buy)) / buy)
    if quantity < 1:
        return None
    net = quantity * (sell - buy) - cost(quantity * buy, quantity * sell)
    return net, sell / buy - 1, net / (quantity * buy), net / (quantity * (buy - stop))


def run_same_day(idea, days):
    """days: {day: {share: (bars, known)}}. Returns [(day, share, entry, stop share, target multiple, result)]."""
    out = []
    for day in sorted(days):
        taken = set()
        for entry, _, symbol, stop, target in sorted(idea(days[day])):
            if len(taken) >= PLACES:
                break
            if symbol in taken or entry > LAST_BAR:
                continue
            played = play(days[day][symbol][0], entry, stop, target)
            result = played and trade(*played, stop, intraday_cost)
            if result:
                taken.add(symbol)
                buy = played[0]
                out.append((day, symbol, entry, (buy - stop) / buy,
                            (target - buy) / (buy - stop) if target else None, result))
    return out


def random_same_day(made, days, seed=1):
    chooser = random.Random(seed)
    options = {}
    for day, shares in days.items():
        for symbol in shares:
            options.setdefault(symbol, []).append(day)
    averages = []
    for _ in range(RUNS):
        rs = []
        for _, symbol, entry, part, multiple, _ in made:
            bars = days[chooser.choice(options[symbol])][symbol][0]
            buy = bars[0][entry]
            stop = buy * (1 - part)
            played = play(bars, entry, stop, buy * (1 + multiple * part) if multiple else None)
            result = played and trade(*played, stop, intraday_cost)
            if result:
                rs.append(result[3])
        averages.append(mean(rs) if rs else 0.0)
    return averages


def summary(made, years):
    """One line per year: trades, win %, average % before and after costs, R, rupees as % of the account."""
    lines = {}
    for year in years:
        mine = [m for m in made if m[0].year == year]
        if not mine:
            lines[year] = None
            continue
        results = [m[-1] for m in mine]
        months = {}
        for m in mine:
            months[m[0].month] = months.get(m[0].month, 0.0) + m[-1][0]
        lines[year] = {
            "n": len(mine), "win": 100 * mean(r[0] > 0 for r in results),
            "gross": 100 * mean(r[1] for r in results), "net": 100 * mean(r[2] for r in results),
            "r": mean(r[3] for r in results), "year": 100 * sum(r[0] for r in results) / CAPITAL,
            "months": f"{sum(x > 0 for x in months.values())}/{len(months)}"}
    return lines


def show(name, year, line):
    if line is None:
        print(f"  {name:18} {year}: no trades")
        return
    print(f"  {name:18} {year}: {line['n']:5} trades, won {line['win']:4.0f}%, a trade {line['gross']:+.2f}% "
          f"before costs {line['net']:+.2f}% after, {line['r']:+.2f} R, year {line['year']:+6.1f}%, "
          f"months up {line['months']}")


# ---------------------------------------------------------------- several-day ideas
# A rule looks at one share's rows up to and including i (a finished day) and returns
# (rank, stop distance, target distance or None) or None. The buy is at the next day's open.

def adr(rows, i):
    return mean(r[2] - r[3] for r in rows[i - 19:i + 1])


def dip_in_rise(rows, i):
    c = [r[4] for r in rows[i - 23:i + 1]]
    if len(c) == 24 and c[-1] < c[-2] < c[-3] < c[-4] and c[-4] > c[-24]:
        distance = 1.5 * adr(rows, i)
        return -c[-4] / c[-24], distance, 2 * distance


def rsi2(closes):
    ups = [max(b - a, 0) for a, b in zip(closes, closes[1:])]
    downs = [max(a - b, 0) for a, b in zip(closes, closes[1:])]
    up, down = mean(ups[:2]), mean(downs[:2])
    for u, d in zip(ups[2:], downs[2:]):
        up, down = (up + u) / 2, (down + d) / 2
    return 100.0 if not down else 100 - 100 / (1 + up / down)


def short_dip(rows, i):
    if i >= 100 and rows[i][4] > mean(r[4] for r in rows[i - 99:i + 1]):
        strength = rsi2([r[4] for r in rows[i - 20:i + 1]])
        if strength < 10:
            return strength, 2 * adr(rows, i), None


def new_high(rows, i):
    c = [r[4] for r in rows[i - 19:i + 1]]
    if c[-1] >= max(c):
        return -c[-1] / c[0], 1.5 * adr(rows, i), None


def big_fall(rows, i):
    change = rows[i][4] / rows[i - 1][4] - 1
    if change <= -0.04:
        return change, 2 * adr(rows, i), None


def month_leaders(rows, i):
    change = rows[i][4] / rows[i - 20][4] - 1
    if change > 0:
        distance = 1.5 * adr(rows, i)
        return -change, distance, 2 * distance


# name, rule, most days held, only after a week's last day, sells on a close above the 5-day average
SEVERAL_DAYS = [("month_leaders", month_leaders, 5, True, False), ("dip_in_rise", dip_in_rise, 5, False, False),
                ("short_dip", short_dip, 5, False, True), ("new_high", new_high, 10, False, False),
                ("big_fall", big_fall, 5, False, False)]


def hold(rows, start: int, stop_distance: float, target_distance, days: int, bounce: bool):
    """Buy at rows[start]'s open. (index sold, buy, sell) or None if the data ends first."""
    buy = rows[start][1]
    stop, target = buy - stop_distance, buy + target_distance if target_distance else None
    for i in range(start, min(start + days, len(rows))):
        _, o, h, l, c, _ = rows[i]
        if i > start and (o <= stop or (target and o >= target)):
            return i, buy, o
        if l <= stop:
            return i, buy, stop
        if target and h >= target:
            return i, buy, target
        if i == start + days - 1 or (bounce and i >= 4 and c > mean(r[4] for r in rows[i - 4:i + 1])):
            return i, buy, c
    return None


def run_several(rule, days_held, weekly, bounce, daily, where, calendar, members):
    made, holding = [], {}  # share -> day it is sold
    for today, tomorrow in zip(calendar, calendar[1:]):
        if weekly and today.isocalendar()[:2] == tomorrow.isocalendar()[:2]:
            continue
        holding = {s: d for s, d in holding.items() if d >= tomorrow}
        found = []
        for symbol in members(today):
            i = where.get(symbol, {}).get(today)
            if i is None or i < 25 or i + 1 >= len(daily[symbol]) or daily[symbol][i + 1][0] != tomorrow:
                continue
            signal = rule(daily[symbol], i)
            if signal:
                found.append((signal[0], symbol, i, signal[1], signal[2]))
        for _, symbol, i, stop_distance, target_distance in sorted(found):
            if len(holding) >= PLACES:
                break
            if symbol in holding:
                continue
            rows = daily[symbol]
            sold = hold(rows, i + 1, stop_distance, target_distance, days_held, bounce)
            if not sold or jumped(rows, i - 19, sold[0]):
                continue
            j, buy, sell = sold
            result = trade(buy, sell, buy - stop_distance, delivery_cost)
            if result:
                holding[symbol] = rows[j][0]
                made.append((tomorrow, symbol, stop_distance / buy,
                             target_distance / stop_distance if target_distance else None, result))
    return made


def random_several(made, days_held, bounce, daily, first, last, seed=1):
    chooser = random.Random(seed)
    options = {s: [i for i, r in enumerate(rows) if first <= r[0] <= last and i >= 25]
               for s, rows in daily.items()}
    averages = []
    for _ in range(RUNS):
        rs = []
        for _, symbol, part, multiple, _ in made:
            rows = daily[symbol]
            i = chooser.choice(options[symbol])
            distance = rows[i][1] * part
            sold = hold(rows, i, distance, multiple * distance if multiple else None, days_held, bounce)
            if sold and not jumped(rows, i - 19, sold[0]):
                result = trade(sold[1], sold[2], sold[1] - distance, delivery_cost)
                if result:
                    rs.append(result[3])
        averages.append(mean(rs) if rs else 0.0)
    return averages


# ---------------------------------------------------------------- buy and hold for weeks

def monthly(daily, where, calendar, members):
    """{name: {month: share of change}}. Prices only; flat charges on 10,000 rupee holdings."""
    ends = [d for d, e in zip(calendar, calendar[1:]) if d.month != e.month] + [calendar[-1]]
    index, level, market = [], 1.0, []
    for a, b in zip(calendar, calendar[1:]):
        moves = []
        for s in members(a):
            i = where.get(s, {}).get(a)
            if i is not None and i + 1 < len(daily[s]) and daily[s][i + 1][0] == b and not jumped(daily[s], i + 1, i + 1):
                moves.append(daily[s][i + 1][4] / daily[s][i][4] - 1)
        move = mean(moves) if moves else 0.0
        above = len(index) >= 100 and level > mean(index[-100:])
        index.append(level)
        level *= 1 + move
        market.append((b, move, above if len(index) >= 100 else None))
    out = {name: {} for name in ("hold_all", "six_month_winners", "calm_shares", "trend_filter")}
    inside = False
    for day, move, above in market:
        key = (day.year, day.month)
        out["hold_all"][key] = (1 + out["hold_all"].get(key, 0.0)) * (1 + move) - 1
        if above is not None:
            cost = 0.0015 if above != inside else 0.0
            inside = above
            gain = (move if inside else 0.0) - cost
            out["trend_filter"][key] = (1 + out["trend_filter"].get(key, 0.0)) * (1 + gain) - 1
    entry_cost = delivery_cost(10000, 10000) / 10000  # buying and later selling one holding
    held = {"six_month_winners": set(), "calm_shares": set()}
    for start, end in zip(ends, ends[1:]):
        scores = {"six_month_winners": {}, "calm_shares": {}}
        ahead = {}
        for s in members(start):
            i, j = where.get(s, {}).get(start), where.get(s, {}).get(end)
            if i is None or j is None or i < 126 or jumped(daily[s], i - 125, j):
                continue
            rows = daily[s]
            ahead[s] = rows[j][4] / rows[i][4] - 1
            scores["six_month_winners"][s] = -(rows[i][4] / rows[i - 126][4])
            scores["calm_shares"][s] = pstdev([rows[n][4] / rows[n - 1][4] - 1 for n in range(i - 59, i + 1)])
        for name, score in scores.items():
            chosen = set(sorted(score, key=score.get)[:10])
            if len(chosen) < 10:
                continue
            changed = len(chosen - held[name]) / 10
            held[name] = chosen
            out[name][end.year, end.month] = mean(ahead[s] for s in chosen) - changed * entry_cost
    return out


def show_monthly(name, months, years):
    parts, everything, level, peak, worst = [], [], 1.0, 1.0, 0.0
    for year in years:
        mine = [v for (y, _), v in sorted(months.items()) if y == year]
        if mine:
            parts.append(f"{year} {100 * (math.prod(1 + v for v in mine) - 1):+.0f}%")
            everything += mine
    for v in everything:
        level *= 1 + v
        peak = max(peak, level)
        worst = min(worst, level / peak - 1)
    if everything:
        a_year = 100 * (level ** (12 / len(everything)) - 1)
        print(f"  {name:18} {a_year:+5.1f}% a year, worst fall {100 * worst:.0f}%, months up "
              f"{sum(v > 0 for v in everything)}/{len(everything)} | {', '.join(parts)}")


# ----------------------------------------------------------------

def main(arguments) -> int:
    if len(arguments) != 2:
        print("Use: try_idea_batch.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db")
        return 2
    members_on, bars, daily = load(Path(arguments[0]), Path(arguments[1]))
    known = context(bars, daily)
    days = {day: {s: (b, known[day, s]) for s, b in shares.items() if (day, s) in known}
            for day, shares in bars.items()}
    days = {d: v for d, v in days.items() if v}

    print(f"SAME DAY: {len(days)} days of 2022 and 2023")
    for idea in SAME_DAY:
        made = run_same_day(idea, days)
        lines = summary(made, (2022, 2023))
        for year in (2022, 2023):
            show(idea.__name__, year, lines[year])
        if made:
            average = mean(m[-1][3] for m in made)
            beaten = sum(average > x for x in random_same_day(made, days))
            passed = all(lines[y] and lines[y]["net"] > 0 for y in (2022, 2023)) and len(made) >= 100 and beaten >= 19
            print(f"  {idea.__name__:18} beat {beaten} of {RUNS} random runs -> {'PASS' if passed else 'fail'}")

    where = {s: {row[0]: i for i, row in enumerate(rows)} for s, rows in daily.items()}
    calendar = sorted({row[0] for rows in daily.values() for row in rows})
    early_members = members_on(date(2022, 1, 1))
    members = lambda day: early_members if day.year < 2022 else members_on(day)
    periods = (("2016-2021", [d for d in calendar if d.year < 2022]),
               ("2022-2023", [d for d in calendar if d.year >= 2022]))

    print("\nSEVERAL DAYS")
    for name, rule, held, weekly, bounce in SEVERAL_DAYS:
        good = []
        for label, dates in periods:
            made = run_several(rule, held, weekly, bounce, daily, where, dates, members)
            years = sorted({m[0].year for m in made})
            results = [m[-1] for m in made]
            total = 100 * sum(r[0] for r in results) / CAPITAL
            by_year = summary(made, years)
            random_runs = random_several(made, held, bounce, daily, dates[0], dates[-1])
            beaten = sum(mean(r[3] for r in results) > x for x in random_runs)
            net = 100 * mean(r[2] for r in results)
            good.append(net > 0 and (label == "2016-2021" or beaten >= 19))
            print(f"  {name:14} {label}: {len(made):5} trades, won {100 * mean(r[0] > 0 for r in results):.0f}%, "
                  f"a trade {100 * mean(r[1] for r in results):+.2f}% before costs {net:+.2f}% after, "
                  f"{total / len(years):+.1f}% a year, years up {sum(by_year[y]['year'] > 0 for y in years)}/"
                  f"{len(years)}, beat {beaten}/{RUNS} random")
        print(f"  {name:14} -> {'PASS' if all(good) else 'fail'}")

    print("\nBUY AND HOLD FOR WEEKS (comparison only)")
    for label, dates in periods:
        out = monthly(daily, where, dates if label == "2016-2021" else calendar, members)
        print(f" {label}")
        years = range(2016, 2022) if label == "2016-2021" else (2022, 2023)
        for name, months in out.items():
            show_monthly(name, months, years)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
