# Store

Owner: Half B (storage changes need both)
Source files: src/gems/store.py, tests/test_recovery.py
Last checked: 2026-12-16

- One SQLite file in `data/` (`practice.db`). `data/` is not in git. [code] [docs]
- Table `state`: one row, the order handling's record, kept as text. [code]
- Table `finished_trades` (`idea_id` primary key, `body`): finished practice trades, kept for good. `record_trade` uses INSERT OR IGNORE, so the first copy stays and a restart cannot count a trade twice. [code]
- If the file is damaged, loading raises, so nothing starts trading on a guess. [code]
- Both tables are storage changes that both of us must agree. Pull request 14 (with `finished_trades`) was approved and merged by Half A. [docs]
