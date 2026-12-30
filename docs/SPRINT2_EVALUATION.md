# Sprint 2 Counterfactual Scenario Evaluation

Reproducible evaluation via [eval_sprint2_counterfactual.py](file:///C:/Users/GUVEN%20POLAT/.gemini/antigravity/scratch/fearlessedge/backend/scripts/eval_sprint2_counterfactual.py) and `test_sprint2_counterfactual_decision_and_flex_tiers` in [test_fearless_engine.py](file:///C:/Users/GUVEN%20POLAT/.gemini/antigravity/scratch/fearlessedge/backend/tests/test_fearless_engine.py).

## Scenario Results (Controlled Fixtures)

| Scenario | Observed Output | Status |
| :--- | :--- | :---: |
| **1. Legal Ban Alternatives (`G3`, Step 0)** | Recommends `BAN Nautilus (SUP)` (`utility 216.9`) over 2 ranked alternatives; reports `Opponent open comfort 5->4 (SUP share -29.4%)`, `Zero comfort loss to your open roles`, and `1-game ban only; preserves Nautilus for G4+ (2 future game(s) left)`. | PASS |
| **2. Pick-Order Optimizer (`B1` Early vs `B4` Late)** | Early `B1` flags `Early blind-safe priority; series survival removes 1 comfort slot from future G4+`; late `B4` flags `Late-phase targeted pick`. | PASS |
| **3. Hard vs Soft Fearless Downstream** | Separates Hard Fearless (`locks for both teams`) from Soft Fearless (`self-picks only`). | PASS |
| **4. Multi-Role Flex Evidence Tiers** | Classifies `Aurora` without multi-role player games as `META_CHAMPION_FLEX` (`Theoretical champion flex (MID/TOP) with insufficient player-role games`) and uncatalogued champions as `SINGLE_ROLE_OR_INSUFFICIENT`. | PASS |
| **5. Sparse Comp & Missing Metadata** | `evaluate_composition_intelligence` with 1 uncatalogued pick sets `has_uncertainty = true` and emits both low-pick-count and missing-metadata warnings. | PASS |
| **6. DEMO / LIVE Isolation** | Fresh `FearlessDataStore("live")` contains 0 `DEMO_STORE` teams (`live_isolated = true`). | PASS |
| **7. Utility Breakdown & Hard > Soft Invariant** | `sum(utility_breakdown.values()) == strategic_utility` within rounding (`0.1`), and Hard Fearless `series_lock_modifier` (`8.0`) strictly exceeds Soft Fearless (`3.0`) on identical Game 3 states. | PASS |

## Known Limitations
1. Counterfactual outcomes are simulated state transitions (pool depth, lockouts, flex exposure), not observed win-rate counterfactuals.
2. In-game lane-swap execution and opponent mid-draft adaptation beyond legal Fearless lockouts are not modeled.
