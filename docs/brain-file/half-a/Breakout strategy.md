# Breakout strategy

Owner: Half A
Source files: src/gems/strategies/breakout.py, docs/breakout.md, tests/test_breakout.py
Last checked: 2026-12-16

Written by Half B from reading Half A's files. Half A should check it.

**It only suggests. It never decides how many shares and never places an order. The 15-minute version failed the history test on 26 December 2026 (docs/history-test-result.md). Nothing shows it makes money.** [docs]

**Since 25 December the history test uses the 15-minute version, `strategies/breakout_15m.py` (see docs/breakout.md). What follows is the 5-minute version, still used by the practice screen and `live.py`.**

## When it suggests a buy [code] [docs]
A 5-minute bar has just ended, and:
1. Its close is above the highest price of the 12 bars before it (one hour).
2. The bar before it had not already broken out (only the first one counts).
3. All 14 bars it looks at are from the same day with none missing (otherwise: no idea).
4. It is before 15:00 India time.
The first possible idea is at 10:25 if trading opens at 09:15.

## What it suggests
- Buy: the close of that bar.
- Stop: 1.5 times the average bar range of those 12 bars below the buy price.
- Target: twice the stop distance above the buy price.
- Time limit: 90 minutes, never past 15:00.
- Stop and target are rounded to 0.05 rupees. It gives no expected gain, so the risk engine blocks its ideas unless a made-up one is supplied (the practice screen labels it made up).

## Settled values, fixed before any real price is tested [code]
`LOOKBACK = 12`, stop 1.5 ranges, target 2 stop distances, 90 minutes, 15:00. Changing them later spoils the history test. 12 bars is a choice, not compared with anything, and must not be tuned on test data. [docs]

## Open [docs]
- It can still suggest a buy at 14:55. Should there be an earlier last buying time?
- The 0.05 step is assumed. Check the real step per share with the broker.
- It holds its own 90 minutes and 15:00; a test fails if they differ from [Risk limits](../shared/Risk%20limits.md).

`idea_from` is shared with the [History tester](History%20tester.md) so random buying exits the same way. [code]
Tests: 14 in `tests/test_breakout.py`.
