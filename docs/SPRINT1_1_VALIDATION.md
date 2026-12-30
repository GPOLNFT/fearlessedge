# Sprint 1.1 Validation Report (Series-Clustered Bootstrap & Pick Audit)

Independent validation of commit `7c8a74f` on branch `sprint1/adaptive-draft-intelligence` via [audit_sprint1_1.py](file:///C:/Users/GUVEN%20POLAT/.gemini/antigravity/scratch/fearlessedge/backend/scripts/audit_sprint1_1.py).

- **Bootstrap Protocol:** `B = 5,000` iterations, deterministic seed `20261231`, resampling **complete series** with replacement (all `g >= 2` perspectives of a series remain together).
- **Important Scope Disclosure:** `season2026` was previously inspected in `exp/ban-rerank`, so `2026` results are second-look temporal validation rather than a blind holdout. Statistical superiority is claimed **only** when the 95% paired series-cluster bootstrap CI excludes `0.0`.

---

## 1. Exact Reproduction & Series-Clustered 95% CIs

### `all2025` (`417` evaluated series / `1,454` perspectives)
| Comparison (`Adaptive Full` minus Baseline) | Top-1 Any Δ [95% CI] | Top-3 Any Δ [95% CI] | Top-1 Own Δ [95% CI] | Top-3 Own Δ [95% CI] | NDCG@3 Δ [95% CI] | UNTOUCHED Δ [95% CI] | MY_PICK Δ [95% CI] |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| vs `Old Engine` | **`+32.0`** `[28.0, 36.0]` | **`+24.2`** `[21.3, 27.0]` | **`+16.6`** `[13.5, 19.6]` | **`+28.0`** `[24.9, 31.3]` | **`+0.292`** `[0.267, 0.316]` | **`-20.2`** `[-22.3, -18.2]` | **`-4.1`** `[-5.3, -2.9]` |
| vs `Meta-Ban` | **`+18.2`** `[14.3, 22.1]` | **`+7.4`** `[4.9, 9.8]` | **`+8.2`** `[5.4, 11.0]` | **`+8.4`** `[5.4, 11.5]` | **`+0.108`** `[0.088, 0.127]` | **`-11.5`** `[-13.3, -9.8]` | `+1.8` `[1.0, 2.5]` |
| vs `Repeat-Ban` | **`+11.5`** `[6.8, 16.4]` | **`+4.2`** `[1.6, 6.8]` | **`+4.8`** `[1.8, 7.9]` | `+3.4` `[0.0, 6.8]` (NS) | **`+0.057`** `[0.026, 0.088]` | `+1.8` `[-0.7, 4.2]` (NS) | **`-2.5`** `[-3.7, -1.3]` |
| vs `Adaptive No-Pinch` | **`+4.4`** `[1.3, 7.6]` | `+1.1` `[-0.6, 2.8]` (NS) | `+1.2` `[-1.1, 3.4]` (NS) | `+0.4` `[-1.9, 2.8]` (NS) | **`+0.018`** `[0.002, 0.034]` | **`-4.7`** `[-6.2, -3.1]` | `+2.4` `[1.7, 3.2]` |

### `season2026` (`133` evaluated series / `474` perspectives)
| Comparison (`Adaptive Full` minus Baseline) | Top-1 Any Δ [95% CI] | Top-3 Any Δ [95% CI] | Top-1 Own Δ [95% CI] | Top-3 Own Δ [95% CI] | NDCG@3 Δ [95% CI] | UNTOUCHED Δ [95% CI] | MY_PICK Δ [95% CI] |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| vs `Old Engine` | **`+38.4`** `[31.0, 45.7]` | **`+28.5`** `[23.2, 33.8]` | **`+21.1`** `[15.9, 25.9]` | **`+30.6`** `[25.0, 36.5]` | **`+0.356`** `[0.310, 0.402]` | **`-30.7`** `[-34.1, -27.4]` | **`-2.2`** `[-4.3, -0.1]` |
| vs `Meta-Ban` | **`+5.7`** `[1.0, 10.7]` | `+1.9` `[-1.1, 5.1]` (NS) | **`+5.7`** `[1.8, 9.6]` | `+2.7` `[-1.3, 6.6]` (NS) | **`+0.045`** `[0.020, 0.071]` | **`-6.1`** `[-8.5, -3.7]` | `+1.3` `[-0.3, 2.9]` (NS) |
| vs `Repeat-Ban` | **`+12.9`** `[4.0, 21.8]` | `-1.9` `[-5.5, 1.5]` (NS) | **`+9.3`** `[4.2, 14.5]` | `+3.2` `[-2.0, 8.4]` (NS) | **`+0.080`** `[0.033, 0.129]` | **`-8.6`** `[-12.2, -5.1]` | `+1.2` `[-0.8, 3.2]` (NS) |
| vs `Adaptive No-Pinch` | `+3.4` `[-1.1, 8.0]` (NS) | `-0.2` `[-3.3, 2.7]` (NS) | **`+4.2`** `[0.4, 8.1]` | `-1.1` `[-4.9, 2.6]` (NS) | `+0.007` `[-0.016, 0.030]` (NS) | `-2.2` `[-4.4, 0.0]` (NS) | `+1.7` `[0.2, 3.2]` |

### `target` (`88` evaluated series / `338` perspectives) & `nontarget2026` (`156` catalog rows)
- **`target` vs `Repeat-Ban`:** `Top-3 Any` difference is `+0.3` `[-4.4, 5.0]` (NS), `Top-1 Any +8.0 [-2.2, 17.7]` (NS), `Top-3 Own +2.1 [-4.0, 8.0]` (NS). Against `Meta-Ban`, `Adaptive Full` is significantly higher across `Top-1 Any` (`+16.3 [9.4, 23.5]`), `Top-3 Any` (`+8.6 [2.7, 15.2]`), `Top-1 Own` (`+6.5 [1.9, 11.2]`), `Top-3 Own` (`+7.1 [0.9, 13.2]`), and `NDCG@3` (`+0.103 [0.066, 0.142]`).
- **`nontarget2026` (disjoint from `target` and `all2025`):** `Adaptive Full` significantly beats `Old Engine` (`Top-3 Any +29.7 [23.6, 36.0]`, `NDCG@3 +0.398 [0.342, 0.455]`) and significantly beats BOTH `Repeat-Ban` and `Meta-Ban` on `Top-1 Any` (`+14.7 [3.4, 26.2]` / `+7.0 [1.7, 12.5]`), `Top-1 Own` (`+9.8 [2.9, 17.2]` / `+5.9 [0.4, 11.5]`), and `UNTOUCHED` (`-9.2 [-14.3, -4.3]` / `-3.8 [-7.1, -0.6]`), while `Top-3 Any` and `Top-3 Own` CIs overlap `0` against both heuristics.

---

## 2. Decision Quality Separation
1. **Historical Ban Prediction:** `Adaptive Full` achieves statistically significant improvements in **ranking order** (`Top-1 Any`, `Top-1 Own`, `NDCG@3`) over both `Repeat-Ban` and `Meta-Ban` in `all2025`, `season2026`, and `nontarget2026`, while tying them on `Top-3 Any` in `2026`.
2. **Own-Team Opportunity Cost (`MY_PICK`):** Drops from `14.3%` to `10.2%` in `all2025` (`-4.1 [-5.3, -2.9]`) and `14.5%` to `12.3%` in `season2026` (`-2.2 [-4.3, -0.1]`).
3. **Opponent Role-Pool Depletion:** Unchanged (`CRITICAL 84.1-84.7%` vs `HEALTHY 28.1-38.3%` off-comfort picks on `g >= 3`).
4. **Downstream Series Flexibility:** Hard Fearless pick recommendations annotate remaining series lockouts (`max_games - current_game_number`), and flex champions (`>= 2` open roles) receive explicit priority weight.
5. **Non-Win-Probability Guarantee:** Historical ban/pick recall measures agreement with observed pro drafts and is **never** presented as calibrated draft win probability.

---

## 3. Pick Engine Audit (Ablation, Roles & Sample Size)

### Pick Ablation (`Top-1 / Top-3 / Top-5` Own-Team Pick Recall & `NDCG@3`)
| Cohort | Method | Top-1 | Top-3 | Top-5 | NDCG@3 |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `all2025` | `old_pick` (comfort only) | `14.6%` | `36.3%` | `51.7%` | `0.138` |
| `all2025` | `comfort_plus_synergy` | `15.3%` | `36.7%` | `52.6%` | `0.142` |
| `all2025` | `comfort_synergy_meta` | **`20.2%`** | `43.6%` | `60.5%` | `0.178` |
| `all2025` | `adaptive_pick_full` (+hard deny/downstream) | `19.5%` | **`44.8%`** | **`61.6%`** | **`0.181`** |
| `season2026` | `old_pick` | `12.7%` | `35.7%` | `50.0%` | `0.134` |
| `season2026` | `comfort_plus_synergy` | `12.4%` | `36.3%` | `51.1%` | `0.137` |
| `season2026` | `comfort_synergy_meta` | `13.9%` | `40.7%` | **`62.0%`** | `0.152` |
| `season2026` | `adaptive_pick_full` | **`16.2%`** | **`42.6%`** | `60.3%` | **`0.165`** |

### Role & Sample-Size Breakdown (`adaptive_pick_full`, per-role top-3)
- **By Role (`all2025` / `season2026`):** `SUP` (`36.3%` / `38.2%`) and `BOT` (`31.7%` / `36.3%`) are highest; `JGL` (`31.9%` / `32.1%`), `MID` (`28.3%` / `28.7%`), and `TOP` (`26.5%` / `32.1%`) show more counter-pick variability.
- **By Prior Sample Size (`all2025`):** `<3G` (`113` obs): `12.4%`; `3-7G` (`290` obs): `20.3%`; `>=8G` (`6,847` obs): `31.7%`.
