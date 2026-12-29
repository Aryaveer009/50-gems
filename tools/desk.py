"""What the live desk page shows: the agents, what they tell each other, and the supervisor. Reads only.

The page is served by tools/web_api.py at http://127.0.0.1:8503/desk, on this computer only. It shows
prices and headlines, which are for your own use: do not share screenshots of it.
"""

import shutil
from datetime import date, datetime, time, timedelta
from pathlib import Path

import agent_team
import control_room
from agent_panel import chart_agent
from idea_scan import average_prices, signals, whole_from_open

from gems import collection_report
from gems.bar_store import BarStore
from gems.bars import BAR_LENGTH, INDIA
from gems.kill_switch import KillSwitch
from gems.risk_limits import load_limits
from gems.run_history_test import read_sectors

OPEN, CLOSE = time(9, 15), time(15, 10)
AGENTS_FROM = time(10, 25)  # the agents' job starts at 10:21
BARS_LATE = timedelta(minutes=12)
NEWS_LATE = timedelta(minutes=35)  # the news watcher runs every 15 minutes
ROOM_NEEDED_GB = 2
MOST_FEED = 80


def tone(text: str) -> int:
    """The news agent's word count on one headline: +1 sounds good, -1 sounds bad."""
    words = agent_team._words(text)
    good, bad = len(words & agent_team.GOOD), len(words & agent_team.BAD)
    return (good > bad) - (bad > good)


def market_hours(now: datetime) -> bool:
    return now.weekday() < 5 and OPEN <= now.time() < CLOSE


def _check(name: str, status: str, detail: str) -> dict:
    return {"name": name, "status": status, "detail": detail}


def _broke(path: Path, now: datetime) -> bool:
    """Did today's log end in a Python error?"""
    if not path.exists() or datetime.fromtimestamp(path.stat().st_mtime, INDIA).date() != now.date():
        return False
    return any("Traceback" in line for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-40:])


def supervise(folder: Path, now: datetime) -> dict:
    """The supervisor agent: is every part doing its job? ok, resting (nothing is due) or problem."""
    now = now.astimezone(INDIA)
    shares, checks = control_room.watch_list(folder), []
    store = BarStore(folder / "prices.db") if (folder / "prices.db").exists() else None

    if not market_hours(now) or now.time() < time(9, 22):
        checks.append(_check("Prices", "resting", "no bars are due now"))
    else:
        behind = []
        for share in shares:
            bars = store.day(share, now.date()) if store else []
            due = min(now, datetime.combine(now.date(), time(15, 5), INDIA))
            if not bars or due - (bars[-1].start + BAR_LENGTH) > BARS_LATE:
                behind.append(share)
        checks.append(_check("Prices", "problem", f"no fresh bars for {', '.join(behind)}. Is the collector running?")
                      if behind else _check("Prices", "ok", f"all {len(shares)} shares are up to date"))

    days_file = folder / "practice-days.txt"
    practised = days_file.exists() and now.date().isoformat() in days_file.read_text(encoding="utf-8").split()
    if not market_hours(now) or now.time() < time(9, 25):
        checks.append(_check("Practice trading", "resting", "only during market hours"))
    else:
        checks.append(_check("Practice trading", "ok", "running today") if practised else
                      _check("Practice trading", "problem", "it has not started today"))

    calls = control_room._rows(folder / "journal.db", "SELECT max(at) FROM calls WHERE day = ?",
                               (now.date().isoformat(),))
    last = datetime.fromisoformat(calls[0][0]) if calls and calls[0][0] else None
    if not market_hours(now) or now.time() < AGENTS_FROM:
        checks.append(_check("Agents", "resting", "they look from 10:21 to 15:06"))
    elif last is None or min(now, datetime.combine(now.date(), time(15, 5), INDIA)) - last > BARS_LATE:
        checks.append(_check("Agents", "problem", "no look in the last 12 minutes"))
    else:
        checks.append(_check("Agents", "ok", f"last look at {last.astimezone(INDIA):%H:%M}"))

    log = folder / "news-watch.log"
    fetched = datetime.fromtimestamp(log.stat().st_mtime, INDIA) if log.exists() else None
    if fetched is None:
        checks.append(_check("News watcher", "problem", "it has never run"))
    elif now - fetched > NEWS_LATE:
        checks.append(_check("News watcher", "problem", f"last run {fetched:%d %b %H:%M}"))
    elif _broke(log, now):
        checks.append(_check("News watcher", "problem", "its last run hit an error"))
    else:
        checks.append(_check("News watcher", "ok", f"last run {fetched:%H:%M}"))

    broken = [name for name in ("scheduled.log", "agent-team.log") if _broke(folder / name, now)]
    checks.append(_check("Error logs", "problem", f"an error in {', '.join(broken)}") if broken else
                  _check("Error logs", "ok", "no errors today"))
    free = shutil.disk_usage(folder).free / 1e9
    checks.append(_check("Disk space", "ok" if free >= ROOM_NEEDED_GB else "problem", f"{free:.0f} GB free"))

    states = [c["status"] for c in checks]
    return {"status": "problem" if "problem" in states else "resting" if "resting" in states else "ok",
            "checks": checks}


