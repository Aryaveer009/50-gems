# Strategy 1: breakout

Code: `src/gems/strategies/breakout.py`. Demo on made-up prices: `python3.11 tools/demo_breakout.py`.
**The 15-minute version failed the history test on 26 December 2026: it lost money after costs
(`docs/history-test-result.md`). The 5-minute version has not been run on the history.**

## The 15-minute version (used by the history test, approved 25 December)

Code: `src/gems/strategies/breakout_15m.py`. Three 5-minute bars make one 15-minute candle. A candle has just
ended and its close is above the highest price of the 4 candles before it (one hour), for the first time. The stop
is 1.5 times the average range of those candles, the target twice that. The first possible idea is at 10:45. A
trade ends at its stop, its target or 15:00.

Longer candles move further, so costs are a smaller part of the risk. It also means fewer signals, and a target
that is reached less often before 15:00. The sections below describe the 5-minute version, which the practice
screen and `live.py` still use.

## When it suggests a buy

A 5-minute bar has just ended and:

1. Its closing price is above the highest price of the 12 bars before it (one hour).
2. The bar before it had not already broken out. Only the first one counts.
3. All 14 bars it looks at are from the same day with none missing.
4. It is before 15:00 India time.

The first possible idea is at 10:25, if trading opens at 9:15.

## What it suggests

| | |
|---|---|
| Buy | The closing price of that bar |
| Stop | 1.5 times the average bar range of those 12 bars below the buy price |
| Target | Twice the stop distance above the buy price |
| Time limit | 90 minutes, never past 15:00 |

Stop and target are rounded to 0.05 rupees.

It gives no expected gain, so the risk engine will block its ideas until something can
work that out honestly.

## Choices to settle before the history test

- 12 bars is our choice. It has not been compared with anything, and must not be tuned on test data.
- It can still suggest a buy at 14:55. Should there be an earlier last buying time?
- The price step of 0.05 is assumed. Check the real step for each share with the broker.
