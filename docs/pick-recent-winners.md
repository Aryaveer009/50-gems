# Does picking the recent winners work? Written before it was run

**29 December 2026, Half B. A first look on past prices. Practice only.**

The idea comes from a public video (`45YdRk-uNqE`, a trading bot on a practice crypto account): test a very large
number of rules, keep seven that did well lately and lose at different times, and run those. We test the picking,
on our own rules and shares. His market, fees and borrowing are not copied.

## The rule

- A **setup** is one of our 17 trading rules (`docs/idea-batch.md`) on one share. Each setup is tried on its own.
- On the first day of each month, using only trades already finished, a setup can be picked if it has at least 20
  past trades, made money after costs over the last 30 days and the last 90 days, and its past winnings are at
  least 1.2 times its past losses.
- Rank by money made after costs over the last 90 days. Take the best 7, at most one per share and two per rule.
- Trade those 7 for that month. Then pick again.

His "over 100 past trades" cannot be asked of one rule on one share here, so 20 is used. Borrowing is left out.

## What is measured

The average trade of the picked setups **in the 90 days they were picked on** against the average trade **in the month
after**, before and after costs. The same month is also traded by 7 setups picked at random, 1,000 times.

**The picking works** only if the month after is above zero after costs, and better than 95 in 100 random picks.

Same-day and several-day rules on 2022 and 2023; the several-day rules again on 2016 to 2021, where there are more
months. For several-day rules, trades of the last 14 days before a pick are not used, as they may not have finished.

## Result (29 December 2026)

Average trade after costs, in the 90 days a setup was picked on, then in the month after:

| Test | Trades after picking | Picked on | Month after | Random picks | Verdict |
|---|---|---|---|---|---|
| Same day, 2022-2023 | 57 | +0.55% | -0.53% | -0.37% | does not work |
| Several days, 2022-2023 | 3 | +1.11% | -3.31% | -1.39% | does not work (too few to say much) |
| Several days, 2016-2021 | 19 | +2.52% | +0.23% | -1.36% | passes the written mark |

**The one pass is too weak to use.** Looked at afterwards: 19 trades; the likely range is -1.69% to +2.14%;
without the single best trade the average is -0.26%; 2017 and 2018 lost money; nothing after 2020. 4 of 10 small
changes to the rule fail. The shares are those in the index in 2022, which flatters 2016-2021. And it is one pass
out of three tries.

**What it shows:** a setup that did well lately mostly did worse the month after. So a list of recent winners, as in
the video, looks better than what follows.
