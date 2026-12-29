# Progress: Half B

## 13 December 2026
- Done: Half B set up on a Mac. All 8 tests pass there. Wrote the GitHub test run
  (`.github/workflows/tests.yml`). It has not run on GitHub yet.
- Next: after the test run is merged, stage 1: risk engine, practice broker, one screen.
- Blocked: the trade idea format is not approved yet. See the requests below.

### Requests for Half A: trade idea format
Each item was tried on the code on 13 December.

1. `expected_r_after_costs` accepts `"Infinity"`, `"NaN"` and a float. `Infinity` could pass a
   "gain of at least 0.15" check. Please accept only a normal number written as text, or empty.
2. The same agent can be listed more than once, under different families. That could fake
   "three families agree". Please refuse repeated agent names.
3. `idea_id` accepts a number, and `reasons` accepts one string (it becomes single letters).
   Please check the types.
4. A price such as `"abc"` raises `InvalidOperation`, not `ValueError`. Please raise `ValueError`.

### Questions for both of us
- When `expected_r_after_costs` is empty, Half B should block the trade (safety rule 3). Then the
  made-up example can never be bought. Should stage 1 examples carry a made-up number?
- `docs/history-test-rules.md` mentions "NSE tools". Which tools are they? Please confirm they do
  not scrape the NSE website (safety rule 9).
- `docs/plan.md` says tests use `pytest`, but they use `unittest`. Which do we keep?

## 13 December 2026, later
- Done: risk engine (`src/gems/risk_engine.py`, `src/gems/risk_limits.py`) with tests. 38 tests pass
  on a Mac. Each rule was also switched off in a copy, one at a time (32 in all), and a test failed
  every time. It has only seen made-up numbers.
- Next: practice broker. It must remember which ideas were handled, and update the account after
  each approval, before the next idea is checked.
- Blocked: nothing for the practice broker. The trade idea format is still not approved.

### What the risk engine does not do yet
- Share size uses buy price minus stop. Costs, slippage and a price jumping past the stop can make
  a real loss bigger.
- It does not know market opening time or holidays. It relies on the "market data is fresh" flag.
- It does not apply "at least three families agree": we have not agreed when that starts.
- The sector of each share is passed in by Half B. No list of sectors exists yet.
- It reports "stop everything" after the 8% drop. The kill switch itself is stage 2.
- The two real-money limits are read but not used, because real money is not built.

### More requests
5. Trade idea: add `bar_time`, the time of the price bar the idea came from, so Half B can tell
   if the price behind it is old.
6. For both of us: move "expected gain at least 0.15", "sell everything at 15:00" and "an idea
   lasts 90 minutes" into `config/risk.yaml`. Today they are fixed in the risk engine.

## 13 December 2026, practice broker
- Done: practice broker (`src/gems/practice_broker.py`) and order handling
  (`src/gems/execution.py`). A made-up trade now goes from idea to sold, with tests. 66 tests pass
  on a Mac. 19 safety lines were broken one at a time in a copy; tests caught 18, and the other
  changes nothing when removed.
- Next: one screen. It needs Streamlit, which is not installed.
- Blocked: nothing.

### What the practice broker does not do yet
- No charges or slippage, so its money results are not real performance.
- Nothing is saved. A restart forgets which ideas were handled (stage 2: restart recovery).
- It acts only when a price arrives or `sync` is called. Nothing calls `sync` on a clock yet.
- One `Execution` covers one day. There is no start-of-next-day step.
- There is no kill switch for the owner yet (stage 2). After the 8% drop it stops buying and sells,
  and nothing releases it.

## 13 December 2026, practice screen
- Done: one screen (`src/gems/screen.py`) that plays made-up price stories from idea to sold.
  68 tests pass on a Mac with Streamlit installed; without it, the screen test is skipped.
  The "target" story was also clicked through in a browser. Windows is checked only by GitHub.
- New shared files to agree on: `requirements.txt` (Streamlit), `.streamlit/config.toml` (only this
  computer can open the screen), and the GitHub test run now installs `requirements.txt`.
- Next: after Half A's breakout strategy, feed its ideas through this. Then stage 2 for Half B.
- Blocked: stage 1 is only complete for Half B. No strategy makes the idea yet.

## 13 December 2026, fresh ideas
- Done: ideas older than 60 seconds are refused. The expected gain (0.15), sell time (15:00), idea
  length (90 minutes) and age limit (60 seconds) are now in `config/risk.yaml`. The screen takes its
  idea from the breakout strategy. Its expected gain is made up and labelled so.
- Next: approve the history test rules with Half A, then stage 2: price collection, kill switch,
  restart recovery.
