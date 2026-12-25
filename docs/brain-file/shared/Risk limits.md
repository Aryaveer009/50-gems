# Risk limits

Owner: both (changing needs BOTH to agree)
Source files: config/risk.yaml, src/gems/risk_limits.py
Last checked: 2026-12-16

`config/risk.yaml` is a flat list of `name: value` lines. [Risk limits code](../half-b/Risk%20limits%20code.md) reads it and raises if anything looks wrong, so nothing trades. [code]

| Setting | Value [code] | In plain words |
|---|---|---|
| risk_per_trade_pct | 0.25 | Risk at most 0.25% of capital on one trade |
| max_position_pct | 20 | One position at most 20% |
| max_invested_pct | 80 | At most 80% invested |
| max_open_positions | 5 | At most 5 positions |
| max_sector_pct | 40 | One sector at most 40% |
| daily_loss_stop_pct | 1 | A 1% loss in a day stops new buying |
| max_losses_in_a_row | 3 | 3 losses in a row stops new buying |
| max_buys_per_day | 8 | 8 buys in a day stops new buying |
| max_drop_from_peak_pct | 8 | An 8% drop from the peak stops everything |
| min_reward_to_risk | 1.5 | Reward at least 1.5 times the risk |
| stop_required | true | No trade without a stop |
| borrowing_allowed | false | No borrowed money |
| short_selling_allowed | false | Buying only |
| live_trading_enabled | false | Real money is OFF |
| live_max_rupees_per_day | 25000 | If real money ever: at most 25,000 rupees a day |
| live_hand_approved_buys_before_automatic | 20 | 20 buys approved by hand first |
| min_expected_r_after_costs | 0.15 | Expected gain at least 0.15 of the amount risked |
| oldest_idea_seconds | 60 | Older ideas are refused |
| oldest_price_seconds | 10 | A price older than this is stale (a starting guess) |
| longest_idea_minutes | 270 | An idea lasts at most 270 minutes, never past 15:00 |
| sell_everything_at | 15:00 | India time |
| market_opens_at | 09:15 | India time, Monday to Friday |

- The two live-money settings are read but not used, because real money is not built. [docs]
- "Percentages are of total capital." [code]
- The strategies hold their own times: `breakout_15m.py` (history test) 270 minutes, `breakout.py` (practice screen) 90 minutes, both never past 15:00. [code]
