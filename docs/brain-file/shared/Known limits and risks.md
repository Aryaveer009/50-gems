# Known limits and risks

Owner: both
Source files: docs/progress-B.md, docs/progress-A.md, docs/breakout.md
Last checked: 2026-12-16

**Money and rules**
- No charges or slippage in the practice broker, so its money results are not real performance. Real charge rates are not written down. [docs]
- Share size uses buy price minus stop. Costs, slippage and a price jumping past the stop can make a real loss bigger. [docs]
- Money in `trade_record.py` is shown before charges and taxes. [code]
- The daily loss stop and losses-in-a-row stop see results before costs. [docs]

**Market**
- Market holidays are not known to the risk checks. A weekday holiday is not blocked. Weekends and times before 09:15 are blocked. [docs]
- A 5-minute bar cannot show what happens inside 60 seconds. [docs]
- The breakout strategy can still suggest a buy at 14:55. [docs]

**Data**
- If one share's prices stop while others continue, its bar can be saved with prices missing. If the whole feed is silent for a minute in market hours, the bar is thrown away (pull request 22). [code]
- The live last-price stream does not carry all volume, and two different trades with the same time, price and size count once. [code]
- Market holidays are still not checked by the program, although Upstox has a holiday list. [code]
- Upstox data is for private use only. Do not share it. [docs]

**Program**
- A real broker may forget orders overnight; the new day would then stay blocked. Needs handling when a real broker is added. [docs]
- An order the broker showed once and can no longer find blocks trading. One it never showed is treated as not sent, which a slow real broker could break. [docs]
- If the program stops while saving is broken, the file can be older than the broker's state. Tried only with the practice broker. [docs]
- The practice screen does not save trades and does not use live prices. [docs]
- If the file that holds the kill switch cannot be written, a buy that cannot be saved is still held back, and a finished trade with no record still blocks new ideas. [code]

**Strategy**
- The breakout strategy has never been tested on real prices. 12 bars is our choice and must not be tuned on test data. [docs]
- Simple same-day rules failed on past US prices in earlier notes we have not checked. [docs]

**Found 16 Dec (dress rehearsal)**
- A dropped connection loses the bar being built. [code]
- `live.py` closes bars with no wait at all, so practice trading on the real feed would have the late-price problem. Fix before connecting it. [code]

**Bug hunt, 16 Dec: seven problems, all fixed in pull request 24**
- The collector could die silently; a far-future price could block a share; an evening start exited; an unknown market status failed the setup check.
- Half A's `http_fetch` still does not catch a half-received reply itself; the Half B code catches it where it is used.
