# FearlessEdge: Analytical & Statistical Methodology

## 1. Data Processing & Stateless Provenance
FearlessEdge ingests official GRID Series Events JSONL and Zstandard-compressed **`.jsonl.zst`** streams from `stl-hackathon-2026-grid-starter` (`tournament-started-series`, `series-started-game`, `team-banned-character`/`champion`, `team-picked-character`/`champion`, `player-killed-player`, `player-completed-slay*Drake`/`VoidGrub`/`RiftHerald`/`Baron`, `player-destroyed-tower`, `team-won-game`, and `series-ended-game`).
- **Rollback & Clock Integrity:** Transactions containing `!` rollback markers are ignored and final per-game rosters / `draftActions` are reconciled against `seriesState.games[]`. Season 2026 Role Quest inventory rewards, early-game coordinates (`110s-260s`), and neutral-vs-lane CS counts resolve lane roles accurately even when feeds list players out of positional order (with `>5`-player roster guards). When 15-minute (`900s`) `netWorth` telemetry exists in `seriesState`, lane `GD@15` is computed directly from observed snapshots.
- **Observed Metrics:** Game counts, raw win rates (`wins / games`), First Blood frequency (`team FB / games with FB event`), Voidgrub-before-Dragon split (`games Voidgrub taken first / contested objective games`), average objective timestamps, and Gold Difference at 15 (`GD@15`) are strictly observed aggregates from parsed events. `DataProvenance` also reports exact `head_to_head_matches` and `head_to_head_series` alongside per-team coverage.
- **Division-by-Zero & Missing Data Guards:** When an event type has zero observations or a team has fewer than 3 analyzed games (`sample_sufficient = false`), composite heuristic indices are suppressed (`null` / `-`) rather than fabricated. Zero-score unknown champion sets return `"Unclassified / Balanced"` rather than defaulting to an arbitrary archetype.
- **Strict Demo vs. Stateless Live Isolation:** `8` synthetic demonstration JSONL files (`30` synthetic games) are tagged `is_synthetic: true` inside `DEMO_STORE`. Real GRID API imports, `.jsonl.zst` streams, and user uploads are tagged `is_synthetic: false` and processed strictly in per-request isolated stores backed by bounded browser `sessionStorage` (`max 8 series`) with zero global `LIVE_STORE` leakage across users and zero synthetic fallback.

---

## 2. Core Coaching Questions Answered
1. **What pick/ban tendencies repeat most often for this opponent?**  
   FearlessEdge aggregates each player's historical champion frequency across `164` curated champion metadata entries, Bayesian-smoothed win rate, recency decay, and early gold differential to rank highest-leverage targets and generate plain-English *"How to Win"* counter-plans.
2. **How does the opponent's draft strategy shift in a Fearless Draft Game 3, 4, or 5 scenario?**  
   Prior picks are locked across games under Hard or Soft Fearless rules, recalculating each role's remaining comfort depth, AP/AD damage balance, blind-safe availability, `FLEX THREAT RADAR` alerts, and projected `G1-G5` collapse curves in real time.

---

## 3. Fearless Draft Rules
FearlessEdge implements a single shared rule specification in `backend/app/draft_rules.py` and `frontend/src/utils/draftRules.ts`:
- **20-Step Competitive Order:**
  - Ban Phase 1: `B1, R1, B2, R2, B3, R3`
  - Pick Phase 1: `B1, R1, R2, B2, B3, R3`
  - Ban Phase 2: `R4, B4, R5, B5`
  - Pick Phase 2: `R4, B4, B5, R5`
- **Hard Fearless (`Series-Locked`):** Any champion **picked** by *either* team in Games $1 \dots (N-1)$ cannot be **picked** by either team in Game $N$. Prior-game bans do not lock across games.
- **Soft Fearless (`Enemy Locked`):** A team cannot **pick** any champion that *that same team* already picked in Games $1 \dots (N-1)$, while the opponent remains eligible to pick it unless they also used it.
- **Current-Game Integrity:** Duplicate bans, duplicate picks across sides, picking an already-banned champion, team side mismatches, duplicate roles on the same side, and out-of-turn actions are rejected with explicit explanations.

---

## 4. Heuristic Calculations (Clearly Labeled `heuristic`)
> **Important:** Heuristic scores are decision-support rankings for coaches and are **never** presented as calibrated win probabilities.

