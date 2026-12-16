# History tester

Owner: Half A
Source files: src/gems/history_test.py, tests/test_history_test.py, docs/history-test-rules.md
Last checked: 2026-12-16

Written by Half B from reading Half A's files. Half A should check it.

Replays past 5-minute bars through the **real** strategy, risk engine and order handling, as the [History test rules](../shared/History%20test%20rules.md) describe. It downloads nothing and has only been run on made-up prices. [code]

- `Costs` has no defaults on purpose. Each number must come from the broker's charges page. Brokerage (percent, with a cap), GST on brokerage, buy and sell taxes and fees, slippage. [code]
- `run_day` and `run` play each day with a fresh 1,00,000 rupee account. The first day only ranks shares for the second. If several ideas come at once, the share with the most money traded the day before goes first. [code]
- `Result` per trade: day, symbol, time asked, R (profit after costs in units of the amount risked), exit reason. [code]
- `random_buying`: 20 runs by default, same shares and times of day on random days, same exits. [code]
- `low_end`: low end of the 95% range, by resampling whole days (2000 samples). [code]
- `verdict`: the five pass rules (at least 200 trades; average above 0 R; low end above 0 R; better than random buying; at least 2 years positive). All must hold. [code]
- On 750 made-up days of random prices it averaged -0.016 R before costs (standard error 0.018). Not a result about any real share. [docs]
- Not built: loading Upstox prices, the real charge rates, and what to do with days with missing bars. [docs]
- Tests: 16 in `tests/test_history_test.py`.
