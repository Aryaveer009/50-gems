# Half A: please read before downloading the history

**24 December 2026, from Half B.** Costs look far too large for the breakout's stop size. No rule or code is changed
here, and no history test result has been seen (nothing is downloaded on Half B's side).

## What was measured

On the bars saved on Half B's Mac in December 2026, which are after the judged dates:

- Buying and selling a 20,000 rupee position (the largest the limits allow on 1,00,000) costs **0.372%** of it, with
  the test's own `upstox_intraday_costs` at 0.05% slippage.
- The breakout's stop was typically **0.25%** below the buy price (56 signals).
- So costs are about **1.5 R** per trade, and the target is 2 R.

A trade that reaches the target would then make about +0.5 R and a stopped one lose about -2.5 R. To break even the
target would have to be hit about 8 times in 10. Trades ending on the 90 minute limit change this a little. The
history test will probably fail for this reason alone. A few December days are a small sample, so please check it.

## Your choice, before the download

After the download no rule or setting can change (section 2 of the test rules).

1. **Run it as it is.** A fail is a real answer, and these dates cannot then be used to try another version.
2. **Change the plan first**, with both of us agreeing and a new commit ID. For example wider stops with longer
   holding, or longer bars, so that costs are a small part of the risk. Pick the numbers from cost arithmetic and
   on the learning years only, never from the judged years.

Half B can redo the measurement with any settings you name.

## Longer candles cost much less, in R

Cost arithmetic only, on the same December bars grouped into longer candles. Stop taken as 1.5 times the typical
candle range. No signals or outcomes were looked at.

| Candle | Typical stop | Cost per trade | Hit rate to break even at a 2 R target |
|---|---|---|---|
| 5 min | 0.24% | 1.6 R | 85% |
| 10 min | 0.34% | 1.1 R | 70% |
| 15 min | 0.42% | 0.9 R | 63% |
| 30 min | 0.62% | 0.6 R | 53% |
| 60 min | 0.97% | 0.4 R | 46% |

Longer candles also need a longer time limit than 90 minutes, and a 2 R target is reached less often before 15:00.
So this does not show that any version makes money. Upstox has all minute candles only from January 2022
([historical candles](https://upstox.com/developer/api-documentation/v3/get-historical-candle-data)), so longer ones do not give more years. Daily candles go back to 2000, but they suit holding overnight,
which the plan does not do.