- Blocked: live price collection needs a broker account.

### For Half A
- `config/risk.yaml`, `docs/trade-idea.md` and `README.md` are shared: please approve before merge.
- `strategies/breakout.py` still has its own 90 minutes and 15:00. A test fails if they differ from
  `config/risk.yaml`. Should the strategy read them from the file?
- An idea dated on a Sunday or at night is still approved: market hours and holidays are not built.

## 13 December 2026, kill switch and restart recovery
- Done: kill switch (`src/gems/kill_switch.py`), saving to SQLite (`src/gems/store.py`) and recovery
  after a restart. Stop buttons on the screen. 124 tests pass on a Mac. 17 safety rules were broken
  one at a time in a copy and a test failed each time.
- Next: live price collection (stage 2). Also: starting a new day.
- Blocked: live prices need a broker account.

### Storage change, please both agree
- One SQLite file in `data/`, holding the order handling's record as text. `data/` is not in git.

### Limits of this work
- Restarts are only tested with a practice broker that keeps running. The practice broker itself is
  not saved.
- The screen uses the kill switch but does not save trades.
- A record from an earlier day blocks new buying: there is no "start a new day" step yet.
- After the 8% drop, releasing the switch does not reset the high point, so the next check turns it
  on again. We need to decide what the owner's release should do.
- An order the broker showed once and can no longer find blocks trading. One it never showed is
  still treated as not sent; a slow real broker could break this.

## 13 December 2026, price collection (no broker connected yet)
- Done: `price_feed.py` (live prices into 5-minute bars, stale check), `bar_store.py` (bars saved in
  `data/`) and `live.py` (prices to bars to strategy to orders). 147 tests pass on a Mac. 19 rules
  were broken one at a time in a copy and a test failed each time. All prices are made up.
- A bar with a known break in the connection is thrown away. The strategy already refuses a gap.
- Next: connect a broker's live feed. Blocked: each of us needs our own broker account and token,
  kept in `~/.gems`.

### Please both agree
- New shared setting `oldest_price_seconds: 10` in `config/risk.yaml`. 10 is a starting guess. A share
  that has not traded for 10 seconds counts as stale.

### Broker choice (pages read 13 December 2026)
- **Fyers' API terms say its data may not be used for paper trading or for developing technical
  tools.** This project does both. https://fyers.in/terms-and-conditions-api
- Upstox allows paper trading, backtesting and keeping the data, for your own private use only.
  https://upstox.com/developer/api-documentation/api-usage-policy/
- So we should not share downloaded or collected prices with each other, or show them to anyone else.
- Upstox has a read-only "Analytics Token": valid one year, cannot place orders.
  https://upstox.com/developer/api-documentation/analytics-token/
- To check before stage 4: whether sending Upstox prices to an outside AI model counts as sharing.

### Limits of this work
- If the feed goes silent without reporting a lost connection, a bar with missing prices can be
  saved. Buying is still blocked, because the price is stale.
- No market hours or holidays. The screen does not use live prices yet.

## 13 December 2026, market hours and starting a new day
- Done: no buying before 09:15 India time or at weekends. Bars from before 09:15 are ignored.
  A finished day is now cleared, so the next day can trade. 159 tests pass on a Mac. 15 rules were
  broken one at a time in a copy and a test failed each time.

### Please both agree
- New shared setting `market_opens_at: 09:15` in `config/risk.yaml`.
- "3 losses in a row" and "8 buys a day" now start again at zero each day. The high point for the
  8% drop carries over.
- If anything is still open from an earlier day, the kill switch turns on (stop buying).

### Limits of this work
- Market holidays are not known, so a holiday on a weekday is not blocked. Special weekend sessions
  are blocked.
- A real broker may forget the day's orders overnight. The new day would then stay blocked, because
  an old order cannot be found. Needs handling when a real broker is added.

## 14 December 2026, price chart on the practice screen
- Done: candle chart with target, buy and stop lines, and marks where the bot bought and sold
  (`src/gems/chart.py`). Made-up prices only. 163 tests pass on a Mac. Checked in a browser in light
  and dark. Uses `altair`, which Streamlit already installs.
- Next: show real prices in it, once a broker is connected.

### Please both agree
- The long-term aim discussed: a platform with live charts for Indian shares first, other markets
  much later. This adds to the plan, so both should agree before more is built.

## 14 December 2026, late prices
- Done: fixed the bug noted on pull request 11. A price that arrives late is no longer passed to
  order handling as the current price. 181 tests pass on a Mac.
