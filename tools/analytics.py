"""Figures for the desk's Analytics page, worked out from prices saved on this computer. Nothing here is advice.

    .venv/bin/python tools/analytics.py download     (the last two years of daily prices, for current figures)

Without that file the page shows the newest years that are saved, and says which they are.
Read-only towards Upstox, private use. It prints counts only, never a price.
"""

import json
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean, pstdev
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import company_fetch  # noqa: E402
from quant_checks import regress, sharpe, sortino  # noqa: E402

from gems import upstox_feed  # noqa: E402
from gems.bars import INDIA  # noqa: E402
from gems.collect_day import read_watch  # noqa: E402
from gems.download_history import read_shares  # noqa: E402
from gems.kill_switch import data_folder  # noqa: E402
from gems.run_history_test import read_sectors  # noqa: E402

YEAR, MONTH, QUARTER = 252, 21, 63  # market days
FUNDS = {"NIFTYBEES": "NSE_EQ|INF204KB14I2", "GOLDBEES": "NSE_EQ|INF204KB17I5"}
NIFTY = "NIFTYBEES"
JUMP = 0.2  # a day this big is taken as a split or a bad price, and is not counted


def watched(folder: Path) -> list[str]:
    try:
        return list(upstox_feed.parse_shares(read_watch(folder / "watch.txt")).values())
    except (OSError, ValueError):
        return []


def source(folder: Path) -> Path | None:
    """The file the share prices are read from: the recent download, or else the newest history."""
    if (folder / "daily-recent.db").exists():
        return folder / "daily-recent.db"
    older = sorted(folder.glob("history-*.db"))
    return older[-1] if older else None


def _read(path: Path, sql: str) -> list:
    with closing(sqlite3.connect(f"file:{quote(str(path))}?mode=ro", uri=True)) as database:
        return database.execute(sql).fetchall()


def load(folder: Path) -> tuple[dict, bool]:
    """({share or fund: [(day, close, volume)] oldest first}, whether it is the recent download)."""
    path = source(folder)
    if path is None:
        return {}, False
    recent = path.name == "daily-recent.db"
    if recent:
        rows = _read(path, "SELECT symbol, day, close, volume FROM daily ORDER BY symbol, day")
    else:  # 5-minute bars: the day's close is that of its latest bar
        rows = _read(path, "SELECT symbol, substr(start, 1, 10) AS day, close, sum(volume), max(start) FROM bars "
                           "GROUP BY symbol, day ORDER BY symbol, day")
    series: dict = {}
    for symbol, day, close, volume, *_ in rows:
        series.setdefault(symbol, []).append((day, float(close), int(volume)))
    if not recent and (folder / "funds-daily.db").exists() and series:
        last = max(found[-1][0] for found in series.values())
        for symbol, day, close in _read(folder / "funds-daily.db",
                                        "SELECT symbol, day, close FROM daily ORDER BY symbol, day"):
            if day <= last:
                series.setdefault(symbol, []).append((day, float(close), 0))
    return series, recent


def moves(rows: list) -> dict:
    """{day: change from the day before}, leaving out jumps."""
    return {day: close / before - 1 for (_, before, _), (day, close, _) in zip(rows, rows[1:])
            if abs(close / before - 1) < JUMP}


def broken(rows: list, days: int) -> bool:
    part = rows[-days - 1:]
    return any(abs(b[1] / a[1] - 1) >= JUMP for a, b in zip(part, part[1:]))


def change(rows: list, days: int) -> float | None:
    if len(rows) <= days or broken(rows, days):
        return None
    return rows[-1][1] / rows[-days - 1][1] - 1


def worst_fall(daily_moves: list) -> float:
    level = peak = 1.0
    worst = 0.0
    for move in daily_moves:
        level *= 1 + move
        peak = max(peak, level)
        worst = min(worst, level / peak - 1)
    return worst


