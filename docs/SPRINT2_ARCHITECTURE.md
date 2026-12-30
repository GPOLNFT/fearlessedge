# Sprint 2 Architecture: Counterfactual Draft Intelligence

Sprint 2 extends `sprint1/adaptive-draft-intelligence` (`8a770c9`) with a modular, deterministic counterfactual decision layer in `backend/app/counterfactual_engine.py`, integrated cleanly into `simulate_fearless_draft` and `DraftWarRoom.tsx` without altering Hard/Soft Fearless rules, G1-G5 collapse curves, or DEMO/LIVE isolation.

## Module Overview

1. **Module 1: Counterfactual Ban Simulator (`build_counterfactual_decision`):**
   Evaluates top legal ban candidates against the no-action state and runner-up alternatives, reporting opponent comfort drop, own-team comfort cost, verified flex exposure, and 1-game ban preservation for G3-G5.
2. **Module 2: Pick Order Optimizer (`build_counterfactual_decision` on PICK turns):**
   Distinguishes early blind-safe priority (`picks < 2`) from late-phase targeted picks and quantifies Hard Fearless opponent denial over remaining future games.
3. **Module 3: Role Flex Intelligence (`assess_champion_flex`):**
   Separates four evidence tiers (`VERIFIED_PLAYER_FLEX`, `TEAM_OBSERVED_FLEX`, `META_CHAMPION_FLEX`, `SINGLE_ROLE_OR_INSUFFICIENT`) so theoretical meta flex is never misrepresented as verified player comfort.
4. **Module 4: Series Survival Optimizer:**
   Computes downstream G3/G4/G5 opportunity cost (`max_games - current_game_number`) respecting Hard (`Series-Locked` for both teams) vs Soft (`Enemy Locked` for self-picks only) Fearless rules.
5. **Module 5: Composition Intelligence (`evaluate_composition_intelligence`):**
   Evaluates AP/AD balance, engage, disengage/peel, frontline, waveclear, early, scaling, and blind-pick safety, emitting explicit uncertainty warnings when fewer than 2 picks exist or uncatalogued champions appear.
6. **Module 6: Explainable UI (`DraftWarRoom.tsx`):**
   Renders a compact **COUNTERFACTUAL DECISION** card showing the recommended action, strategic utility, opponent impact, own-team cost, future series impact, uncertainty note, and two compared alternatives.
