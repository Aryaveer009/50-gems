# History tester

Owner: Half A
Source files: src/gems/history_test.py, tests/test_history_test.py, docs/history-test-rules.md
Last checked: 2026-12-22 (Half A)

First written by Half B from reading Half A's files; corrected by Half A on 18 December 2026.

Replays past 5-minute bars through the **real** strategy, risk engine and order handling, as the [History test rules](../shared/History%20test%20rules.md) describe. It downloads nothing. [code] It ran once on real prices on 26 December 2026 and the strategy failed (docs/history-test-result.md). The download is `download_history.py`; the one real run is `run_history_test.py` (pull request 35). [docs]

- `Costs` has no defaults on purpose. Brokerage (percent, with a cap), GST on brokerage, buy and sell taxes and fees, slippage. `upstox_intraday_costs(slippage)` fills them from the Upstox charges page read on 16 December 2026: 0.1% or 20 rupees brokerage, 0.0069% on buys, 0.0289% on sells. Today's rates are used for every year. Read the page again on the day of the run. [code]
- `run_day` and `run` play each day with a fresh 1,00,000 rupee account. The first day only ranks shares for the second. If several ideas come at once, the share with the most money traded the day before goes first. [code]
- `Result` per trade: day, symbol, time asked, R (profit after costs in units of the amount risked), exit reason. [code]
- `random_buying_runs`: 20 runs by default, same shares and times of day on random days, same exits. Gives one average R per run. [code]
- `low_end`: low end of the 95% range, by resampling whole days (2000 samples). [code]
- `verdict`: the six pass rules (at least 200 trades; average above 0 R; low end above 0 R; better than at least 19 of the 20 random runs; at least 2 years positive; average above 0 R at 0.10% slippage). All must hold. [code]
- On 750 made-up days of random prices it averaged -0.016 R before costs (standard error 0.018). Not a result about any real share. [docs]
- Days with missing bars: a share missing any bar from 09:15 to the one starting 15:00 (70 bars) is left out for that day. The 2022 days have 75 bars, 2026 days 77. [docs]
- The run is judged once on 1 January 2024 to 30 November 2026, slippage 0.05% (must also stay positive at 0.10%). No rule or setting change after the data is fetched. [docs]
- Tests: 20 in `tests/test_history_test.py`, 17 more for the run command.