- Next: connect a broker's live feed (needs our own Upstox accounts).
- Open: history test rules need both approvals. Also to agree: what releasing the kill switch does
  after the 8% drop, and the 10-second stale limit.

## 14 December 2026, clean-day checker
- Done: `collection_report.py` says which saved days have every 5-minute bar, for Gate 1's
  "10 clean days". 187 tests pass on a Mac. 11 rules were broken one at a time in a copy and a test
  failed each time.
- Run: `python src/gems/collection_report.py SHARE1 SHARE2 ...`
- Next: connect the Upstox live feed (needs our own accounts).

### Please both agree
- What "clean" means: every watched share has every bar from 09:15 to 15:05 on a weekday (the
  last bar starts at 15:00; fixed on 15 December, see below). The plan does not say. Also whether the 10 days must be in a row (today they need not be).

### Limits of this work
- A saved bar that missed some prices, because the feed went silent, still counts.

## 14 December 2026, record of practice trades
- Done: every finished practice trade is now written to the saved file for good, so starting a new
  day no longer loses it. `python src/gems/trade_record.py` lists them. 193 tests pass on a Mac.
  9 rules were broken one at a time in a copy and a test failed each time.
- Next: connect the Upstox live feed (needs our own accounts).

### Storage change, please both agree
- A second table, `finished_trades`, in the same SQLite file.

### Limits of this work
- Money is shown before charges and taxes. The real rates are not written down yet.
- The practice screen does not save trades, so the made-up stories never enter the record.

## 15 December 2026, two fixes from the review of the record work
- Done: the clean-day checker now also needs the bar that starts at 15:00 (70 bars a day, not 69),
  as the history test rules ask. A trade is now written to the record **before** it is marked closed.
  If the write fails (locked or full disk) the trade stays open, "stop buying" is switched on, and
  the next look tries again. A loss is counted once, only after the write works. 194 tests pass on a
  Mac. 9 rules were broken one at a time in a copy and a test failed each time.
- Next: connect the Upstox live feed (needs our own accounts).

### Limits of this work
- If the saved file stays unwritable, trading stays stopped until the owner releases it.

## 15 December 2026, a failed save no longer crashes trading
- Done: if the saved file cannot be written (locked or full disk), the program no longer crashes.
  A new buy is **not sent** if it cannot be saved first, and "stop buying" is switched on. A stop or
  a sell **is still sent**, because shares left unprotected are the bigger risk and a repeat of the
  same order id is never a second order. If the "stop buying" file cannot be written either, a buy
  that cannot be saved is still held back, and a finished trade with no record still blocks new
  ideas. 201 tests pass on a Mac. 11 rules were broken one at a time in a copy and a test failed
  each time.
- Next: connect the Upstox live feed (needs our own accounts).

### Please both agree
- Sending a stop or sell when it cannot be saved first (a real broker may not treat a repeated id
  as the same order, so this needs checking when a real broker is connected).

### Limits of this work
- If the program stops while saving is broken, the file on disk can be older than what the broker
  holds. After a restart the program reads the broker again, but this has only been tried with the
  practice broker.

## 16 December 2026, fixes after Half A's review of pull request 19
- Done: (1) After a restart the program now takes over orders it sent but never managed to save,
  found in the broker's order book by their ids (`idea:stop:N`, `idea:sell:N`). Before, a stop
  that had been sent while saving was broken could hold the shares at the broker while the program
  believed it still held them all, so every sell was refused. (2) A sell the broker refuses is
  tried at most 3 times, not forever with new ids. After that "stop buying" is switched on and the
  trade stays open for the owner. (3) The three remaining kill-switch writes (the 8% drop in
  `submit` and `sync`, and an unfinished day) no longer crash when the file cannot be written.
  If the file cannot be written, the kill switch now stays on in this program anyway: before, it
  forgot, so "sell everything" had no effect. It lifts only on a restart, or when a later write
  works and the owner releases it. A "sell everything" that could not be written now also beats an
  older "stop buying" that is already in the file (found by Half A in the second review). 216 tests
  pass on a Mac (three skipped without Streamlit).
  19 rules were broken one at a time in a copy and a test failed each time. In 400 random runs of
  failed saves, restarts and partial fills, followed by "sell everything": 17 runs sent sells that
  were refused over and over before these fixes, and none after.
- Not done: the program does not read the broker's holdings. It relies on the order book. A real
  broker's order book needs to show our own order ids (a tag) for this to work. To check when a real
  broker is connected.
- Half A's third point (the "no record" mark is kept only in memory): a restart retries the record
  on the first look, and a new idea cannot be bought before that look, so it is blocked while the
  write keeps failing. A test now shows this.
