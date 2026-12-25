# Request to Half A: a panel of agents, and making it the point of the project

**Status: draft by Half B, 24 December 2026. Nothing here is decided.** It would change `docs/agents-design.md` and
the order of the stages in `docs/plan.md`, so it needs both of us. No file in `src/` or `config/` changes.

## What Half B wants

Each agent does one job (charts, news and so on), they are combined into one decision, and each day we can see
which watched shares look bullish or bearish, what to trade and when.

## What exists now: `tools/agent_panel.py`

Four agents, all plain rules on the saved bars. No AI model, no cost, no price leaves the computer.

| Agent | Its one job |
|---|---|
| chart | Is the share above or below the day's average price, and higher or lower than an hour ago? |
| volume | In the last hour, was there more trading in rising bars or in falling ones? |
| strength | Is it one of the strongest or weakest of the watched shares since the open? |
| market | Are most watched shares above their open, or most below? Same vote for all. |

Each votes up, down or nothing. **Code adds the votes**: 2 or more net is bullish, 2 or more against is bearish.
For a bullish share it shows the latest entry idea (breakout or one of the three in
`request-half-a-strategies.md`). Bearish means leave it alone, because we only buy.

**It is not tested.** All four look at the same bars, so their agreeing is weaker proof than it seems.
`agent_panel.py score` counts how often the 11:00 calls came true, next to how often any share rose.

## Questions for Half A

1. Do we want this as the main direction, ahead of the order in the plan? Gate 1 still stands before real money.
2. The design says start with one AI agent, after Gate 1. Is this rule-based panel fine to build before that?
3. News: which source may we use? It must allow this use. No scraping of the exchange's website.
4. A news agent that reads text needs an AI model, which costs money. Who pays, and what is the limit?
5. May Upstox prices be sent to an outside AI? Until we have a clear yes, none are.
