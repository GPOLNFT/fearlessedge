# Counterfactual Draft Methodology & Utility Formula

## 1. Epistemic Boundary (Observed vs Simulated)
Historical match records only show the outcomes of drafts that actually occurred; they do **not** observe the outcomes of unchosen counterfactual actions. Accordingly:
- `strategic_utility` is a deterministic, interpretable decision-support score (`basis = "heuristic"`), **never** a calibrated win probability.
- Observed metrics (games played, win/loss counts, role comfort depth) remain strictly separated from simulated counterfactual impacts.

## 2. Scale & Weight Justification (Bounded Strategic Modifiers)
In Sprint 1 (`priority_score`), candidate scores typically span `50-250` points (dominated by causal meta frequency `0-160`, opponent pinch `0-110`, series repeats `0-35`, and own-pool cost `0 to -55`).
The Sprint 2 counterfactual modifiers act as **interpretable strategic tie-breakers** that resolve close rank ties cleanly while synchronizing the primary `ban_recommendations` / `draft_step_advice` order with `counterfactual_decision` on the user's turn (and hiding `counterfactual_decision` on the opponent's turn so opponent ban predictions remain consistent). BAN modifiers stay within `±5.0` to `+6.0` points, while PICK `series_lock_modifier` scales with remaining future games up to `+16.0` in Bo5 Game 1 under Hard Fearless:

### BAN Turn Utility (`utility_breakdown`)
`strategic_utility = base_priority + flex_modifier + survival_modifier`
- `base_priority`: Sprint 1 causal score (`pinch_score + 160*meta + 35*repeat + 8*flex - 55*own_cost`).
- `flex_modifier` (`+6.0` or `0.0`): Added only when the candidate has `VERIFIED_PLAYER_FLEX` or `TEAM_OBSERVED_FLEX` evidence on the opponent's open roles (~3% nudge, preventing unverified theoretical flexes from inflating rank).
- `survival_modifier` (`+5.0` or `0.0`): Added when targeting the opponent's tightest open role (`remaining_comfort_champions <= 3`).

### PICK Turn Utility (`utility_breakdown`)
`strategic_utility = base_pick_priority + blind_order_modifier + hard_deny_modifier + series_lock_modifier`
- `blind_order_modifier` (`+6.0` early blind-safe when `picks < 2`, `-4.0` risky early blind, `0.0` in late pick phases): Bounded order-safety adjustment.
- `hard_deny_modifier` (`+8.0` or `0.0`): Added under Hard Fearless when the pick locks out an opponent comfort option (`comfort >= 55.0`).
- `series_lock_modifier`: `4.0 * future_games` (Hard Fearless, max `+16.0` in G1 of Bo5) vs `1.5 * future_games` (Soft Fearless, max `+6.0`), reflecting that Hard Fearless removes the champion from **both** teams across future games.

## 3. Auditable Breakdown & Uncertainty Rules
- Every `CounterfactualAlternative` exposes its exact additive terms in `utility_breakdown` (rendered in the UI) so judges and coaches can verify why #1 beat #2 and #3 without relying on a single opaque total.
- Low sample (`LOW` / `INSUFFICIENT` confidence) appends explicit sample-size warnings.
- Fewer than 2 picks on board appends `"Partial comp (<2 picks)"` and suppresses overconfident comp claims.
- Unverified champion flex (`META_CHAMPION_FLEX`) is flagged `"Unverified flex"`.
