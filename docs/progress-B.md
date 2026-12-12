# Progress: Half B

## 13 December 2026
- Done: Half B set up on a Mac. All 8 tests pass there. Wrote the GitHub test run
  (`.github/workflows/tests.yml`). It has not run on GitHub yet.
- Next: after the test run is merged, stage 1: risk engine, practice broker, one screen.
- Blocked: the trade idea format is not approved yet. See the requests below.

### Requests for Half A: trade idea format
Each item was tried on the code on 13 December.

1. `expected_r_after_costs` accepts `"Infinity"`, `"NaN"` and a float. `Infinity` could pass a
   "gain of at least 0.15" check. Please accept only a normal number written as text, or empty.
2. The same agent can be listed more than once, under different families. That could fake
   "three families agree". Please refuse repeated agent names.
3. `idea_id` accepts a number, and `reasons` accepts one string (it becomes single letters).
   Please check the types.
4. A price such as `"abc"` raises `InvalidOperation`, not `ValueError`. Please raise `ValueError`.

### Questions for both of us
- When `expected_r_after_costs` is empty, Half B should block the trade (safety rule 3). Then the
  made-up example can never be bought. Should stage 1 examples carry a made-up number?
- `docs/history-test-rules.md` mentions "NSE tools". Which tools are they? Please confirm they do
  not scrape the NSE website (safety rule 9).
- `docs/plan.md` says tests use `pytest`, but they use `unittest`. Which do we keep?
