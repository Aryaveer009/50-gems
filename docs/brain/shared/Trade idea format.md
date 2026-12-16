# Trade idea format

Owner: Half A writes, Half B approves
Source files: docs/trade-idea.md, src/gems/trade_idea.py, docs/examples/trade_idea.json
Last checked: 2026-12-16

Status in the file: "draft by Half A, waiting for Half B to approve". [docs] UNKNOWN whether Half B has formally approved it. The code uses it and the tests pass.

| Field | Meaning [docs] |
|---|---|
| `idea_id` | Unique name. Never act on the same one twice |
| `symbol` | Share symbol |
| `strategy` | Which strategy saw the setup |
| `buy_price`, `stop_price`, `target_price` | Rupees as text. Stop below buy, target above |
| `created_at`, `expires_at` | Time with time zone. After `expires_at` there is no new buy and anything held is sold |
| `agent_answers` | Each agent: name, family, for / against / abstain, short note. Each agent may answer once |
| `reasons` | Plain sentences |
| `expected_r_after_costs` | Expected gain after costs in units of the amount risked. Empty if unknown. Never invent it |

- There is no quantity. Half B works out the shares from the risk limits. Buying only. [docs]
- `created_at` is the end of the price bar the idea came from. An idea more than 60 seconds old is refused. [docs]
- Wrong types are refused: numbers must be normal numbers written as text; ids and reasons must be text. [docs] The four fixes Half B asked for were made in pull request 5. [code]
- The format only checks sense. Money limits belong to the risk engine.
- Half B asked (request 5) for a `bar_time` field. UNKNOWN whether it was added; the docs list `created_at` as the bar end.

See also [Risk limits](Risk%20limits.md) and [Trade idea code](../half-a/Trade%20idea%20code.md).
