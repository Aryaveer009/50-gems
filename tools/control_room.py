"""What every part is doing now, in plain words. It only reads, and it places no order.

    .venv/bin/python tools/control_room.py          (prints the brief and saves data/brief-YYYY-MM-DD.txt)

The brief holds no prices and no headline text, so it can be shown to a partner or read into an AI chat.
The same facts are on the first tab of tools/dashboard.py. No strategy has passed its test.
"""

import sqlite3
import sys
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import agent_team  # noqa: E402
import practice_day  # noqa: E402

from gems.bar_store import BarStore  # noqa: E402
from gems.bars import BAR_LENGTH, INDIA  # noqa: E402
from gems.collection_report import CLEAN_DAYS_NEEDED, expected_starts, missing_bars  # noqa: E402
from gems.kill_switch import KillSwitch, data_folder  # noqa: E402
from gems.risk_limits import load_limits  # noqa: E402
from gems.run_history_test import read_sectors  # noqa: E402

SAVE_DELAY = timedelta(seconds=20)  # the collector waits a little before closing a bar


def watch_list(folder: Path) -> list[str]:
    path = folder / "watch.txt"
    if not path.exists():
        return []
    lines = (line.split("#")[0].strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line.partition("=")[0].strip() for line in lines if line]


def _rows(path: Path, query: str, values: tuple = ()) -> list[tuple]:
    """Read without creating or changing anything. A missing file or table gives nothing."""
    if not path.exists():
        return []
    try:
        with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as database:
            return database.execute(query, values).fetchall()
    except sqlite3.OperationalError:
        return []


def collection(folder: Path, now: datetime) -> list[str]:
    limits, shares = load_limits(), watch_list(folder)
    if not (folder / "prices.db").exists():
        return ["No prices have been collected yet."]
    store = BarStore(folder / "prices.db")
    days = store.days()
    if not days or not shares:
        return ["No prices or no watch list."]
    today = now.astimezone(INDIA).date()
    lines = []
    if today in days or (today.weekday() < 5 and now.astimezone(INDIA).time() >= limits.market_opens_at):
        due = [s for s in expected_starts(today, limits) if s + BAR_LENGTH + SAVE_DELAY <= now]
        short = []
        for share in shares:
            saved = {bar.start for bar in store.day(share, today)}
            gaps = len([s for s in due if s not in saved])
            if gaps:
                short.append(f"{share} {gaps}")
        lines.append(f"Today: {len(due)} bars due for each of {len(shares)} shares. "
                     + (f"MISSING: {', '.join(short)}. Check the collector." if short else "None missing."))
    else:
        lines.append(f"The market has not opened today. Latest saved day: {days[-1]}.")
    clean = sum(day.weekday() < 5 and not missing_bars(store, shares, day, limits) for day in days)
    lines.append(f"Clean days: {clean} of the {CLEAN_DAYS_NEEDED} needed.")
    return lines


def news(folder: Path, now: datetime) -> list[str]:
    seen = [datetime.fromisoformat(row[0]) for row in _rows(folder / "news.db", "SELECT seen_at FROM news")]
    if not seen:
        return ["No news saved yet."]
    recent = sum(timedelta() <= now - when <= timedelta(hours=24) for when in seen)
    return [f"{recent} headlines first seen in the last 24 hours. Latest fetch with something new: "
            f"{max(seen).astimezone(INDIA):%d %b %H:%M}."]


def agent_calls(folder: Path, day: date) -> list[str]:
    rows = _rows(folder / "journal.db", "SELECT at, decision FROM calls WHERE day = ?", (day.isoformat(),))
    if not rows:
        return [f"No live calls saved for {day}."]
    counts: dict[str, int] = {}
    for _, decision in rows:
        counts[decision] = counts.get(decision, 0) + 1
    last = datetime.fromisoformat(max(at for at, _ in rows))
    return [f"{day}: {len({at for at, _ in rows})} looks, last at {last.astimezone(INDIA):%H:%M}. "
            + ", ".join(f"{name.lower().replace('_', ' ')} {count}" for name, count in sorted(counts.items()))]


def practice(folder: Path) -> list[str]:
    return practice_day.review(folder)


def practice_trades(folder: Path, most: int = 20) -> list[dict]:
    """The newest practice trades, without prices."""
    return [{"day": t.get("day", "-"), "share": t.get("symbol", "-"), "strategy": t.get("strategy", "-"),
             "why it ended": t.get("exit_reason", "-"), "R after costs": t["r_after_costs"]}
            for t in practice_day.recorded(folder)[::-1][:most]]


def _names(shares: list[str]) -> str:
    return ", ".join(shares) or "none"


