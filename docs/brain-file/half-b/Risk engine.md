# Risk engine

Owner: Half B
Source files: src/gems/risk_engine.py, tests/test_risk_engine.py
Last checked: 2026-12-16

**Decides if one trade idea may be bought and how many shares. It never places an order. When something is missing or unsure, the answer is "no". Agent answers cannot change any limit.** [code]

## It blocks when [code]
- The kill switch is on or its state is unknown; market data is stale or unknown; the broker connection is not certain; an order's status cannot be verified. (Each must be exactly True or False, so None or "yes" blocks.)
- The idea was already handled, is dated in the future, has expired, is more than 60 seconds old, lasts longer than 90 minutes, or is from another day.
- It is a weekend, before 09:15, or at or after 15:00 India time.
- The expected gain after costs is unknown or below 0.15.
- The reward is less than 1.5 times the risk.
- Down 8% from the peak (also reports "stop everything"), a 1% loss today, 3 losses in a row, 8 buys today, or 5 positions already open.
- Anything it needs is missing or the wrong kind (sector unknown, account state incomplete, no time zone).

## How many shares [code]
The smallest of: 0.25% of equity risked divided by (buy price minus stop), 20% in one position, 80% invested, 40% in one sector, and cash (no borrowing). Rounded down. Fewer than one share means blocked.

## Does not do [docs]
Costs, slippage and a price jumping past the stop are not in the share size. "At least three families agree" is not applied (not agreed when it starts). Sectors come from a list Half B passes in; no list of sectors exists yet. Holidays are unknown.

Tests: 31 in `tests/test_risk_engine.py`. All 32 rule-breaks in a copy were caught. [docs]
Limits: see [Risk limits](../shared/Risk%20limits.md).
