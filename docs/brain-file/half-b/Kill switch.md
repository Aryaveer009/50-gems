# Kill switch

Owner: Half B
Source files: src/gems/kill_switch.py, tests/test_kill_switch.py, README.md
Last checked: 2026-12-16

**Anything may turn it on. Only the account owner turns it off, by typing the word RELEASE in a terminal.** It is a small file in `data/`, so it stays on after a restart. [code]

- States: "stop buying" and "sell everything". "Sell everything" is never weakened to "stop buying". [code]
- A damaged or unreadable file counts as on. [code]
- Commands: `python3.11 src/gems/kill_switch.py status | on | sell-all | release`. Windows: `py -3.11`. `release` refuses without a terminal. [docs] README.md
- If its file cannot be written (full disk), it still counts as on in the running program; it is cleared by a restart or a later good write plus the owner's release. [code] (pull request 19)
- The data folder can be changed with the `GEMS_DATA_DIR` setting. [code]
- The practice screen has two buttons that turn it on. [code]
- Open question: after an 8% drop, release does not reset the high point, so it turns on again at the next look. [docs]
- 12 tests. 17 of 17 rule-breaks caught (kill switch and recovery together). [docs]
