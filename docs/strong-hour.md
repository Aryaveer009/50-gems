# Strategy idea: strong first hour

**Status: draft by Half B, 28 December 2026. Not agreed by Half A. Not tested on real prices. Not shown to make money.**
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
