# Map

Owner: both
Source files: src/gems/live.py, execution.py, risk_engine.py, practice_broker.py, price_feed.py, strategies/breakout.py, store.py
Last checked: 2026-12-16

## From a price to a record [code]
1. **Live prices** arrive as ticks. [Price feed](../half-b/Price%20feed.md) builds 5-minute bars. A bar is thrown away if we were not listening for all five minutes.
2. [Bar store](../half-b/Bar%20store.md) saves each finished bar in `data/`. Bars before 09:15 are skipped. [Live session](../half-b/Live%20session.md) does this.
3. The **strategy** ([Breakout strategy](../half-a/Breakout%20strategy.md), Half A) reads the day's bars and may return one trade idea.
4. The idea goes to [Execution](../half-b/Execution.md), which first reads the broker's orders back (an accepted order is not a filled order).
5. [Risk engine](../half-b/Risk%20engine.md) approves or blocks it and works out the number of shares. "No trade" is normal.
6. If approved, the buy is **saved first**, then sent to the broker. A buy that cannot be saved is not sent.
7. The [Practice broker](../half-b/Practice%20broker.md) fills it when a price reaches it. A stop is placed under every filled share.
8. The trade ends at the target, the stop, the time limit, 15:00, or when the kill switch says sell. Unfilled buys are cancelled after 60 seconds.
9. The finished trade is written to the lasting record ([Trade record](../half-b/Trade%20record.md)) **before** it is marked closed.
10. The [Kill switch](../half-b/Kill%20switch.md) can stop buying or sell everything at any step. Only the owner releases it.

## Who owns what [code] [docs]
- Half A: `bars.py`, `trade_idea.py`, `strategies/breakout.py`, `history_test.py`.
- Half B: everything else in `src/gems`.
- Shared and needing both: `config/risk.yaml`, the trade idea format, storage changes, `README.md`, `requirements.txt`, `.streamlit/config.toml`, `.github/workflows/tests.yml`.

## The screens never decide money rules [docs] (rule 8)
The practice screen only asks for the next price. See [Screen and demo](../half-b/Screen%20and%20demo.md).
