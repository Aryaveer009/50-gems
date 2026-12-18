# Half A overview

Owner: Half A (Aryaveer009)
Source files: src/gems/bars.py, trade_idea.py, strategies/breakout.py, history_test.py, docs/progress-A.md, docs/breakout.md, docs/trade-idea.md, docs/history-test-rules.md
Last checked: 2026-12-18 (Half A)

First written by Half B from reading Half A's files; corrected by Half A on 18 December 2026.

Half A is "the brain": it makes trade ideas and tests whether they make money. [docs]

| Part | Note | State |
|---|---|---|
| Price bar format | [Bars code](Bars%20code.md) | Done, with tests [code] |
| Trade idea format | [Trade idea code](Trade%20idea%20code.md), [Trade idea format](../shared/Trade%20idea%20format.md) | Done; Half B approval UNKNOWN |
| One strategy: breakout | [Breakout strategy](Breakout%20strategy.md) | Done on made-up prices; never tested on real ones |
| History tester | [History tester](History%20tester.md) | Written, real Upstox charges in the code; run only on made-up prices |
| Upstox price loader | `src/gems/upstox_prices.py` (pull request 20) | Refuses redirects, needs 70 bars a day, checks the key file's permissions. A real probe of 5 requests worked (nothing saved) |
| Download command | `src/gems/download_history.py` (pull request 31, merged) | Refuses to run until the commit ID in the rules is filled in. The real 2022 to 2026 download has not been run |
| NIFTY 50 lists | `config/nifty50/` (pull request 34, open) | Members on each date, Upstox codes. Start list for 1 January 2022 is cross-checked, not official |
| Run command | `src/gems/run_history_test.py` (pull request 35, open) | `check` then `run`, once. Tested on made-up prices only |
| Agents | `docs/agents-design.md` (pull request 33, open) | Design only. Cap of 5, start with one analyst. Nothing built |
| History test rules | [History test rules](../shared/History%20test%20rules.md) | Approved by both, merged |

Half A's own diary: [the progress notes](../../progress-B.md) (entries labelled "Half A"). 

## What is still missing [docs]
- Both pull requests 34 and 35 merged, then the commit ID written in the rules (docs only), then the real download and the one run.
- Half B to check the 1 January 2022 member list and the sector file.
- A rule for jumps on company-event days (Tata Motors, October 2025): written once the data check is read, before the run.
- Whether the Tata Motors split of October 2025 is adjusted in Upstox: not known, deliberately not looked at.
- Agents: nothing built. They start only after Gate 1.
- The charges page must be read again on the day of the run.
