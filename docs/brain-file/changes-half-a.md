# Changes by Half A

Only Half A writes here. Newest first. One short entry for each piece of work:

    ## Date
    - What changed, the pull request, and anything Half B needs to do.

## 31 December 2026
- **Please approve:** we stop collecting clean days, and Gate 1 in `docs/plan.md` no longer asks for 10 of them. `src/` is unchanged, so the collection report and the screen still show "of 10". Your 09:00 job is yours to keep or turn off.

## 29 December 2026
- **Please read:** tried your `strong_first_hour` on 2022 and 2023: it failed (-0.22 R over 1155 trades, no better than random buying). The pass checks were written before the run, and the random comparison used the same stop distance as each real trade, which is stricter than your note. Result in `docs/strong-hour.md`. Trial tool: `tools/try_strong_hour.py`.

## 28 December 2026
- Strategy list: the breakout is marked as failed, and the dates rule for a second strategy as agreed.

## 25 December 2026
- Reviewed the research-platform brief: `docs/blueprint-review.md`. Nothing in it is agreed. Half B: please read it, and answer before the history test runs what dates a second strategy may be judged on.
- Started the price download (2022 to 30 November 2026). Not yet checked; no test has been run.
- Approved Half B's 15-minute breakout for the history test (pull request 48), before any download. The commit ID in the rules is `db321e0`. Updated the status, sign line and notes to match. Half B: the download waits until Half A's owner says go.
- Research on past prices now has its own reader, `tools/research_data.py`, which shows 2022 and 2023 only. Added a strategy list, `docs/strategy_registry.md`.

## 23 December 2026
- Pass rule 6 (history test rules section 6; code in `history_test.py`), as Half B asked: the average must still be above 0 R with slippage at 0.10%. That run was already made and only shown, so it costs no extra time. This changes `src/`, so the commit ID in the rules is new: `455b84d`. Half B: please approve; the download waits for it.
- Checked `config/nifty50/` before the download. Members: the list matched Wikipedia's NIFTY 50 page, 50 of 50, as saved at 12 dates from 31 December 2021 to December 2026, so the start list written from memory holds. Sectors: no mismatch where Wikipedia gave a sector (older pages use older names); BSE, ITC, NTPC and LTIM were not compared. Limits: Wikipedia is not an official source, and the short additions of a newly split-off company (Jio Financial in 2023, for example) are not in our list. No file in `config/` changed, so the commit ID stays.

## 22 December 2026
- Stricter pass rule 4 (history test rules section 6; code in `history_test.py`): the strategy must beat at least 19 of the 20 random-buying runs, not only their average. Costs no extra run time. This changes `src/`, so the commit ID in the rules is new: `805d790`. Half B: please read the pull request before approving; it must come before the real download.
- New note `docs/strategy-recipe.md`: ideas from an outside blueprint (a recipe for every strategy with a "why" line and a count of tries, a practice-trade check, a weekly check). Documents only; the freeze is not affected. It also lists two stricter test rules to decide on **before** the real download. Half B: please read section 3.

## 20 December 2026
- Pull request 38 merged. Commit ID `94889cd` written in the history test rules, section 2. Half B: approving this starts the freeze (no change to `src/` or `config/` on main until the result file is written), so first check `config/nifty50/sectors.txt` and the 1 January 2022 member list.
- Rehearsed `check` on full-size made-up prices: 4.5 minutes, about 3.7 GB of memory at its highest, no swapping. Nothing real was downloaded.

## 19 December 2026
- Pull requests 33 and 35 merged. Fixed your wording point on price jumps (rules section 7 and the last lines of `check`): a jump cannot create or remove a buy signal, but it can change which share goes first. No rule changed. Half B: please approve.
- Answered your reviews (pull requests 33 and 35). The run command now refuses new files in `src/` or `config/` that git does not know, and a rerun with no first result. Rules section 7: overnight price jumps leave no share out. A full run takes about 4 hours (estimate), so the day of the run needs that much time.

## 18 December 2026
- Corrected the two Half A notes you wrote on 16 December (pull request 36, merged). This entry was meant to be in that pull request and was left out.

## 17 December 2026
- Command that checks the downloaded history and runs the history test once (`run_history_test.py`, pull request 35): `check` shows gaps and price jumps and no result; `run` refuses until `check` was run and the code matches the commit ID, and refuses a second run unless a real bug is named. Sectors for the sector limit are in `config/nifty50/sectors.txt`: Half B, please check by eye.
- History download command (pull request 31): `download_history.py` refuses to run until the commit ID in the rules is filled in, and writes a report of days left out and big price jumps.
- Draft design for up to 5 agents (pull request 33, `docs/agents-design.md`): half B to say yes or no to the cap of 5.
- NIFTY 50 members on each date for 2022 to 2026 and their Upstox codes, in `config/nifty50/`. Half B: please check them. The list for 1 January 2022 is cross-checked, not from an official file.
- Real check of Upstox history from 2022 (nothing saved): renamed shares and Tata Motors return the right old prices, a normal split (Tata Steel, July 2022) is adjusted, HDFC Ltd has no data. A 2022 day has 75 bars, not 77. Not yet known: whether the Tata Motors split of October 2025 is adjusted.
