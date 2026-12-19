"""Downloads the past 5-minute prices the history test is judged on. Run it once, on purpose.

    .venv/bin/python src/gems/download_history.py SHARES_FILE FIRST_DAY LAST_DAY

SHARES_FILE has one "NAME=NSE_EQ|CODE" per line (# starts a note), like data/watch.txt.
Days are written 2022-01-01. Prices go into a NEW file, data/history-<today>.db, and a report goes
into data/history-<today>-report.txt. An existing file is never touched.

It refuses to start unless all of these hold (docs/history-test-rules.md):
- the commit ID line in section 2 is filled in, and src/ and config/ are exactly as at that commit;
- the days lie between 1 January 2022 (where Upstox's 5-minute data starts) and 30 November 2026
  (the last day the test is judged on).

It only reads prices. The token comes from `~/.gems/upstox_token` and goes only to api.upstox.com.
Upstox allows private use of its prices only: never share the saved file.
"""

import re
import subprocess
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gems.bar_store import BarStore
from gems.kill_switch import data_folder
from gems.upstox_connect import named_fetch
from gems.upstox_prices import AuthError, PriceError, RateLimiter, ShareReport, load_share, load_token

PROJECT = Path(__file__).resolve().parents[2]
RULES = PROJECT / "docs" / "history-test-rules.md"
EARLIEST = date(2022, 1, 1)  # Upstox has 5-minute bars from January 2022
LATEST = date(2026, 11, 30)  # the rules judge up to and including this day
COMMIT_LINE = re.compile(r"commit ID here before fetching: `([^`]*)`")


def read_shares(path: Path) -> dict[str, str]:
    """{name: instrument key}. Raises ValueError saying what is wrong."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        raise ValueError(f"cannot read the share list {path}") from None
    shares = {}
    for line in (line.strip() for line in lines):
        if not line or line.startswith("#"):
            continue
        name, _, key = line.partition("=")
        segment, _, code = key.partition("|")
        if not (name.strip() and segment and code):
            raise ValueError(f"not NAME=SEGMENT|CODE: {line!r}")
        if name.strip() in shares:
            raise ValueError(f"{name.strip()} is listed twice")
        shares[name.strip()] = key
    if not shares:
        raise ValueError(f"no shares in {path}")
    return shares


def check_days(first: date, last: date) -> str | None:
    if last < first:
        return "the last day is before the first day"
    if first < EARLIEST:
        return f"Upstox has no 5-minute bars before {EARLIEST}"
    if last > LATEST:
        return f"the rules judge up to {LATEST}; nothing later may be fetched for this test"
    return None


def _git(project: Path, *words: str) -> int:
    done = subprocess.run(["git", "-C", str(project), *words], capture_output=True, timeout=30)
    if words[0] == "ls-files" and done.returncode == 0:
        return 1 if done.stdout.strip() else 0  # listing anything is the "no"
    return done.returncode


def commit_gate(rules: Path = RULES, project: Path = PROJECT,
                git: Callable[..., int] = _git) -> str | None:
    """None when it is allowed to fetch, otherwise why not."""
    found = COMMIT_LINE.search(rules.read_text(encoding="utf-8"))
    if not found:
        return f"cannot find the commit ID line in {rules.name}"
    commit = found.group(1).strip()
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        return f"the commit ID in {rules.name} section 2 is not filled in yet"
    if git(project, "cat-file", "-e", f"{commit}^{{commit}}") != 0:
        return f"commit {commit} is not in this project's history"
    if git(project, "diff", "--quiet", commit, "--", "src", "config") != 0:
        return f"src/ or config/ differ from commit {commit}: the rules say nothing may change after the commit ID is written"
    # `git diff` does not see a new file that was never added to git.
    if git(project, "ls-files", "--others", "--exclude-standard", "--", "src", "config") != 0:
        return "src/ or config/ hold a new file that is not saved in git: remove it, or save it and write a new commit ID"
    return None


def report_text(reports: list[ShareReport], first: date, last: date, started: date) -> str:
    lines = [f"History download of {started}: {len(reports)} shares, {first} to {last}", ""]
    saved = sum(len(r.days_saved) for r in reports)
    left = sum(len(r.left_out) for r in reports)
    lines.append(f"Complete share-days saved: {saved}. Left out for a missing bar: {left}.")
    for r in reports:
        lines.append(r.summary())
        for day in sorted(r.left_out):
            missing = r.left_out[day]
            lines.append(f"    left out {day}: {len(missing)} bars missing, first at {missing[0]:%H:%M}")
        lines += [f"    jump: {note}" for note in r.jumps[:10]]
        lines += [f"    dropped: {row}" for row in r.dropped_rows[:5]]
    lines += ["", "Before anything is run on this data: look at the left-out days and the jumps.",
              "A day with no bars at all is not counted as left out: compare shares day by day."]
    return "\n".join(lines) + "\n"


def main(arguments: list[str], *, folder: Path | None = None, today: date | None = None,
         fetch: Callable[[str], str] | None = None, gate: Callable[[], str | None] = commit_gate,
         limiter: RateLimiter | None = None) -> int:
    if len(arguments) != 3:
        print("Use: download_history.py SHARES_FILE FIRST_DAY LAST_DAY   (days like 2022-01-01)")
        return 2
    try:
        shares = read_shares(Path(arguments[0]))
        first, last = (date.fromisoformat(word) for word in arguments[1:])
    except ValueError as error:
        print(error)
        return 2
    problem = check_days(first, last) or gate()
    if problem:
        print(f"Not started: {problem}.")
        return 2
    folder, today = folder or data_folder(), today or date.today()
    database, report_file = folder / f"history-{today}.db", folder / f"history-{today}-report.txt"
    if database.exists() or report_file.exists():
        print(f"Not started: {database.name} already exists. A download is never mixed into an old one.")
        return 2
    try:
        fetch = fetch or named_fetch(load_token())
    except PriceError as error:
        print(f"Not started: {error}")
        return 1
    folder.mkdir(parents=True, exist_ok=True)
    store, limiter, reports = BarStore(database), limiter or RateLimiter(), []
    print(f"Downloading {len(shares)} shares, {first} to {last}, into {database.name}. Read-only.")
    try:
        for number, (name, key) in enumerate(shares.items(), start=1):
            report = load_share(name, key, first, last, fetch, store, limiter)
            reports.append(report)
            print(f"[{number}/{len(shares)}] {report.summary()}")
    except AuthError as error:
        print(f"Stopped: {error}\nThe file {database.name} is unfinished: do not use it for the test.")
        return 1
    except KeyboardInterrupt:
        print("Stopped by you. The file has the shares finished so far; do not use it for the test.")
        return 1
    text = report_text(reports, first, last, today)
    report_file.write_text(text, encoding="utf-8")
    print(f"\nReport saved in {report_file.name}.")
    if any(r.failed_windows for r in reports):
        print("Some requests failed, so some days are missing. Read the report before using this file.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