def team(folder: Path, now: datetime) -> tuple[str, list[dict], list[dict]]:
    """(when the bars are from, one row for each agent, one row for each share)."""
    if not (folder / "prices.db").exists() or not BarStore(folder / "prices.db").days():
        return "No prices have been collected yet.", [], []
    day = BarStore(folder / "prices.db").days()[-1]
    world = agent_team.look(folder, day, None, now)
    sectors, limits = read_sectors(ROOT / "config" / "nifty50" / "sectors.txt"), load_limits()
    judged = agent_team.judge(world, sectors, limits, KillSwitch(folder / "kill_switch.txt"))
    shares = sorted(world.shares)

    def voted(agent: str, way: int) -> list[str]:
        return [s for s in shares if judged[agent][s].vote == way]

    fresh = judged["fresh"]
    events = [s for s in shares if not judged["events"][s].notes[0].startswith("no company event")]
    notices = sum(timedelta() <= world.at - seen <= timedelta(hours=agent_team.NEWS_HOURS)
                  for _, _, seen in world.notices)
    checked = sorted({idea.strategy: idea for idea in fresh.values()})
    evidence = [agent_team.validation_agent(world, name, sectors, limits) for name in checked]
    votes = {s: [judged[a][s].vote for a in ("news", "screen", "technical")] for s in shares}
    risks = {s: judged["calls"][s][2] for s in fresh if s in judged["calls"] and judged["calls"][s][2]}
    vetoed = [f"{s} ({'; '.join(r.reasons)})" for s, r in sorted(risks.items()) if not r.approved]

    cards = [
        ("1 News", "Counts good and bad words in headlines",
         f"Sounds good: {_names(voted('news', 1))}. Sounds bad: {_names(voted('news', -1))}."),
        ("2 Screening", "Ranks the shares against each other",
         f"Strong in the group: {_names(voted('screen', 1))}. Weak: {_names(voted('screen', -1))}."),
        ("3 Events", "Looks for results, dividends and notices",
         f"In this week's headlines: {_names(events)}. Public notices in 2 days: {notices}."),
        ("4 Technical", "Reads the chart and volume",
         f"Pointing up: {_names(voted('technical', 1))}. Down: {_names(voted('technical', -1))}."),
        ("5 Signals", "Runs the entry ideas on the last bar",
         "Buy idea now: " + _names([f"{s} ({fresh[s].strategy})" for s in sorted(fresh)]) + "."),
        ("6 Validation", "Tries each idea on the saved days",
         " ".join(evidence) or "Nothing to check without a buy idea."),
        ("7 Bull", "Argues for buying",
         f"Two or more votes for: {_names([s for s in shares if votes[s].count(1) >= 2])}."),
        ("8 Bear", "Argues against",
         f"Two or more votes against: {_names([s for s in shares if votes[s].count(-1) >= 2])}. "
         "No strategy has passed its test."),
        ("9 Risk", "The risk engine, which can block any idea",
         (f"Allowed: {_names([s for s, r in sorted(risks.items()) if r.approved])}. Vetoed: {_names(vetoed)}."
          if risks else "No buy idea to size.")),
        ("10 Journal", "Writes live calls down to check later", agent_calls(folder, day)[0]),
    ]
    mark = {1: "for", -1: "against", 0: "-"}
    table = []
    for share, (decision, reason, _) in sorted(judged["calls"].items(), key=lambda item: (item[1][0], item[0])):
        row = {"share": share, "decision": decision, "why": reason}
        if share in world.shares:
            row |= {"news": mark[judged["news"][share].vote], "chart": mark[judged["technical"][share].vote],
                    "group": mark[judged["screen"][share].vote],
                    "buy idea": fresh[share].strategy if share in fresh else "-"}
        table.append(row)
    when = f"Bars of {day} up to {world.at.astimezone(INDIA):%H:%M}." + (" THESE BARS ARE OLD." if world.stale else "")
    return when, [dict(zip(("agent", "job", "now"), card)) for card in cards], table


def research(registry: Path = ROOT / "docs" / "strategy_registry.md") -> list[dict]:
    """The strategy list: everything tried and where it stands."""
    if not registry.exists():
        return []
    rows = []
    for line in registry.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip().replace("`", "").replace("**", "") for cell in line.strip().strip("|").split("|")]
        if line.startswith("| `") and len(cells) == 5:
            rows.append(dict(zip(("name", "candles", "code", "where it stands", "versions tried"), cells)))
    return rows


def brief(folder: Path, now: datetime) -> str:
    when, cards, table = team(folder, now)
    switch = KillSwitch(folder / "kill_switch.txt").state()
    lines = [f"50 GEMS brief, {now.astimezone(INDIA):%d %b %Y %H:%M} India time. Practice only, not advice.",
             f"Emergency stop: {'ON, ' + switch if switch else 'off'}", "",
             "COLLECTION", *collection(folder, now), "", "NEWS", *news(folder, now), "",
             "AGENTS. " + when]
    lines += [f"{c['agent']:<13}{c['now']}" for c in cards]
    if table:
        lines += ["", "DECISIONS"]
        lines += [f"{r['share']:<12}{r['decision']:<23}{r['why']}" for r in table]
    lines += ["", "PRACTICE TRADING", *practice(folder)]
    lines += [f"{t['day']} {t['share']:<12}{t['strategy']:<12}{t['why it ended']:<10}{t['R after costs']} R"
              for t in practice_trades(folder, 10)]
    failed = [r for r in research() if r["where it stands"].startswith("Failed")]
    lines += ["", "RESEARCH", f"Strategies written down: {len(research())}. Marked failed: {len(failed)}. "
              "None is shown to make money."]
    return "\n".join(lines) + "\n"


def main(arguments: list[str], folder: Path | None = None, clock=lambda: datetime.now(INDIA)) -> int:
    folder = folder or data_folder()
    now = clock()
    text = brief(folder, now)
    print(text, end="")
    if folder.is_dir():
        (folder / f"brief-{now.astimezone(INDIA):%Y-%m-%d}.txt").write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
