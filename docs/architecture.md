# 50 GEMS: plan for the 10-agent research system

**Status: proposal by Half B, 24 December 2026. Half A has not agreed to it. Nothing new here is built.** It answers a
longer brief Half B wrote. Where it differs from `docs/plan.md` or `docs/agents-design.md`, those still hold until
both of us agree a change. No file in `src/` or `config/` changes while the history test freeze is on.

## 1. What the repository has today

| Area | Exists, with tests | Missing |
|---|---|---|
| Prices | Live 5-minute collection, gap checks, history loader (not yet run) | Index and sector bars, corporate actions |
| Strategies | Breakout | Momentum, mean reversion (ideas only: pull request 46) |
| Validation | History test: costs, slippage, random-buying comparison, 6 pass rules, one judged period | Walk-forward, Sharpe, Sortino, drawdown and the other measures |
| Risk | Risk engine with hard veto, limits in `config/risk.yaml`, kill switch | Correlation, VaR, expected shortfall, liquidity limit |
| Execution | Practice broker, stops, 15:00 sell, restart recovery, trade record | Practice trading on live prices (`live.py` is not connected) |
| Screen | Streamlit practice screen and market page | News, watchlists, agent reports, performance |
| Agents | A four-agent rule panel on a local branch, not committed | News, fundamentals, bull, bear |
| Data shapes | `Bar`, `TradeIdea`, `Decision`, `Order`, `Trade` | News event, agent report, backtest result |

**Kept as they are:** Python 3.11, code in `src/gems/`, `unittest`, SQLite, Streamlit, plain dataclasses, tests on
Ubuntu and Windows. The brief suggests other folders and tools; changing them now would rebuild what works.

## 2. Architecture

One program runs fixed steps in order. Agents write reports; they never talk freely to each other. Code makes the
decision, and the risk engine can veto it. New packages are added only when they have real code in them.

## 3. The 10 agents

```mermaid
flowchart TD
    D[Price and news data] --> A2[2 Data and screening]
    A2 --> A1[1 News]
    A2 --> A3[3 Fundamentals]
    A2 --> A4[4 Technical]
    A2 --> A5[5 Quant signals]
    A1 & A3 & A4 & A5 --> A7[7 Bull case]
    A1 & A3 & A4 & A5 --> A8[8 Bear case]
    R[(Strategy registry)] --- A6[6 Validation]
    A5 --> A6
    A6 & A7 & A8 --> O{Orchestrator: fixed rules in code}
    O --> A9[9 Risk: hard veto]
    A9 --> A10[10 Practice execution and journal]
```

| Agent | First version | AI model needed? | Status |
|---|---|---|---|
| 1 News | Collect headlines, match shares, word-list sentiment | No. A local model later, an outside AI only if agreed | New |
| 2 Data and screening | Ranked watchlist | No | Data exists, ranking new |
| 3 Fundamentals | Earnings-date warning first | No | Waits for a data source |
| 4 Technical | Indicators with stated settings | No | VWAP only so far |
| 5 Quant signals | Registry strategies | No | Breakout exists |
| 6 Validation | The history test, plus walk-forward | No | Partly exists |
| 7 Bull | Lists the evidence for, with sources | Later, optional | New |
| 8 Bear | Lists the evidence against, can delay a trade | Later, optional | New |
| 9 Risk | The risk engine | Never | Exists |
| 10 Execution and journal | Practice broker and trade record | Never | Exists, not live |

The first version of every agent is plain code, so it costs nothing and gives the same answer every time.

## 4. Inputs and outputs

| Agent | Reads | Writes |
|---|---|---|
| 1 | Headlines and official releases | `NewsEvent`, `AgentReport` |
| 2 | Bars, share list | `Watchlist` |
| 3 | Point-in-time company figures | `AgentReport` |
| 4, 5 | Finished bars | `AgentReport`, `TradeIdea` |
| 6 | History, `StrategyDefinition` | `BacktestResult`: PASS, FAIL or INSUFFICIENT_EVIDENCE |
| 7, 8 | Reports from 1 to 5 | `AgentReport` |
| 9 | `TradeIdea`, account | `Decision` |
| 10 | Approved `Decision` | `Order`, `Trade`, journal line |

