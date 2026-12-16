# 50 GEMS agents: a proposal for us to agree

**From Half B, 16 December 2026. Nothing here is built or decided.**

## Why now
I drafted a large plan for 50 AI agents. Before anyone builds it, we need to agree on a few things. Today there is no AI agent in the project, and nothing has used real prices.

## Decisions I need from you

**1. What are we building?**
- **A (my recommendation):** keep our plan, same-day practice trading on NSE shares. Agents help judge trade ideas.
- **B:** also IPO and company research with reports for clients. This is a new product. Giving clients research or advice in India generally needs SEBI registration, which we would have to check first. Upstox data is for private use only, so it could not go into client reports.

**2. Who owns the agents?**
I suggest you do, as Half A ("the brain"). I provide the price data, the validation tools and the trade records.

**3. When?**
I suggest after Gate 1: the history test passes and we have 10 clean days of collection. Our plan already says AI agents start at stage 4.

**4. How many at first?**
I suggest 3, not 50:

| Agent | Job |
|---|---|
| Intraday analyst | Says for, against or abstain on each trade idea, with a short reason |
| Auditor | Challenges claims that have no evidence |
| Bear case | Says why this trade could lose |

The check against past prices stays **ordinary code**, not an AI, so it gives the same answer every time.

**5. How do we know an agent helps?**
- Every agent answers on every idea, before the result is known.
- We compare the results of ideas it was for with ideas it was against, in R, after costs.
- No judgement before at least 200 ideas. An agent that shows no help is removed.
- To do this, the trade record must also save the agents' answers. It does not today. That is a storage change we both agree.

## What does not change
- No agent can loosen a risk limit or place an order.
- Practice trading only.
- No invented prices, confidence or agent messages.
- Agents answer through the existing trade idea format (`agent_answers`).

## Still unknown
- Cost and usage limits of running agents.
- Whether sending Upstox prices to an AI counts as sharing them.

## Your answer
1. A or B: ____
2. Half A owns the agents: yes / no
3. After Gate 1: yes / no
4. Start with these 3: yes / no, or: ____
5. Scoring as above: yes / no, or: ____
