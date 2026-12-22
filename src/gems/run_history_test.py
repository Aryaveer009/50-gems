"""Checks the downloaded history, then runs the history test once. See docs/history-test-rules.md.

    run_history_test.py check  data/history-YYYY-MM-DD.db
    run_history_test.py run    data/history-YYYY-MM-DD.db [--rerun-for-bug "what the bug was"]

`check` shows gaps and price jumps and no result. `run` refuses until `check` has been run and the code
matches the commit ID written in the rules, and it refuses a second run unless a real bug is named.
It never goes to the internet and it only reads the file.
`run` takes about four hours. On a Mac start it with `caffeinate -i` in front and keep the Mac plugged in.
If it is cut off before it writes a result, nothing was seen: start it again the same way.
"""

import sys
from collections.abc import Callable, Mapping
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gems.bar_store import BarStore
from gems.bars import Bar
from gems.download_history import commit_gate
from gems.history_test import (Result, low_end, random_buying_runs, run, upstox_intraday_costs, verdict)
from gems.risk_limits import load_limits
from gems.upstox_prices import price_jumps, required_starts

PROJECT = Path(__file__).resolve().parents[2]
LISTS = PROJECT / "config" / "nifty50"
JUDGED_FIRST, JUDGED_LAST = date(2024, 1, 1), date(2026, 11, 30)
THIN_DAY = 40  # a day with fewer complete shares than this is listed in the data check


def read_members(path: Path) -> Callable[[date], set[str]]:
    """members_on(day): the NIFTY 50 as on that day. A swap counts from the open of its EFFECTIVE day."""
    start, swaps = set(), []
    for line in path.read_text(encoding="utf-8").splitlines():
        words = line.split("#")[0].split()
        if not words:
            continue
        if words[0] == "START":
            start = set(words[1:])
        elif words[0] == "EFFECTIVE" and len(words) == 6 and words[2] == "OUT" and words[4] == "IN":
            swaps.append((date.fromisoformat(words[1]), words[3], words[5]))
        else:
            raise ValueError(f"cannot read this line of {path.name}: {line!r}")
    if not start:
        raise ValueError(f"{path.name} has no START line")

    def members_on(day: date) -> set[str]:
        members = set(start)
        for effective, out, new in sorted(swaps):
            if effective <= day:
                members.discard(out)
                members.add(new)
        return members

    return members_on


def read_sectors(path: Path) -> dict[str, str]:
    sectors = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            name, _, sector = line.partition("=")
            sectors[name.strip()] = sector.strip()
    return sectors


def load_days(store: BarStore, members_on: Callable[[date], set[str]]):
    """({day: {share: bars}} for members with every required bar, left-out notes, jump notes, thin days)."""
    days: dict[date, dict[str, list[Bar]]] = {}
    left_out, jumps, thin, never = [], [], [], set()
    stored = set(store.symbols())
    per_share: dict[str, dict[date, list[Bar]]] = {}
    for day in store.days():
        complete = {}
        for symbol in sorted(members_on(day)):
            if symbol not in stored:
                never.add(symbol)
                continue
            bars = store.day(symbol, day)
            if not bars:
                continue
            missing = [s for s in required_starts(day) if s not in {b.start for b in bars}]
            if missing:
                left_out.append(f"{day} {symbol}: {len(missing)} bars missing, first at {missing[0]:%H:%M}")
                continue
            complete[symbol] = bars
            per_share.setdefault(symbol, {})[day] = bars
        if complete:
            days[day] = complete
            if len(complete) < THIN_DAY:
                thin.append(f"{day}: only {len(complete)} shares complete")
    for symbol, share_days in sorted(per_share.items()):
        jumps += [f"{symbol} {note}" for note in price_jumps(share_days)]
    return days, left_out, jumps, thin, sorted(never)


def check_text(days, left_out, jumps, thin, never, members_on) -> str:
    years = sorted({d.year for d in days})
    lines = ["Data check. No result has been looked at.", ""]
    lines.append(f"Days with at least one complete share: {len(days)}. By year: "
                 + ", ".join(f"{y} {sum(d.year == y for d in days)}" for y in years))
    shares_days = sum(len(v) for v in days.values())
    lines.append(f"Complete share-days: {shares_days}. Left out for a missing bar: {len(left_out)}.")
    lines.append("Members with no bars at all in the file (so never tested): " + (", ".join(never) or "none"))
    lines.append(f"Days with fewer than {THIN_DAY} complete shares: {len(thin)}")
    lines += [f"    {t}" for t in thin[:40]]
    lines.append(f"Price jumps flagged: {len(jumps)}")
    lines += [f"    {j}" for j in jumps[:60]]
    lines.append("Left out:")
    lines += [f"    {x}" for x in left_out[:100]]
    if len(left_out) > 100:
        lines.append(f"    ... and {len(left_out) - 100} more")
    lines += ["", "Price jumps leave nothing out (rules, section 7): yesterday only sets which share goes first.",
              "Look at the thin days. Write down any new rule BEFORE running the test."]
    return "\n".join(lines) + "\n"


def usable(days, first: date, last: date):
    """The judged days plus the last earlier day, which is only used to rank the shares of the first."""
    window = sorted(d for d in days if first <= d <= last)
    before = sorted(d for d in days if d < first)
    chosen = ([before[-1]] if before else []) + window
    return {d: days[d] for d in chosen}


