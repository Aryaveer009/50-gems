# Trade record

Owner: Half B
Source files: src/gems/trade_record.py, src/gems/store.py, tests/test_trade_record.py
Last checked: 2026-12-16

- `python3.11 src/gems/trade_record.py` lists finished practice trades from `data/practice.db`. [code]
- The record per trade: idea id, day, symbol, strategy, shares, bought, sold, exit reason. [code]
- Money is shown **before** broker charges and taxes, because real rates are not written down. [code]
- The practice screen does not write to it, so made-up stories never enter the record. [docs]
- Restarting does not count a trade twice. [code]
- Partner's note on review: write the record before closing the trade (fixed, pull request 16). [docs]
- 7 tests. 9 of 9 rule-breaks caught. [docs]
