# The YT test

**29 December 2026, Half B. Ideas from YouTube videos, tried on our own past prices. Practice only, no orders.**

| Video | What we tried | Result |
|---|---|---|
| `45YdRk-uNqE`: a trading bot on a practice crypto account | Picking the recent winners each month | **Too weak to use** ([pick-recent-winners.md](pick-recent-winners.md)) |
| `gJLKVsIqiTE`: a three-hour course | Testing the tester on fake prices with a known answer | **Passed** (`tools/check_tester.py`) |
| the same course | Nifty fund above its 200-day line, otherwise gold fund | **Failed from 2024 on** ([nifty-gold-switch.md](nifty-gold-switch.md)) |
| a third video | Nothing: it is a **scam** that empties crypto wallets. Never run its code. | |

No money-making strategy came out of it.

## The tester check

- A 1% gain planted in made-up prices was found: +1.05% a trade before costs.
- On random prices our rules found nothing, except one (`short_dip`, +0.44%). Over 12 more made-up markets it
  averaged +0.04% (+/- 0.12), so that was chance. The script still marks it on its own first market.
- None of the 17 rules changes a buy when everything after the buy is changed. A rule made to cheat was caught.

It does not check that the cost rates or the downloaded prices are right.

## Running it again

The price files are private and only on Half B's computer.

    .venv/bin/python tools/try_picking.py data/history-2026-12-29.db data/daily-2016-2021.db
    .venv/bin/python tools/check_tester.py data/history-2026-12-29.db data/daily-2016-2021.db
    .venv/bin/python tools/try_switch.py test data/funds-daily.db
