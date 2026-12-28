# Half A's answer to the 50 GEMS research-platform brief

**Status: draft by Half A, 25 December 2026. Nothing here is agreed.** This is the "first deliverable before coding"
(section 15 of the brief). No code, setting or rule was changed. It builds on Half B's `docs/architecture.md` and does
not replace it. Where it differs from `docs/plan.md`, the plan holds until both of us change it.

## The short answer

The brief is good on the things that matter most: code (not an AI) decides money, the risk engine can veto, tests use
later data only, paper trading comes first, and a small working base comes before ten agents. Keep all of that.

Push back on these:

| The brief says | Our answer |
|---|---|
| Half A does news and analysis, Half B does strategies and testing | No. `docs/plan.md` has Half A as the brain and Half B as the hands, and the code follows it. Do not swap. |
| A new folder layout, Pydantic, FastAPI, PostgreSQL | Not now. It rebuilds working code and breaks the freeze. Add only what has a use. |
| Ten agents | Ten **roles** are fine. Most are plain code. At most 5 ever use an AI model, starting with one (`docs/agents-design.md`). |
| Many algorithms, sections A to P | Each new one is another try, and more tries make a lucky result more likely. Two or three, written down first. |
| Short trades | No. We only buy. A bearish view means "do not buy". |
| `.env.example` for settings | Fine as a list of names. Keys stay in `~/.gems`, never in the project folder. |
| Walk-forward testing | Yes, but only on 2022 and 2023. 2024 to 2026 is judged once. |

**The biggest gap in the brief:** it does not mention trading costs as a design limit. Half B measured that on 5-minute
bars, costs are about 1.6 R a trade. A same-day idea whose stop is that small needs to win about 85% of the time to
break even. Every new idea has to pass this sum **before** it is tested.

## Decide before the first history result is seen

1. **What may a second strategy be judged on?** The rules say "If it fails: stop. No new versions on these dates."
   `docs/strategy-recipe.md` says a second strategy gets its own test. We must agree now which dates it may use and how
   much harder its pass rule is. After a result is seen, any answer will look like moving the goalposts.
2. **Research code must not read 2024 to 2026.** The download holds all years in one file. Anything we build to compare
   ideas should refuse dates after 31 December 2023.

## 1. What the repository has today

| Area | State |
|---|---|
| Prices | Live 5-minute collection on 10 shares (2 clean days of 10). History from 2022 downloading now, not yet checked. |
| Strategy | Breakout on 15-minute candles for the history test; the 5-minute one for practice. Neither shown to make money. |
| Testing | History test with costs, slippage, random-buying comparison and 6 pass rules. No result yet. |
| Risk | Risk engine with veto, limits in `config/risk.yaml`, kill switch. |
| Execution | Practice broker, stops, 15:00 sell, restart recovery, trade record. |
| Trial code in `tools/` | Ten rule-based agents, idea scanner, indicators, news and company data savers, results report, dashboard, local web service, practice day (not switched on). |
| Missing | Walk-forward testing, index and sector prices, drawdown and Sharpe in the history test, a strategy list, AI agents. |
| Tests | 519 pass. GitHub runs them on Ubuntu and Windows. |

Out of date: `README.md` says no live price connection exists, and `docs/architecture.md` section 1 says the agent
panel is not committed and the history loader has not run.

## 2. Architecture

One program, fixed steps, no free conversation between agents:

```
prices and news -> checks (fresh? complete?) -> screen -> independent reports -> fixed rules -> risk veto -> practice order -> journal
                                                              ^
                                      history test: decides which strategies may be used at all
```

## 3. The 10 roles

```mermaid
flowchart TD
    D[Saved prices and news] --> S[2 Screening: code]
    S --> N[1 News: code, AI later]
    S --> F[3 Company facts: code]
    S --> T[4 Technical: code]
    S --> Q[5 Signals: code]
    N & F & T & Q --> B[7 Bull: code, AI later]
    N & F & T & Q --> R[8 Bear: code, AI later]
    V[6 Validation: history test] --- Q
    B & R & V --> O{Fixed rules}
    O --> K[9 Risk: code only, hard veto]
    K --> E[10 Practice broker and journal: code only]
```

