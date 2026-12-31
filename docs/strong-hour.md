# Strategy idea: strong first hour

**Status: FAILED its trial on 2022 and 2023 (29 December 2026). The rule stops here. See the result at the bottom.**
Drafted by Half B on 28 December 2026; Half A agreed to try it the same day.
Written before any result, as `docs/strategy-recipe.md` asks. Code: `tools/strong_hour.py`.

| | |
|---|---|
| Name | `strong_first_hour` |
| Why it should work (a guess) | A large buyer fills an order over hours, so a share with a strong first hour may go on rising. |
| Fixed logic | At 10:15, buy a share that is up at least 1% from the open and in the top quarter of the hour's range. Stop at the hour's low, target 2 times the stop distance, sell by 14:45. |
| Settings | 1 hour, 1% rise, top quarter. One value each. |
| Tries | 1 |
| When not to trade it | A bar missing in the first hour. |

## Why this shape

- The stop is at least about 0.74% below the buy, so the 0.37% cost of a trade is at most about 0.5 R.
  The failed breakout paid about 0.7 R.
- It stays same-day, as the plan says.
- Lower cost does not make it right more often. Buying after a rise can lose on a sudden turn.
- It is close to `momentum` in `tools/idea_scan.py`.

## Before it is judged

1. Half A and Half B both agree to try it.
2. Try it on 2022 and 2023 only, through `tools/research_data.py`. It must clearly beat its costs.
3. The random-buying comparison must use this idea's stop, target and time limit, not the breakout's.
4. Judge it only on market days after 26 December 2026.

## The trial on 2022 and 2023: what counts as a pass

Agreed to be tried by Half A on 28 December 2026. **Written before the first run on real prices.** One version, no
setting changed, run through `tools/try_strong_hour.py`. All of these must be true, with the costs of the history test:

1. At least 200 trades.
2. Average result above 0 R after costs.
3. The low end of the 95% range is also above 0 R.
4. Better than at least 19 of 20 runs of random buying. A random buy is made at 10:15, on the same share, on a
   random day, with **the same stop distance in percent** as the real trade, the same target (2 times the stop)
   and the same time limit. So only the choice of day differs.
5. Both 2022 and 2023 are positive.
6. Still above 0 R with slippage at 0.10%.

Also shown, but not part of the verdict: random buying with its stop at that day's own first-hour low. Such stops
can be very narrow, where costs are huge in R, so it is an easier thing to beat.

A pass here proves nothing by itself. It only earns a talk between Half A and Half B about judging the rule on
market days after 26 December 2026. A fail means the rule stops here: no other settings are tried.

## Result (run once, 29 December 2026)

3 January 2022 to 29 December 2023, 491 market days. **Failed 5 of the 6 checks.**

| | |
|---|---|
| Trades | 1155 |
| Average after costs | -0.22 R (low end of the 95% range -0.26 R) |
| At 0.10% slippage | -0.28 R |
| 2022 / 2023 | -0.21 R / -0.23 R |
| How trades ended | 99 at the stop, 7 at the target, 1049 at the time limit |
| Random buying, same stop distance | -0.23 R on average; the rule beat 13 of 20 runs (19 needed) |
| Random buying, stop at its own hour's low | -1.64 R on average; the rule beat 20 of 20 (not part of the verdict) |

- Waiting for a strong first hour did about the same as buying on a random day.
- The target of 2 times the stop was reached 7 times in 1155, so nearly every trade was simply sold at 14:45.
- Passed only the trade count. No other settings are tried.
