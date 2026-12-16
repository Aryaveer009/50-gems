# Execution

Owner: Half B
Source files: src/gems/execution.py, tests/test_execution.py, tests/test_recovery.py, tests/test_new_day.py, tests/test_save_failure.py
Last checked: 2026-12-16

Takes an approved idea to "sold" on the practice broker. [code]

## Rules [code] [docs]
- Reads every order back from the broker before acting. Accepted is not filled.
- A buy is **saved first**, then sent. Unfilled buys are cancelled after 60 seconds.
- A stop is placed under every filled share (and under what a part-fill gives).
- Exits: stop; target; time limit; 15:00 India time; "stop everything" (8% drop or kill switch "sell everything"); or "stop order refused" (never keep a share without a stop). A price saved before a restart is old and never triggers a sale.
- Before selling, the stops are cancelled and read back, so nothing sells twice.
- If the broker cannot be read, or an order it showed once cannot be found, it does nothing on a guess.
- **New day:** starts only when the day's trades are closed and nothing is held or open. Otherwise the kill switch ("stop buying") turns on. A new day clears that day's counts; the high point for the 8% drop carries over.

## Saved state and failures
- Everything it needs is saved in [Store](Store.md) and restored after a restart. After a restart it treats statuses as unknown until it has read the broker again. [code]
- **Merged (pull request 16):** the record is written first. If the write fails, the trade stays open, "stop buying" is turned on, and the next look tries again. A loss is counted once, after the write works.
- **Merged (pull request 19):** if the main save fails, a new buy is not sent and the idea is refused; a stop or sell is still sent; no crash. If the kill switch file cannot be written either, a buy that cannot be saved is still held back and a finished trade with no record still blocks new ideas.

- **Also merged:** after a restart the program takes over orders it sent but never saved (found in the broker's order book by their ids `idea:stop:N` and `idea:sell:N`). A sell the broker refuses is tried at most 3 times, then "stop buying" is switched on and the trade stays open. All kill switch writes are protected: if the kill switch file cannot be written, it still counts as on in this program. [code]

## Known limits
See [Known limits and risks](../shared/Known%20limits%20and%20risks.md). Tests: 28 + 17 + 9 + 7 in the files above.
