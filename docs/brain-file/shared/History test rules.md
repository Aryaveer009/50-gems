# History test rules

Owner: both (approval needed from both)
Source files: docs/history-test-rules.md
Last checked: 2026-12-16

**Status: APPROVED by both halves, merged into `main` on 2026-12-16** (pull request 15). Half A signed 15 Dec, Half B (Virinchi8) signed 16 Dec. [docs]
**Still blank, must be written in before any run:** the commit ID (section 2) and the real charges (section 5). [docs] Charges: Charges request for Half A (Half A confirmed them and will add them). No history has been downloaded. [Open questions](Open%20questions.md)

- **Changed 25 December:** the breakout is read on 15-minute candles (proposed by Half B, approved by Half A, before any download). The commit ID is `db321e0`.
- **Question:** does 50 GEMS, exactly as coded, make money after costs on Indian shares it has never seen?
- **Tested:** the code at one saved version (the commit ID is still blank: UNKNOWN), the breakout strategy, agents and risk limits from `config`. The "minimum expected gain" check is switched off, because this test measures the gain. Each day starts a fresh 1,00,000 rupee account.
- **Shares and dates:** NIFTY 50 members as they were on each date. 5-minute bars adjusted for splits and bonuses. Learning only: 2022 and 2023. Judged: 1 Jan 2024 to 30 Nov 2026. The code may only use what was known at that moment.
- **Fills:** a buy only if the next bar opens at or below our price; sell at target, stop or at 15:00; if one bar touches both stop and target count the stop; if price jumps past the stop sell at the worse price; everything sold by 15:00.
- **Costs:** all broker charges and taxes, to be checked against the broker's page and written in before the run (UNKNOWN today). Slippage 0.05% each way, also shown at 0.10%.
- **Pass (all six):** at least 200 trades; average above 0 R after costs; low end of the 95% range above 0 R; better than at least 19 of 20 runs of random buying (changed 22 December, before any data was fetched); at least 2 of the 3 judged years positive; average still above 0 R at 0.10% slippage (added 23 December, before any data was fetched).
- **Judged once.** Check data gaps first. If it fails: stop, no new versions on those dates, real money stays off. If it passes it only earns practice trading.
- Added by Half A in pull request 15 [docs]: a share missing any 5-minute bar between 09:15 and 15:05 is left out for that day, and the count is reported.

See [History tester](../half-a/History%20tester.md).
