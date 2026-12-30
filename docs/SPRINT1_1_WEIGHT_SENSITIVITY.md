# Sprint 1.1 Scoring Weight Sensitivity & Ablation Audit

Audit of `priority_score = 1.0 * pinch + 160.0 * meta_norm + 35.0 * repeat_norm + 8.0 * flex_bonus - 55.0 * own_cost_norm` across `all2025` (`1,454` perspectives) and `season2026` (`474` perspectives).

## 1. Candidate Expansion vs Component Removal (Leave-One-Out)

| Variant | `all2025` Top-1 Any | `all2025` Top-3 Any | `all2025` Top-1 Own | `all2025` NDCG@3 | `2026` Top-1 Any | `2026` Top-3 Any | `2026` Top-1 Own | `2026` NDCG@3 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline_default` | `66.9%` | `94.6%` | `32.5%` | `0.621` | `68.6%` | `93.9%` | `37.1%` | `0.642` |
| `expansion_only_no_weights` | `34.9%` | `70.4%` | `16.0%` | `0.329` | `30.2%` | `65.6%` | `16.0%` | `0.287` |
| `loo_no_pinch` (`w_pinch=0`) | `62.5%` | `93.5%` | `31.4%` | `0.602` | `65.2%` | `94.1%` | `32.9%` | `0.635` |
| `loo_no_meta` (`w_meta=0`) | `58.6%` | `91.5%` | `27.0%` | `0.540` | `55.5%` | `92.6%` | `28.9%` | `0.526` |
| `loo_no_repeat` (`w_repeat=0`) | `54.7%` | `88.4%` | `25.6%` | `0.516` | `59.9%` | `91.8%` | `31.9%` | `0.572` |
| `loo_no_own` (`w_own=0`) | `68.4%` | `95.3%` | `33.0%` | `0.632` | `67.7%` | `93.2%` | `36.7%` | `0.638` |
| `loo_no_flex` (`w_flex=0`) | `67.1%` | `94.1%` | `32.1%` | `0.617` | `68.6%` | `93.9%` | `36.9%` | `0.641` |

**Key Findings:**
1. **Candidate expansion alone adds ~0:** `expansion_only_no_weights` matches `Old Engine` (`70.4%` vs `70.4%` in `all2025`; `65.6%` vs `65.2%` in `2026`). The improvement comes from the causal signals, not the larger pool alone.
2. **Primary drivers:** `w_meta` and `w_repeat` dominate recall and `NDCG@3` (`loo_no_meta` drops `NDCG@3` by `-0.081` / `-0.116`; `loo_no_repeat` drops `-0.105` / `-0.070`).
3. **Role Pinch contribution:** Removing `w_pinch` drops `Top-1 Any` by `-4.4` pts in `2025` and `-3.4` pts in `2026`, and drops `Top-1 Own` by `-4.2` pts (`CI [0.4, 8.1]`) in `2026`.
4. **Own-pool cost tradeoff:** Removing `w_own` slightly increases raw ban recall in `2025` (`94.6% -> 95.3%`), confirming that `w_own` intentionally trades a small amount of raw recall to avoid recommending bans that strip your own roster's comfort picks (`MY_PICK` reduction).

## 2. Weight Perturbation Stability (`±10%`, `±20%`, `±30%`)

| Perturbation Range | `all2025` Top-3 Any | `all2025` NDCG@3 | `season2026` Top-3 Any | `season2026` NDCG@3 |
| :--- | :---: | :---: | :---: | :---: |
| `w_meta` (`-30%` to `+30%`) | `93.6% – 95.6%` | `0.605 – 0.625` | `93.5% – 94.1%` | `0.634 – 0.642` |
| `w_repeat` (`-30%` to `+30%`) | `93.5% – 95.6%` | `0.593 – 0.643` | `93.9% – 94.5%` | `0.629 – 0.655` |
| `w_own` (`-30%` to `+30%`) | `94.2% – 94.8%` | `0.614 – 0.626` | `93.7% – 94.7%` | `0.641 – 0.645` |

Performance varies smoothly (`<= 2.1%` Top-3 spread and `<= 0.050` NDCG spread across `±30%` perturbations), indicating no fragile knife-edge tuning.
