# A batch of ideas, written before any of them was run

**29 December 2026, Half B. A first look on past prices. Nothing here is agreed, judged or shown to make money.**

All buy only. NIFTY 50 shares. ADR means the average daily range (high minus low) of the last 20 days.
Costs: Upstox charges plus 0.05% slippage on each buy and sell. Order size: the smaller of 20,000 rupees and what
keeps the loss at the stop to 250 rupees. At most 5 shares at once. One value for each setting.

## Same day (5-minute bars). Look at 2022, then check on 2023

| Name | Rule | Stop / target |
|---|---|---|
| gap_down_bounce | Opens 1% or more below yesterday's close. Buy at 09:20 | 0.5 ADR / 1 ADR |
| gap_up_go | Opens 1% up, first 15 minutes end above the open. Buy at 09:30 | first 15-minute low / 2 times |
| opening_range | First close above the first 30 minutes' high, before 12:00 | first 30-minute low / none |
| vwap_pullback | Up 1% from the open, then dips to the day's average price and closes above it | 0.5 ADR / 1 ADR |
| fallen_alone | At 13:00 down 2% or more while the middle share is down under 0.5% | 0.5 ADR / none |
| noon_leaders | At 12:00 buy the 5 strongest since yesterday | 0.5 ADR / none |
| noon_losers | At 13:00 buy the 5 weakest since yesterday | 0.5 ADR / none |
| last_hour | At 14:00 buy the 5 strongest, if up 1% or more | 0.5 ADR / none |
| yesterday_high | First close above yesterday's high, before 14:00 | 0.5 ADR / 1 ADR |
| trend_day | At 10:15 above yesterday's high and the day's average price, with 1.5 times usual volume | 0.5 ADR / none |
| breakout_filtered | The old breakout, only when most shares are up, on 2 times usual volume, no target | 1.5 candle ranges / none |
| first_hour_wide | Strong first hour, only when most shares are up, wide stop, no target | 1 ADR / none |

All sell at 15:00 at the latest. A pass: average after costs above zero in **both** 2022 and 2023, at least 100
trades, and better than at least 19 of 20 random-day runs with the same exits.

## Several days (daily prices). Look at 2016 to 2021, then check on 2022 and 2023

| Name | Rule | Stop / target / sell |
|---|---|---|
| month_leaders | Weekly, buy the biggest risers of the last 20 days | 1.5 ADR / 2 times / day 5 |
| dip_in_rise | 3 falling closes after a 20-day rise | 1.5 ADR / 2 times / day 5 |
| short_dip | Above the 100-day average and 2-day RSI under 10 | 2 ADR / none / first close above 5-day average, day 5 |
| new_high | Close is the highest of 20 days | 1.5 ADR / none / day 10 |
| big_fall | A day down 4% or more | 2 ADR / none / day 5 |

## Buy and hold for weeks (no stop, so the plan would not allow them; for comparison)

| Name | Rule |
|---|---|
| hold_all | Hold every member equally. The line everything else has to beat |
| six_month_winners | Monthly, hold the 10 that rose most over 6 months |
| calm_shares | Monthly, hold the 10 whose price moved least |
| trend_filter | Hold every member only while their average is above its own 100-day average, else cash |

A pass for the several-day ideas: after costs above zero on 2016 to 2021 and on 2022 to 2023, and better than
random-day runs on 2022 to 2023.

## Limits of this look

- 21 ideas are tried. One can easily look good by luck, so a pass is only a reason to test further on new days.
- 2016 to 2021 uses the members of January 2022, who are the ones that did well enough to be in the list. Results
  there look better than they were. Compare with hold_all, which has the same advantage.
- Dividends are left out. A trade spanning an overnight move of 20% or more is skipped.

## Results (run once, 29 December 2026)

**All 17 trading ideas failed. Every one lost money after costs**, in every period it was run on.

- Same day (12): before costs a trade made between -0.09% and +0.22%. Costs were about 0.37%. The yearly loss on
  1,00,000 rupees was between 11% and 88%.
- Several days (5): before costs -0.16% to +0.24% a trade. At the risk limit the orders are small, so the flat charges
  made costs 1.2% to 2.8%. The yearly loss was between 9% and 19%. This includes both ideas in pull request 58.
- Some picked shares better than random days did (breakout_filtered, first_hour_wide, last_hour), but by far less
  than the costs.

Holding, for comparison (yearly change of equal weight members; no dividends, no tax, cash earns nothing):

| | 2016 to 2021 | 2022 to 2023 | Worst fall, month ends |
|---|---|---|---|
| hold_all | +19.0% | +17.2% | -30% / -10% |
| trend_filter | +16.4% | +12.9% | -9% / -7% |
| six_month_winners | +21.7% | -1.8% | -25% / -25% |
| calm_shares | +14.5% | +7.5% | -22% / -13% |

**A check of trend_filter** (done after seeing the result): with averages of 20, 50, 100, 150 and 200 days, and with
or without a day's delay, it made money in 2017 to 2021 and in 2022 to 2023, and fell less than holding did. It
**earned less than simply holding** in every one of those versions. It had months down about half the time.
Run it with `tools/check_trend_filter.py`.

Falls measured day by day are deeper than the month-end ones in the table. With 100 days: holding fell 39% and
trend_filter 12% to 14% (2017 to 2021); holding fell 17% and trend_filter 11% to 15% (2022 to 2023).

2016 to 2021 flatters all these numbers, because the shares were picked knowing they were members in 2022.
