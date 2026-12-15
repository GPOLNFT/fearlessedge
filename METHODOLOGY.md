# FearlessEdge — Analytical & Statistical Methodology

## 1. Data Processing & Provenance
FearlessEdge ingests official GRID Series Events JSONL and Zstandard-compressed **`.jsonl.zst`** streams from `stl-hackathon-2026-grid-starter` (`tournament-started-series`, `series-started-game`, `team-banned-character`/`champion`, `team-picked-character`/`champion`, `player-killed-player`, `player-completed-slay*Drake`/`VoidGrub`/`RiftHerald`/`Baron`, `player-destroyed-tower`, `team-won-game`, and `series-ended-game`).
- **Rollback & Clock Integrity:** Transactions containing `!` rollback markers are ignored and final per-game rosters/`draftActions` are reconciled against `seriesState.games[]`. When 15-minute (`900s`) `netWorth` telemetry exists in `seriesState`, lane `GD@15` is computed directly from observed snapshots.
- **Observed Metrics:** Game counts, raw win rates (`wins / games`), First Blood frequency (`team FB / games with FB event`), Voidgrub-before-Dragon split (`games Voidgrub taken first / contested objective games`), average objective timestamps, and Gold Difference at 15 (`GD@15`) are strictly observed aggregates from parsed events.
- **Division-by-Zero & Missing Data Guards:** When an event type has zero observations or a team has fewer than 3 analyzed games (`sample_sufficient = false`), composite heuristic indices are suppressed (`null` / `—`) rather than fabricated.
- **Strict Demo vs. Live Isolation:** Synthetic demonstration JSONL files are tagged `is_synthetic: true` inside `DEMO_STORE`. Real GRID API downloads and user-uploaded `.jsonl` / `.jsonl.zst` files populate `LIVE_STORE` (`is_synthetic: false`). No endpoint silently substitutes demo data for missing live data.

---

## 2. Core Coaching Questions Answered
1. **What pick/ban tendencies repeat most often for this opponent?**  
   FearlessEdge aggregates each player's historical champion frequency, Bayesian-smoothed win rate, recency decay, and early gold differential to rank highest-leverage targets and generate plain-English *"How to Win"* counter-plans.
2. **How does the opponent's draft strategy shift in a Fearless Draft Game 3, 4, or 5 scenario?**  
   Prior picks are locked across games under Hard or Soft Fearless rules, recalculating each role's remaining comfort depth, AP/AD damage balance, blind-safe availability, and projected G1–G5 collapse curves in real time.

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
   $$\text{WR}_{\text{smoothed}} = \frac{\text{wins} + \alpha \cdot p_0}{\text{games} + \alpha}, \quad \alpha = 2.0,\; p_0 = 0.50$$
2. **Player Comfort Score (0–100):**
   Weighted blend of smoothed win rate (40%), log-scaled games played $\frac{\ln(1 + \text{games})}{\ln(1 + 6)}$ (34%), bounded recency decay relative to latest dataset date (14%), and KDA / early-gold efficiency (12%).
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
