# Strategy recipe, and what we took from an outside blueprint

**Status: draft by Half A, 22 December 2026. Documents only: no rule, setting or code changes.** It does not touch
the history test or the freeze.

## Where this comes from

A PDF called "The strategy factory blueprint" (algoground.com, December 2026), shared with us by a person who built a
similar project. It is a free guide that also promotes the author's own paid product. It is about forex and
MetaTrader 5, not Indian shares. The results and pass numbers in it are the author's own claims and own choices.
**We took ideas, not numbers.** Our own rules in `docs/history-test-rules.md` stay as they are.

## 1. A recipe for every strategy

A strategy is written down before any test, so nobody can bend it afterwards.

| | |
|---|---|
| Name | One line |
| **Why it should work** | Who keeps losing on the other side of the trade, and why. A pattern with no reason is only a pattern that happened to fit. |
| Fixed logic | When to buy, where the stop and target are, when to sell. Never changes. |
| Settings | At most 5, each with a short list of values written down **before** any test |
| Tries | Settings multiply: 4 settings with 3 values each is 81 versions, and each is one try. Write the number. |
| When not to trade it | Written before the test, not after |

Example, our breakout (`docs/breakout.md`): fixed logic = a 15-minute candle closes above the highest of the previous
4 candles, stop 1.5 times the average candle range, target 2 times the stop, sell by 15:00. **Why:** many traders watch a
share's recent high. When the price closes above it, people who bet on a fall buy back to limit their loss, and new
buyers join. We hope to earn from that rush, mostly from those who sold near the old high. We do not know if this is
strong enough on 15-minute candles to beat trading costs; the history test will tell us. **Tries: 1.** Nothing has been tuned.

Rules that go with it:
- Every version counts as a try. The more tries, the more likely one looks good by luck, so the bar has to rise.
- Settings are never chosen on the judged dates. A second strategy is a second recipe, and it gets its own test.

## 2. Checks we will add when practice trading starts

- Every practice trade is compared with what the history test said it would do: did the buy fill, how big was the
  slippage, how did it exit. A gap is a finding, and real money waits until it is explained.
- A short weekly check, about 30 minutes: new results, clean collection days counted (so far 1 of 10), the
  collector ran, disk space free, no rule changed in the middle of a run.

## 3. Worth deciding BEFORE the real download

These change the test, so they need a new commit ID and both of us to approve. After the download they cannot
change. Both were agreed and made on 22 and 23 December.

1. **Beat the random runs, not their average.** *Done, in the pull request after this one.* It used to be: better
   than the average of 20 random-buying runs. The blueprint asks for better than 95% of 1,000 random versions.
   We now ask for better than at least 19 of our 20 runs, at no extra time (the runs are done anyway).
2. **Still positive at higher costs.** *Done, after Half B asked for it.* 0.10% slippage used to be shown only. The
   blueprint requires a pass at 1.5 times the costs. We now also require a positive average at 0.10% slippage.

## 4. Later, after Gate 1

- Enter one bar later: should still be positive (our fills are not instant).
- A cap on the deepest fall and on how long it takes to recover. The blueprint uses 20 R and 24 months: its own
  numbers, so we set ours from our data.
- If we ever tune a setting: the neighbouring values should work too (a plateau, not one lucky peak).
- With several strategies: drop near-copies, keep only the best of a family.

## 5. Not taken

MetaTrader and expert advisors, forex and 23 markets, profit factor limits, a fixed 70/30 split of the data (ours is
2022 to 2023 for learning and 2024 to 2026 for judging), and making thousands of versions by machine. That last
one is what the blueprint's own filter exists to survive. We start with one strategy and one set of settings.

## 6. Agents

Fits `docs/agents-design.md` and changes nothing there: one piece of code, not an agent, makes the final call, and
only live paper days count towards the 200 ideas, so an agent is never graded on history it may have read about. The blueprint also lets an agent write the plain-words
report for a new find. That could be added later.
