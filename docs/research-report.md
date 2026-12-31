# Do simple buy rules survive costs on NIFTY 50 shares?

A study from the 50 GEMS project, 29 December 2026. Practice money only. **Short answer: none of ours did, and
none of the holding rules that made money can be told apart from the market and luck.**

## Question

Can simple, fully written-down buy rules earn more than their costs, and more than just holding, on large Indian
shares?

## Method

1. **Written down first.** Each rule, its settings and its pass mark were recorded before it was run
   (`docs/history-test-rules.md`, `docs/idea-batch.md`, `docs/steady-batch.md`, `docs/strategy_registry.md`).
2. **Real costs.** Upstox charges, taxes and 0.05% slippage on every buy and sell.
3. **Point-in-time members** of the NIFTY 50 from 2022 (`config/nifty50/members.txt`).
4. **Split samples.** Choose on one period, check on another.
5. **Random controls.** Each trading rule is compared with 20 runs of random days using the same exits.
6. **The same trading code** for the main history test as for live practice: risk engine, stops and fills.
7. **Counting tries.** 61 versions are written down, and the last check below allows for that.

## Results

### The one formal test: a 15-minute breakout, 2024 to 2026

4,028 trades, **-0.75 R** a trade after costs, worse than all 20 random-buying runs. Failed 5 of 6 pass rules
(`docs/history-test-result.md`). Run once, never retuned.

### Trading ideas, 2016 to 2023

One more draft rule (`strong_first_hour`: -0.22 R, no better than random) and 17 others (`docs/idea-batch.md`).
**All 17 lost money after costs.** Before costs a trade made between -0.16% and +0.24%. A same-day round trip cost
about 0.37%, and a several-day one 1.2% to 2.8% at the small order sizes the risk limit allows. A few rules picked
better than random, by far less than the costs.

### Holding rules, 2017 to 2023

Daily returns, cash earns nothing, falls measured day by day. `tools/quant_checks.py`.

| Rule | Sharpe | Beta to holding | Alpha a year (t) | 95% range, Sharpe minus holding | Deflated Sharpe of alpha |
|---|---|---|---|---|---|
| Hold every member | 1.13 | 1.00 | - | - | - |
| Half held, half cash | 1.13 | 0.50 | +0.0% (0.0) | 0.00 to 0.00 | - |
| 100-day trend filter | 1.23 | 0.43 | +5.6% (1.7) | -0.65 to +0.92 | 58% |
| Three-average trend vote | 1.33 | 0.44 | +5.9% (2.0) | -0.49 to +0.93 | 68% |
| Size by recent swing | 1.29 | 0.56 | +3.0% (1.7) | -0.22 to +0.50 | 56% |
| Trend vote and swing size | 1.26 | 0.33 | +4.4% (1.8) | -0.62 to +0.91 | 61% |
| 10 calmest, trend filter | 0.80 | 0.28 | +2.3% (0.7) | -1.31 to +0.59 | 21% |
| 10 recent winners, trend filter | 0.51 | 0.47 | -1.7% (-0.4) | -1.52 to +0.24 | 3% |

How to read it:

- **Every range for the Sharpe gap includes zero.** No rule is shown to be better than holding.
- **The usual bar for the deflated Sharpe is 95%.** None reaches 70%.
- The trend and swing rules **do** make falls smaller, mostly by holding less (beta 0.3 to 0.6).
- Alpha is weaker in 2022 to 2023 than in 2017 to 2021 for every one of them.

`Size by recent swing` met its written pass mark (more return for each 1% of worst fall than holding, in both
periods). The checks above say that pass is **not** evidence of skill.

## Limits

- 2016 to 2021 uses the members of January 2022, so companies that dropped out earlier are missing. All levels for
  those years are too high, holding included.
- No dividends, no income tax, no interest on cash.
- Daily results assume a change is made at the next day's close.
- Upstox's prices are taken as given, and trades across an overnight move of 20% or more are left out.
- Upstox prices are for private use and are not in this repository.

## What comes next

Proposed, not built yet: a **forward test** that writes each day's decision down before the outcome is known. Old
prices have now been looked at many times; new days have not. Practice trading of the 5-minute breakout starts on
30 December 2026, to check that live fills and costs match what the tester assumes. It is expected to lose.

## Run it again

```
.venv/bin/python tools/download_daily.py data/daily-2016-2021.db
.venv/bin/python tools/try_idea_batch.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db
.venv/bin/python tools/try_steady_batch.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db
.venv/bin/python tools/quant_checks.py data/history-YYYY-MM-DD.db data/daily-2016-2021.db
```

The 2022 and 2023 file comes from `src/gems/download_history.py`. Each person needs their own Upstox account.
