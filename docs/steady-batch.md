# A second batch, aimed at steadiness. Written before it was run

**29 December 2026, Half B. A first look on past prices. Nothing here is agreed or shown to make money.**

The first batch (`docs/idea-batch.md`) found no trading idea that paid its costs. Only holding made money. These
rules all start from holding and try to make it steadier. They were chosen after seeing those results.

Look at 2017 to 2021 (2016 is warm-up), then check on 2022 and 2023. A change decided at one day's close is made at
the next day's close. Cash earns nothing. No dividends or tax.

| Name | Rule |
|---|---|
| hold | Every member, equally, all the time |
| half | Half in the members, half in cash, all the time. The control: less money in means smaller falls |
| trend_100 | All in while the members' average is above its 100-day average, else cash |
| trend_vote | A third in for each of the 50, 100 and 200-day averages it is above |
| calm_size | Weekly: put in less when the last 20 days swung more (aim: 10% swing a year, never above all in) |
| vote_and_calm | trend_vote times calm_size |
| calm_ten | Monthly, the 10 calmest shares, only while the average is above its 100-day average |
| winners_ten | Monthly, the 10 best over 6 months, only while the average is above its 100-day average |

Costs: 0.15% of every rupee moved for the all-member rules (like an index fund); for the ten-share rules, Upstox
delivery charges on 10,000 rupee holdings.

**A pass, in both periods:** made money, and earned more for each 1% of worst fall than both `hold` and `half` did.

8 rules, one set of numbers each.

## Results (29 December 2026)

**One rule passed: `calm_size`.** It made money and earned more for each 1% of worst fall than `hold` and `half`.
It **earned less than `hold`** and did not have clearly more months up.

| | 2017 to 2021 | | 2022 to 2023 | |
|---|---|---|---|---|
| | a year | worst fall | a year | worst fall |
| hold | +20.5% | -39% | +17.3% | -17% |
| calm_size | +14.3% | -19% | +14.3% | -12% |
| trend_vote | +16.5% | -14% | +10.4% | -13% |

Months up with `calm_size`: 68% and 54% (`hold`: 67% and 62%). `trend_100`, `trend_vote` and `vote_and_calm` did well
in 2017 to 2021 and failed 2022 to 2023. `calm_ten` and `winners_ten` lost money in 2022 to 2023.

**Nearby settings** (done after seeing the result): aims of 8, 10, 12 and 15% with windows of 10, 20, 40 and 60
days. 11 of the 16 passed in both periods. The 60-day window failed 2017 to 2021. The margin in 2022 to 2023 is
small for the chosen setting (1.16 against 1.04), so this could still be luck.
Run it with `tools/check_calm_size.py`.
