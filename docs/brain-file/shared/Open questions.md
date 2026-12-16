# Open questions

Owner: both
Source files: docs/progress-*.md, pull request reviews
Last checked: 2026-12-16

**Blocking**
- Half B's Upstox account is still being opened. [said]
- The history test rules need the commit ID and charges written in before any run. [docs]

**To agree**
- May each of us merge our own brain-file-only pull requests without waiting for approval? Today the rule is that the other person approves.
- May we fill a gap left by a dropped connection from Upstox's own candles? It changes what "clean" means.
- Should a day with wrong prices (not just missing bars) stop counting as clean?
- The five questions on agents (pull request 25).
- `requirements.txt` gains `protobuf` and `websockets` (pull request 22).
- How much difference between our bars and Upstox's is acceptable (after real numbers).
- Whether the 10 clean days must be in a row.
- Sending a stop or sell when it cannot be saved first (needs checking with a real broker). A real broker's order book must show our order ids.
- What releasing the kill switch does after an 8% drop (the high point is not reset).
- The 10-second stale price limit.
- The storage change `finished_trades`.
- The long-term aim: live charts for India first.
- Before stage 4: does sending Upstox prices to an outside AI count as sharing?
- Should the strategy read 90 minutes and 15:00 from `config/risk.yaml`? Should buying stop before 14:55?
- When does "at least three families agree" start?

**UNKNOWN**
- Whether Half B formally approved the trade idea format; the `bar_time` request.
- Which "NSE tools" the history rules mention (rule 9 forbids scraping).
- Upstox's brokerage for API orders today, and whether to use today's charge rates for all years.
- Whether Upstox history is adjusted for splits and bonuses.

**Settled 2026-12-16:** a complete day has 70 bars (to the bar that starts at 15:00).
