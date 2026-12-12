# Trade idea: where the two halves meet

**Status: draft by Half A, waiting for Half B to approve.**

Half A makes a trade idea. Half B decides if it is safe and places the practice order.
Code: `src/gems/trade_idea.py`. Made-up example: `docs/examples/trade_idea.json`.

| Field | Meaning |
|---|---|
| `idea_id` | Unique name for this idea. Half B must never act on the same one twice |
| `symbol` | Share symbol |
| `strategy` | Which strategy saw the setup |
| `buy_price`, `stop_price`, `target_price` | Rupees, written as text so no decimals are lost. Stop below buy, target above |
| `created_at`, `expires_at` | Time with time zone. Time limit. After `expires_at` there is no new buy, and anything held is sold |
| `agent_answers` | Each agent: name, family, `for`, `against` or `abstain`, and a short note |
| `reasons` | Plain sentences a person can read |
| `expected_r_after_costs` | Expected gain after costs, in units of the amount risked. Empty if not known. Never invent it |

A wrong kind of value is refused: numbers must be normal numbers written as text, ids and
reasons must be text, and each agent may answer only once.

`created_at` is the end of the price bar the idea came from. The risk engine refuses an idea more
than 60 seconds after that (`oldest_idea_seconds` in `config/risk.yaml`).

There is no quantity. Half B works out how many shares to buy from the risk limits.
Buying only: there is no sell-first idea.

The format only checks that an idea makes sense. Money limits, such as reward to risk,
belong to the risk engine.