Trial versions of all ten exist in `tools/agent_team.py`. They are untested as predictors and decide nothing real.

## 4. Agent inputs and outputs

| Role | Reads | Gives |
|---|---|---|
| 1 News | Headlines with the time we saw them | Events, per share |
| 2 Screening | Bars for the watched shares | Ranked list with data status |
| 3 Company facts | Figures, only from the time saved | Background lines |
| 4 Technical | Finished bars | Trend and level readings |
| 5 Signals | Finished bars, strategy list | `TradeIdea` |
| 6 Validation | History, one strategy | PASS, FAIL or INSUFFICIENT_EVIDENCE |
| 7 Bull, 8 Bear | Reports 1 to 5 | Reasons for and against |
| 9 Risk | `TradeIdea`, account | `Decision` |
| 10 Journal | Approved `Decision` | Order, fill, result |

One report shape for every role that speaks:

```
AgentReport: report_id, agent, agent_version, symbol, as_of (with time zone), data_version,
             vote (for / against / abstain), evidence[], evidence_against[], missing[], sources[]
```

A badly formed or late report counts as abstain. A report can block an idea and can never create one.

## 5. Data flow

Before the open: save news and company figures, check the watch list. Each finished candle: check data is complete and
fresh, run signals, collect reports, apply the fixed rules, ask risk, send a practice order. After the close: check the
day's bars, record results, compare them with what the history test expected.

## 6. Shared shapes and interfaces

| Shape in the brief | Today | Do |
|---|---|---|
| MarketBar | `Bar` | Keep |
| TradeHypothesis, TradeProposal | `TradeIdea` (already has a slot for agent answers) | Keep |
| RiskDecision | `Decision` | Keep |
| OrderRequest, OrderStatus, Position, journal | In the practice broker, risk engine and trade record | Keep |
| AgentReport, NewsEvent, StrategyDefinition, BacktestResult | Missing or loose in `tools/` | Add as plain dataclasses, agreed by both, when the code using them moves to `src/` |
| Instrument, FundamentalRecord, TechnicalSignal, QuantSignal | Missing | Only when something needs them |

The halves meet at `TradeIdea` and `AgentReport`. Changing either needs both of us.

## 7. First algorithms

The first milestone asks for one momentum and one mean-reversion strategy. Half B's `momentum` and `zscore_reversion`
ideas are the natural pair. As written they use 5-minute bars and a 90-minute limit, so **rewrite both on 15-minute
candles before any test**, and count that as their one try.

| | Momentum | Return from an unusual low |
|---|---|---|
| Idea | A strong rise may go on while large orders are filled | A price pushed far below its recent average may come part way back |
| Data | Same-day bars | Same-day bars |
| Purpose and horizon | Buy, out the same day | Buy, out the same day |
| Weakness | A sudden turn | Buys into a real fall |
| Check needed | Cost sum, then 2022-2023 quarter by quarter | The same |
| Computer cost | Tiny | Tiny |
| First version? | Yes | Yes |

With 15-minute candles, a z-score over 20 candles cannot speak until the afternoon. That has to be settled when it is
written down, not after seeing results.

Screening uses relative volume at the same time of day and relative strength. Neither is a strategy by itself.

## 8. Later, in this order

1. Logistic and ridge regression as simple yardsticks.
2. Random forest, then gradient boosting, only if a simple method shows something.
3. A finance sentiment model on the Mac, once enough headlines are saved.
4. Market-state rules, then pairs trading, Kalman and Bayesian methods.
5. Monte Carlo only to stress-test losses. It proves nothing about prediction.

No reinforcement learning, deep networks or AI price guessing.

## 9. Testing and validation

