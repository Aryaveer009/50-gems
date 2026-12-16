# Bars code

Owner: Half A
Source files: src/gems/bars.py
Last checked: 2026-12-16

Written by Half B from reading Half A's files. Half A should check it.

- `Bar` is a frozen record: `symbol`, `start` (time with time zone), `open`, `high`, `low`, `close` (all `Decimal`, above zero), `volume` (whole number, zero or more). [code]
- It refuses bad bars: no symbol, no time zone, non-Decimal or non-positive prices, open or close outside low and high, bad volume. [code]
- `end` = `start` + 5 minutes. `INDIA` is a fixed UTC+05:30 offset (India has no daylight saving). [code]
- Used by [Price feed](../half-b/Price%20feed.md), [Bar store](../half-b/Bar%20store.md), [Breakout strategy](Breakout%20strategy.md), [History tester](History%20tester.md) and [Collection report](../half-b/Collection%20report.md).
