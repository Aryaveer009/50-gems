"""Starts the collection day by itself each weekday at 09:00 India time, on a Mac.

    python3.11 src/gems/schedule.py on       # turn it on
    python3.11 src/gems/schedule.py status
    python3.11 src/gems/schedule.py off      # turn it off and remove it

While a collection is running, `on` and `off` leave an existing start alone, because
changing it can stop that collection. Add `force` to do it anyway.

It uses the Mac's own scheduler (a "launch agent" in your Library folder). It runs
collect_day.py from this project folder, which only reads prices. The Mac must be logged in,
with the lid open; a sleeping Mac starts late, when it wakes.
"""

import os
import plistlib
import subprocess
import sys
import time as clock_time
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, tzinfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gems.bars import INDIA
from gems.one_collector import collecting

LABEL = "in.gems.collect"
START = time(9, 0)  # India time, before the 09:15 open
PROJECT = Path(__file__).resolve().parents[2]


def start_times(today: date, zone: tzinfo | None) -> list[dict]:
    """09:00 India time, Monday to Friday, in the clock and weekdays of this computer."""
    monday = today - timedelta(days=today.weekday())
    times = []
    for offset in range(5):
        here = datetime.combine(monday + timedelta(days=offset), START, INDIA).astimezone(zone)
        times.append({"Weekday": here.isoweekday() % 7, "Hour": here.hour, "Minute": here.minute})
    return times


def job(project: Path, today: date, zone: tzinfo | None) -> bytes:
    log = str(project / "data" / "scheduled.log")
    return plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": [str(project / ".venv" / "bin" / "python"),
                             str(project / "src" / "gems" / "collect_day.py")],
        "WorkingDirectory": str(project),
        "StandardOutPath": log,
        "StandardErrorPath": log,
        "StartCalendarInterval": start_times(today, zone),
    })


def _run(command: list[str]) -> int:
    return subprocess.run(command, check=False, capture_output=True, timeout=30).returncode


def _load(run, user: int, plist: Path, sleep) -> bool:
    """A Mac can refuse for a moment just after unloading, so try a few times."""
    for attempt in range(3):
        if attempt:
            sleep(1)
        if run(["launchctl", "bootstrap", f"gui/{user}", str(plist)]) == 0:
            return True
    return False


def main(arguments: list[str], project: Path = PROJECT, agents: Path | None = None, *,
         run: Callable[[list[str]], int] = _run, platform: str = sys.platform,
         today: date | None = None, zone: tzinfo | None = None, user: int | None = None,
         sleep: Callable[[float], None] = clock_time.sleep) -> int:
    force = arguments[1:] == ["force"]
    word = arguments[0] if len(arguments) == 1 or force else ""
    if word not in ("on", "off", "status"):
        print("Say one of: on, off, status.")
        return 2
    if platform != "darwin":
        print("This works only on a Mac. On other computers, start collect_day.py yourself.")
        return 1
    agents = agents or Path.home() / "Library" / "LaunchAgents"
    user = os.getuid() if user is None else user
    plist = agents / f"{LABEL}.plist"

    if word == "status":
        print("The morning start is on." if plist.exists() else "The morning start is off.")
        return 0
    if plist.exists() and not force and collecting(project / "data"):
        print("A collection is running, and changing the morning start can stop it. Nothing was "
              f"changed. Try again when it has finished, or say: {word} force")
        return 1
    if word == "off":
        if plist.exists():
            run(["launchctl", "bootout", f"gui/{user}/{LABEL}"])
            plist.unlink()
        print("The morning start is off.")
        return 0

    if not (project / ".venv" / "bin" / "python").exists():
        print("Set the project up first: the .venv folder with its libraries is missing.")
        return 1
    agents.mkdir(parents=True, exist_ok=True)
    (project / "data").mkdir(exist_ok=True)
    older = plist.read_bytes() if plist.exists() else None
    if older is not None:
        run(["launchctl", "bootout", f"gui/{user}/{LABEL}"])  # replace an older one
    plist.write_bytes(job(project, today or datetime.now(INDIA).date(), zone))
    if not _load(run, user, plist, sleep):
        if older is not None:
            plist.write_bytes(older)
            if _load(run, user, plist, sleep):
                print("The Mac could not load the new one. The morning start is still on, as before.")
                return 1
        plist.unlink()
        print("The Mac could not load it. The morning start is off. Try `on` again.")
        return 1
    print("On. Collection starts by itself every weekday at 09:00 India time.")
    print("Keep the Mac logged in, plugged in and with the lid open. Turn it off with: off")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
