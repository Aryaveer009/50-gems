# Half B overview

Owner: Half B (Virinchi8)
Source files: src/gems/*.py (Half B files), docs/progress-B.md, tests/
Last checked: 2026-12-16

Half B is "the hands": it decides if a trade idea is safe and carries it out on a practice broker. Everything here runs on **made-up prices**. [docs]

| Part | Note | State |
|---|---|---|
| Risk rules | [Risk engine](Risk%20engine.md), [Risk limits code](Risk%20limits%20code.md) | Done, merged |
| Practice broker | [Practice broker](Practice%20broker.md) | Done, merged. No charges or slippage |
| Order handling | [Execution](Execution.md) | Done, merged. Later fixes merged in pull requests 16 and 19 |
| Kill switch | [Kill switch](Kill%20switch.md) | Done, merged |
| Saving and recovery | [Store](Store.md) | Done, merged |
| Price feed to bars | [Price feed](Price%20feed.md), [Bar store](Bar%20store.md), [Live session](Live%20session.md) | Done, merged, no broker connected |
| Practice screen and chart | [Screen and demo](Screen%20and%20demo.md), [Chart](Chart.md) | Done, merged. Made-up prices only |
| Clean-day checker | [Collection report](Collection%20report.md) | Done, merged |
| Live Upstox connection | [Live price connection](Live%20price%20connection.md) | Open pull request 22, never connected |
| Bar checker | [Bar checker](Bar%20checker.md) | Open pull request 23 |
| Day runner, setup check | [Collection day and setup check](Collection%20day%20and%20setup%20check.md) | Open pull request 24 |
| Lasting trade record | [Trade record](Trade%20record.md) | Done, merged |

## Not built
- A tried-and-working live connection: built, but Half B's Upstox account is not open yet. [said]
- Portfolio screens, alerts, unattended practice trading (stage 3). [docs]
- A real broker connection (stage 5). [docs]
- Market holidays. [docs]

Half B's work log: see the day notes in [the progress notes](../../progress-B.md).
