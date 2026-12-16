# Half A overview

Owner: Half A (Aryaveer009)
Source files: src/gems/bars.py, trade_idea.py, strategies/breakout.py, history_test.py, docs/progress-A.md, docs/breakout.md, docs/trade-idea.md, docs/history-test-rules.md
Last checked: 2026-12-16

Written by Half B from reading Half A's files. Half A should check it.

Half A is "the brain": it makes trade ideas and tests whether they make money. [docs]

| Part | Note | State |
|---|---|---|
| Price bar format | [Bars code](Bars%20code.md) | Done, with tests [code] |
| Trade idea format | [Trade idea code](Trade%20idea%20code.md), [Trade idea format](../shared/Trade%20idea%20format.md) | Done; Half B approval UNKNOWN |
| One strategy: breakout | [Breakout strategy](Breakout%20strategy.md) | Done on made-up prices; never tested on real ones |
| History tester | [History tester](History%20tester.md) | Written, run only on made-up prices |
| Upstox price loader | `src/gems/upstox_prices.py` (merged in pull request 20) | Made-up data only. Refuses redirects, needs 70 bars a day, checks the key file's permissions. No command runs it yet |
| History test rules | [History test rules](../shared/History%20test%20rules.md) | Approved by both, merged |

Half A's own diary: [the progress notes](../../progress-B.md) (entries labelled "Half A"). 

## What Half A has said is still missing [docs]
- A command that runs the download (the loader is merged, pull request 20), then a fresh database per download.
- Real charge rates in the code and rules (said to be next).
- What to do with days that have missing bars (today the tester stops). Pull request 15 adds a rule: leave that share out for the day.
- Past NIFTY 50 lists and sectors.
- A 5-minute price source: needs a broker account. Upstox is the choice because Fyers' terms rule out paper trading.
