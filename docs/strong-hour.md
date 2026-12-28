# Strategy idea: strong first hour

**Status: FAILED its try on 2022 and 2023 (29 December 2026). Not to be taken further as it is.**
Half A agreed to the try (pull request 56).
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

## Pass checks for the 2022 and 2023 try (written before the first run, 29 December 2026)

The six checks of `docs/history-test-rules.md`, unchanged, on 2022 and 2023 only. All six must pass:

1. At least 200 trades.
2. Average above 0 R after costs, at 0.05% slippage.
3. Low end of the 95% range above 0 R.
4. Better than at least 19 of 20 random-buying runs.
5. Both 2022 and 2023 above 0 R.
6. Average still above 0 R at 0.10% slippage.

A random buy is the same share at 10:15 on a random day, with the same stop distance (as a share of the price), the
same target and the same time limit as the real trade it copies. Using the random day's own low would often give a
tiny stop and a huge cost in R, which would make this idea look better than it is.

One run. Passing only means the idea is worth judging on market days after 26 December 2026. It is not proof.

Run with `tools/try_strong_hour.py`.

## Result (29 December 2026, one run)

3 January 2022 to 29 December 2023, on Half B's computer. The judged years were not read. Only summary numbers are here.

| | |
|---|---|
| Trades | 1155 |
| Average after costs, 0.05% slippage | -0.22 R |
| Low end of the 95% range | -0.26 R |
| Average at 0.10% slippage | -0.28 R |
| Random buying with the same exits, 20 runs | -0.23 R; the idea was better than 13 |
| By year | 2022: -0.21 R (622 trades); 2023: -0.23 R (533) |

Passed: at least 200 trades. Failed: the other five checks.

**Our reading (an estimate, not part of the checks):** worked back from the two slippage runs, costs were about 0.21 R a
trade, so before costs the rule was about break-even, and it was hardly different from buying at random.