- Next: connect the Upstox live feed (needs our own accounts).
## 16 December 2026, Upstox charges and connection plan (reading only)
- Done: read Upstox's own pages (charges, read-only key, live price feed, limits, history). No code
  was written and nothing was installed or connected.
- Next: when my Upstox account is open (about a day), save the read-only key in `~/.gems` myself, then
  ask before installing a WebSocket library and a Protobuf library, and build the live price
  connection. Plan: the read-only key is enough for live prices, history and market holidays, with no
  fixed IP. The connection has no order calls at all.
- Blocked: my Upstox account is not open yet.

### Request for Half A: costs for the history test
Read on https://upstox.com/brokerage-charges/ on 16 December 2026. Please check the page again on the
day of the run, because the rules say charges must be written here before the run. For equity intraday:
brokerage 20 rupees or 0.1% of the order, whichever is lower; STT 0.025% on the sell side; stamp duty
0.003% on the buy side; NSE charge 0.00307% each way; SEBI fee 0.0001% each way; IPFT tiny; GST 18% on
brokerage and exchange fees; no demat charge for intraday.

Suggested `Costs` values: `brokerage_pct` 0.1, `brokerage_max` 20, `gst_on_brokerage_pct` 18,
`buy_pct` 0.0068, `sell_pct` 0.0288, `slippage_pct` 0.05 (also 0.10, as the rules say). `Costs`
charges GST only on brokerage, so the small GST on exchange fees is inside `buy_pct` and `sell_pct`.
On a made-up 16,600 rupee trade, buying and selling cost about 45 rupees with no slippage, 62 with
0.05% and 78 with 0.10%. With one R about 250 rupees, that is 0.18, 0.25 and 0.31 R a trade.

To check before the run:
- The page's API brokerage ("10 rupees per order") expired on 31 December 2025, so the current API
  rate is not known.
- The page contradicts itself on the IPFT charge. The difference is tiny.
- The page shows today's rates. Decide whether to use them for all years of the history, or each
  date's rates, and say which in the report.
- Upstox Plus (paid) has higher brokerage. We assume the standard plan.

### New market times (from 7 December 2026, from Upstox)
- Trading in the closing-auction shares now runs until 15:30. Upstox squares off intraday positions at
  15:20. Our rule "sell everything at 15:00" is earlier than both. Please check the history rules
  against these times.

## 16 December 2026, live price connection (built, not yet tried on Upstox)
- Done: `src/gems/upstox_feed.py` collects live prices into 5-minute bars in `data/prices.db`. It only
  reads: there is no order code in it. The read-only token goes to api.upstox.com only, to ask for a
  one-time address; redirects are refused and the price stream carries no token. A lost connection is
  retried with growing waits and the broken bar is thrown away. A minute of silence in market hours
  also counts as lost, which closes the old "silent feed saves a partial bar" gap only when the whole
  feed goes quiet, not one share.
- Uses Upstox's own message format (`src/gems/upstox_proto/`, downloaded 16 December, made into
  Python with protoc 37.0).
- Tested on made-up messages only, and once against a small server on this computer. **It has not
  connected to Upstox.** The account is still being opened, so there is no token yet.
- Run: `.venv/bin/python src/gems/upstox_feed.py "NAME=NSE_EQ|CODE" ...`, then
  `collection_report.py NAME ...` to count clean days. Instrument codes come from Upstox's
  instrument list, not downloaded yet.
- Please both agree: `requirements.txt` gains `protobuf==7.37.0` and `websockets==17.4` (both already
  came with Streamlit).

### Not proven or not handled
- The volume in a bar adds only the trades this "last price" stream shows, so it is lower than the
  exchange's volume. Nothing trades on live volume today. The history loader has real volumes, so do
  not compare the two.
- Exact repeats of the same trade are skipped. Two different trades with the same time, price and
  size would count once.
- Market holidays are not checked yet. On a holiday it keeps reconnecting and saves nothing.

## 16 December 2026, checker for the first live test
- Done: `src/gems/bar_check.py` compares today's collected bars with Upstox's own 5-minute candles
  (open, high, low, close) and names what is missing, extra or different. It reads today only, so it
  never touches the history the test is judged on, and saves nothing. Made-up data only; it has not
  asked Upstox anything yet.
- Run, after collecting: `.venv/bin/python src/gems/bar_check.py "NAME=NSE_EQ|CODE" ...`
- Expect some small high or low differences, because the live "last price" stream may skip trades.
  How much is acceptable is for both of us to agree once we have seen real numbers.

