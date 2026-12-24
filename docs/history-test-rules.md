# 50 GEMS: history test rules on Indian prices (Gate 1)

**Status: the 15-minute change of 24 December is proposed by Half B and NOT YET approved by Half A. Do not download until it is approved or undone.** The version before it was approved by Half A and Half B. Written 12 December 2026, last changed 23 December (rule 6 added to section 6, before any data was fetched;
on 22 December rule 4 was made stricter). It is for stage 2.
Do not download the 5-minute history until this is approved.

**Already seen:** while checking the NSE tools, one month of RELIANCE daily prices
(12 November to 11 December 2026) and one live quote were fetched. No rule was tested on them.
Those daily prices do overlap the last judged days (12 to 30 November 2026): daily prices, one share, no rule tested.
Before the 5-minute history download, a few small real checks of Upstox 5-minute prices were made, nothing
saved, no rule or result looked at. None covered 1 January 2024 to 30 November 2026:
- RELIANCE, 14 and 15 December 2026 (after the judged dates): to check the reply format.
- LTIM, ETERNAL, TATAMOTORS (TMPV) and HDFC Ltd, 3 and 4 January 2022: do renamed shares return old prices.
- TATASTEEL, 1 to 12 July 2022: is a split adjusted.

## 1. The question

Does 50 GEMS, exactly as coded, make money after costs on Indian shares it has never been tested on?

## 2. What is tested

- The code at one saved version. Write its commit ID here before fetching: `db321e044a63e0e9b8088a0d55f808f20c23e083`
- The strategies listed here before fetching: breakout on 15-minute candles (`docs/breakout.md`).
- Why 15 minutes (24 December, before any download): on Half B's saved days after the judged dates, buying and
  selling cost about 1.6 R a trade with 5-minute candles and 0.9 R with 15-minute ones. Practice versions of
  5-minute ideas were also run on those days. No 15-minute rule was run on any saved price before it was fixed.
- The agents and risk limits as set in `config` at that version.
- One check is switched off: the minimum expected gain. This test is what measures the gain.
- Each day starts a fresh practice account of 1,00,000 rupees, so the 8% stop cannot end the test early.
- No rule, setting or limit changes after the data is fetched.

## 3. Shares and dates

- **Shares:** NIFTY 50 members **as they were on each date**, not today's list. The lists are in
  `config/nifty50/`. A swap takes effect from the **open** of its EFFECTIVE date (NSE: "effective from 31 March
  2022 (close of 30 March 2022)"), so the old member counts up to the previous trading day's close.
- **HDFC Ltd** (a member until 12 July 2023) has no history at Upstox because it was delisted. It is not
  replaced by another share and nothing is made up. Until 13 July 2023 the test runs on the 49 other members, and
  the report says so. That is inside the learning years, so it does not touch the judged result.
- **Prices:** 5-minute bars, adjusted for splits and bonuses.
- **Learning only:** 2022 and 2023.
- **Judged:** 1 January 2024 to 30 November 2026.
- At every moment the code may use only what was known at that moment.

## 4. How a trade is filled

- A buy happens only if the next bar opens at or below our price. Otherwise it is cancelled.
- Ideas come from 15-minute candles built from the 5-minute bars. Buys and sales are checked on the 5-minute bars.
- Sold at the target, at the stop, or at 15:00. (An idea may last 270 minutes at most, but the first can only come
  at 10:45, so 15:00 always comes first.)
- If several ideas come at once, the share with the most money traded the day before goes first.
- If one bar touches both the stop and the target, count the stop.
- If price jumps past the stop, sell at the worse price.
- Everything is sold by 15:00 India time.
- A 5-minute bar cannot show what happens inside 60 seconds. Say so in the report.
- The daily loss stop and the losses-in-a-row stop see results before costs. Say so in the report.

## 5. Costs

- All broker charges and taxes, checked against the broker's own charges page and written here before the run.
  Read on upstox.com/brokerage-charges on 16 December 2026 by both of us. Check the page again on the day of the run.
  NSE equity bought and sold the same day: brokerage 20 rupees or 0.1% of the order, whichever is lower; STT 0.025% on
  the sell; stamp duty 0.003% on the buy; NSE charge 0.00307%, SEBI fee 0.0001% and IPFT 0.0001% each way (the page
  gives a second, far smaller IPFT figure, so the bigger one is used); GST 18% on brokerage and on those exchange
  fees; no demat charge. In the code these are `upstox_intraday_costs` in `src/gems/history_test.py`.
- Today's rates are used for every year of the history. Older years had slightly different exchange charges, far
  smaller than the slippage. Say this in the report.
- Slippage: 0.05% on each buy and sell. The test is also run at 0.10%, and rule 6 of section 6 uses that run.

## 6. Pass or fail

R is the amount risked on a trade. **All** of these must be true:

1. At least 200 trades.
2. Average result per trade is above 0 R after costs.
3. The low end of the 95% range is also above 0 R (ranges worked out by resampling whole days).
4. It does better than at least 19 of 20 runs of random buying (95% of them), not just their average: same
   shares, same times of day, random days, same exits. A random run that makes no trade counts as 0 R.
5. At least 2 of the 3 judged years are positive.
6. With slippage at 0.10% on each buy and sell instead of 0.05%, the average result per trade is still above 0 R after
   costs.

Results for single strategies, agents or shares are shown for information only. One good part does not pass the test.

## 7. Judged once

- Check the data for gaps and wrong prices **before** looking at any result.
- If a share is missing any 5-minute price bar between 09:15 and 15:05 (the bars that start from 09:15 up to the one
  that starts at 15:00, 70 a day), leave that share out for
  the whole day, and report how many were left out.
- **Overnight price jumps** (a company split, or a real gap after news) leave nothing out, for any share. The
  test never carries a price from one day to the next: each day's buy signals, stops and targets use only that
  day's bars, and nothing is held overnight. So a jump, including one Upstox did not adjust (not yet known for
  Tata Motors, October 2025), cannot create or remove a buy signal. It can still change which trade is taken:
  shares are ordered by the money traded the day before (price times volume), and that order decides which goes
  first when several ideas arrive together. The data check lists every jump.
- Run once. A rerun is allowed only for a real bug, and the bug and both results are written down.
- **If it fails:** stop. No new versions on these dates. Real money stays off.
- **If it passes:** it only earns practice trading. It does not allow real money.

## Approval

- Half A: Aryaveer009  date: 15 December 2026
- Half B (has read it): Virinchi8  date: 16 December 2026
- 15-minute change of 24 December, Half A: not yet approved
