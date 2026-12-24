# Request to Half A: seven more strategy ideas

**Status: draft by Half B, 24 December 2026. Not part of the history test. Nothing has been tested and nothing is
shown to make money.** No file in `src/` or `config/` changes, so the freeze is not touched. The code is in
`tools/idea_scan.py`, only so we can see when each idea would have spoken up.

Written before any result, in the format of `docs/strategy-recipe.md`. All seven buy only and use only the same
day's bars (of one share, except `relative_strength`, which compares the watched shares), and leave a trade exactly as the breakout does (stop 1.5 times the average bar range,
target 2 times the stop, out within 90 minutes), so only the moment of buying differs. They need at least 13
bars, so nothing before 10:20. A missing bar stops an idea for that share for the rest of the day.

"Day's average price" below means the average price paid so far today, weighted by the number of shares traded.

## 1. Pullback to the average (`vwap_pullback`)

| | |
|---|---|
| Why it should work (a guess) | A big buyer filling a large order tends to buy near the day's average price, so a share that has been above it often finds buyers there. |
| Fixed logic | The 6 bars before closed above the day's average price. This bar is the first to touch it again, and closes above it and above its own open. |
| Settings | 6 bars. One value. |
| Tries | 1 |
| When not to trade it | Fewer than 13 bars, or a bar missing. |

## 2. Morning high with heavy trading (`morning_high`)

| | |
|---|---|
| Why it should work (a guess) | Passing the first hour's high with far more shares changing hands than usual suggests many buyers, not a few. |
| Fixed logic | The first close of the day above the highest price of the first hour, on at least 2 times the average volume of the 12 bars before. |
| Settings | 12 bars for the first hour, 2 times volume. One value each. |
| Tries | 1 |
| When not to trade it | A later close above the same high, or a bar missing. |

It is close to the breakout. If both mostly give the same trades, keep only one.

## 3. Bounce after a sharp drop (`dip_bounce`)

| | |
|---|---|
| Why it should work (a guess) | Hurried sellers can push a price too far. When they are done it comes part of the way back. |
| Fixed logic | The bar before went at least 2 average bar ranges below the day's average price, and this bar closes above that bar's high. |
| Settings | 2 ranges. One value. |
| Tries | 1 |
| When not to trade it | A bar missing. It buys against the fall, so it may lose badly on a day of real bad news. |

## 4. Momentum (`momentum`)

| | |
|---|---|
| Why it should work (a guess) | News spreads and large orders are filled slowly, so a strong rise may go on for a while. |
| Fixed logic | The first time today that the price has risen at least 3 average bar ranges over the last hour and is above the day's open. |
| Settings | 1 hour, 3 ranges. One value each. |
| Tries | 1 |
| When not to trade it | A bar missing. It buys after a rise, so a sudden turn hurts. |

It is close to the breakout. If both mostly give the same trades, keep only one.

## 5. Relative strength (`relative_strength`)

| | |
|---|---|
| Why it should work (a guess) | Money moving into a share shows as it doing better than the others, and that can carry on. |
| Fixed logic | The first time today (from 10:20) that the share is one of the 3 strongest of the watched shares since the open, and is up. |
| Settings | 3 strongest. One value. |
| Tries | 1 |
| When not to trade it | Fewer than 6 shares to compare, or a bar missing. |

The history test shows a strategy one share at a time, so this one would need a change to it.

## 6. Moving average crossing (`ma_cross`)

| | |
|---|---|
| Why it should work (a guess) | When the recent average price passes the longer one, a new rise may be starting. |
| Fixed logic | The first time today that the 9-bar exponential average of closing prices moves above the 21-bar one. |
| Settings | 9 and 21 bars, the usual pair. One value each. |
| Tries | 1 |
| When not to trade it | A bar missing. In a day with no direction the averages cross back and forth. |

Needs 22 bars, so nothing before 11:05.

## 7. Return from an unusual low (`zscore_reversion`)

| | |
|---|---|
| Why it should work (a guess) | A price far below its recent average for how much it usually moves may come part of the way back. |
| Fixed logic | The first time today that a bar closed more than 2 standard deviations below its 20-bar average, and the next bar closes back above that line. |
| Settings | 20 bars, 2 standard deviations. One value each. |
| Tries | 1 |
| When not to trade it | A bar missing, or bad news. There is no trend filter yet, so it can buy into a long fall. |

Needs 21 bars, so nothing before 11:00.

## What we ask Half A

1. Do not add these to the first history test. It tests the breakout alone, as agreed.
2. Try them on the learning years (2022 and 2023) only. Each is one more try, eight in all.
3. Before any of them is judged on 2024 to 2026, agree a harder pass rule, because more tries make a lucky result
   more likely. Practice trading on new days is the other fair check.
