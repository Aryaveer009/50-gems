# Strategy list

Every buy rule we have written down, and how many versions of each have been tried. **None is shown to make money.**
Add a row **before** testing anything (`docs/strategy-recipe.md`), and raise the count for every new version.

| Name | Candles | Code | Where it stands | Versions tried |
|---|---|---|---|---|
| `breakout` for the history test | 15 min | `src/gems/strategies/breakout_15m.py` | **Failed** its one history test, 26 December 2026 (`docs/history-test-result.md`). No new versions on those dates | 1 |
| `breakout` for practice | 5 min | `src/gems/strategies/breakout.py` | Practice screen and `live.py` | 1 |
| `vwap_pullback` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `morning_high` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `dip_bounce` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `momentum` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `relative_strength` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `ma_cross` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `zscore_reversion` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `yesterdays_high` | 5 min | `tools/idea_scan.py` | Idea only | 1 |
| `strong_first_hour` | 5 min | `tools/strong_hour.py` | **Failed** on 2022-2023, 29 December 2026 (`docs/strong-hour.md`) | 1 |
| `month_leaders` | 1 day | none yet | Draft, not agreed, not tested (`docs/multi-day-ideas.md`) | 1 |
| `dip_in_rise` | 1 day | none yet | Draft, not agreed, not tested (`docs/multi-day-ideas.md`) | 1 |

- The 5-minute rows have been played on a few December days saved by collection (`tools/results.py`). Those days are
  far too few to judge anything.
- On 5-minute bars costs are about 1.6 times the amount risked (`docs/request-half-a-costs.md`), so do the cost sum
  before testing any of them on history.
- Research on past prices reads through `tools/research_data.py`, which shows 2022 and 2023 only.
- A second strategy is judged only on market days after 26 December 2026 (agreed, `docs/brain-file/shared/Decisions.md`).
