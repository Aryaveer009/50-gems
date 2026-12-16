"""Starts the collection day by itself each weekday at 09:00 India time, on a Mac.

    python3.11 src/gems/schedule.py on       # turn it on
    python3.11 src/gems/schedule.py status
    python3.11 src/gems/schedule.py off      # turn it off and remove it

It uses the Mac's own scheduler (a "launch agent" in your Library folder). It runs
collect_day.py from this project folder, which only reads prices. The Mac must be logged in,
with the lid open; a sleeping Mac starts late, when it wakes.
"""

import os
import plistlib
import subprocess
import sys
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, tzinfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gems.bars import INDIA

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


def main(arguments: list[str], project: Path = PROJECT, agents: Path | None = None, *,
         run: Callable[[list[str]], int] = _run, platform: str = sys.platform,
         today: date | None = None, zone: tzinfo | None = None, user: int | None = None) -> int:
    word = arguments[0] if len(arguments) == 1 else ""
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
    if plist.exists():
        run(["launchctl", "bootout", f"gui/{user}/{LABEL}"])  # replace an older one
    plist.write_bytes(job(project, today or datetime.now(INDIA).date(), zone))
    if run(["launchctl", "bootstrap", f"gui/{user}", str(plist)]) != 0:
        plist.unlink()
        print("The Mac could not load it. Nothing was changed.")
        return 1
    print("On. Collection starts by itself every weekday at 09:00 India time.")
    print("Keep the Mac logged in, plugged in and with the lid open. Turn it off with: off")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
