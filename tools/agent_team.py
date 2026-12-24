"""Ten agents, each with one job, and fixed rules that make the decision. Practice only, not advice.

    .venv/bin/python tools/agent_team.py                        (all shares, the latest bars)
    .venv/bin/python tools/agent_team.py TCS                    (what all ten say about one share)
    .venv/bin/python tools/agent_team.py 2026-12-23 11:20 TCS   (the same, as it stood then)
    .venv/bin/python tools/agent_team.py review                 (how the saved live calls ended)

No AI model is used, nothing is sent anywhere and no order is placed. The agents are plain rules on the
saved prices (data/prices.db) and headlines (data/news.db, from tools/news_fetch.py). No strategy has
passed its test, so nothing here is ever "approved": the most a share can be is a paper candidate.
"""

import re
import sqlite3
import sys
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from agent_panel import (LAST_BAR_ENDS, OLD_AFTER, chart_agent, market_agent,  # noqa: E402
                         strength_agent, usable, volume_agent)
import company_fetch  # noqa: E402
import gov_news  # noqa: E402
from idea_scan import IDEAS, group_strategy, signals, whole_from_open  # noqa: E402
from indicators import readings  # noqa: E402

from gems import history_test, risk_engine  # noqa: E402
from gems.bar_store import BarStore  # noqa: E402
from gems.bars import INDIA  # noqa: E402
from gems.kill_switch import KillSwitch, data_folder  # noqa: E402
from gems.risk_limits import load_limits  # noqa: E402
from gems.run_history_test import read_sectors  # noqa: E402

NEWS_HOURS = 48
EVENT_DAYS = 7
ENOUGH_TRADES = 200
SLIPPAGE = Decimal("0.05")
# Whole words only. A crude first version: it cannot read "not", or tell old news from new.
GOOD = frozenset("gain gains rise rises surge surges jump jumps rally record profit wins win order orders "
                 "upgrade upgrades buyback growth beats beat approval approves partnership expands".split())
BAD = frozenset("fall falls drop drops plunge plunges slump loss losses probe fraud penalty fine downgrade "
                "downgrades strike recall lawsuit resigns miss misses cut cuts raid layoffs ban".split())
EVENTS = frozenset("results earnings dividend merger acquisition acquire demerger split bonus buyback".split())


@dataclass(frozen=True)
class Report:
    vote: int = 0  # +1 for buying, -1 against, 0 no view
    notes: tuple[str, ...] = ()


@dataclass
class World:
    """Everything the agents may see: nothing from after `at`."""

    day: date
    at: datetime
    day_bars: dict  # share: all its bars of the day up to `at`
    shares: dict  # share: bars, only where none is missing
    earlier: dict  # earlier day: share: bars
    news: list  # (share, headline and summary, published, seen)
    stale: bool
    company: dict = field(default_factory=dict)  # share: its yearly figures
    notices: list = field(default_factory=list)  # (source, title, seen), Government, RBI and SEBI


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))


def _headlines(world: World, share: str, back: timedelta) -> list[str]:
    return [text for symbol, text, published, seen in world.news
            if symbol == share and seen <= world.at and world.at - published <= back]


# Agents 1 to 5 look at the market. Each gives its own report on every share.

def news_agent(world: World) -> dict[str, Report]:
    reports = {}
    for share in world.shares:
        texts = _headlines(world, share, timedelta(hours=NEWS_HOURS))
        good = sum(len(_words(t) & GOOD) > len(_words(t) & BAD) for t in texts)
        bad = sum(len(_words(t) & BAD) > len(_words(t) & GOOD) for t in texts)
        note = (f"{good} sound good and {bad} bad, of {len(texts)} headlines in {NEWS_HOURS} hours (word count only)"
                if texts else f"no headlines in the last {NEWS_HOURS} hours")
        reports[share] = Report((good > bad) - (bad > good), (note,))
    return reports