def headlines(folder: Path) -> list[tuple[str, str, datetime]]:
    """(share, heading, when first seen), oldest first."""
    rows = control_room._rows(folder / "news.db", "SELECT symbol, heading, seen_at FROM news ORDER BY seen_at")
    return [(share, heading, datetime.fromisoformat(seen)) for share, heading, seen in rows]


def move_after(store: BarStore, days: dict, share: str, seen: datetime) -> float | None:
    """Percent move in the hour after a headline was seen (after the open, for one seen before it).
    None when the hour is not saved. `days` remembers the bars already read."""
    seen = seen.astimezone(INDIA)
    key = (share, seen.date())
    if key not in days:
        days[key] = store.day(*key)
    start = max(seen, datetime.combine(seen.date(), OPEN, INDIA))
    after = [b for b in days[key] if b.start >= start]
    if len(after) < 12 or start.time() >= time(14, 5):
        return None
    return float(after[11].close / after[0].open - 1) * 100


def news_impact(folder: Path) -> dict:
    """What prices did in the hour after a headline, for good-sounding, bad-sounding and other ones."""
    moves: dict[int, list[float]] = {1: [], -1: [], 0: []}
    if (folder / "prices.db").exists():
        store, days = BarStore(folder / "prices.db"), {}
        for share, heading, seen in headlines(folder):
            move = move_after(store, days, share, seen)
            if move is not None:
                moves[tone(heading)].append(move)
    return {name: {"count": len(moves[key]),
                   "averagePct": round(sum(moves[key]) / len(moves[key]), 2) if moves[key] else None}
            for name, key in (("good", 1), ("bad", -1), ("other", 0))}


def feed(folder: Path, day: date) -> list[dict]:
    """What the agents told each other on one day, newest first."""
    items = []

    def post(when: datetime, sender: str, share: str, text: str, mood: int = 0) -> None:
        items.append({"time": when.astimezone(INDIA).strftime("%H:%M"), "from": sender, "symbol": share,
                      "text": text, "mood": mood, "at": when})

    for share, heading, seen in headlines(folder):
        if seen.astimezone(INDIA).date() == day:
            mood = tone(heading)
            post(seen, "News", share, heading + {1: " (sounds good)", -1: " (sounds bad)", 0: ""}[mood], mood)

    if (folder / "prices.db").exists():
        store = BarStore(folder / "prices.db")
        group = {share: whole_from_open(store.day(share, day)) for share in store.symbols()}
        group = {share: bars for share, bars in group.items() if bars}
        earlier = {past: {share: store.day(share, past) for share in store.symbols()}
                   for past in store.days() if past < day}
        for share, bars in group.items():
            before = 0
            for count in range(13, len(bars) + 1):
                vote, why = chart_agent({share: bars[:count]})[share]
                if vote != before and vote:
                    post(bars[count - 1].start + BAR_LENGTH, "Chart", share,
                         f"now pointing {'up' if vote > 0 else 'down'}: {why}", vote)
                before = vote
            for idea in signals(bars, group, earlier):
                post(idea.created_at, "Signals", share, f"{idea.strategy} says buy (practice)", 1)

    previous: dict[str, str] = {}
    for at, share, decision in control_room._rows(
            folder / "journal.db", "SELECT at, symbol, decision FROM calls WHERE day = ? ORDER BY at, symbol",
            (day.isoformat(),)):
        if decision == "PAPER_CANDIDATE" and previous.get(share) != decision:
            post(datetime.fromisoformat(at), "Decision", share, "worth following on paper", 1)
        previous[share] = decision

    items.sort(key=lambda item: item["at"], reverse=True)
    return [{k: v for k, v in item.items() if k != "at"} for item in items[:MOST_FEED]]


def watch(folder: Path, day: date, table: list[dict]) -> list[dict]:
    """The list at the side: last price, move since the open and each agent's vote."""
    store = BarStore(folder / "prices.db")
    called = {row["share"]: row for row in table}
    rows = []
    for share in control_room.watch_list(folder):
        bars = store.day(share, day)
        row = called.get(share, {})
        rows.append({"symbol": share, "last": float(bars[-1].close) if bars else None,
                     "changePct": round(float(bars[-1].close / bars[0].open - 1) * 100, 2) if bars else None,
                     "decision": row.get("decision", "-"), "why": row.get("why", ""),
                     "news": row.get("news", "-"), "chart": row.get("chart", "-"), "group": row.get("group", "-")})
    return rows


