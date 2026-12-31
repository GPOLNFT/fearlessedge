# FearlessEdge: Final Shooting Script (~2m25s)

**Target Length:** ~2 minutes 25 seconds (strictly under `2:30` and the `3:00` Devpost limit)
**Audio Voiceover:** English (`VoiceBox Profile #2: voice2 / am_michael`, ~145 WPM, ~340 words)
**Narrative Frame:** One Cloud9 coach facing a Game 4 Fearless Draft under a 30-second clock, moving from problem to live decision to verified proof.
**Live URL:** `https://fearlessedge.vercel.app` (Viewport: `1920x1080`, browser zoom `100%`)

---

### 0:00 - 0:15 | The Problem: Multi-Game Fearless Pressure
- **Screen Actions:**
  1. Start on `https://fearlessedge.vercel.app` in **DEMO** mode (`Game 4`, `HARD Fearless`, `30 Locked`).
  2. Hover briefly over the `30s` circular clock and the `Fearless Graveyard (30)` counter on the left sidebar.
- **Voiceover (~36 words):**
  > "In Fearless Draft, thirty champions can be locked off the board by Game 4, and a coach has just thirty seconds on stage to call the next ban. Spreadsheets log past picks; they don't show which enemy role is about to collapse."

---

### 0:15 - 0:40 | Cloud9 Coach Workspace & `10-Second Coach Brief`
- **Screen Actions:**
  1. Click **`1-Click Cloud9 Live`** in the top bar.
  2. Hold 2 seconds as the header switches to **`LIVE GRID / UPLOADED DATA (4 Games / 2 Series)`** (`Team Liquid Alienware` vs `Cloud9 Kia`, `Game 4 · HARD Fearless`).
  3. Sweep cursor across the three **`10-Second Coach Brief`** cards at the top: `TIGHTEST ENEMY ROLE: BOT (Tactical) 0 comfort left (CRITICAL)`, `OPENING PRESSURE TARGET: BAN Skarner`, and `FEARLESS CASCADE: 30 Series-Locked`.
- **Voiceover (~56 words):**
  > "With one click and zero API keys, a Cloud9 coach streams real compressed Cloud9 GRID match archives directly into an isolated live session. In ten seconds, the Coach Brief surfaces the exact bottleneck: Tactical's bot pool is at critical depth, Skarner is the top opening pressure target, and thirty champions are already series-locked."

---

### 0:40 - 1:10 | Draft War Room: Stage Call & `COUNTERFACTUAL DECISION` (Single Continuous Take)
- **Screen Actions (record `Execute Ban -> Red Ban 1 -> Undo` in one continuous uncut take):**
  1. Click **`Start 30s Clock`**.
  2. Scroll slightly so the **`COUNTERFACTUAL DECISION`** panel is centered (`BAN Skarner (JGL)`, `Utility 260.8`).
  3. Click **`Execute Ban`** on `Skarner` to advance to `STEP 2/20 · Red Ban 1 (Predict Opponent Ban)`, showing that `COUNTERFACTUAL DECISION` cleanly steps aside during the opponent's turn while enemy ban predictions remain visible.
  4. Click **`Undo`** to return to Step 1 for the breakdown walkthrough.
- **Voiceover (~68 words):**
  > "When the thirty-second clock starts in Draft Stage, FearlessEdge doesn't just give a bare champion name. The Counterfactual Decision panel recommends banning Skarner, pairs it with the primary stage call, and explains why it squeezes the opponent's jungle pool. Execute the ban, and on the opponent's turn the panel steps aside cleanly so enemy ban predictions never contradict your own strategy."

---

### 1:10 - 1:40 | Alternatives, `utility_breakdown`, Opponent Impact & Own Cost
- **Screen Actions:**
  1. Point to the **`ALTERNATIVES COMPARED`** cards (`BAN Aurora 238.1` and `BAN Kalista 183.3`) next to `BAN Skarner`.
  2. Trace the horizontal **`Base Priority`**, **`Flex Modifier`**, and **`Survival Modifier`** bars.
  3. Point to the split **`Opp:`** (amber) vs **`Own Cost:`** (cyan) cards and the **`Series:`** impact strip, then glance at **`FLEX THREAT RADAR`** and click **`Copy Plan`** inside **`HOW TO WIN PLAN`**.
- **Voiceover (~70 words):**
  > "Every decision is auditable in seconds. Side by side, the coach sees why Skarner outscores Aurora and Kalista, backed by horizontal utility bars for base priority, flex risk, and series survival. Enemy pool squeeze is separated visually from your own team's comfort cost, while Flex Threat Radar and a one-click How to Win Plan keep the whole coaching staff aligned before the clock hits zero."

---

### 1:40 - 2:05 | `G1-G5 Series Survival` & Hard vs. Soft Fearless Rules
- **Screen Actions:**
  1. Click **`G1-G5 Dossier`** in the left navigation to show the **Multi-Role Survival SVG Chart** and `G1 -> G5` role collapse matrix (`Observed` vs `PROJ`).
  2. Hover briefly over **`Print / Save PDF`** and **`Download .md Dossier`**.
  3. Return to **`Draft Stage`** and toggle **`HARD`** -> **`SOFT`** in the left sidebar (`30 Series-Locked` -> `15 Enemy Locked`).
- **Voiceover (~56 words):**
  > "Looking ahead from Game 1 to Game 5, the Scouting Dossier maps how each enemy role collapses across the series, separating observed match telemetry from projected assumptions and exporting straight to PDF. Toggle between Hard and Soft Fearless rules, and every downstream lockout and utility score recalculates deterministically with zero runtime AI cost."

---

### 2:05 - 2:25 | Engineering Verification & Closing
- **Screen Actions:**
  1. Cut to **PyCharm Pro** (`26/26 pytest` + `backend/fearlessedge.http` + **JetBrains AI / Junie** session) and **WebStorm** (`18/18 vitest`), showing engineering reliability alongside a brief Sprint 1.1 backtest summary (`88` evaluated / `118` target GRID series, `338` perspectives).
  2. Cut back to the FearlessEdge live header: `https://fearlessedge.vercel.app` and `github.com/GPOLNFT/fearlessedge`.
- **Voiceover (~49 words):**
  > "AI accelerated telemetry reverse-engineering inside PyCharm Pro and WebStorm. Twenty-six backend tests and eighteen frontend tests verify the engineering. A leakage-audited Sprint 1.1 evaluation across eighty-eight evaluated Cloud9-cohort series, drawn from one hundred eighteen parsed archives, achieved 93.2 percent Top-3 ban recall. FearlessEdge. Predict the collapse. Control the draft."

---

## Pre-Recording Checklist (6 Separate VoiceBox Clips First)
- [ ] Generate **6 separate audio clips** (`clip_01.wav` to `clip_06.wav`) from the 6 voiceover blocks above using **VoiceBox (`voice2 / am_michael`)** so pacing matches cleanly during editing.
- [ ] Open `https://fearlessedge.vercel.app` at `1920x1080` in a clean browser window (bookmarks bar hidden) and record screen segments timed to each audio clip (`Execute Ban -> Red Ban 1 -> Undo` in one continuous uncut take).
- [ ] Pre-stage PyCharm Pro + WebStorm windows for the `2:05 - 2:25` cut.
- [ ] Verify total runtime is `2:15 - 2:25` (`< 2:30`), upload to YouTube, and paste the link into `README.md` and Devpost.
