# Screen and demo

Owner: Half B
Source files: src/gems/screen.py, src/gems/demo.py, tests/test_screen.py, README.md
Last checked: 2026-12-16

**The screen never enforces money rules. The server and execution do.** [docs] (rule 8)
- Start: `.venv/bin/python -m streamlit run src/gems/screen.py`, then open http://127.0.0.1:8501. Needs `requirements.txt` (Streamlit 1.68.0). Only this computer can open it. [docs] README.md
- It plays one of eight **made-up** price stories (target, stop, jump past the stop, buy never fills, time limit, blocked because data is old, blocked because the idea is old, blocked because there is no expected gain). [code] demo.py
- The breakout strategy makes the idea from made-up bars. Its expected gain is made up (0.20) and labelled so. [code]
- It shows the chart, the candles as a table, two kill switch buttons, the idea and what happened. [code]
- It does not save trades and does not use live prices. [docs]
- 9 tests; they are skipped when Streamlit is not installed. [code]
