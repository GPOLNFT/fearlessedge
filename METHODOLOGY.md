# FearlessEdge — Analytical & Statistical Methodology

## 1. Data Processing & Provenance
FearlessEdge ingests GRID Series Events JSONL feeds (`tournament-started-series`, `series-started-game`, `team-banned-champion`, `team-picked-champion`, `player-killed-player`, `team-killed-dragon`, `team-killed-voidgrub`, `team-killed-herald`, `player-destroyed-tower`, `player-game-stats`, and `game-ended`).
- **Observed Metrics:** Game counts, raw win rates (`wins / games`), First Blood frequency (`team FB / games with FB event`), Voidgrub-before-Dragon split (`games Voidgrub taken first / contested objective games`), average objective timestamps, and Gold Difference at 15 (`GD@15`) are strictly observed aggregates from parsed events.
- **Division-by-Zero & Missing Data Guards:** When an event type has zero observations or a team has fewer than 3 analyzed games (`sample_sufficient = false`), composite heuristic indices are suppressed (`null` / `—`) rather than fabricated.
- **Strict Demo vs. Live Isolation:** Synthetic demonstration JSONL files are tagged `is_synthetic: true` inside `DEMO_STORE`. Real GRID API downloads and user-uploaded `.jsonl` files populate `LIVE_STORE` (`is_synthetic: false`). No endpoint silently substitutes demo data for missing live data.

---

## 2. Fearless Draft Rules
FearlessEdge implements a single shared rule specification in `backend/app/draft_rules.py` and `frontend/src/utils/draftRules.ts`:
- **20-Step Competitive Order:**
  - Ban Phase 1: `B1, R1, B2, R2, B3, R3`
  - Pick Phase 1: `B1, R1, R2, B2, B3, R3`
  - Ban Phase 2: `R4, B4, R5, B5`
  - Pick Phase 2: `R4, B4, B5, R5`
- **Hard Fearless:** Any champion **picked** by *either* team in Games $1 \dots (N-1)$ cannot be **picked** by either team in Game $N$. Prior-game bans do not lock across games.
- **Soft Fearless:** A team cannot **pick** any champion that *that same team* already picked in Games $1 \dots (N-1)$, while the opponent remains eligible to pick it unless they also used it.
- **Current-Game Integrity:** Duplicate bans, duplicate picks across sides, picking an already-banned champion, team side mismatches, duplicate roles on the same side, and out-of-turn actions are rejected with explicit explanations.

---

## 3. Heuristic Calculations (Clearly Labeled `heuristic`)
> **Important:** Heuristic scores are decision-support rankings for coaches and are **never** presented as calibrated win probabilities.

1. **Bayesian-Smoothed Win Rate:**
   $$\text{WR}_{\text{smoothed}} = \frac{\text{wins} + \alpha \cdot p_0}{\text{games} + \alpha}, \quad \alpha = 3.0,\; p_0 = 0.50$$
2. **Player Comfort Score (0–100):**
   Weighted blend of smoothed win rate (38%), log-scaled games played $\frac{\ln(1 + \text{games})}{\ln(1 + 12)}$ (36%), exponential recency decay $e^{-\text{days}/110}$ (14%), and KDA / early-gold efficiency (12%).
3. **Marginal Pinch Ban Score:**
   Measures the share of an opponent role's remaining available comfort pool removed by banning champion $c$, amplified when the opponent's remaining comfort pool drops to $\le 5$ (`1.2x`) or $\le 3$ (`1.45x`).
4. **Confidence Levels:**
   - `HIGH`: $\ge 8$ observed games
   - `MEDIUM`: $4\text{–}7$ observed games
   - `LOW`: $2\text{–}3$ observed games
   - `INSUFFICIENT`: $< 2$ observed games (triggers explicit fallback explanation)

---

## 4. Game 1 → Game 5 Forecast Assumptions
- **Games $\le$ Current Game:** Computed strictly from supplied prior-game picks and active draft state (`is_projection = false`).
- **Future Projected Games ($> \text{Current Game}$, marked `is_projection = true`):**
  1. Each role assumes the opponent selects its highest-comfort remaining available champion.
  2. Under **Hard Fearless**, your team is assumed to pick/deny its highest remaining available champion for that role; under **Soft Fearless**, only the opponent's own assumed pick reduces their pool.
  3. Projections intentionally exclude mid-series ban adaptations and cross-role flexes; every projected cell discloses its `assumed_picks` list.

---

## 5. Known Limitations
- Small-sample professional rosters (e.g., 1–3 series) produce `LOW` or `INSUFFICIENT` confidence badges and should be paired with analyst film review.
- Spatial map coordinates fall back to deterministic lane-zone anchors when raw GRID event payloads omit `(x, y)` coordinates.
