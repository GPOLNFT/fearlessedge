# FearlessEdge: Demo Video Script (< 2m30s)

**Target Length:** ~2 minutes 25–29 seconds (strictly under 2m30 and the 3:00 limit)

**Audio Voiceover:** English (`VoiceBox Profile #2: voice2 / am_michael`)

**Tone:** Calm, clear coaching product walkthrough centered on **Game 1 -> Game 5 champion pool collapse** and concrete evidence.

---

### 00:00 - 00:20 | The Problem (Fearless Under a 30s Clock)
- **Visual:** Live `Draft Stage` in **DEMO** mode (`Game 3`, `30 Series-Locked`), pointing to the `30s` circular clock and `10-Second Coach Brief`.
- **Voiceover:**
  > "In Fearless Draft, every picked champion disappears for the rest of the series. By Game 4 or 5, up to forty champions are off the board, and a coach only has thirty seconds on stage to call the next ban or pick. Static spreadsheets show past picks, but they don't calculate how the enemy pool collapses in real time. That is why we built FearlessEdge."

---

### 00:20 - 00:45 | Real Cloud9 GRID Data (`1-Click Cloud9 Live`)
- **Visual:** Click **`LIVE GRID DATA`** -> click **`1-Click Cloud9 Live`** in the top bar -> show badge switch to `LIVE GRID / UPLOADED DATA (4 Games / 2 Series · 4 H2H)` and flash briefly over **`GRID & JSONL`** (`745` Catalog Pro Team Scout + **`Raw JSONL`** preview on series `3000374`).
- **Voiceover:**
  > "FearlessEdge strictly isolates synthetic demo data from real match telemetry. With one click, without an API key, we stream real compressed `.jsonl.zst` Cloud9 match archives directly from Cloud9's official starter repository, or search 745 catalog series on demand. Observed telemetry metrics are derived from parsed GRID events, while heuristic scores and future projections are clearly labeled."

---

### 00:45 - 01:25 | Core Differentiator: `Game 1 -> Game 5` Pool Foresight
- **Visual:** Switch from **`Pool Matrix`** (`TOP/JGL/MID/BOT/SUP` remaining comfort counts) into **`G1-G5 Dossier`**, scrolling smoothly through the `G1 -> G5` collapse table, assumptions note, and **`Print / Save PDF`** / `.md` export button.
- **Voiceover:**
  > "Here is what separates FearlessEdge from standard draft boards: forward series foresight from Game 1 through Game 5. In Pool Matrix, you see exactly how many comfortable blind-safe picks each enemy lane has left. In the G1 to G5 Dossier, FearlessEdge projects which roles collapse next under Hard or Soft rules, discloses its assumptions honestly, and exports a clean printable brief."

---

### 01:25 - 01:55 | Live Stage Coach Decision (`Draft Stage` & `COUNTERFACTUAL DECISION`)
- **Visual:** Back on **`Draft Stage`** (`Game 4`, `Team Liquid Alienware vs Cloud9 Kia`): inspect **`10-Second Coach Brief`** (`BOT (Tactical) 0 comfort left`, `30 Series-Locked`), click **`Start 30s Clock`**, spotlight the **`COUNTERFACTUAL DECISION`** panel showing the #1 Ban/Pick vs. ranked alternatives and its additive **`utility_breakdown`** (`base_priority`, `flex_modifier`, `survival_modifier` / `series_lock_modifier`), toggle `Hard` vs `Soft` Fearless to show downstream impact changing, then execute a Ban (`COUNTERFACTUAL DECISION` cleanly hides on the opponent's prediction turn) and Pick (`Sejuani`) so **`FLEX THREAT RADAR`**, `HOW TO WIN PLAN`, and **`Copy Plan`** update live.
- **Voiceover:**
  > "Now watch the live thirty-second stage clock. At the top, the 10-Second Coach Brief pins Tactical's bot pool at critical depth. Below it, the Counterfactual Decision panel compares legal alternatives side by side and breaks down every utility term, from opponent pool squeeze and verified flex risk to Hard versus Soft series survival. On the opponent's turn, it steps aside cleanly for enemy ban predictions. All draft math runs deterministically in Python and TypeScript with zero runtime AI cost."

---

### 01:55 - 02:24 | JetBrains, Tests & Honest Backtest Evidence
- **Visual:** Cut cleanly to **PyCharm Pro** (`26/26` `pytest` green + `backend/fearlessedge.http` + **JetBrains Air / Junie** live session), then **WebStorm** showing passing `vitest` tests (`18/18`) and TypeScript build, then a brief terminal overlay of the causal backtest summary (`eval_pro_series.py --summary`; full tables in `docs/EMPIRICAL_EVALUATION.md`).
- **Voiceover:**
  > "Under the hood, AI accelerated telemetry reverse-engineering and adversarial audits, while PyCharm Pro, WebStorm, and the JetBrains HTTP client verified 26 backend tests, 18 frontend tests, and a zero-leakage backtest across 118 parsed GRID series, with 88 evaluated series and 338 perspectives in the target cohort. Critical collapse labels hit 84.7 percent off-comfort versus 28.1 percent healthy. Sprint 1.1 Adaptive Intelligence raised target Top-3 ban recall to 93.2 percent, while Sprint 2 Counterfactual Decision added transparent utility breakdowns for every stage call."

---

### 02:24 - 02:29 | Closing
- **Visual:** Hold cleanly on FearlessEdge logo + `https://fearlessedge.vercel.app` + `github.com/GPOLNFT/fearlessedge`.
- **Voiceover:**
  > "FearlessEdge. Predict the collapse. Control the draft."