def result_text(results: list[Result], random_runs: list[float], verdict_: Mapping, extra: Mapping[str, str],
                note: str) -> str:
    lines = ["History test result (Gate 1). Run once, on the rules in docs/history-test-rules.md.", ""]
    if note:
        lines += [note, ""]
    lines.append(f"Trades: {verdict_['trades']}.  Average R after costs at 0.05% slippage: {verdict_['average_r']:.4f}")
    lines.append(f"Low end of the 95% range: {low_end(results):.4f}")
    average_of_runs = sum(random_runs) / len(random_runs) if random_runs else 0.0
    lines.append(f"Random buying: average of the {len(random_runs)} runs {average_of_runs:.4f} R. "
                 f"Our strategy was better than {verdict_['random_runs_beaten']} of them.")
    for name, ok in verdict_["checks"].items():
        lines.append(f"  {'PASS' if ok else 'FAIL'}  {name}")
    lines.append(f"\nGate 1: {'PASSED' if verdict_['passed'] else 'FAILED'}. "
                 + ("It only earns practice trading, never real money." if verdict_["passed"]
                    else "Stop. No new versions on these dates. Real money stays off."))
    lines += ["", "For information only (one good part does not pass the test):"]
    for year in sorted({r.day.year for r in results}):
        part = [r for r in results if r.day.year == year]
        lines.append(f"  {year}: {len(part)} trades, average {float(sum(r.r for r in part) / len(part)):.4f} R")
    lines += [f"  {k}: {v}" for k, v in extra.items()]
    lines += ["", "Limits to say out loud:",
              "- A 5-minute bar cannot show what happens inside 60 seconds.",
              "- The daily loss stop and the losses-in-a-row stop see results before costs.",
              "- Today's broker charges are used for every year.",
              "- HDFC Ltd has no history, so until 13 July 2023 the test had 49 members.",
              "- Days with a missing bar leave that share out for the day (see the data check)."]
    return "\n".join(lines) + "\n"


def main(arguments: list[str], *, gate: Callable[[], str | None] = commit_gate, lists: Path = LISTS) -> int:
    rerun = None
    if "--rerun-for-bug" in arguments:
        at = arguments.index("--rerun-for-bug")
        rerun = " ".join(arguments[at + 1:]).strip()
        arguments = arguments[:at]
        if not rerun:
            print("--rerun-for-bug needs the bug written after it.")
            return 2
    if len(arguments) != 2 or arguments[0] not in ("check", "run"):
        print('Use: run_history_test.py check|run DATABASE   (run also takes --rerun-for-bug "the bug")')
        return 2
    mode, database = arguments[0], Path(arguments[1])
    if not database.exists():
        print(f"Cannot find {database}.")
        return 2
    stem = database.with_suffix("")
    check_file, result_file = Path(f"{stem}-datacheck.txt"), Path(f"{stem}-result.txt")
    try:
        members_on = read_members(lists / "members.txt")
        sectors = read_sectors(lists / "sectors.txt")
    except (OSError, ValueError) as error:
        print(f"Not started: {error}")
        return 2
    if mode == "run":
        problem = gate()
        if problem:
            print(f"Not started: {problem}.")
            return 2
        if not check_file.exists():
            print(f"Not started: run `check` first and read {check_file.name}.")
            return 2
        if rerun and not result_file.exists():
            print(f"Not started: there is no {result_file.name}, so there is nothing to rerun. Run it once first, "
                  "without --rerun-for-bug.")
            return 2
        if result_file.exists() and not rerun:
            print(f"Not started: {result_file.name} exists. The test is judged once. A rerun is allowed only for a "
                  "real bug: add --rerun-for-bug and say what the bug was.")
            return 2
    days, left_out, jumps, thin, never = load_days(BarStore(database), members_on)
    if mode == "check":
        text = check_text(days, left_out, jumps, thin, never, members_on)
        check_file.write_text(text, encoding="utf-8")
        print(text)
        return 0
    chosen = usable(days, JUDGED_FIRST, JUDGED_LAST)
    missing = sorted({s for d in chosen.values() for s in d} - set(sectors))
    if missing:
        print(f"Not started: no sector for {', '.join(missing)} in {lists / 'sectors.txt'}.")
        return 2
    if len(chosen) < 2:
        print("Not started: fewer than 2 usable days in the judged dates.")
        return 2
    limits = load_limits()
    results = run(chosen, sectors, limits, upstox_intraday_costs(Decimal("0.05")))
    # With no trades there is nothing to compare with; the test fails on "at least 200 trades" anyway.
    random_runs = (random_buying_runs(chosen, results, sectors, limits, upstox_intraday_costs(Decimal("0.05")))
                   if results else [])
    decision = verdict(results, random_runs)
    wider = run(chosen, sectors, limits, upstox_intraday_costs(Decimal("0.10")))
    extra = {"at 0.10% slippage": f"{len(wider)} trades, average {float(sum(r.r for r in wider) / len(wider)):.4f} R"
             if wider else "no trades"}
    note = ""
    if rerun:
        number = 2 + len(list(result_file.parent.glob(f"{result_file.stem}-rerun*.txt")))
        note = f"RERUN {number}, for a real bug: {rerun}\nThe earlier result is kept in {result_file.name}."
        result_file = Path(f"{stem}-result-rerun{number}.txt")
    text = result_text(results, random_runs, decision, extra, note)
    result_file.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
