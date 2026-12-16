# Collection day and setup check

Owner: Half B
Source files: src/gems/collect_day.py, check_setup.py, upstox_holidays.py (pull request 24, open)
Last checked: 2026-12-16

- `collect_day.py`: waits to 09:10, collects `data/watch.txt`, stops 15:10, runs [Bar checker](Bar%20checker.md) and [Collection report](Collection%20report.md), keeps `data/collect-DATE.log`. Skips NSE holidays. Mac: stays awake; notifies if it cannot start, if no bar is saved for 12 minutes, and when the day ends. [code]
- `check_setup.py`: list, key, holiday list, then listens to the stream for up to 15 s. Works with the market closed. [code]
- Neither has order code. Never run against Upstox. [said]

## Dress rehearsal, 16 Dec (made-up day)
- All 70 bars matched with a good network. Late messages or a fast Mac clock spoiled bars until the wait became 15 s. See [Live price connection](Live%20price%20connection.md).
- A dropped connection loses one bar.
- "Clean" means no bar missing, not that prices are right.
