# Sprint 1.1 Cohort Independence Audit

Exact cohort sizes, temporal boundaries, overlap counts, and prior-inspection status across `lol/series.csv` (`745` official Cloud9/GRID series).

## 1. Cohort Summary & Temporal Boundaries

| Cohort | Definition | Catalog Rows | Unique Series IDs | Duplicate IDs | Evaluated Series (`g >= 2`, both teams known) | Perspectives (`g >= 2`) | Date Range (`scheduled_start`) | Prior Inspection Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| `all2025` | `scheduled_start` in `2025` | `538` | `538` | `0` | `417` | `1,454` | `2025-01-15T08:00Z` to `2025-09-28T20:00Z` | Used for development/CV |
| `season2026` | `scheduled_start` in `2026` | `207` | `207` | `0` | `133` | `474` | `2026-01-17T16:00Z` to `2026-10-12T23:00Z` | **2nd-look validation** (aggregate baselines seen in `exp/ban-rerank`) |
| `target` | Involves `Cloud9 Kia`, `Team Liquid Alienware`, or `FlyQuest` | `118` | `118` | `0` | `88` | `338` | `2025-01-25T21:00Z` to `2026-10-03T20:00Z` | **Not independent** (subset of `all2025` + `season2026`) |
| `nontarget2026` | `2026` rows excluding `target` teams | `156` | `156` | `0` | `82` | `286` | `2026-01-17T16:00Z` to `2026-10-12T23:00Z` | Disjoint from `all2025` and `target` (`0` overlap) |

## 2. Exact Overlap Matrix
- `target` in `all2025`: **`67`** series (`56.8%` of `target`)
- `target` in `season2026`: **`51`** series (`43.2%` of `target`)
- `all2025` in `season2026`: **`0`** series (strictly disjoint calendar years)
- `nontarget2026` in `target`: **`0`** series
- `nontarget2026` in `all2025`: **`0`** series

## 3. Weight Selection Provenance & Honesty
- Default weights (`w_pinch=1.0, w_meta=160.0, w_repeat=35.0, w_flex=8.0, w_own=-55.0`) were set once in `backend/app/adaptive_draft.py` prior to running `backtest_sprint1.py`, informed by earlier `2025` tuning in `exp/ban-rerank` (`w_meta=200, w_repeat=30, w_own=90`).
- Because `season2026` baseline numbers were previously observed during `exp/ban-rerank`, Sprint 1.1 treats `season2026` and `nontarget2026` transparently as **second-look temporal validation** rather than claiming a fresh unseen holdout. A genuinely untouched holdout would require newly ingested `2027` GRID series.