## 16 December 2026, one command for a collection day
- Done: `src/gems/collect_day.py` waits until 09:10 India time, collects the shares listed in
  `data/watch.txt`, stops at 15:10, runs the bar checker and the clean-day count, and keeps a log in
  `data/`. On a Mac it asks the computer not to go to sleep while it runs. No order code. Made-up data
  only.
- Run: `.venv/bin/python src/gems/collect_day.py`, any time before 09:10 on a weekday.

### Limits of this work
- You still have to start it each morning. Nothing is scheduled.
- A Mac with the lid closed may still sleep. Keep it open and on power.
- Market holidays are not known: on a holiday it connects, saves nothing and ends at 15:10.

## 16 December 2026, setup check before a collection day
- Done: `src/gems/check_setup.py` checks the share list and the key, says whether the next day is a
  market holiday (Upstox's list), opens the live stream and listens for up to 15 seconds. It works
  with the market closed, saves nothing and cannot trade. Made-up data only.
- Run: `.venv/bin/python src/gems/check_setup.py`
- The holiday list is only shown here. The collector and the risk checks still do not use it.

## 16 December 2026, trouble alerts and holidays for the collection day
- Done: `collect_day.py` skips NSE market holidays (from Upstox's list; if the list cannot be read it
  carries on). On a Mac it shows a notification if it cannot start, if no bar is saved for 12 minutes
  while the market is open, and when the day ends (saying whether the bars matched Upstox's).
  The holiday reading moved to `upstox_holidays.py`, shared with `check_setup.py`.
- Made-up data only. A test notification was sent on this Mac.

### Limits of this work
- The 12 minutes is for all shares together: one share going quiet alone is not noticed.
- No notification on Windows. The risk checks still do not use the holiday list.

## 16 December 2026, late prices at the end of a bar (found by a dress rehearsal)
- Found: playing a made-up whole day, the collector lost the last prices of bars when messages were
  late or the Mac's clock ran fast, because it closed a bar 2 seconds after it ended. With the clock
  5 s fast only 40 to 45 of 70 bars had the right prices.
- Done: it now waits 15 seconds (nothing trades on these bars). In the rehearsal all 70 bars were
  right with messages 4 s late and the clock up to 12 s fast. 318 tests pass on a Mac.
- Not fixed: a dropped connection loses one bar, so that day is not clean. Filling the gap from
  Upstox's candles would change what "clean" means, so both of us would need to agree. "Clean" only
  means no bar is missing, not that its prices are right.
- `live.py` (practice trading on live prices) closes bars with no wait at all. Look at this before
  it is ever connected to the real feed.

## 16 December 2026, a bug hunt through the collection code
Seven problems were reproduced with made-up data and fixed, each with a test that failed first.
- The collector died silently (no notification, nothing in the log) on a failed bar save, a price
  that rounds to 0.00, an absurd timestamp or a text message. Now a bad message or price is skipped,
  a failed save loses only that bar, and anything else that stops it is written to the log and
  notified (kind and place only, never the error's words).
- A price dated far ahead would have made every real price of that share look late. It is skipped.
- A reply cut off half way (`http.client.IncompleteRead`) is now an ordinary failure everywhere the
  download functions are used. Half A's `http_fetch` itself is unchanged: it could catch it too.
- `collect_day.py` started after a day is over (nothing saved) or at a weekend now waits for the next
  market day, instead of exiting.
- `check_setup.py` shows a market status it does not know as a warning, not a failure.
332 tests pass on a Mac. 18 fixes were broken one at a time in a copy and a test failed each time.
The made-up full day gave the same results as before.

## 16 December 2026, a new practice screen
- Done: a dark trading layout with a price bar, a large chart, a trade panel, tabs and a "Play to the
  end" button. The chart now uses TradingView Lightweight Charts 5.4.0 (Apache-2.0), kept in
  `src/gems/vendor/` with its licence; it loads nothing from the internet. Still made-up prices only.
  338 tests pass on a Mac.
- Please both agree: a third-party library file in the repo, and the dark theme in
  `.streamlit/config.toml`.
- Not done: the screen does not show live prices. The TradingView logo on the chart must stay.

## 16 December 2026, a Market page for collected prices
- Done: the screen has a second page, "Market", that draws the bars the collector saved (share and
  day pickers, the day's figures, bars saved, clean days of 10), and refreshes every 30 seconds. A
  missing bar stays a gap. It only reads `data/prices.db`; it was tried with made-up prices.
  346 tests pass on a Mac.
- Upstox prices are for private use: the screen opens only on this computer and says not to share.
- Not done: it shows finished 5-minute bars, not every price as it happens.

## 16 December 2026, watchlist, longer candles and moving averages
- Done: the Market page has a watchlist with each share's price and change, 5 minute, 15 minute and
  1 hour candles, and 9 and 20 candle moving averages that can be switched off. Longer candles are
  added up from saved 5-minute bars; one with a bar missing is left as a gap, and an average is drawn
  only where every candle it needs was saved. 353 tests pass on a Mac. Made-up prices only.
- Next: see it with real prices before adding more to the screen.

## 16 December 2026, start collection by itself (built, not switched on)
- Done: `src/gems/schedule.py` with `on`, `status` and `off` puts a weekday 09:00 India time start of
  `collect_day.py` into the Mac's own scheduler, and removes it again. 363 tests pass on a Mac. It has
  not been switched on.
- Turn it on only after the key is saved and `check_setup.py` says ready.

### Limits of this work
- Mac only. The Mac must be logged in with the lid open; if it was asleep it starts late.
- It runs whatever is in the project folder at that moment.

## 16 December 2026, nine fixes to the screen, the morning start and the collector
- Done: turning the morning start on again no longer loses it quietly, and `on`/`off` leave it alone
  while a collection is running (`force` overrides). Only one collection runs at a time. A bad share
  list now shows a notification. The screen keeps the chosen story and day, counts clean days by
  `data/watch.txt`, draws unchanged candles grey and says when there are too few for an average.
  372 tests pass on a Mac. Made-up data only.
- Not tried: the changes to the morning start have not been run against the Mac's real scheduler.

## 16 December 2026, first real connection to Upstox
- Done: the read-only key is saved and `check_setup.py` says ready: holiday list read, price stream
  opened, a price came for 3 of 3 shares. No bars collected yet.
- Fixed: Upstox's front door (Cloudflare) refused Python's default program name with HTTP 403
  ("Error 1010") before looking at the key. `src/gems/upstox_connect.py` now names the program on
  every request. 374 tests pass on a Mac.
- For Half A: `http_fetch` in the price loader sends no program name, so a history download will be
  refused the same way. Its message also calls every 403 a refused key.

## 17 December 2026, first collection day
- Done: the first real collection day. `collect_day.py` was started the evening before and stopped by
  itself after the 15:00 bar. RELIANCE, TCS and HDFCBANK each have all 70 bars from 09:15 to 15:00 and
  no gaps. The collector's own count says **clean days: 1 of the 10 needed**. 400 tests pass on a Mac.
- Bar check against Upstox's own candles: only 11, 19 and 18 of 70 bars matched exactly, because the
  check wants every open, high, low and close identical. Every bar is there at the right time, and for
  every share our high-low range sat inside Upstox's in 70 of 70 bars: our high is never above theirs and
  our low never below, so the live stream misses some price moves. The typical gap is about 0.01%; the
  largest about 0.3% (one open, one high). Not changed.
- Not done / for both of us: decide whether the check should stay exact or allow a small gap. The
  history test uses Upstox's own history, so this does not touch it.
- Not known: whether the Mac notification at the end of the day showed on screen.
- Decided: from Friday 18 December the live list is **10 shares**, not 3: RELIANCE, TCS, HDFCBANK,
  ICICIBANK, INFY, ITC, BHARTIARTL, LT, MARUTI and SUNPHARMA (codes read from Upstox's public NSE list;
  `check_setup.py` found a price for 10 of 10). A clean day needs every share on the list to have all 70
  bars, so the 3-share day does not count toward the 10: **Friday 18 December is clean day 1 of 10** on the
  new list. We stay on these 10 for the 10 days and widen later only with a reason, because each widening
  restarts the count.
- Not tried: how our collector copes with 10 shares. Upstox's pages say the light price stream we use takes
  up to 5,000 shares, so 10 is far inside the limit. Friday will show it.
- Found: if `collect_day.py` is started after 15:10 on a day that already has saved bars, it does not wait
  for the next day: it only checks that day and stops. It waits when started before 09:10 or after midnight.
  Not changed.
- Next: more collection days (Friday 18 December). The morning start is still switched off.

## 18 December 2026, first day on 10 shares: not a clean day

- Started the collector at 01:48; it waited for 09:10 and began on time. All 10 shares came in together from
  09:15 with no share missing (8 bars each at 09:55). So 10 shares at once works.
- It stopped at 11:25. The collector was running in a Terminal tab inside the Claude app, and the app
  relaunched at 11:25, which closed the tab. The Mac did not sleep and stayed on power. Each share has 26 of 70
  bars (09:15 to 11:20). The 44 later bars cannot be recovered, because the collector only records live.
- Result: not a clean day. Clean days on the 10-share list: **0 of 10**. Thursday's 3-share day still does not count for it.
- Decided: keep the 10 shares. A lost day does not reset anything, because the plan does not say the 10 days must be in a row
  (still an open question).
- Fix, no code change: start the collector from the Mac's own Terminal app (not from inside Claude), plugged in,
  lid open, before 09:10, and do not restart or update the Claude app between 09:00 and 15:10. The morning
  start (`schedule.py on`) would also avoid this, because it does not depend on the app; still switched off.
- Next: Monday 21 December (markets are shut at the weekend).

## 21 December 2026, first clean day on 10 shares

- Result: **clean day 1 of 10** on the 10-share list. All 10 shares have all 70 bars (09:15 to 15:00), none
  missing, and the collector's own end-of-day check says clean. Clean days on the 10-share list: **1 of 10**.
- One extra: LT also has a bar at 15:05 (71 bars). It does not break the day, because a clean day only needs
  all 70 bars from 09:15 to 15:00. Not looked into.
- How it ran: as a background job started by the Mac itself (launchd, with `caffeinate -i`), outside the Claude
  app, started the night before. It waited for 09:10 on its own and stopped after the 15:00 bar. The Mac was
  plugged in with the lid open all day. This fixes the 18 December problem without a code change.
- Not changed: the open questions stay open (days in a row or not; whether the bar check should allow a small gap).
- Next: Tuesday 22 December, the same way.

## 22 December 2026, one bar missing: not a clean day

- All 10 shares are missing the 10:25 bar and only that one. The log shows one lost connection, and it reconnected
  by itself. The charger was unplugged at about 10:27; whether that caused the drop is not known.
- The missing bar cannot be got back, because the collector only records live.
- Result: not a clean day. Clean days on the 10-share list stayed at **1 of 10**.

## 23 December 2026, clean day 2 of 10

- All 10 shares have all 70 bars (09:15 to 15:00), none missing, and the collector's own check says clean. Some
  shares also have a bar at 15:05. Clean days on the 10-share list: **2 of 10**.
- The Mac restarted at 09:06 (cause not known), which removed the waiting background job. It was noticed at 09:08
  and started again before 09:10, so nothing was missed. After any restart the job has to be started again by hand.
- Next: Thursday 24 December, the same way.


## 24 December 2026, not clean; three strategy ideas written down

- No bars in the morning: the lid was closed from 01:42 to 12:30 and the Mac slept. Clean days stay at **2 of 10**.
- Written `docs/request-half-a-strategies.md`, a request to Half A: pullback to the day's average price, morning
  high on heavy trading, bounce after a sharp drop. None is tested.
- `tools/idea_scan.py` shows when each idea and the breakout would have spoken up on a collected day (names and
  times, no prices). Practice only. Nothing in `src/` or `config/` changed.
- Also wrote `tools/agent_panel.py`: four rule-based agents (chart, volume, strength, market) vote on each share, and
  code adds the votes. Untested as a predictor; there is no news agent. Questions for Half A are in
  `docs/request-half-a-agents.md`.
- Wrote `docs/architecture.md`, a proposed plan for the 10-agent system and news. Not agreed, nothing new built. Next: try the Upstox news feed, if the owner says so.
- `tools/news_fetch.py` saves Upstox news for the watched shares to `data/news.db`. The feed works with the read-only token. No sentiment yet.
- A weekday job at 08:45 on this Mac (`gems.news.morning`, log in `data/news-fetch.log`) runs the news saver. Remove with `launchctl bootout gui/$(id -u)/gems.news.morning` and delete its file in `~/Library/LaunchAgents`.
- `tools/agent_team.py`: ten agents, each with one job, and fixed rules that decide. Nothing is ever approved, only marked a paper candidate. Found that costs are about 1.5 R per breakout trade: see `docs/request-half-a-costs.md`.
- A weekday job (`gems.agents.market`, log in `data/agent-team.log`) runs the agents every 5 minutes from 10:21 to 15:06, so live calls are saved. It needs price collection running. Remove with `launchctl bootout gui/$(id -u)/gems.agents.market` and delete its file in `~/Library/LaunchAgents`.
- Turned on the 09:00 weekday start for price collection (`src/gems/schedule.py on`). Turn it off with `python src/gems/schedule.py off`.
- `tools/practice_day.py`: live practice trading beside collection (paper only, pretend broker), with `review` and `replay` commands. Not switched on. Replaying the saved days: 23 trades, average -1.30 R after costs. The expected-gain check is off, as in the history test. Half A should know.
- Added trial code in `tools/`: ideas `momentum` and `relative_strength` (written down first), technical indicators shown by agent 4, a strongest and weakest list, `results.py` (every idea on the saved days, with costs) and `dashboard.py`. All are untested ideas. On the saved days none made money.
- Also in `tools/`: ideas `ma_cross` and `zscore_reversion` (written down first), more scores and a losing-streak test in `results.py`, a chart and an emergency stop button on the dashboard, and `gov_news.py` (public feeds of the Government, Reserve Bank and SEBI, run by `news_fetch.py`). Checked: the read-only Upstox token also gives company ratios, income, balance sheet and cash flow (`/v2/fundamentals/{ISIN}/...`). Nothing uses them yet.
- `tools/company_fetch.py` saves yearly results and ratios each day (run by `news_fetch.py`). Agent 3 shows them, with public notices that may touch the share's industry (a word list). No votes: background for bull and bear only. Figures are only used from the time they were saved.
- Added idea `yesterdays_high` (written down first; nine ideas now). It needs the previous weekday whole, so it says nothing after a holiday or a lost day. No counted trades on the saved days yet.
- `tools/web_api.py`: a local service on 127.0.0.1:8503 for a new web page. Only pages served from this computer may read it; it can turn the emergency stop on, never off. The page itself is to be made outside this project from a prompt with sample data only, and would add Node as a tool: Half A should agree before it goes in the repository.

## 24 December 2026, 15-minute breakout (proposed, needs Half A)

- Half B's owner asked for it, as Half A is busy. It changes Half A's history test and `config/risk.yaml`, so it
  is a pull request that waits for Half A's approval. Nothing was downloaded and it was not run on real history.
- Still on 5-minute candles: the practice screen, `live.py` and the trial tools.

## 28 December 2026
- Done: draft of a second strategy, `strong_first_hour` (`tools/strong_hour.py`, `docs/strong-hour.md`), with tests on made-up prices.
- Next: Half A to say whether to try it on 2022 and 2023. Before judging, random buying must use this idea's exits.
- Blocked: not tested on real prices.

## 29 December 2026
- Done: wrote down two slower ideas, `month_leaders` and `dip_in_rise` (`docs/multi-day-ideas.md`), before any test.
- Done: a separate run of `strong_first_hour` on 2022 and 2023 agreed with Half A's (pull request 57): 1155 trades, average -0.22 R. Half B downloaded only those two years.
- Done: tried 21 ideas once on past prices (`docs/idea-batch.md`). All 17 trading ideas lost money after costs, `month_leaders` and `dip_in_rise` included. Downloaded daily prices for 2016 to 2021 for this; 2024 onwards stays unread.
- Done: holding only while the market is above its 100-day average made money and fell less than holding, but earned less.
- Done: a second batch of 8 rules aimed at steadiness (`docs/steady-batch.md`). Only putting less in when the market swings more passed. It earns less than just holding.
- Done: a control room tab on the dashboard and a brief with no prices (`tools/control_room.py`); quant checks (`tools/quant_checks.py`) and a write-up (`docs/research-report.md`). The checks show no holding rule can be told apart from the market and luck.
- Done: the 09:00 job now practice-trades while it collects (paper only).
- Done: a live desk at http://127.0.0.1:8503/desk (`tools/web_api.py`): chart with timeframes, studies and drawing, live prices (read-only), the agents with a page each, what they tell each other, and a supervisor. A job fetches news every 15 minutes while the Mac is awake.
- Done: tested picking recent winners each month (`tools/try_picking.py`): does not work well enough to use (`docs/pick-recent-winners.md`).
- Next: Half A to say whether a holding rule is worth taking further.
- Blocked: not agreed; the plan allows same-day practice only.
- Done: checked the idea tester on fake prices with a known answer, and for looking ahead (`tools/check_tester.py`). Passed, so the losing results stand.
- Done: tried switching between a Nifty fund and a gold fund on a 200-day line (`tools/try_switch.py`): failed from 2024 on (`docs/nifty-gold-switch.md`).
- Written down, not yet tested: buying after a big jump in results season (`docs/results-day-idea.md`). Past results dates cannot be collected by program.
- Done: tested the results-season stand-in (`tools/try_results_jump.py`): failed. Delivery trades at our order sizes cost about 2%.
- Done: an Analytics page at http://127.0.0.1:8503/analytics (`tools/analytics.py`): today heat map, screener, one-share panel with a comparison chart, correlations and basket risk. Current figures need `tools/analytics.py download` (not run yet).
- Done: rotation graph, risk numbers, swing ranges and risk parts on the Analytics page, and Donchian, Supertrend, Stochastic, ATR and ADX on the desk chart. Ideas from the open-source OpenBB project; our own code, nothing installed.
