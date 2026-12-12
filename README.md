# 50 GEMS

A practice trading platform for Indian shares, built by two people.
**Practice (paper) trading only. Nothing here can place a real order.**

## Where we are

Stage 1: a breakout strategy, a risk engine, a practice broker and a practice screen, all on made-up
prices. The screen shows the strategy's idea, with a made-up expected gain. No rule has been shown to
make money.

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

## Read next

- `docs/plan.md`: the plan, safety rules and who does what
- `docs/trade-idea.md`: what passes from Half A to Half B
- `docs/history-test-rules.md`: draft rules for the history test
