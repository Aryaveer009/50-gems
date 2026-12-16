# Live session

Owner: Half B
Source files: src/gems/live.py, tests/test_live.py
Last checked: 2026-12-16

`PracticeSession`: prices in, bars saved, strategy asked, orders looked after. [code]
- `on_tick` for each price; `on_time` about once a second so bars finish and time limits act even when no price arrives. [code]
- Orders first, so a stop is not kept waiting while the strategy thinks. [code]
- A price is passed to the orders only if it is the newest price for that share and is fresh. A late price is not the current price (bug found by Half A, fixed in pull request 12). [code] [docs]
- Bars that start before 09:15 are skipped. [code]
- A strategy idea goes to [Execution](Execution.md) with the fresh flag. [code]
- 10 tests, made-up prices only.
