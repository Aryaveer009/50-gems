# 50 GEMS

A practice trading platform for Indian shares, built by two people.
**Practice (paper) trading only. Nothing here can place a real order.**

## Where we are

Stage 1 is done and stage 2 has started. The practice tools run on **made-up prices** and no orders
can reach a broker. The history test on real past prices **failed** on 26 December 2026
(`docs/history-test-result.md`): no rule has been shown to make money.

Built so far:

- Half A: a breakout strategy, the price bar and trade idea formats, and a history tester (run once on
  real prices).
- Half B: a risk engine, a practice broker and order handling, a kill switch, saving and restart
  recovery, price collection into 5-minute bars, market hours and a new-day step, a practice screen
  with a price chart, a clean-day checker and a lasting record of finished practice trades.

Not built yet: a live price connection (needs our own broker accounts), real charges, market
holidays, and anything from stages 3 to 5. Gate 1 is not passed, so stage 4 and real money
do not start. What each of us did and what is next is in
`docs/progress-A.md` and `docs/progress-B.md`.

## Run the tests

In this folder, with Python 3.11:

```
python3.11 -m unittest
```

On Windows:

```
py -3.11 -m unittest
```

## Open the practice screen

In this folder, once:

```
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Then each time:

```
.venv/bin/python -m streamlit run src/gems/screen.py
```

On Windows use `py -3.11` for the first line and `.venv\Scripts\python` in place of
`.venv/bin/python`. Open http://127.0.0.1:8501 in your browser. Press Ctrl+C to stop it.

## The kill switch

The screen has two buttons that turn it on. It stays on, even after a restart, until you release it
yourself in a terminal:

```
python3.11 src/gems/kill_switch.py status
python3.11 src/gems/kill_switch.py on
python3.11 src/gems/kill_switch.py sell-all
python3.11 src/gems/kill_switch.py release
```

On Windows use `py -3.11` in place of `python3.11`. It is kept in the `data` folder, which git ignores.

## Read next

- `docs/brain-file/README.md`: **the brain file.** Read it before starting work, and add to it after.
- `docs/plan.md`: the plan, safety rules and who does what
- `docs/trade-idea.md`: what passes from Half A to Half B
- `docs/history-test-rules.md`: rules for the history test
- `docs/history-test-result.md`: the result (failed)
