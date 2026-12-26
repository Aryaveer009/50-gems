# How far shares move, compared with what a trade costs (26 December 2026)

A study, not a strategy and not a test. It asks what kind of idea could even cover its costs.

- Shares: NIFTY 50 members on each date. Days: 3 January 2022 to 29 December 2023 (491). The judged years were not read.
- Order size: 20,000 rupees, the largest position our limits allow on 1,00,000.
- Costs include 0.05% slippage on each buy and sell. Overnight (delivery) charges were read on Upstox's charges page
  on 26 December 2026; same-day charges are those of the history test.
- Run it with `.venv/bin/python tools/move_study.py data/history-2026-12-25.db`. Only summary numbers are written here.

| Held for | Typical (median) move | Average move | Cost to buy and sell | Must be right, out of 10 |
|---|---|---|---|---|
| 1 hour | 0.23% | 0.32% | 0.37% (74 rupees) | more than 10: impossible |
| 10:15 to 15:00 | 0.56% | 0.75% | 0.37% (74 rupees) | 7.5 |
| 1 day | 0.84% | 1.16% | 0.68% (135 rupees) | 7.9 |
| 5 days | 2.07% | 2.74% | 0.68% (135 rupees) | 6.2 |
| 20 days | 4.66% | 5.78% | 0.68% (135 rupees) | 5.6 |

"Must be right" is how often the direction must be guessed correctly just to break even, if a win or a loss is the
average move. Real stops and targets change it, so it is a rough guide.

## What it suggests

- Holding about an hour cannot work at these costs. Holding most of a day needs a very good rule.
- One day is worse than same day, because holding overnight costs more.
- About 5 days is worth looking at. 20 days is easier on costs, but with 5 positions at a time, 200 trades would take
  more than 3 years, against about 10 months at 5 days.

## What it does not show

- That any rule is right that often.
- The extra risks of holding overnight: a price can jump past a stop, and money stays tied up.
- A slower rule should also beat simply holding the shares.

The plan is same-day only (`docs/plan.md`). Changing that needs both of us to agree.