def screening_agent(world: World) -> dict[str, Report]:
    """Where does each share stand in the group, and is it trading more than usual by this time of day?"""
    strength, market = strength_agent(world.shares), market_agent(world.shares)
    clock = world.at.astimezone(INDIA).time()
    reports = {}
    for share, bars in world.shares.items():
        before = []
        for shares in world.earlier.values():
            same = [b for b in shares.get(share, ()) if b.end.astimezone(INDIA).time() <= clock]
            if len(same) == len(bars):
                before.append(sum(b.volume for b in same))
        notes = [strength[share][1], market[share][1]]
        if before and sum(before):
            times = sum(b.volume for b in bars) * len(before) / sum(before)
            notes.append(f"trading {times:.1f} times its usual by this time (from {len(before)} earlier days)")
        reports[share] = Report(strength[share][0], tuple(notes))
    return reports


def company_lines(facts: dict | None, sector: str | None) -> list[str]:
    if not facts:
        return ["no company figures had been saved by this time"]
    lines = []
    changes = [f"{name} {facts[name + '_change']}" for name in ("revenue", "profit") if facts.get(name + "_change")]
    if changes:
        lines.append(f"year to {facts['period']}: " + ", ".join(changes))
    if facts.get("ratios"):
        lines.append(", ".join(f"{name} {own} (sector {group})" for name, (own, group) in facts["ratios"].items()))
    if "owes_percent" in facts:
        usual = " (normal for a bank or lender)" if sector == "Financial Services" else ""
        lines.append(f"owes {facts['owes_percent']}% of what it owns{usual}")
    return lines


def notices_for(world: World, sector: str | None) -> list[str]:
    """Public notices first seen in the last two days that may touch this industry."""
    return [f"{source}: {title}" for source, title, when in world.notices
            if when <= world.at and world.at - when <= timedelta(hours=NEWS_HOURS)
            and gov_news.may_touch(title, sector)]


def events_agent(world: World, sectors: dict | None = None) -> dict[str, Report]:
    """Company events in the headlines, the company's yearly figures, and public notices.
    None of it votes: it is background, not a signal for today."""
    reports = {}
    for share in world.shares:
        found = set()
        for text in _headlines(world, share, timedelta(days=EVENT_DAYS)):
            found |= _words(text) & EVENTS
        note = (f"in this week's headlines: {', '.join(sorted(found))}. Check the date before buying"
                if found else "no company event seen in this week's headlines")
        sector = (sectors or {}).get(share)
        notes = [note, *company_lines(world.company.get(share), sector)]
        notices = notices_for(world, sector)
        notes += [f"may touch this industry: {text}" for text in notices[-3:]]
        reports[share] = Report(0, tuple(notes))
    return reports


def technical_agent(world: World) -> dict[str, Report]:
    """Price and volume are one opinion, not two: both come from the same bars."""
    chart, volume = chart_agent(world.shares), volume_agent(world.shares)
    reports = {}
    for share in world.shares:
        total = chart[share][0] + volume[share][0]
        # The indicators are shown, not voted on: they repeat what the same prices already say.
        reports[share] = Report((total > 0) - (total < 0),
                                (chart[share][1], volume[share][1], readings(world.shares[share])))
    return reports


def signal_agent(world: World) -> tuple[dict[str, Report], dict]:
    """Which entry idea spoke on the bar that just ended? Older ones are too late to act on."""
    reports, fresh = {}, {}
    for share, bars in world.shares.items():
        found = signals(bars, world.shares)
        now = [idea for idea in found if idea.created_at == bars[-1].end]
        if now:
            fresh[share] = now[0]
            reports[share] = Report(1, tuple(f"{idea.strategy} says buy now" for idea in now))
        else:
            old = f"{found[-1].strategy} spoke at {found[-1].created_at.astimezone(INDIA):%H:%M}, too late now" \
                if found else "no entry idea so far today"
            reports[share] = Report(0, (old,))
    return reports, fresh


# Agent 6 checks what the evidence for a strategy really is.

def validation_agent(world: World, strategy: str, sectors: dict, limits) -> str:
    """Plays the idea on earlier saved days with the history test's own fills and costs."""
    if len(world.earlier) < 2:
        return f"INSUFFICIENT_EVIDENCE: {strategy} has too few saved days to try it on"
    costs = history_test.upstox_intraday_costs(SLIPPAGE)
    rule = IDEAS.get(strategy) or group_strategy(world.earlier)
    trades = history_test.run(world.earlier, sectors, limits, costs, rule)
    average = sum(t.r for t in trades) / len(trades) if trades else Decimal(0)
    verdict = "FAIL" if len(trades) >= ENOUGH_TRADES and average <= 0 else "INSUFFICIENT_EVIDENCE"
    return (f"{verdict}: {strategy} made {len(trades)} practice trades (earlier days: {len(world.earlier) - 1}), "
            f"average {average:+.2f} R after costs. Only the history test can pass it")


