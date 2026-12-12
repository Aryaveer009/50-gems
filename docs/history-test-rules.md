# 50 GEMS: history test rules on Indian prices (Gate 1)

**Status: DRAFT, not approved.** Written 12 December 2026, before any code exists. It is for stage 2.
Do not download the 5-minute history until this is approved.

**Already seen:** while checking the NSE tools, one month of RELIANCE daily prices
(12 November to 11 December 2026) and one live quote were fetched. No rule was tested on them.

## 1. The question

Does 50 GEMS, exactly as coded, make money after costs on Indian shares it has never been tested on?

## 2. What is tested

- The code at one saved version. Write its commit ID here before fetching: `________`
- The strategies that are built and listed here before fetching: `________`
- The agents and risk limits as set in `config` at that version.
- No rule, setting or limit changes after the data is fetched.

## 3. Shares and dates

- **Shares:** NIFTY 50 members **as they were on each date**, not today's list.
- **Prices:** 5-minute bars, adjusted for splits and bonuses.
- **Learning only:** 2022 and 2023.
- **Judged:** 1 January 2024 to 30 November 2026.
- At every moment the code may use only what was known at that moment.

## 4. How a trade is filled

- Buy at the next bar's opening price after the signal, plus slippage.
- If one bar touches both the stop and the target, count the stop.
- If price jumps past the stop, sell at the worse price.
- Everything is sold by 15:00 India time.
- The 60-second cancel of unfilled buys cannot be seen in 5-minute bars. Say so in the report.

## 5. Costs

- All broker charges and taxes, checked against the broker's own charges page and written here before the run.
- Slippage: 0.05% on each buy and sell. Also show the result at 0.10%.

## 6. Pass or fail

R is the amount risked on a trade. **All** of these must be true:

1. At least 200 trades.
2. Average result per trade is above 0 R after costs.
3. The low end of the 95% range is also above 0 R (ranges worked out by resampling whole days).
4. It beats random buying of the same shares, at the same times of day, with the same exits.
5. At least 2 of the 3 judged years are positive.

Results for single strategies, agents or shares are shown for information only. One good part does not pass the test.

## 7. Judged once

- Check the data for gaps and wrong prices **before** looking at any result.
- Run once. A rerun is allowed only for a real bug, and the bug and both results are written down.
- **If it fails:** stop. No new versions on these dates. Real money stays off.
- **If it passes:** it only earns practice trading. It does not allow real money.

## Approval

- Half A: ________  date: ______
- Half B (has read it): ________  date: ______