Proposed new shapes, every time with a time zone:

- `NewsEvent`: event_id, source, link, headline, published_at, seen_at, symbols, sector, kind, sentiment,
  relevance, method and its version, duplicate_of.
- `AgentReport`: report_id, agent, agent_version, symbol, as_of, data_version, vote (for, against, abstain),
  evidence and evidence against (each with source and time), missing data, data status.
- `StrategyDefinition`: name, version, reason it should work, fixed logic, settings, tries, when not to trade.
- `BacktestResult`: strategy and version, data range, settings, costs, measures, verdict, reasons.

`seen_at` matters: a test may use a headline only from the moment we actually had it.

## 5. Data flow

Before the open: collect headlines and releases, check event dates, build the watchlist. During the day: finished
bars, then agents 1, 4 and 5 separately, then bull and bear, then the fixed rules, risk, and a practice order. After
the close: check the bars, record results, compare what was expected with what happened.

Stale or missing data means no trade. A strong bull case cannot override failed validation or a risk veto.

States: DATA_PENDING, DATA_VALIDATED, WATCHLIST_CREATED, ANALYSIS_COMPLETE, HYPOTHESIS_CREATED, STRATEGY_VALIDATED,
ADVERSARIAL_REVIEW_COMPLETE, RISK_APPROVED, PAPER_ORDER_SUBMITTED, POSITION_OPEN, POSITION_CLOSED, TRADE_REJECTED,
SYSTEM_ERROR.

Final answers: APPROVED_FOR_PAPER_TRADING, REJECTED, WAIT_FOR_CONFIRMATION, INSUFFICIENT_DATA, RISK_VETO,
SYSTEM_ERROR.

## 6, 13. Who owns what, and where the halves meet

The brief splits the work differently from how it has been built. Proposal: **do not move existing code.**

| Half A (brain) | Half B (hands) | To agree |
|---|---|---|
| Strategies, history test, what each agent concludes | Price and news collection, risk, practice broker, journal, screen | `NewsEvent`, `AgentReport`, orchestrator, `config/`, `requirements.txt` |

The halves meet at the data shapes in section 4 and at `TradeIdea`. Both of us approve any change to a shared one.

## 7. First algorithms

| Algorithm | Idea | Data and horizon | Weakness | Check needed | Computer cost |
|---|---|---|---|---|---|
| Relative volume, same time of day | Unusual trading draws attention | 20 days of bars, same day | Volume has no direction | Does it change later results? | Tiny |
| Relative strength | Strong shares may stay strong | Bars for all shares, same day | Reverses on turning days | History test | Tiny |
| Time-series momentum | A move may continue | Bars, same day | Loses in choppy markets | Walk-forward | Tiny |
| VWAP deviation | A stretched price may come back | Bars with volume, same day | Buys into real bad news | Walk-forward | Tiny |
| Word-list news sentiment | Good and bad words hint at direction | Headlines, same day | Misses context and "already known" | Event study on saved headlines | Tiny |

All belong in the first version. Settings are written down before testing, and each version counts as a try.

## 8. Later algorithms, in order

1. A finance sentiment model running on the Mac (FinBERT), compared with the word list.
2. Logistic and ridge regression, as simple baselines.
3. Random forest, then gradient boosting, only if the simple ones show something.
4. Market-state rules; then pairs trading, Kalman, Bayesian methods.
5. Monte Carlo for stress tests only. It does not prove a strategy predicts anything.

No reinforcement learning, deep networks or AI price prediction without a reason from the steps before.

## 9. Testing strategies

