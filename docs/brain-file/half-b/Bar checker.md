# Bar checker

Owner: Half B
Source files: src/gems/bar_check.py, tests/test_bar_check.py (pull request 23, open)
Last checked: 2026-12-16

Compares today's collected bars with Upstox's own 5-minute candles. [code]
- Open, high, low, close. Names what is missing, extra or different. Volume is not compared. [code]
- Today only, so it never touches the judged history. Saves nothing. [code]
- Run: `.venv/bin/python src/gems/bar_check.py "NAME=NSE_EQ|CODE" ...`
- Not yet run against Upstox.

See [Live price connection](Live%20price%20connection.md).
