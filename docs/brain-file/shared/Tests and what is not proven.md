# Tests and what is not proven

Owner: both
Source files: tests/*.py, .github/workflows/tests.yml, docs/progress-*.md
Last checked: 2026-12-16

## How to run
- With the libraries: `.venv/bin/python -m unittest` (runs everything).
- `python3.11 -m unittest` also works, but skips tests that need Streamlit, protobuf or websockets.
- GitHub runs them on Linux and Windows for every pull request and every push to `main`. [code]

## Counts on 2026-12-16 [code]
- `main` (after pull request 21): 249. Pull request 22: 269. 23: 281. 24: 332.
- On Windows one test is skipped (key file permissions work differently there).

## How they were checked [docs]
New rules are broken one at a time in a copy, to see that a test fails. Some were missed at first and tests were added.

## What is NOT proven
- **No rule has been shown to make money.** The automated tests use made-up prices. The one history test on
  real prices failed on 26 December 2026.
- Nothing has connected to Upstox or any broker. Upstox's real messages and replies are unseen.
- Restarts are tried only with a practice broker that keeps running.
- The history tester has run once on real prices; its 5-minute bars cannot show what happens inside 60 seconds.
