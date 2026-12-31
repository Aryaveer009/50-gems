# Decisions

Owner: both
Source files: docs/progress-A.md, docs/progress-B.md, docs/plan.md
Last checked: 2026-12-16

| Date | Decision | Reason | Who agreed |
|---|---|---|---|
| 2026-12-12 | Python 3.11, SQLite and Streamlit first, `unittest` | Keep it simple; same on Mac and Windows | Both [docs] |
| 2026-12-13 | Trade idea gets four fixes (no Infinity or NaN, no repeated agent names, type checks, `ValueError` for bad prices) | Half B found each one could fake an approval | Merged by Half A in pull request 5 [docs] |
| 2026-12-13 | Timing limits (0.15 gain, 15:00, 90 min, 60 s) moved into `config/risk.yaml` | One place both can read | Pull request 7, merged by Half A [docs] |
| 2026-12-13 | A bar with a known break in the connection is thrown away | Never guess a price | Pull request 9 [docs] |
| 2026-12-13 | Fyers is not used | Its API terms say data may not be used for paper trading or technical tools | Both [said] [researched] |
| 2026-12-14 or later (exact date UNKNOWN) | Upstox is the broker for prices and later orders | Terms allow paper trading and storing data for private use only | Both agreed [said] |
| 2026-12-13 | Downloaded or collected prices are not shared between us | Upstox allows private use only | [docs] progress-B |
| 2026-12-14 | A late price is not passed to orders as the current price | Bug found by Half A in review | Pull request 12 [docs] |
| 2026-12-14 | Finished trades kept in a second table `finished_trades` | Starting a new day was losing them | Pull request 14 approved by Half A. Formal agreement on the storage change UNKNOWN [docs] |
| 2026-12-15 | The clean-day checker needs the bar that starts at 15:00 (70 bars) | History test rules ask for bars to 15:05 | Pull request 16, merged |
| 2026-12-15 | The trade record is written before the trade is closed | A failed write used to lose the record | Pull request 16, merged |
| 2026-12-15 | If a save fails: new buys are not sent; stops and sells still are | Unprotected shares are the bigger risk. After a restart the program takes over unsaved orders from the broker's order book | Merged in pull request 19 after two reviews |
| 2026-12-15 | No Angel One MCP | Only community versions exist; one needs client code, password and TOTP secret and can place real orders | Half B, after research [researched] |
| 2026-12-25 | The history test reads the breakout on 15-minute candles, with a 270 minute limit | Costs are a smaller part of the risk than on 5 minutes; not shown to make money | Half B proposed, Half A approved (pull request 48) |
| 2026-12-26 | A second strategy, if one is ever tried, is judged only on market days after the day the first history test result is seen, not on 2024–2026 again. The first test's rules are unchanged | Another try on dates whose result is already known could flatter it. Agreed before the first result was seen | Both [said]; Half B's yes passed on by Half A |
| 2026-12-31 | We stop collecting clean days, and Gate 1 no longer asks for 10 of them. Gate 1 is now the history test alone | 4 different days were clean (21, 23, 28 and 29 December), and we do not think going on to 10 is worth it. The gate no longer checks that live collection works | Both [said]; Half B's yes passed on by Half A |
| always | Commits carry no AI co-author line | Team rule | Both [docs] |
| 2026-12-16 | A complete day has 70 bars | Selling at 15:00 needs the bar that starts at 15:00 | Both (pull request 20) |
| 2026-12-16 | The live feed uses `ltpc` mode and has no order code | Lightest data; collection must not be able to trade | Half B, in open pull request 22 |
| 2026-12-16 | The bar checker reads today's candles only | Never touch the history the test is judged on | Half B, in open pull request 23 |
| 2026-12-16 | The collector waits 15 seconds after a bar ends before closing it | Late messages or a fast clock lost the last prices; nothing trades on these bars | Half B, in open pull request 24 |
