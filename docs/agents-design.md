# Agents: how the panel works (draft from Half A)

**Draft, 17 December 2026. Nothing here is built or decided.** It builds on `docs/proposal-50-agents.md`
(agreed: Half A owns the agents, they start after Gate 1, every agent must prove it helps).

## What changes from the proposal
The cap is **5 agents, as a ceiling only** (agreed by Half B). We **start with one**, the intraday analyst, not
three: it is simpler to measure and nothing can disagree with itself. The auditor and the bear case join
only after the analyst has shown it helps over at least 200 ideas. Each later agent joins the same way.
Every agent has to earn its place.

## What an agent is
One request to an AI model with a fixed role written in plain words. It reads a one-page summary of a trade
idea and answers in a fixed form. It cannot place an order, change a limit or look anything up on its own.

## The five roles
| # | Agent | Job | Joins |
|---|---|---|---|
| 1 | Intraday analyst | For, against or abstain, from the price bars | first, alone |
| 2 | Auditor | Challenges any claim that has no number behind it | after the analyst helps over 200 ideas |
| 3 | Bear case | Says why this trade could lose | after the analyst helps over 200 ideas |
| 4 | Market mood | Is the whole market trending or choppy today? Reads our own index bars | later; needs NIFTY index bars, which the collector does not save yet (Half B can add them if we agree) |
| 5 | Past cases | Finds similar earlier ideas in our own records and says how they ended | only once we have enough saved trades |

Not agents, because ordinary code gives the same answer every time: the check against past prices, costs,
position size and every risk limit.

## How they decide
With one agent there is no discussion yet; rounds 1 and 2 begin when a second agent joins.

**With one agent, its vote can only stop an idea.** The strategy makes the ideas; the analyst may say no to one
and can never create or change one. Whether "abstain" also stops an idea is settled in the deciding rule.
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

## What one saved answer looks like (for Half B's trade record, nothing built)
One row per agent, per round, per idea:
- idea id, agent name, round (1 or 2), time saved
- vote: for, against or abstain
- reason (short text)
- number quoted, and the line of the summary it came from
- what would change my mind (short text)
- status: accepted, or rejected with the reason (no number, number not in the summary, wrong form)
- model name and version, so we know what answered
- the idea's later result is NOT in this row; it is joined from the trade record afterwards

## How we know an agent helps
As in the proposal: compare ideas an agent was for with ideas it was against, in R after costs, over at
least 200 ideas. No judgement before that. An agent that shows no help is removed. A new agent joins only
when we can say what it adds that the others do not.

- **Every idea is followed on paper, taken or not**, to the same stop, target and time limit, with no order placed.
  Without this the ideas voted against would never have a result and the two groups could not be compared.
- **Only ideas from live paper days count towards the 200.** Replays of old history do not count: an AI model may
  already know how those days went.

## To settle before any agent sees a price
- Whether sending Upstox prices to an outside AI counts as sharing them. Without a clear yes, nothing is sent.
- The deciding rule, written and agreed by both before any result is known.
- Whether Half B collects the NIFTY index, for agent 4.

## Still unknown
- Running cost and usage limits.
- Whether sending Upstox prices to an outside AI counts as sharing them (Upstox data is private use only).
- Where agent answers are stored (a change to the trade record, agreed by both).
- Whether 5 agents agreeing is better than 3. We only find out by measuring.
