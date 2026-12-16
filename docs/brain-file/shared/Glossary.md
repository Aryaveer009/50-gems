# Glossary

Owner: both
Source files: docs/*.md, src/gems/*.py
Last checked: 2026-12-16

- **Paper trading / practice trading**: pretend trading. No real money, no real order.
- **Bar**: a summary of price movement over 5 minutes (open, high, low, close, volume).
- **Trade idea**: the note Half A hands to Half B: share, buy, stop, target, time limit, reasons.
- **Stop**: a sell order that limits a loss if the price falls to it.
- **Target**: the price where we sell to take the gain.
- **R**: the amount risked on one trade. "0.15 R" means an expected gain of 15% of that amount.
- **Risk engine**: the code that says yes or no to an idea and works out how many shares.
- **Kill switch**: an emergency switch. "Stop buying" or "sell everything". Only the owner releases it by typing RELEASE.
- **Fresh / stale**: a price is fresh if it is recent enough to trust (10 seconds).
- **Clean day**: every watched share has every 5-minute bar for the day.
- **Gate 1 / Gate 2**: hard stops in the plan. Gate 1 is the history test plus 10 clean days.
- **History test**: replaying past prices through the real trading code to see if it would have made money after costs.
- **Slippage**: the gap between the price you expect and the price you get.
- **Breakout**: the price closes above its recent high.
- **NSE / NIFTY 50**: the National Stock Exchange of India and its 50 big shares.
- **Upstox / Fyers**: Indian brokers. Upstox is our choice.
- **SQLite**: a small database in one file.
- **Streamlit**: the tool that makes the practice screen.
- **Pull request**: a request to merge a branch into `main`, reviewed by the other person.
- **Vault**: this folder of notes, opened by Obsidian.
