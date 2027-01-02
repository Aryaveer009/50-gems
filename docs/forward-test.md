# Forward test of `calm_size`. Written before the first record

**1 January 2027, Half A. Practice only, places no orders. Half B has not agreed it yet.**

## Why

Past prices have been looked at many times. New days have not. The program writes down what the rule would hold
before the outcome is known, so nobody can adjust it afterwards.

## The rule

`calm_size` exactly as in `docs/steady-batch.md`, run by the same code (`tools/try_steady_batch.py`). It holds every
NIFTY 50 member equally and puts in less money when the last 20 days swung more. It decides at the close of the
week's first trading day and acts at the next day's close.

## Once a week

On the morning after the week's first trading day (normally Tuesday), before 15:30:

    .venv/bin/python tools/forward_test.py

It needs your read-only Upstox key. It adds one line to `docs/forward-test-record.csv` (the date, when it was
written, and the part of the money put in) and keeps no prices. `check` in place of no word tries the download and
writes nothing.

- It refuses to write late, twice, or when a member's price is missing.
- A missed week is not filled in. The last recorded size stays.
- Commit and push the record after writing it. The push is the outside proof of when it was written.

## How it is read

    .venv/bin/python tools/forward_test.py score

It shows `calm_size` beside holding everything and holding half, after the tester's costs, counted only from the
first record.

- **Pass mark, the same as before:** made money, and earned more for each 1% of worst fall than both.
- Not read as a result before 248 trading days of records, about one year.
- Even a pass after a year would not show skill. In the past-price checks, luck could not be ruled out over seven
  years.
- On past prices it earned **less** than holding. Its point was smaller falls.

## Limits

- Prices from 2026 are used only to start the rule off. No day before the first record is judged.
- No dividends, tax or interest on cash.
- The NIFTY 50 changes about twice a year. Add each change to `config/nifty50/members.txt` and `codes.txt`, or the
  test follows an old list.
