# Next steps

Owner: both
Source files: GitHub, docs/progress-A.md, docs/progress-B.md
Last checked: 2026-12-16

## Where the work stands (16 December 2026)
- Open pull requests from Half B: 22 (live price connection), 23 (bar checker), 24 (day runner, setup check, bug fixes), 25 (proposal on AI agents). Merge 22, 23, 24 in that order: fixes for 22 and 23 are in 24. See [Pull requests](Pull%20requests.md).
- What these notes say about the live connection, bar checker and day runner is **not on main until 22 to 24 are merged**.
- Half A said next: put the real charges into the code and into section 5 of the history test rules.
- Half B's Upstox account is still being opened. Nothing has connected to Upstox yet.

## Half B, next
1. Save the read-only Upstox token in `~/.gems/upstox_token`, then run `python src/gems/check_setup.py`.
2. Run `python src/gems/collect_day.py` on market days until there are 10 clean days.

## Half A, next
1. Review pull requests 22 to 25.
2. The charges, and later the command that downloads price history.

## Still to agree
See [Open questions](Open%20questions.md).
