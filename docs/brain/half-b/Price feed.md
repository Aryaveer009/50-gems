# Price feed

Owner: Half B
Source files: src/gems/price_feed.py, tests/test_price_feed.py
Last checked: 2026-12-16

Turns live prices (ticks) into 5-minute bars and says when a price is too old. **No broker is connected.** [code]
- Whatever delivers prices calls `connected`, `add`, `close_due` and `disconnected`. [code]
- A bar is made only if we were listening for all five minutes. A bar with a known break is thrown away, never guessed. [code]
- A price is fresh if it is within 10 seconds of now (`oldest_price_seconds`); a price from the future is not fresh. [code]
- A price that arrives after its bar finished is counted as late and ignored. Prices may arrive out of order inside a bar. [code]
- Not covered: if the feed goes silent without reporting a lost connection, a bar with missing prices can be saved. Buying is still blocked because the price is stale. [docs]
- 16 tests. All prices are made up.
