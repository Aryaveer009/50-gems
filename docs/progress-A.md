# Progress: Half A

## 12 December 2026
- Done: stage 0 set up on one Mac. Trade idea format drafted with tests.
- Next: invite partner to the private GitHub repository. Then the breakout strategy on made-up prices.
- Blocked: nothing. History test rules still need approval before any price history is downloaded.

## 13 December 2026
- Done: price bar format and the breakout strategy, with tests, on made-up prices only. Pushed
  straight to `main` (agreed for this change). Checked in a temporary copy with Half B's three open
  pull requests: all 80 tests pass together. With a MADE-UP expected gain a breakout idea goes from
  buy to sold; without one the risk engine blocks it.
- Next: answer Half B's requests and questions in their `docs/progress-B.md`, and review their
  three pull requests.
- Blocked: the trade idea format is not approved yet. History test rules still need approval.
- Later: merged Half B's pull request 1. Made the four trade idea fixes on the branch
  `half-a/trade-idea-fixes`. It must wait until pull requests 2 and 3 are in, because four of
  their tests build the bad values that the format now refuses.
- Later: reviewed and merged pull requests 2, 3, 4 and 5. Added an end-to-end test
  (`tests/test_stage1.py`): a breakout idea, with a made-up expected gain, goes from buy to sold.
  `docs/plan.md` now says `unittest`.
- Next: agree requests 5 and 6 and approve the trade idea format with Half B. Approve the history
  test rules before any price history is downloaded. Then stage 2: real past prices.
- Blocked: a 5-minute price source (needs a broker account).

## 14 December 2026
- Done: reviewed and merged Half B's pull requests 7 to 11. Changed the draft test rules to match
  the code. Wrote the history tester (`src/gems/history_test.py`), with tests, on made-up prices.
  On 750 made-up days of purely random prices it averaged -0.016 R before costs (standard error
  0.018), so it shows no false profit there. That is not a result about any real share.
- Next: approve the test rules. Open an Upstox account for past prices (Fyers' terms rule out
  paper trading). Get past NIFTY 50 lists and sectors.
- Not built yet: loading Upstox prices into the tester, real charge rates, and what to do with
  days that have missing bars (today the tester stops).

## 15 December 2026
- Done: approved the history test rules as Half A, with one added line: a share with a missing
  5-minute bar is left out for that day.
- Next: Half B approves the rules. The price loading must follow the missing-bar line.

## 26 December 2026
- Done: downloaded the 2022 to November 2026 history, checked it, and ran the history test once. **It failed**
  (docs/history-test-result.md).
- Next: agree with Half B what idea to try next. It is judged only on market days after today.
- Blocked: Gate 1 is not passed, so stage 4 and real money do not start.

## 31 December 2026
- Done: stopped collecting clean days (agreed with Half B) and took the 10-day rule out of Gate 1.
- Next: agree with Half B what to try next.
- Blocked: Gate 1 is not passed, so stage 4 and real money do not start.
