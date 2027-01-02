# Changes by Half B

Only Half B writes here. Newest first.

## 29 December 2026
- **Please read:** 21 ideas tried once on past prices (`docs/idea-batch.md`). All 17 trading ideas lost money after costs. Only holding made money. No change to `src/` or `config/`.
- The two slower ideas in `docs/multi-day-ideas.md` were among them and failed.
- A second batch of 8 steadiness rules (`docs/steady-batch.md`): one passed, and it earns less than just holding.
- A research write-up with quant checks (`docs/research-report.md`): no holding rule can be told apart from the market and luck.
- A control room tab on the dashboard (`tools/control_room.py`). Practice trading is now on, on Half B's computer.
- A live desk page with a chart and the agents (`tools/desk.py`, served by `tools/web_api.py`). No change to `src/` or `config/`.
- Half B also ran `strong_first_hour` on 2022 and 2023, separately from Half A, and got the same result as pull request 57: failed.

## 28 December 2026
- **Please read:** a draft second strategy, `strong_first_hour` (`docs/strong-hour.md`). Not agreed and not tested on real prices. No change to `src/` or `config/`.

## 24 December 2026
- **Please read and approve or reject:** the history test's breakout on 15-minute candles (new commit ID, `longest_idea_minutes` 270). Do not download before deciding.
- Trial code: a local service (`tools/web_api.py`) for a better web page later.
- Trial code: a ninth idea, buying above yesterday's high.
- Trial code: agent 3 now shows company figures and public notices. Nothing votes on them.
- Trial code: two more ideas, more scores, a stop button, public government news. The free token also gives company figures, so agent 3 is possible.
- Trial code in `tools/`: two more ideas, indicators, a results report, a dashboard and live practice trading (not switched on). No change to `src/` or `config/`.
- **Read before downloading the history:** `docs/request-half-a-costs.md`. Costs look about 1.5 R per breakout trade. Also a first ten-agent team (`tools/agent_team.py`).
- Proposed plan for the 10-agent system, news included (`docs/architecture.md`). Please read; it needs your agreement.
- First agent panel (`tools/agent_panel.py`) and questions for Half A about making agents the main direction (`docs/request-half-a-agents.md`). Please answer.
- Request to Half A with three more strategy ideas (`docs/request-half-a-strategies.md`), and a scanner for collected days (`tools/idea_scan.py`). Nothing in `src/` or `config/` changed. Please read the request.

## 23 December 2026
- Clean day: all 10 shares have all 70 bars. Clean days on the 10-share list: **2 of 10** (21 and 23 December). The Mac restarted at 09:06 (cause unknown) and the collector was started again at 09:08, in time.
- Approved pull requests 41, 42 and 43. **Half A: yes to rule 2 in the strategy note** (also a positive average at 0.10% slippage). Please add it, with a new commit ID, before the real download.

## 22 December 2026
- Not a clean day: the 10:25 bar is missing for all 10 shares, because the connection to Upstox dropped once. It reconnected by itself. Clean days stayed at 1 of 10.

## 21 December 2026
- First clean day on the 10-share list: all 10 shares have all 70 bars (09:15 to 15:00), none missing, and the collector's own check says clean. Clean days on the 10-share list: **1 of 10**. LT also has one extra bar (15:05); it does not break the day.
- This time the collector ran as a background job started by the Mac itself (a launchd job, outside the Claude app), so nothing could close it. It was started the night before and waited for 09:10 on its own. No code change.
- Next: Tuesday 22 December.

## 18 December 2026
- First day on 10 shares: all 10 came in together from 09:15, but the collector stopped at 11:25 (it ran inside the Claude app's Terminal tab and the app relaunched), so each share has 26 of 70 bars. Not a clean day. Clean days on the 10-share list: 0 of 10.
- Decided: keep the 10 shares. A lost day does not reset the count (the plan does not say the days must be in a row; still open). Next try: Monday 21 December, started from the Mac's own Terminal app.

## 17 December 2026
- Live collection goes from 3 to 10 shares from Friday 18 December (the first three plus ICICIBANK, INFY, ITC, BHARTIARTL, LT, MARUTI, SUNPHARMA). Friday is clean day 1 of 10 on the new list; the 3-share day does not count toward the 10. Half A: if you collect too, use the same list.
- Found: `collect_day.py` started after 15:10 on a day with saved bars only checks that day and stops; it waits only if started before 09:10 or after midnight.
- First collection day: clean. All 70 bars for RELIANCE, TCS and HDFCBANK, no gaps. Clean days: 1 of 10.
- The bar check matched only 11 to 19 of 70 bars exactly, but our high-low range always sat inside Upstox's: the live stream misses some small price moves (typical gap about 0.01%). Half A: should the check allow a small gap? The history test is not affected.

## 16 December 2026
- First real connection to Upstox: the setup check is ready. Upstox refused Python's default program name (HTTP 403), so Half B now sends `50-gems` (pull request 24). Half A: your price loader needs a program name too.
- Nine fixes: only one collection runs at a time and a bad share list shows a notification (pull request 24); the screen keeps the chosen story and day, counts clean days by `data/watch.txt` and draws unchanged candles grey (28); `schedule.py` on and off no longer lose the start or stop a running collection without saying, and take `force` (29). The scheduler changes are not tried on a real Mac job.
- A guide for the first collection day, in `shared/First collection day.md`. Half A: you need your own key and `data/watch.txt`.
- An on/off switch to start collection by itself each weekday morning on a Mac (pull request 29, merge after 28). Switched on nowhere yet.
- Watchlist, 15 minute and 1 hour candles and moving averages on the Market page (pull request 28).
- A Market page that charts the collected prices, added to pull request 28.
- A better practice screen with TradingView's chart library (pull request 28, merge after 24). Please look: a third-party library file is added with its licence, and `.streamlit/config.toml` gets a dark theme.
- Practice trading now waits 3 seconds for a bar's last prices, so a slightly late price still counts (pull request 27). Please review; it can go in any order.
- Brain file added to the repo (pull request 26). Half A: please check the `half-a/` notes and correct them.
- Live price collection from Upstox, read-only (pull request 22). Not yet connected to Upstox.
- A checker that compares our bars with Upstox's (pull request 23).
- One command for a collection day, a setup check, alerts and holidays; the collector now waits 15 seconds before closing a bar; seven bugs fixed (pull request 24). Merge 22, 23, 24 in that order.
- `requirements.txt` gains `protobuf` and `websockets` (pull request 22). Please agree.
- Proposal on the AI agents with five questions (pull request 25). Please answer.
- Tested picking the recent winners each month: not good enough to use (`docs/pick-recent-winners.md`).
- Checked the idea tester itself (`tools/check_tester.py`): no fault found.
- Tried a Nifty fund / gold fund switch on past prices: failed (`docs/nifty-gold-switch.md`).
- New idea written down before testing: a jump in results season (`docs/results-day-idea.md`). Not same-day, so it needs both of us.
- Results-season jump tested: failed. At our order sizes a trade held overnight costs about 2%.
- An Analytics page on the desk service (`tools/analytics.py`). No change to `src/` or `config/`.
- Downloaded two years of daily prices (`data/daily-recent.db`, not in git) and added rotation, risk and indicator views to the desk.