def together(first: dict, second: dict) -> float | None:
    """Correlation over the days both have: 1 together, 0 unrelated, -1 opposite."""
    days = sorted(first.keys() & second.keys())[-YEAR:]
    if len(days) < 60:
        return None
    x, y = [first[d] for d in days], [second[d] for d in days]
    spread = pstdev(x) * pstdev(y)
    if not spread:
        return None
    mx, my = mean(x), mean(y)
    return max(-1.0, min(1.0, mean((a - mx) * (b - my) for a, b in zip(x, y)) / spread))


def stats(rows: list, market: dict) -> dict:
    own = moves(rows)
    year = [own[d] for d in sorted(own)[-YEAR:]]
    out = {"month": change(rows, MONTH), "quarter": change(rows, QUARTER), "year": change(rows, YEAR),
           "swing": pstdev(year) * YEAR ** 0.5 if len(year) >= 60 else None,
           "fall": worst_fall(year) if len(year) >= 60 else None,
           "beta": None, "fromHigh": None, "above200": None, "busy": None}
    days = sorted(own.keys() & market.keys())[-YEAR:]
    if len(days) >= 60 and pstdev([market[d] for d in days]):
        x, y = [market[d] for d in days], [own[d] for d in days]
        mx, my = mean(x), mean(y)
        out["beta"] = mean((a - mx) * (b - my) for a, b in zip(x, y)) / pstdev(x) ** 2
    if len(rows) >= 200 and not broken(rows, 200):
        out["above200"] = rows[-1][1] > mean(r[1] for r in rows[-200:])
    if len(rows) >= 60 and not broken(rows, min(YEAR, len(rows) - 1)):
        out["fromHigh"] = rows[-1][1] / max(r[1] for r in rows[-YEAR:]) - 1
    before = [r[2] for r in rows[-MONTH:-1]]
    if len(before) == MONTH - 1 and mean(before) > 0:
        out["busy"] = rows[-1][2] / mean(before)
    return out


def risk(rows: list, market: dict) -> dict | None:
    """The usual risk numbers for the last year of daily moves. Cash is taken to earn nothing."""
    own = moves(rows)
    days = sorted(own)[-YEAR:]
    if len(days) < 60 or not pstdev([own[d] for d in days]):
        return None
    year = [own[d] for d in days]
    ordered, middle, spread = sorted(year), mean(year), pstdev(year)
    worst = ordered[:max(1, int(len(ordered) * 0.05))]
    lost = -sum(m for m in year if m < 0)
    out = {"sharpe": sharpe(year), "sortino": sortino(year),
           "omega": sum(m for m in year if m > 0) / lost if lost else None,
           "badDay": -worst[-1], "worstDays": -mean(worst),
           "skew": mean(((m - middle) / spread) ** 3 for m in year),
           "tails": mean(((m - middle) / spread) ** 4 for m in year), "alpha": None}
    both = [d for d in days if d in market]
    if len(both) >= 60 and pstdev([market[d] for d in both]):
        out["alpha"] = regress([own[d] for d in both], [market[d] for d in both])[1] * YEAR
    return out


