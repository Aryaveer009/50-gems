# Two slower ideas: month leaders, and a dip in a rising share

**Status: both ideas failed a first look later on 29 December 2026 (`docs/idea-batch.md`). Half B ran it before Half A
had answered. Not agreed. Not shown to make money.** The rest of this page is as written before the run.
Written before any result, as `docs/strategy-recipe.md` asks. Both hold shares for days, which the plan does not allow
today.

## Why look at slower ideas

In `docs/move-study.md` the typical price move grows with the time a share is held, while the cost of a trade stays
much the same. A longer hold leaves more room to cover the cost.

## Shared by both

- Shares: NIFTY 50 members on each date. Buy only.
- A day is one market day, built from 5-minute bars: its high, its low, and its price at 15:00 (the "close").
- Decide after a day is over, from finished days only.
- Buy on the next market day at the price at 09:20, plus slippage.
- Stop: 1.5 times the average daily range (high minus low) of the last 20 days, below the buy.
- Target: 2 times the stop distance, above the buy.
- Sell at the stop, at the target, or at 15:00 on the 5th market day held (the buy day is day 1).
- If a day opens past the stop or the target, sell at that opening price. If one bar touches both, count the stop.
- At most 5 shares held at once, never the same share twice, and the size and sector limits in `config/risk.yaml`.
- Do not trade a share if a day is missing in the days the rule looks at, or its price changed more than 20% overnight
  in that time (a split that was not adjusted can look like a crash).

## Idea 1: month leaders

| | |
|---|---|
| Name | `month_leaders` |
| Why it should work (a guess) | Large buyers take weeks to build a holding, so recent winners may go on for some days. The other side is people who sell a winner early to keep the gain. |
| Fixed logic | After the last market day of a week, rank the shares by the change in their close over the last 20 days. Buy the highest ones that rose, up to the free places. |
| Settings | Look back 20 days, hold 5 days. One value each. |
| Tries | 1 |
| When not to trade it | As above. |

## Idea 2: dip in a rising share

| | |
|---|---|
| Name | `dip_in_rise` |
| Why it should work (a guess) | After a rise, some holders take their gain over a few days. Buyers who missed the rise may then step in. The other side is the people selling the dip. |
| Fixed logic | A share closed lower 3 days in a row, and before those 3 days its close was higher than 20 days earlier. Buy it. If more shares qualify than there are free places, take those that rose most first. |
| Settings | 3 falling days, look back 20 days, hold 5 days. One value each. |
| Tries | 1 |
| When not to trade it | As above. |

## The cost sum is harder than the study's table

The study worked with a 20,000 rupee order. Our risk limit (0.25% of 1,00,000, so 250 rupees) makes the order smaller
when the stop is further away, and the flat 20 rupee charges then weigh more. Worked from the study's charges and its
average 5-day move of 2.74%. This is a sum, not a test.

| Stop below the buy | Order (rupees) | Cost to buy and sell | Must be right, out of 10 |
|---|---|---|---|
| 1.25% | 20,000 | 0.68% | 6.2 |
| 2.0% | 12,500 | 0.89% | 6.6 |
| 2.7% | 9,300 | 1.09% | 7.0 |
| 3.5% | 7,100 | 1.31% | 7.4 |

How wide these ideas' stops really are has not been measured. If it is near 2.7%, they must be right about 7 times in
10, which is very hard. Real stops and targets change the sum, so it is a rough guide.

## What would have to change first (needs both of us)

- `docs/plan.md`: it says same day only.
- `config/risk.yaml`: `longest_idea_minutes` and `sell_everything_at`.
- `src/`: the history tester starts a fresh account every day, and practice trading sells everything by 15:00. Both
  would have to carry shares overnight, with Upstox's overnight charges.
- Risk: a price can jump past a stop while the market is shut, so a loss can be larger than planned. The daily loss
  stop and the fall-from-peak limit must count shares still held.

## Before either is judged

1. Both agree to try them, and to allow holding overnight in research.
2. Measure the stop widths on 2022 and 2023 and do the cost sum again. Drop an idea that cannot pay its costs.
3. Write down the pass checks before the first run.
4. Try them on 2022 and 2023 only, through `tools/research_data.py`. Compare each with random buying that uses the same
   exits, and with simply holding the shares.
5. Judge them only on market days after 26 December 2026. With at most 5 places and holds of up to 5 days, 200 trades
   would take many months.
