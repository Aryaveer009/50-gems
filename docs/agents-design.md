# Agents: how the panel works (draft from Half A)

**Draft, 17 December 2026. Nothing here is built or decided.** It builds on `docs/proposal-50-agents.md`
(agreed: Half A owns the agents, they start after Gate 1, every agent must prove it helps).

## What changes from the proposal
The proposal started with 3 agents. The owner of Half A would like a cap of **5**, starting small and
growing slowly. This draft keeps the cap at 5 and keeps the rule that **each agent has to earn its place**.
Half B: please say yes or no to a cap of 5 (the proposal said 3 at first).

## What an agent is
One request to an AI model with a fixed role written in plain words. It reads a one-page summary of a trade
idea and answers in a fixed form. It cannot place an order, change a limit or look anything up on its own.

## The five roles
| # | Agent | Job | Starts |
|---|---|---|---|
| 1 | Intraday analyst | For, against or abstain, from the price bars | at first |
| 2 | Auditor | Challenges any claim that has no number behind it | at first |
| 3 | Bear case | Says why this trade could lose | at first |
| 4 | Market mood | Is the whole market trending or choppy today? Reads our own index bars | after the first 3 prove useful |
| 5 | Past cases | Finds similar earlier ideas in our own records and says how they ended | only once we have enough saved trades |

Not agents, because ordinary code gives the same answer every time: the check against past prices, costs,
position size and every risk limit.

## How they decide
1. Code builds the one-page summary: share, signal, recent bars, costs, what the history test says.
2. **Round 1, alone.** Each agent answers without seeing the others (so they do not just copy each other).
3. **Round 2.** Each reads the others' answers and may change its vote, and must say why.
4. **Code decides**, with a rule written down before any result is known. Example: take the idea only if
   at least 2 of 3 say for and the auditor and bear case raised nothing unanswered.
5. Risk limits run last. No agent can override them.

## What stops decisions being vague
- Every answer has a fixed form: vote, reason, **at least one number taken from the summary**, and
  "what would change my mind".
- Code rejects an answer whose number is not in the summary, or that has no number. A rejected answer
  counts as abstain and is saved as rejected.
- No invented prices, no invented confidence.
- Every answer, in both rounds, is saved with the trade record, so we can check later.

## How we know an agent helps
As in the proposal: compare ideas an agent was for with ideas it was against, in R after costs, over at
least 200 ideas. No judgement before that. An agent that shows no help is removed. A new agent joins only
when we can say what it adds that the others do not.

## Still unknown
- Running cost and usage limits.
- Whether sending Upstox prices to an outside AI counts as sharing them (Upstox data is private use only).
- Where agent answers are stored (a change to the trade record, agreed by both).
- Whether 5 agents agreeing is better than 3. We only find out by measuring.
