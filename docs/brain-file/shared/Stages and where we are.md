# Stages and where we are

Owner: both
Source files: docs/plan.md section 5, docs/progress-A.md, docs/progress-B.md
Last checked: 2026-12-16

## The stages [docs]
| Stage | Half A (brain) | Half B (hands) | Done when |
|---|---|---|---|
| 0 Set up | Folder, private repo, trade idea format, one test | Approve the trade idea format | Both can run the test |
| 1 One trade start to finish | Breakout strategy on made-up prices | Risk engine, practice broker, one screen | A made-up trade goes from idea to sold, with tests |
| 2 Real past prices | Test rules approved, then 5-minute history and the history test | Live price collection, kill switch, restart recovery | **Gate 1**: positive after costs on unseen data, and 10 clean days of collection |
| 3 Grow | More strategies, first agents | Portfolio screens, alerts, unattended practice trading | 20 practice days, nothing held after 15:00, records agreeing |
| 4 AI debate | AI agents and a real debate | Debate screen, two practice accounts side by side | **Gate 2**: keep it only if it helps |
| 5 Real broker | Keep testing agents | Broker sandbox, daily login, fixed IP, backups | Every failure drill passes |

Gate 1 is a hard stop. If it fails, do not go on to stage 4 or towards real money. Real money needs at least 60 trading days and 200 practice trades positive after costs, then each person decides alone. [docs]

## Where we are on 2026-12-16
- **Stage 1: done**, on made-up prices. [code] [docs]
- **Stage 2, Half B:** kill switch, restart recovery, price feed to bars, market hours and new day, chart, clean-day checker and trade record are merged. The live Upstox connection (pull request 22) and bar checker (23) are open. None of it has touched real prices. [code]
- **Stage 2, Half A:** history tester and Upstox price loader merged, on made-up data. History test rules approved by both. Charges not yet in the code. No command downloads yet. [docs] [code]
- **Gate 1 is not passed or attempted.** No real price history has been downloaded and no clean day has been collected. The rules' commit ID is still blank. [docs]
- **Blocked:** Half B's Upstox account is still being opened. UNKNOWN for Half A. [said]
- **Not started:** stages 3, 4 and 5.

## Warning in the plan [docs]
Earlier notes on a design like this, not checked by us, found that simple same-day buying rules tested on past US prices all failed to show a profit after costs. Ours may fail too.
