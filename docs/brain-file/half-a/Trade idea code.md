# Trade idea code

Owner: Half A
Source files: src/gems/trade_idea.py, docs/trade-idea.md
Last checked: 2026-12-16

Written by Half B from reading Half A's files. Half A should check it.

Fields and meaning are in [Trade idea format](../shared/Trade%20idea%20format.md).
- Classes: `AgentAnswer` and `TradeIdea`. `TradeIdea.from_dict` builds one from text and refuses wrong values. `is_expired` says whether the time limit has passed. [code]
- "Changing these fields needs both partners to agree." [code]
- Tests: 13 in `tests/test_trade_idea.py`. [code]
- Used by [Risk engine](../half-b/Risk%20engine.md), [Execution](../half-b/Execution.md) and [Breakout strategy](Breakout%20strategy.md).