1. Check the downloaded data for gaps and jumps, before any result.
2. Run the breakout history test once, as agreed. That is Gate 1.
3. New ideas: cost sum first, then written down, then 2022-2023 only.
4. Walk-forward: needed when a setting is chosen. Choose on 6 months, judge on the next 3, move on. A fixed rule with
   nothing to choose is reported quarter by quarter instead.
5. Keep a count of every version tried.
6. Judging on later dates waits for decision 1 above. Practice trading on new days is the cleanest check.

## 10. Paper trading

The pieces exist: `tools/practice_day.py` runs beside collection with the pretend broker. It is not switched on. One
thing to agree first (Half B asked): it fills in the "expected gain" with the required minimum, so that check blocks
nothing. That is acceptable **only** if every such trade is labelled as measuring, not as approved.

Stages for a strategy: research, backtested, checked on unseen data, practice, under review, then a separate decision
about real money (at least 60 days and 200 practice trades positive after costs).

## 11. Risk

Keep the limits in `config/risk.yaml`. Missing from the brief's list: a correlation limit, a liquidity limit, and
value-at-risk and expected-shortfall reports. None is needed for Gate 1; adding any changes `config/`, so it waits for
the freeze to end. No Kelly sizing. A stop is not a guaranteed maximum loss.

## 12. Folders

Keep `src/gems/`, `config/`, `docs/`, `tests/`, `tools/`. Add `src/gems/agents/` when the first agent is real. No empty
folders.

## 13. Who does what

| Half A | Half B | Both agree |
|---|---|---|
| Strategies, history test, research on 2022-2023, what agents conclude | Collection, news and company data, practice broker, risk, journal, screens | Shapes, `config/`, `requirements.txt`, storage |

Only the needed documents: `docs/strategy_registry.md` (name, logic, settings, tries) is worth adding. Decisions are
already kept in `docs/brain-file/shared/Decisions.md`, and the workflow in `docs/plan.md` section 8.

## 14. Dependencies

Now: `streamlit`, `protobuf`, `websockets`. Nothing new for the steps below. Later, asking first: `numpy`, `pandas`,
`scikit-learn`, `statsmodels`.

## 15. Tests

Keep `unittest` and the GitHub run. Add with each new piece: known-answer tests for indicators, a test that research
code refuses dates after 2023, a test that no later bar is used, and repeatable results. No test needs an AI model.

## 16. Assumed and unknown

Assumed: NSE, buy only, same day, practice capital 1,00,000 rupees, no paid AI before Gate 1.

Unknown: whether the history data is complete enough; whether Upstox prices or news may be sent to an outside AI (until
clear, they are not); a company-data source we may rely on; any budget.

### Half B's five questions (Half A's suggested answers)

1. Agents as the main direction? Not before Gate 1.
2. Rule-based panel before then? Yes, as a trial in `tools/` that decides nothing.
3. News source? Official feeds and Upstox news, for private use, once their terms are read.
4. Who pays for an AI? No paid AI before Gate 1.
5. Upstox prices to an outside AI? No, not without a clear yes.

## 17. Order of work

| Step | What | Who | Waits for |
|---|---|---|---|
| 1 | Finish the download, check the data | Half A | Running now |
| 2 | Agree what a second strategy may be judged on | Both | Nothing. Must be before step 3 |
| 3 | Run the history test once | Half A | Steps 1 and 2, Half A's go |
| 4 | Strategy list, and a 2022-2023-only loader in `tools/` | Half A | Step 1 |
| 5 | Momentum and unusual-low on 15-minute candles, 2022-2023 | Half A | Step 4 |
| 6 | 10 clean days | Half B | Market days |
| 7 | Practice trading on live prices, journal, screen | Half B | The open point in section 10 |
| 8 | Shared `AgentReport`, then the first AI agent | Both | Gate 1 |

If the history test fails, stop at Gate 1 and rethink before steps 7 and 8 count for anything.