# Agents 7 and 8 argue the two sides. They only repeat what the others found.

AGAINST_THE_FALL = ("dip_bounce", "zscore_reversion")  # ideas that buy after a fall, so the chart is down


def bull_agent(reports: Sequence[Report], extra: Sequence[str] = ()) -> tuple[str, ...]:
    return tuple(note for report in reports if report.vote > 0 for note in report.notes) + tuple(extra) or ("nothing",)


def bear_agent(reports: Sequence[Report], events: Report, strategy: str | None, market: int,
               extra: Sequence[str] = ()) -> tuple[str, ...]:
    against = [note for report in reports if report.vote < 0 for note in report.notes]
    if market < 0:
        against.append("most watched shares are falling")
    if not events.notes[0].startswith("no company event"):
        against.append("a company event is in the news")
    if strategy in AGAINST_THE_FALL:
        against.append("this idea buys against a fall")
    against += extra
    against.append("no strategy has passed its test")
    return tuple(against)


# Agent 9: the project's own risk engine, with its hard veto.

def risk_agent(idea, sector: str | None, world: World, switch: KillSwitch, limits) -> risk_engine.Decision:
    """A fresh practice account. The expected-gain check is off, as in the history test."""
    money = history_test.CAPITAL
    account = risk_engine.AccountState(
        equity=money, cash=money, day_start_equity=money, peak_equity=money, positions=(), buys_today=0,
        losses_in_a_row=0, seen_idea_ids=frozenset(), market_data_fresh=not world.stale,
        broker_connected=True, order_statuses_known=True, kill_switch_on=switch.state() is not None)
    idea = replace(idea, expected_r_after_costs=limits.min_expected_r_after_costs)
    return risk_engine.check(idea, sector, account, limits, world.at)


def decide(news: Report, technical: Report, idea, risk) -> tuple[str, str]:
    """The fixed rules. No agent can talk its way past them."""
    if news.vote < 0:
        return "REJECTED", "the news sounds bad"
    if technical.vote < 0 and (idea is None or idea.strategy not in AGAINST_THE_FALL):
        return "REJECTED", "the chart points down"
    if idea is None:
        return "WAIT_FOR_CONFIRMATION", "no entry idea on this bar"
    if not risk.approved:
        return "RISK_VETO", "; ".join(risk.reasons)
    return "PAPER_CANDIDATE", "worth following on paper. Not approved: no strategy has passed its test"


# Agent 10 writes down live calls, so we can see later whether they were any good.

