# History test result: Gate 1 FAILED (26 December 2026)

The 15-minute breakout lost money after costs on NIFTY 50 shares from 1 January 2024 to 30 November 2026.
Rules: `docs/history-test-rules.md`. Under section 7 we stop: no new versions on these dates, real money stays off.
It was practice money only.

## How it was run

- Once, on Half A's computer, on 26 December 2026 from about 13:27 to 16:26 India time. No rerun.
- Code at commit `db321e044a63e0e9b8088a0d55f808f20c23e083` (`src/` and `config/` unchanged).
- Prices downloaded from Upstox on 25 December. They stay on that computer and are not in git.
- Upstox's charges page was read again the same day and matched the code.
- Data checked before any result was looked at: 1,209 market days from 2022 to November 2026, none with fewer
  than 40 complete shares; 491 share-days left out for a missing bar (mostly Diwali evening sessions, two special
  Saturdays and 7 March 2022); two overnight price jumps (ONGC, March 2022, and Tata Motors, October 2025), which
  the rules keep. No new rule was added.

## The result, as the program wrote it

```text
History test result (Gate 1). Run once, on the rules in docs/history-test-rules.md.

Trades: 4028.  Average R after costs at 0.05% slippage: -0.7528
Low end of the 95% range: -0.8015
At 0.10% slippage: 4028 trades, average -0.9493 R
Random buying: average of the 20 runs -0.6925 R. Our strategy was better than 0 of them.
  PASS  at least 200 trades
  FAIL  average above 0 R
  FAIL  low end of 95% range above 0 R
  FAIL  better than at least 95% of random-buying runs
  FAIL  at least 2 years positive
  FAIL  average above 0 R at 0.10% slippage

Gate 1: FAILED. Stop. No new versions on these dates. Real money stays off.

For information only (one good part does not pass the test):
  2024: 1432 trades, average -0.7127 R
  2025: 1387 trades, average -0.8193 R
  2026: 1209 trades, average -0.7238 R

Limits to say out loud:
- A 5-minute bar cannot show what happens inside 60 seconds.
- The daily loss stop and the losses-in-a-row stop see results before costs.
- Today's broker charges are used for every year.
- HDFC Ltd has no history, so until 13 July 2023 the test had 49 members.
- Days with a missing bar leave that share out for the day (see the data check).
```

## Our reading (an estimate, not part of the test)

- Random buying also lost heavily (-0.69 R), so trading costs did most of the damage.
- Worked back from the runs at 0.05% and 0.10% slippage, 1 R was about 0.5% of an order, and buying and selling a
  20,000 rupee order costs about 0.37% of it, or about 0.7 R. Before costs the rule was then close to break-even.
- The rule did slightly worse than every one of the 20 random runs.

## What follows

- The breakout is not tried again in a new version on these dates. A second strategy is judged only on market days
  after 26 December 2026 (agreed by both before this result was seen; pull request 51).
- Stage 4 (the AI debate) and anything towards real money do not start (`docs/plan.md`, section 5).
- Still useful and worth keeping: the data download and check, the risk engine, order handling, records and the
  test program. Clean-day collection goes on.
