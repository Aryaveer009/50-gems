# 50 GEMS: the plan

Our shared plan. "I" means each of us.

## 1. How to work with me

- I am a beginner. Explain in plain, short words.
- Keep going to the next step without asking me to continue.
- Ask me first before: committing or pushing to git, installing or downloading anything, spending money, creating accounts, or sending anything outside my computer.
- Report honestly. If a test fails or something is unproven, say so.
- Never ask me to paste a password or key into chat.

## 2. What we are building

**We started from scratch on 12 December 2026. Code now exists: see the README for where we are.**

50 GEMS is a trading intelligence platform. The long-term goal is 50 specialised "agents" in 10 departments (technical, quantitative, fundamental, news, macro, risk, algorithmic, market psychology, predictive, senior management), with an independent risk engine, replaceable broker connections and a dashboard a beginner can use.

The flow: market data → agents → debate → senior management → risk approval → trade decision → execution → broker → portfolio monitoring.

- **Market:** India (NSE shares) first, US much later. Same-day trading.
- **Proposed starting choices:** buying only, no short selling, no borrowed money.
- **Two people, long-term, no deadline.**
- **Final goal:** real orders, each person only through their own authorised account. Until then, paper (practice) trading only.

Start small. A few agents that are tested beat 50 that are not. Do not create empty placeholder code for agents or features we have not reached.

## 3. Safety rules that must never be broken

1. Paper trading is the default. Real money needs the account owner's explicit setting and confirmation, broker authorisation and independent risk approval.
2. No AI agent or management agent can override or loosen a hard risk limit.
3. No trade if market data is stale, risk checks fail, the broker connection is uncertain, an order's status cannot be verified or information is missing.
4. An order accepted by a broker is not a filled order. Always read the status back.
5. Protect against duplicate orders, handle retries and lost connections, and keep an emergency kill switch. Only the account owner releases it, by typing it themselves.
6. No keys, tokens or passwords in source code, in the project folder or in the browser. They live in a `.gems` folder in the user's home folder.
7. Never invent prices, results, performance, confidence or agent messages. Label sample data clearly.
8. The screens never enforce money rules. The server and execution do.
9. Never scrape the National Stock Exchange website, and never build in a tool that collects data that way.
10. The first real money needs the owner's authorisation, a very small limit and their approval of every order.

## 4. Starting design

- Python 3.11. Code must run on both Mac and Windows.
- Keep it simple at first: SQLite for storage and a Streamlit dashboard. Move to PostgreSQL and a React dashboard only when we both agree it is needed.
- Folders: `src/gems` (code), `config`, `docs`, `tests`.
- Automated tests with Python's built-in `unittest` from the first day.
- AI language models only from stage 4, because they cost money.

**How a paper trade is decided**
1. When a 5-minute bar completes, a strategy looks at each watched share.
2. A setup becomes one trade idea: buy now, stop 1.5 times the recent range below, target twice that distance above, within the time limit in `config/risk.yaml` (at most 270 minutes) and never past 15:00. The history test reads the breakout on 15-minute candles (`docs/breakout.md`).
3. Agents answer from past data or abstain.
4. A purchase needs an expected gain after costs of at least 0.15 of the amount risked. Once there are enough agents, at least three different families must agree.
5. The risk engine approves or blocks it.
6. Execution sends it to a practice broker, places a stop under every filled share, cancels unfilled buys after 60 seconds and sells everything by 15:00 India time. "No trade" is a normal result.

**Starting risk limits** (`config/risk.yaml`): 0.25% of capital risked per trade; one position at most 20%; at most 80% invested; at most 5 positions; one sector at most 40%; daily loss of 1% stops new buying; 3 losses in a row or 8 buys in a day stop new buying; an 8% drop from the peak stops everything; reward at least 1.5 times risk; a stop is required; no borrowing. Real money, if ever enabled: at most ₹25,000 a day, and 20 buys approved by hand before any automatic ones.

## 5. The stages

| Stage | Half A: the brain | Half B: the hands | Done when |
|---|---|---|---|
| 0. Set up (Half A only) | Project folder, private GitHub repository, trade idea format, one test | Approve the trade idea format | Both can run the test |
| 1. One trade, start to finish | One breakout strategy on made-up prices | Risk engine, practice broker, one screen | A made-up trade goes from idea to sold, with tests |
| 2. Real past prices | Test rules approved, then 5-minute history and the history test | Live price collection, kill switch, restart recovery | **Gate 1:** positive after costs on unseen data, and 10 clean days of collection |
| 3. Grow | More strategies and the first agents | Portfolio screens, alerts, unattended practice trading | 20 practice days, nothing held after 15:00, records agreeing |
| 4. AI debate | Claude agents and a real debate | Debate screen, two practice accounts side by side | **Gate 2:** we keep it only if it helps |
| 5. Real broker | Keep testing agents | Broker sandbox, daily login, fixed IP, backups | Every failure drill passes |

**Gate 1 is a hard stop.** If it fails, do not go on to stage 4 or towards real money. Rethink the ideas. Real money needs at least 60 trading days and 200 practice trades positive after costs, and then each of us decides alone.

A warning from earlier notes on a design like this, not checked by us: simple same-day buying rules tested on past US prices all failed to show a profit after costs. Expect that ours may fail too.

## 6. Prices

- Daily prices are not enough. Same-day trading needs 5-minute bars.
- Options: Upstox (history from 2022) or Fyers (free plan, last 1 year). Check the current price and terms on the broker's own pages before choosing.
- Each person uses their own broker account. Do not share keys or downloaded price data.
- Write down the history test rules **before** downloading the history.

## 7. Where the halves meet

A **trade idea** passes from Half A to Half B: share, buy price, stop, target, time limit, each agent's answer and the reasons. It is written down in `docs/trade-idea.md`. Half A writes it and Half B approves it. After that each half works alone using made-up examples.

## 8. Rules for working together

- Private GitHub repository. Nobody pushes straight to `main`: work on a branch, open a pull request, and the other person approves it.
- Change only your own half. If you need something in the other half, write the request for your partner instead of editing it.
- These need both of us to agree: the trade idea format, `config/risk.yaml`, storage changes and code both halves share.
- Keys, holdings files and downloaded price data never go into git.
- Commit with your own name and email, with **no AI co-author or attribution**.
- At the end of each work session, add a few lines to `docs/progress-A.md` or `docs/progress-B.md` (your half only): what was done, what is next, what is blocked.