def save_calls(path: Path, world: World, rows: Sequence[tuple]) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS calls (day TEXT, at TEXT, symbol TEXT, decision TEXT, "
                   "strategy TEXT, news INTEGER, technical INTEGER, screen INTEGER, PRIMARY KEY (day, at, symbol))")
        db.executemany("INSERT OR IGNORE INTO calls VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       [(world.day.isoformat(), world.at.isoformat(), *row) for row in rows])


def review(path: Path, store: BarStore) -> list[str]:
    if not path.exists():
        return ["No live calls are saved yet. They are saved when you run this during market hours."]
    with closing(sqlite3.connect(path)) as db:
        rows = db.execute("SELECT day, at, symbol, decision FROM calls").fetchall()
    count: dict[str, list[int]] = {}
    for day, at, symbol, decision in rows:
        bars = whole_from_open(store.day(symbol, date.fromisoformat(day)))
        then = [b for b in bars if b.end == datetime.fromisoformat(at)]
        if not then or bars[-1].end.astimezone(INDIA).time() < LAST_BAR_ENDS:
            continue  # the day is not complete
        higher = count.setdefault(decision, [0, 0])
        higher[0] += bars[-1].close > then[0].close
        higher[1] += 1
    return ["Saved live calls, and how many of the shares ended the day higher:"] + [
        f"  {decision:<22} {higher} of {total}" for decision, (higher, total) in sorted(count.items())]


def read_news(path: Path) -> list[tuple]:
    if not path.exists():
        return []
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'news'").fetchone():
            return []  # only public notices have been saved so far
        rows = db.execute("SELECT symbol, heading || ' ' || summary, published_at, seen_at FROM news").fetchall()
    return [(s, text, datetime.fromisoformat(published), datetime.fromisoformat(seen))
            for s, text, published, seen in rows]


def look(folder: Path, day: date, asked: time | None, now: datetime) -> World:
    """Gather what was known at the time asked about."""
    store = BarStore(folder / "prices.db")
    all_bars = {share: store.day(share, day) for share in store.symbols()}
    ends = [bars[-1].end for bars in all_bars.values() if bars]
    last_wanted = datetime.combine(day, LAST_BAR_ENDS, INDIA)
    at = datetime.combine(day, asked, INDIA) if asked else \
        min(max(ends, default=datetime.combine(day, time(9, 15), INDIA)), last_wanted)
    day_bars = {share: [b for b in bars if b.end <= at] for share, bars in all_bars.items() if bars}
    earlier = {}
    for past in store.days():
        if past < day:
            whole = {share: whole_from_open(store.day(share, past)) for share in store.symbols()}
            complete = {share: bars for share, bars in whole.items()
                        if bars and bars[-1].end.astimezone(INDIA).time() >= LAST_BAR_ENDS}
            if complete:
                earlier[past] = complete
    stale = day == now.date() and now.time() < time(15, 10) and now - at > OLD_AFTER
    return World(day, at, day_bars, usable(day_bars, at), earlier, read_news(folder / "news.db"), stale,
                 company_fetch.read(folder / "company.db", at), gov_news.seen(folder / "news.db"))


def judge(world: World, sectors: dict, limits, switch: KillSwitch) -> dict:
    """Every agent's report on every share, and what the fixed rules decide."""
    news, screen = news_agent(world), screening_agent(world)
    events, technical = events_agent(world, sectors), technical_agent(world)
    signal, fresh = signal_agent(world)
    market = market_agent(world.shares)
    calls = {}
    for share in world.day_bars:
        if share not in world.shares:
            calls[share] = ("INSUFFICIENT_DATA", "a bar is missing, or it is too early", None)
        elif world.stale:
            calls[share] = ("INSUFFICIENT_DATA", "the bars are old", None)
        else:
            idea = fresh.get(share)
            risk = risk_agent(idea, sectors.get(share), world, switch, limits) if idea else None
            calls[share] = (*decide(news[share], technical[share], idea, risk), risk)

    return {"news": news, "screen": screen, "events": events, "technical": technical, "signal": signal,
            "fresh": fresh, "market": market, "calls": calls}


def leaning(world: World, judged: dict, most: int = 3) -> tuple[list[str], list[str]]:
    """(leaning up, leaning down): by the news, chart and group votes, then by the move since the open.
    It says how the day has gone so far, not where a share goes next."""
    score = {share: judged["news"][share].vote + judged["technical"][share].vote + judged["screen"][share].vote
             for share in world.shares}
    move = {share: bars[-1].close / bars[0].open for share, bars in world.shares.items()}
    up = sorted((s for s in score if score[s] > 0), key=lambda s: (-score[s], -move[s], s))
    down = sorted((s for s in score if score[s] < 0), key=lambda s: (score[s], move[s], s))
    return up[:most], down[:most]


def agent_lines(share: str, world: World, judged: dict, sectors: dict, limits, journal: str) -> list[tuple]:
    """(agent, what it says) for one share that has all its bars."""
    news, screen, events = judged["news"][share], judged["screen"][share], judged["events"][share]
    technical, signal = judged["technical"][share], judged["signal"][share]
    idea, risk = judged["fresh"].get(share), judged["calls"][share][2]
    mine = (news, screen, technical, signal)
    evidence = validation_agent(world, idea.strategy, sectors, limits) if idea else \
        "nothing to check without an entry idea"
    if risk is None:
        size = "nothing to size without an entry idea"
    elif risk.approved:
        size = f"allows up to {risk.quantity} shares of a practice account"
    else:
        size = "VETO: " + "; ".join(risk.reasons)
    facts = world.company.get(share) or {}
    good = ["latest yearly profit rose"] if facts.get("profit_rose") is True else []
    bad = ["latest yearly profit fell"] if facts.get("profit_rose") is False else []
    if notices_for(world, sectors.get(share)):
        bad.append("a government or regulator notice may touch this industry")
    return [("1 news", news.notes), ("2 screening", screen.notes), ("3 events", events.notes),
            ("4 technical", technical.notes), ("5 signals", signal.notes), ("6 validation", (evidence,)),
            ("7 bull", bull_agent(mine, good)),
            ("8 bear", bear_agent(mine, events, idea.strategy if idea else None, judged["market"][share][0], bad)),
            ("9 risk", (size,)), ("10 journal", (journal,))]


def main(arguments: Sequence[str], folder: Path | None = None, clock=lambda: datetime.now(INDIA),
         sectors: dict | None = None) -> int:
    folder = folder or data_folder()
    if not (folder / "prices.db").exists():
        print("No prices have been collected yet.")
        return 1
    store = BarStore(folder / "prices.db")
    if list(arguments) == ["review"]:
        print("\n".join(review(folder / "journal.db", store)))
        return 0

    days, asked, wanted = store.days(), None, None
    day = max(days, default=None)
    try:
        for word in arguments:
            if re.fullmatch(r"\d{4}-\d\d-\d\d", word):
                day = date.fromisoformat(word)
            elif re.fullmatch(r"\d\d:\d\d", word):
                asked = time.fromisoformat(word)
            else:
                wanted = word.upper()
    except ValueError:
        print("Write it like 2026-12-23 11:20 TCS.")
        return 2
    if day not in days:
        print("No bars are saved for that day.")
        return 1

    now = clock().astimezone(INDIA)
    world = look(folder, day, asked, now)
    if wanted and wanted not in world.day_bars:
        print(f"No bars for {wanted} at that time.")
        return 1
    sectors = sectors if sectors is not None else read_sectors(ROOT / "config" / "nifty50" / "sectors.txt")
    limits, switch = load_limits(), KillSwitch(folder / "kill_switch.txt")

    judged = judge(world, sectors, limits, switch)
    news, screen, technical = judged["news"], judged["screen"], judged["technical"]
    fresh, calls = judged["fresh"], judged["calls"]

    live = day == now.date() and timedelta() <= now - world.at <= OLD_AFTER
    if live:
        save_calls(folder / "journal.db", world, [
            (share, calls[share][0], fresh[share].strategy if share in fresh else None,
             news[share].vote, technical[share].vote, screen[share].vote) for share in world.shares])

    print(f"{day}, bars up to {world.at.astimezone(INDIA):%H:%M}. PRACTICE ONLY, NOT ADVICE.")
    if wanted is None:
        mark = {1: "for", -1: "against", 0: "-"}
        print(f"\n{'share':<12}{'decision':<23}{'news':<9}{'chart':<9}{'group':<9}entry")
        for share, (decision, _, _) in sorted(calls.items(), key=lambda item: (item[1][0], item[0])):
            if share not in world.shares:
                print(f"{share:<12}{decision}")
                continue
            entry = fresh[share].strategy if share in fresh else "-"
            print(f"{share:<12}{decision:<23}{mark[news[share].vote]:<9}{mark[technical[share].vote]:<9}"
                  f"{mark[screen[share].vote]:<9}{entry}")
        up, down = leaning(world, judged)
        print(f"\nLeaning up:   {', '.join(up) or 'none'}\nLeaning down: {', '.join(down) or 'none'}")
        print("\nFor all ten agents on one share, add its name, such as TCS.")
        return 0

    decision, reason, _ = calls[wanted]
    print(f"\n{wanted}")
    if wanted in world.shares:
        journal = "saved this call" if live else "not a live call, so not saved"
        for name, notes in agent_lines(wanted, world, judged, sectors, limits, journal):
            print(f"  {name:<14}{notes[0]}")
            for note in notes[1:]:
                print(f"  {'':<14}{note}")
    print(f"\nDECISION: {decision}. {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
