# Counterfactual Draft Methodology & Utility Formula

## 1. Epistemic Boundary (Observed vs Simulated)
Historical match records only show the outcomes of drafts that actually occurred; they do **not** observe the outcomes of unchosen counterfactual actions. Accordingly:
- `strategic_utility` is a deterministic, interpretable decision-support score (`basis = "heuristic"`), **never** a calibrated win probability.
- Observed metrics (games played, win/loss counts, role comfort depth) remain strictly separated from simulated counterfactual impacts.

## 2. Utility Formulation

### BAN Turn Utility
`strategic_utility = priority_score + flex_delta + survival_delta`
- `priority_score`: Sprint 1 causal score (`pinch_score + 160*meta + 35*repeat + 8*flex - 55*own_cost`).
- `flex_delta`: `+6.0` when the candidate has `VERIFIED_PLAYER_FLEX` or `TEAM_OBSERVED_FLEX` evidence on the opponent's open roles.
- `survival_delta`: `+5.0` when targeting the opponent's tightest open role (`remaining_comfort_champions <= 3`).

### PICK Turn Utility
`strategic_utility = pick_priority_score + blind_bonus + deny_bonus + future_lock_weight`
- `blind_bonus`: `+6.0` if early pick (`picks < 2`) and `blind_safe = True`; `-4.0` if early pick and not `blind_safe`; `0.0` in late pick phases.
- `deny_bonus`: `+8.0` under Hard Fearless when the champion removes an opponent comfort option (`comfort >= 55.0`).
- `future_lock_weight`: `4.0 * future_games` (Hard Fearless) or `1.5 * future_games` (Soft Fearless).

## 3. Uncertainty & Missing-Evidence Rules
- Low sample (`LOW` / `INSUFFICIENT` confidence) appends explicit sample-size warnings.
- Fewer than 2 picks on board appends `"Partial comp (<2 picks)"` and suppresses overconfident comp claims.
- Unverified champion flex (`META_CHAMPION_FLEX`) is flagged `"Unverified flex"`.