1. **Bayesian-Smoothed Win Rate:**
   $$\text{WR}_{\text{smoothed}} = \frac{\text{wins} + \alpha \cdot p_0}{\text{games} + \alpha}, \quad \alpha = 2.0,\; p_0 = 0.50$$
2. **Player Comfort Score (0-100):**
   Weighted blend of smoothed win rate (40%), log-scaled games played $\frac{\ln(1 + \text{games})}{\ln(1 + 6)}$ (34%), bounded recency decay relative to latest dataset date (14%), and KDA / early-gold efficiency (12%).
3. **Marginal Pinch Ban Score:**
   Measures the share of an opponent role's remaining available comfort pool removed by banning champion $c$, amplified when the opponent's remaining comfort pool drops to $\le 5$ (`1.2x`) or $\le 3$ (`1.45x`).
4. **Confidence Levels:**
   - `HIGH`: $\ge 8$ observed games
   - `MEDIUM`: $4\text{-}7$ observed games
   - `LOW`: $2\text{-}3$ observed games
   - `INSUFFICIENT`: $< 2$ observed games (triggers explicit fallback explanation)

---

## 5. Game 1 to Game 5 Forecast Assumptions
- **Games $\le$ Current Game:** Computed strictly from supplied prior-game picks and active draft state (`is_projection = false`).
- **Future Projected Games ($> \text{Current Game}$, marked `is_projection = true`):**
  1. Each role assumes the opponent selects its highest-comfort remaining available champion.
  2. Under **Hard Fearless**, your team is assumed to pick/deny its highest remaining available champion for that role; under **Soft Fearless**, only the opponent's own assumed pick reduces their pool.
  3. Projections intentionally exclude mid-series ban adaptations and cross-role flexes; every projected cell and SVG curve point discloses its `assumed_picks` list and simulated state.

---

## 6. Empirical Backtest & Known Limitations
- **Causal Backtest ([docs/EMPIRICAL_EVALUATION.md](docs/EMPIRICAL_EVALUATION.md)):** Strict chronological evaluation over `118` real GRID series involving the three target teams (`300` games, `3,000` player rows, `0` failed archives, `0` unknown champions across `164` metadata entries) plus a full `745`-series catalog robustness check. Across `338` causal `g >= 2` perspectives (`169` distinct games; no future leakage), Top-3 ban recall is `60.9%` (`206/338`, 95% CI `55.7–66.0`) vs `19.2%` random, contested priority `88.8%` (`300/338`), and own-team ban recall `34.3%`. **Simple causal baselines:** meta-ban-frequency (`84.6%`) and repeat-series-bans (`92.9%`) heuristics score higher on ban recall, so the pinch ranking is not claimed to beat them, and `48.8%` of ranked targets go untouched. On `g >= 3` role collapse (`757` role-game observations), off-comfort pick rates are monotonic: `CRITICAL` `84.7%` (`127/150`), `WARNING` `58.9%` (`89/151`), `HEALTHY` `28.1%` (`128/456`). The full `745`-series catalog (`553` evaluated, `1,934` perspectives; `0` failed archives, `0` unknown champions across `164` entries) reproduces the same pattern: engine Top-3 ban recall `66.4%` (`1,285/1,934`, 95% CI `64.3–68.5`) vs `19.0%` random, contested `91.7%`, own-team ban `37.3%`; causal meta-ban (`85.6%`) and repeat-series-ban (`91.7%`) heuristics again score higher on ban recall, while `g >= 3` off-comfort is monotonic (`CRITICAL` `84.1%` `381/453`, `WARNING` `57.9%` `558/963`, `HEALTHY` `32.5%` `868/2,669`). The Season 2026-only scope (`207` rows, `133` evaluated, `474` perspectives; `0` failures/unknown) gives engine Top-3 ban recall `65.2%` (`309/474`, 95% CI `60.8–69.3`) vs `19.1%` random, with meta-ban (`92.0%`) and repeat-series (`95.8%`) baselines ahead and monotonic collapse labels (`CRITICAL` `83.6%`, `WARNING` `52.2%`, `HEALTHY` `38.3%`).
- Small-sample professional rosters (e.g., 1-3 series) produce `LOW` or `INSUFFICIENT` confidence badges and should be paired with analyst film review.
- The causal backtest measures Top-3 ban recommendations and `g >= 3` role-collapse calibration only; pick recommendations, `Draft Edge`, macro indices, and counterfactual win value are not validated by it.
- Spatial map coordinates fall back to deterministic lane-zone anchors when raw GRID event payloads omit `(x, y)` coordinates.