def cones(rows: list) -> list[dict]:
    """How much the price has been swinging, next to how much it usually has over the saved days."""
    daily = [m for _, m in sorted(moves(rows).items())]
    out = []
    for length in (20, 60, 120):
        if len(daily) < 2 * length:
            continue
        found = [pstdev(daily[i - length:i]) * YEAR ** 0.5 for i in range(length, len(daily) + 1)]
        ordered = sorted(found)
        out.append({"days": length, "now": found[-1], "low": ordered[0], "usual": ordered[len(ordered) // 2],
                    "high": ordered[-1]})
    return out


def rotation(series: dict, names: list) -> list[dict]:
    """Each one against the Nifty fund: is it ahead of its own three-month average (strength above 100),
    and is that growing over a month (momentum above 100)? The last five weeks make the tail.
    A simple version of a relative rotation graph, worked out our own way."""
    market = {r[0]: r[1] for r in series.get(NIFTY, [])}
    out = []
    for name in names:
        relative = [close / market[day] for day, close, _ in series.get(name, []) if day in market]
        if len(relative) < QUARTER + MONTH + 20 or name == NIFTY:
            continue
        strength = [100 * relative[i] / mean(relative[i - QUARTER + 1:i + 1])
                    for i in range(QUARTER - 1, len(relative))]
        tail = [{"strength": strength[i], "momentum": 100 * strength[i] / strength[i - MONTH]}
                for i in range(len(strength) - 21, len(strength), 5)]
        out.append({"symbol": name, "tail": tail})
    return out


def risk_parts(all_moves: dict, names: list) -> list[dict]:
    """How much of the swing of an equal holding each one brings. The parts add to 1."""
    names = [n for n in names if n in all_moves]
    if not names:
        return []
    days = sorted(set.intersection(*(set(all_moves[n]) for n in names)))[-YEAR:]
    if len(days) < 60:
        return []
    whole = [mean(all_moves[n][d] for n in names) for d in days]
    middle = mean(whole)
    variance = mean((w - middle) ** 2 for w in whole)
    if not variance:
        return []
    out = []
    for name in names:
        own = [all_moves[name][d] for d in days]
        average = mean(own)
        shared = mean((a - average) * (w - middle) for a, w in zip(own, whole))
        out.append({"symbol": name, "part": shared / variance / len(names)})
    return sorted(out, key=lambda r: -r["part"])


def basket(all_moves: dict, names: list) -> dict | None:
    """The risk of holding these in equal parts, over the last year."""
    names = [n for n in names if n in all_moves]
    if not names:
        return None
    days = sorted(set.intersection(*(set(all_moves[n]) for n in names)))[-YEAR:]
    if len(days) < 60:
        return None
    daily = [mean(all_moves[n][d] for n in names) for d in days]
    links = [together(all_moves[a], all_moves[b]) for i, a in enumerate(names) for b in names[i + 1:]]
    links = [v for v in links if v is not None]
    return {"shares": len(names), "days": len(days), "swing": pstdev(daily) * YEAR ** 0.5,
            "fall": worst_fall(daily), "badDay": -sorted(daily)[int(len(daily) * 0.05)],
            "together": mean(links) if links else None,
            "beta": stats_beta(dict(zip(days, daily)), all_moves.get(NIFTY, {}))}


def stats_beta(own: dict, market: dict) -> float | None:
    days = sorted(own.keys() & market.keys())
    if len(days) < 60 or not pstdev([market[d] for d in days]):
        return None
    x, y = [market[d] for d in days], [own[d] for d in days]
    mx, my = mean(x), mean(y)
    return mean((a - mx) * (b - my) for a, b in zip(x, y)) / pstdev(x) ** 2


def snapshot(folder: Path) -> dict:
    series, recent = load(folder)
    shares = {s: rows for s, rows in series.items() if s not in FUNDS}
    if not shares:
        return {"shares": [], "funds": [], "from": None, "to": None, "recent": False,
                "correlation": {"names": [], "rows": []}, "basket": None, "rotation": [], "parts": []}
    all_moves = {s: moves(rows) for s, rows in series.items()}
    market = all_moves.get(NIFTY, {})
    sectors, mine = read_sectors(ROOT / "config" / "nifty50" / "sectors.txt"), watched(folder)
    row = lambda s: {"symbol": s, "sector": sectors.get(s, ""), "watched": s in mine, **stats(series[s], market)}
    names = [s for s in mine if s in series] + [f for f in FUNDS if f in series]
    ends = sorted(rows[-1][0] for rows in shares.values())
    return {"recent": recent, "to": ends[-1],
            "from": sorted(rows[-YEAR:][0][0] for rows in shares.values())[len(shares) // 2],
            "shares": [row(s) for s in sorted(shares)], "funds": [row(f) for f in FUNDS if f in series],
            "correlation": {"names": names,
                            "rows": [[together(all_moves[a], all_moves[b]) for b in names] for a in names]},
            "basket": basket(all_moves, mine), "parts": risk_parts(all_moves, mine),
            "rotation": rotation(series, mine + [f for f in FUNDS if f != NIFTY])}


def company(folder: Path, share: str, now: datetime) -> dict | None:
    """One share: its saved company figures, latest headlines, and its year next to the two funds."""
    series, _ = load(folder)
    if share not in series:
        return None
    names = [share] + [f for f in FUNDS if f in series and f != share]
    common = sorted(set.intersection(*({r[0] for r in series[n]} for n in names)))[-YEAR - 1:]
    lines = {}
    for name in names:
        closes = {r[0]: r[1] for r in series[name]}
        level, before, points = 100.0, None, []
        for day in common:
            if before and abs(closes[day] / before - 1) < JUMP:
                level *= closes[day] / before
            before = closes[day]
            points.append({"time": day, "value": round(level, 2)})
        lines[name] = points
    headlines = []
    if (folder / "news.db").exists():
        with closing(sqlite3.connect(folder / "news.db")) as database:
            if database.execute("SELECT 1 FROM sqlite_master WHERE name = 'news'").fetchone():
                headlines = [{"date": d, "headline": h} for d, h in database.execute(
                    "SELECT published_at, heading FROM news WHERE symbol = ? ORDER BY published_at DESC LIMIT 6",
                    (share,))]
    sectors = read_sectors(ROOT / "config" / "nifty50" / "sectors.txt")
    market = moves(series[NIFTY]) if NIFTY in series else {}
    return {"symbol": share, "sector": sectors.get(share, ""), "compare": [{"name": n, "points": lines[n]} for n in names],
            "risk": risk(series[share], market), "cones": cones(series[share]),
            "figures": company_fetch.read(folder / "company.db", now).get(share), "headlines": headlines}


def download(folder: Path, fetch: Callable[[str], str] | None = None, today: date | None = None,
             codes: dict | None = None) -> list[str]:
    """Two years of daily prices for the listed shares and the two funds, into data/daily-recent.db."""
    from gems.upstox_connect import named_fetch
    from gems.upstox_prices import BASE_URL, PriceError, RateLimiter, load_token
    if codes is None:
        codes = dict(read_shares(ROOT / "config" / "nifty50" / "codes.txt"))
        with_watch = upstox_feed.parse_shares(read_watch(folder / "watch.txt"))
        codes.update({share: key for key, share in with_watch.items()})
        codes.update(FUNDS)
    fetch = fetch or named_fetch(load_token())
    today = today or datetime.now(INDIA).date()
    limiter, rows, failed = RateLimiter(), [], []
    for name, key in codes.items():
        limiter.wait()
        try:
            text = fetch(f"{BASE_URL}/{quote(key, safe='')}/days/1/{today}/{today - timedelta(days=740)}")
            rows += [(name, r[0][:10], float(r[4]), int(r[5])) for r in json.loads(text)["data"]["candles"]]
        except (PriceError, ValueError, KeyError, TypeError, IndexError):
            failed.append(name)
    if not rows:
        return ["Nothing was saved."] + ([f"Could not be read: {', '.join(failed)}"] if failed else [])
    part = folder / "daily-recent.part"
    part.unlink(missing_ok=True)
    with closing(sqlite3.connect(part)) as database, database:
        database.execute("CREATE TABLE daily (symbol TEXT, day TEXT, close REAL, volume INTEGER, "
                         "PRIMARY KEY (symbol, day))")
        database.executemany("INSERT OR REPLACE INTO daily VALUES (?,?,?,?)", rows)
    part.replace(folder / "daily-recent.db")
    lines = [f"Saved {len(rows)} share-days for {len({r[0] for r in rows})} of {len(codes)}."]
    if failed:
        lines.append(f"Could not be read: {', '.join(failed)}")
    return lines


if __name__ == "__main__":
    if sys.argv[1:] != ["download"]:
        print(__doc__)
        sys.exit(2)
    print("\n".join(download(data_folder())))
