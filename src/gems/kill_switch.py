"""The emergency kill switch.

Anything may turn it on. Only the account owner turns it off, by typing the word
RELEASE in a terminal. It is a small file, so it stays on after a restart.

    python src/gems/kill_switch.py status
    python src/gems/kill_switch.py on          # no new buying
    python src/gems/kill_switch.py sell-all    # no new buying, and sell everything
    python src/gems/kill_switch.py release
"""

import os
import sys
from pathlib import Path

STOP_BUYING = "stop buying"
SELL_EVERYTHING = "sell everything"
RELEASE_WORD = "RELEASE"


def data_folder() -> Path:
    """Where practice data is kept. Git ignores it."""
    return Path(os.environ.get("GEMS_DATA_DIR") or Path(__file__).resolve().parents[2] / "data")


class KillSwitch:
    def __init__(self, path: Path | None = None):
        """Without a path it only lasts as long as the program. Used in tests and demos."""
        self.path = None if path is None else Path(path)
        self._memory = None
        self._unwritten = None  # set only while the file could not be written

    def state(self) -> str | None:
        """None when off. If the file cannot be understood, it counts as on."""
        if self.path is None:
            return self._memory
        try:
            text = self.path.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return self._unwritten  # None, unless the file could not be written
        except (OSError, UnicodeError):
            return self._unwritten or STOP_BUYING  # unreadable counts as on, and never as less
        answer = SELL_EVERYTHING if text == SELL_EVERYTHING else STOP_BUYING
        # A "sell everything" that could not be written still beats an older "stop buying" in the file.
        return SELL_EVERYTHING if self._unwritten == SELL_EVERYTHING else answer

    def engage(self, sell_everything: bool = False) -> None:
        # "Sell everything" is never turned back into the weaker "stop buying".
        sell = sell_everything or self.state() == SELL_EVERYTHING
        new = SELL_EVERYTHING if sell else STOP_BUYING
        self._memory = new
        if self.path is not None:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_text(new + "\n", encoding="utf-8")
            except OSError:
                self._unwritten = new  # still on for this run, even though it cannot be saved
                raise
            self._unwritten = None

    def release(self, typed: str) -> bool:
        if typed != RELEASE_WORD:
            return False
        self._memory = None
        self._unwritten = None
        if self.path is not None:
            try:
                self.path.unlink()
            except (FileNotFoundError, NotADirectoryError):
                pass  # there was no file to remove
        return True


def default_switch() -> KillSwitch:
    return KillSwitch(data_folder() / "kill_switch.txt")


def main(arguments: list[str], switch: KillSwitch | None = None) -> int:
    switch = switch or default_switch()
    command = arguments[0] if len(arguments) == 1 else ""
    if command == "on":
        switch.engage()
    elif command == "sell-all":
        switch.engage(sell_everything=True)
    elif command == "release":
        if not sys.stdin.isatty():
            print("Release must be typed by the account owner in a terminal.")
            return 1
        if not switch.release(input(f"Type {RELEASE_WORD} to allow buying again: ")):
            print("Not released.")
            return 1
    elif command != "status":
        print("Use one of: status, on, sell-all, release")
        return 2
    print(f"Kill switch: {switch.state() or 'off'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
