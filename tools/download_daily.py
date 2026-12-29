"""Downloads past DAILY prices, for trying out slower ideas. Read-only, private use.

    .venv/bin/python tools/download_daily.py OUT.db

2016 to 2021 only: years before anything this project has tested or will judge.
2024 onwards is left unseen on purpose (tools/research_data.py).
"""

import json
import sqlite3
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gems.upstox_connect import named_fetch  # noqa: E402
from gems.upstox_prices import BASE_URL, PriceError, RateLimiter, load_token  # noqa: E402
from gems.download_history import read_shares  # noqa: E402

FIRST, LAST = "2016-01-01", "2021-12-31"


def main(arguments) -> int:
    if len(arguments) != 1:
        print("Use: download_daily.py OUT.db")
        return 2
    out = Path(arguments[0])
    if out.exists():
        print(f"Not started: {out.name} already exists.")
        return 2
    fetch, limiter = named_fetch(load_token()), RateLimiter()
    shares = read_shares(ROOT / "config" / "nifty50" / "codes.txt")
    database = sqlite3.connect(out)
    database.execute("CREATE TABLE daily (symbol TEXT, day TEXT, open REAL, high REAL, low REAL, close REAL, "
                     "volume INTEGER, PRIMARY KEY (symbol, day))")
    failed = []
    for name, key in shares.items():
        limiter.wait()
        try:
            text = fetch(f"{BASE_URL}/{quote(key, safe='')}/days/1/{LAST}/{FIRST}")
            rows = json.loads(text)["data"]["candles"]
            database.executemany("INSERT OR REPLACE INTO daily VALUES (?,?,?,?,?,?,?)",
                                 [(name, row[0][:10], *map(float, row[1:5]), int(row[5])) for row in rows])
        except (PriceError, ValueError, KeyError, TypeError) as error:
            failed.append(f"{name}: {type(error).__name__}: {error}"[:120])
    database.commit()
    share_days, shares_got = database.execute("SELECT count(*), count(DISTINCT symbol) FROM daily").fetchone()
    database.close()
    print(f"Saved {share_days} share-days for {shares_got} of {len(shares)} shares.")
    for line in failed:
        print("failed", line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
