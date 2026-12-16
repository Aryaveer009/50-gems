# Collection report

Owner: Half B
Source files: src/gems/collection_report.py, tests/test_collection_report.py
Last checked: 2026-12-16

Says which days of collected prices are complete, for Gate 1's "10 clean days". [code]
- Run: `python3.11 src/gems/collection_report.py SHARE1 SHARE2 ...` (reads `data/prices.db`). Counts clean weekdays out of the 10 needed. [code]
- **Clean:** every share has every bar from 09:15 through the bar that starts at 15:00 (70 bars). [code]
- It cannot tell whether a saved bar itself missed some prices. [docs]
- Open: whether the 10 days must be in a row (today they need not be). [docs]
- 6 tests. 11 of 11 rule-breaks caught. [docs]