- First, the breakout history test exactly as agreed (`docs/history-test-rules.md`). It is Gate 1.
- New ideas are built and walk-forward tested on **2022 and 2023 only**. 2024 to 2026 stays unseen.
- Fit everything on earlier data, judge on later data, never shuffle. Include costs and slippage.
- Report the number of tries, the sample size and a verdict of PASS, FAIL or INSUFFICIENT_EVIDENCE.
- **News cannot be tested on the past yet.** The Upstox news feed goes back 7 days, so we start saving now. GDELT
  has longer history and is free with a citation, but its coverage of our shares is unchecked.

## 10. Practice trading

Connect the existing practice session to the live collector, so approved ideas become practice orders with costs.
It is in `src/`, so it waits for the freeze to end. Stages: research, backtested, out-of-sample checked, practice
trading, under review, then a separate decision about real money. Real money needs at least 60 trading days and
200 practice trades positive after costs (`docs/plan.md`).

## 11. Risk

The current limits stay: 0.25% of capital at risk per trade, at most 5 positions, sector and daily-loss limits, an 8%
drawdown stop, stale-data veto, no borrowing, no short selling. A bearish view means **do not buy**. To add, with both
agreeing: correlation and liquidity limits, VaR and expected shortfall as reports. A stop is not a guaranteed
maximum loss.

## News sources looked at

| Source | What we know | Still to check |
|---|---|---|
| [Upstox News API](https://upstox.com/developer/api-documentation/get-news/) | Per share, last 7 days, 30 shares per call; the docs list News for the free read-only token | Tried 24 December: it works, but is thin (25 articles in 7 days, none for 2 of 10 shares). Whether its text may go to an AI is not stated |
| [PIB](https://www.pib.gov.in/ViewRss.aspx), [RBI](https://rbi.org.in/pressreleases_rss.xml), [SEBI](https://www.sebi.gov.in/rss.html) feeds | Official government, central bank and regulator releases | Reuse terms |
| [GDELT](https://gdeltproject.org/about) | World news, free with a citation | Coverage of Indian shares |

The exchange's website is never scraped.

## 12. Folders, when there is code

```
src/gems/news/        collectors and sentiment
src/gems/agents/      one file per agent
src/gems/orchestrator.py
src/gems/strategies/  one file per strategy (exists)
tools/                trials that are not yet part of the system
```

## 14. Dependencies

Now: `streamlit`, `protobuf`, `websockets`. The first news version needs nothing new. Later, each asked first:
`pandas`, `numpy`, `scikit-learn`, `statsmodels`, `lightgbm`, `transformers` and `torch` for FinBERT. Not now:
FastAPI, PostgreSQL, Redis, Docker, agent frameworks. A fixed list of steps in Python is enough.

## 15. Tests

Keep `unittest` and the automatic run on every pull request. Add: known-value tests for each indicator, no use of
later data, repeatable backtests, news duplicates and times, risk veto, duplicate orders, part fills, lost feeds,
and one full practice day from start to finish. No test needs an AI model.

## 16. Assumed, and still unknown

Assumed: NSE, buy only, same day, the 10 shares in `data/watch.txt`, practice capital of 1,00,000 rupees.

Unknown: whether Half A agrees; a fundamentals data source; whether Upstox prices or news may be sent to an outside
AI (until it is clear, they are not); any budget for a paid AI.

## 17. Order of work

| Step | What | Who | Waits for |
|---|---|---|---|
| 1 | News headlines collected and saved | Half B | Trial works (`tools/news_fetch.py`) |
| 2 | Word-list sentiment and event dates | Both agree owner | Step 1 |
| 3 | Watchlist ranking | Half B | Nothing |
| 4 | History test of the breakout | Half A | Their go, about 4 hours of running |
| 5 | Momentum and mean reversion, walk-forward on 2022 and 2023 | Half A | Step 4 |
| 6 | Agent reports, bull, bear, orchestrator | Both | Data shapes agreed |
| 7 | Practice trading on live prices, journal, screen | Half B | Freeze over |
| 8 | Models and later algorithms | Both | Evidence from 5 to 7 |

Trials in `tools/` may run ahead of this, clearly marked as untested.
