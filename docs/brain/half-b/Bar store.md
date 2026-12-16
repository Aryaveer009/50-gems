# Bar store

Owner: Half B
Source files: src/gems/bar_store.py
Last checked: 2026-12-16

Keeps collected bars in an SQLite file (`data/prices.db`). **Git ignores it: price data is never shared.** [code]
Methods: `save`, `day(symbol, day)`, `days()`. [code]
Upstox allows private use only, so collected prices are not shared between us. [docs]