def history(folder: Path, share: str) -> dict | None:
    """All the saved 5-minute bars of one share, with the ideas that spoke. None for an unknown share."""
    if not (folder / "prices.db").exists():
        return None
    store = BarStore(folder / "prices.db")
    symbols = store.symbols()
    if share not in symbols:
        return None
    written = lambda moment: moment.astimezone(INDIA).isoformat()
    bars, ideas, earlier = [], [], {}
    for day in store.days():
        saved = store.day(share, day)
        group = {symbol: store.day(symbol, day) for symbol in symbols}
        if saved:
            bars += [{"time": written(b.start), "open": float(b.open), "high": float(b.high), "low": float(b.low),
                      "close": float(b.close), "volume": b.volume} for b in saved]
            ideas += [{"time": written(idea.created_at - BAR_LENGTH), "algorithm": idea.strategy}
                      for idea in signals(saved, group, earlier)]
        earlier[day] = group
    return {"symbol": share, "bars": bars, "signals": ideas}


POSTS_AS = {1: "News", 4: "Chart", 5: "Signals", 10: "Decision"}  # the name each posts under in the team feed


def agent_page(folder: Path, now: datetime, number: int) -> dict | None:
    """One agent's own page: what it is doing, what it says on each share and what it told the others."""
    state = snapshot(folder, now)
    if not 1 <= number <= len(state["agents"]):
        return None
    card = state["agents"][number - 1]
    day = date.fromisoformat(state["day"]) if state["day"] else None
    columns, rows = [], []
    if number == 11:
        columns = ["part", "state", "detail"]
        rows = [[c["name"], c["status"], c["detail"]] for c in state["supervisor"]["checks"]]
    elif number == 1:
        columns = ["first seen", "share", "sounds", "move in the next hour", "headline"]
        store = BarStore(folder / "prices.db") if day else None
        kept: dict = {}
        for share, heading, seen in headlines(folder)[::-1][:60]:
            move = move_after(store, kept, share, seen) if store else None
            rows.append([f"{seen.astimezone(INDIA):%d %b %H:%M}", share,
                         {1: "good", -1: "bad", 0: "-"}[tone(heading)],
                         "not measured" if move is None else f"{move:+.2f}%", heading])
    elif number == 10 and day:
        columns = ["share", "looks today", "paper candidate", "rejected", "wait"]
        calls = control_room._rows(folder / "journal.db", "SELECT symbol, decision FROM calls WHERE day = ?",
                                   (day.isoformat(),))
        for share in sorted({symbol for symbol, _ in calls}):
            mine = [decision for symbol, decision in calls if symbol == share]
            rows.append([share, str(len(mine)), *(str(mine.count(name)) for name in
                                                 ("PAPER_CANDIDATE", "REJECTED", "WAIT_FOR_CONFIRMATION"))])
    elif day:
        columns = ["share", "what it says"]
        world = agent_team.look(folder, day, None, now)
        sectors, limits = read_sectors(Path(__file__).resolve().parents[1] / "config" / "nifty50" / "sectors.txt"), \
            load_limits()
        judged = agent_team.judge(world, sectors, limits, KillSwitch(folder / "kill_switch.txt"))
        for share in sorted(world.shares):
            lines = agent_team.agent_lines(share, world, judged, sectors, limits, "-")
            rows.append([share, " / ".join(lines[number - 1][1])])
    posts = [item for item in state["feed"] if item["from"] == POSTS_AS.get(number)]
    return {"number": number, **card, "columns": columns, "rows": rows, "posts": posts}


def snapshot(folder: Path, now: datetime) -> dict:
    """Everything the page needs besides one share's bars."""
    when, cards, table = control_room.team(folder, now)
    store = BarStore(folder / "prices.db") if (folder / "prices.db").exists() else None
    days = store.days() if store else []
    day = days[-1] if days else None
    supervisor = supervise(folder, now)
    problems = [f"{c['name']}: {c['detail']}" for c in supervisor["checks"] if c["status"] == "problem"]
    cards = cards + [{"agent": "11 Supervisor", "job": "Checks that everyone is doing their job",
                      "now": " ".join(problems) if problems else "Nothing is wrong."}]
    shares = control_room.watch_list(folder)
    limits = load_limits()
    return {
        "now": now.astimezone(INDIA).strftime("%H:%M:%S"),
        "day": day.isoformat() if day else None, "when": when,
        "marketHours": market_hours(now.astimezone(INDIA)),
        "stop": KillSwitch(folder / "kill_switch.txt").state(),
        "supervisor": supervisor, "agents": cards,
        "watch": watch(folder, day, table) if day else [],
        "feed": feed(folder, day) if day else [],
        "newsImpact": news_impact(folder),
        "practice": control_room.practice(folder), "trades": control_room.practice_trades(folder),
        "cleanDays": sum(d.weekday() < 5 and not collection_report.missing_bars(store, shares, d, limits)
                         for d in days) if shares else 0,
        "cleanDaysNeeded": collection_report.CLEAN_DAYS_NEEDED,
    }
