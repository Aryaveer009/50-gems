# Strategy list

Every buy rule we have written down, and how many versions of each have been tried. **None is shown to make money.**
Add a row **before** testing anything (`docs/strategy-recipe.md`), and raise the count for every new version.

| Name | Candles | Code | Where it stands | Versions tried |
|---|---|---|---|---|
| `breakout` for the history test | 15 min | `src/gems/strategies/breakout_15m.py` | **Failed** its one history test, 26 December 2026 (`docs/history-test-result.md`). No new versions on those dates | 1 |
| `breakout` for practice | 5 min | `src/gems/strategies/breakout.py` | Practice screen and `live.py` | 1 |
| `month_leaders` | 1 day | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `dip_in_rise` | 1 day | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `gap_down_bounce` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `gap_up_go` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `opening_range` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `vwap_pullback (batch)` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `fallen_alone` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `noon_leaders` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `noon_losers` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `last_hour` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `yesterday_high` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `trend_day` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `breakout_filtered` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `first_hour_wide` | 5 min | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `short_dip` | 1 day | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `new_high` | 1 day | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `big_fall` | 1 day | `tools/try_idea_batch.py` | **Failed** a first look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `hold_all` | 1 day | `tools/try_idea_batch.py` | Comparison only, holds for weeks. First look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `six_month_winners` | 1 day | `tools/try_idea_batch.py` | Comparison only, holds for weeks. First look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `calm_shares` | 1 day | `tools/try_idea_batch.py` | Comparison only, holds for weeks. First look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 1 |
| `trend_filter` | 1 day | `tools/try_idea_batch.py` | Made money but less than holding. Not agreed, the plan does not allow it. First look on 2016 to 2023, 29 December 2026 (`docs/idea-batch.md`) | 10 |
| `calm_size` | 1 day | `tools/try_steady_batch.py` | Passed: smoother than holding, earns less. Could be luck. Not agreed, the plan does not allow it. First look on 2017 to 2023, 29 December 2026 (`docs/steady-batch.md`) | 16 |
| `trend_vote` | 1 day | `tools/try_steady_batch.py` | **Failed**. First look on 2017 to 2023, 29 December 2026 (`docs/steady-batch.md`) | 1 |
| `vote_and_calm` | 1 day | `tools/try_steady_batch.py` | **Failed**. First look on 2017 to 2023, 29 December 2026 (`docs/steady-batch.md`) | 1 |
| `calm_ten` | 1 day | `tools/try_steady_batch.py` | **Failed**. First look on 2017 to 2023, 29 December 2026 (`docs/steady-batch.md`) | 1 |
| `winners_ten` | 1 day | `tools/try_steady_batch.py` | **Failed**. First look on 2017 to 2023, 29 December 2026 (`docs/steady-batch.md`) | 1 |
| `vwap_pullback` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `morning_high` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `dip_bounce` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `momentum` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `relative_strength` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `ma_cross` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `zscore_reversion` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `yesterdays_high` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `strong_first_hour` | 5 min | `tools/strong_hour.py` | **Failed** the 2022–2023 trial, 29 December 2026: -0.22 R over 1155 trades (`docs/strong-hour.md`) | 1 |

- The 5-minute rows have been played on a few December days saved by collection (`tools/results.py`). Those days are
  far too few to judge anything.
- On 5-minute bars costs are about 1.6 times the amount risked (`docs/request-half-a-costs.md`), so do the cost sum
  before testing any of them on history.
- Research on past prices reads through `tools/research_data.py`, which shows 2022 and 2023 only.
- A second strategy is judged only on market days after 26 December 2026 (agreed, `docs/brain-file/shared/Decisions.md`).
