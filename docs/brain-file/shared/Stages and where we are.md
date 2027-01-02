# Stages and where we are

Owner: both
Source files: docs/plan.md section 5, docs/progress-A.md, docs/progress-B.md
Last checked: 2026-12-31

## The stages [docs]
| Stage | Half A (brain) | Half B (hands) | Done when |
|---|---|---|---|
| 0 Set up | Folder, private repo, trade idea format, one test | Approve the trade idea format | Both can run the test |
| 1 One trade start to finish | Breakout strategy on made-up prices | Risk engine, practice broker, one screen | A made-up trade goes from idea to sold, with tests |
| 2 Real past prices | Test rules approved, then 5-minute history and the history test | Live price collection, kill switch, restart recovery | **Gate 1**: positive after costs on unseen data |
| 3 Grow | More strategies, first agents | Portfolio screens, alerts, unattended practice trading | 20 practice days, nothing held after 15:00, records agreeing |
| 4 AI debate | AI agents and a real debate | Debate screen, two practice accounts side by side | **Gate 2**: keep it only if it helps |
| 5 Real broker | Keep testing agents | Broker sandbox, daily login, fixed IP, backups | Every failure drill passes |

Gate 1 is a hard stop. If it fails, do not go on to stage 4 or towards real money. Real money needs at least 60 trading days and 200 practice trades positive after costs, then each person decides alone. [docs]

## Where we are on 2026-12-26
- **Stage 1: done**, on made-up prices.
- **Stage 2:** the history test ran once and **failed** (docs/history-test-result.md). Clean collection days: 2 of 10
  (21 and 23 December, Half B's note).
- **Gate 1 is not passed.** Stage 4 and real money do not start. The plan says: rethink the ideas.
- **31 December 2026:** we stopped collecting clean days, and Gate 1 no longer asks for them (see Decisions).

## Warning in the plan [docs]
Earlier notes on a design like this, not checked by us, found that simple same-day buying rules tested on past US prices all failed to show a profit after costs. Ours may fail too.
