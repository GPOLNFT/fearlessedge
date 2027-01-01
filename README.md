# FearlessEdge

[![FearlessEdge CI](https://github.com/GPOLNFT/fearlessedge/actions/workflows/ci.yml/badge.svg)](https://github.com/GPOLNFT/fearlessedge/actions/workflows/ci.yml)

**Predict the opponent's shrinking options. Make the next draft decision with confidence.**

FearlessEdge is a deterministic Fearless Draft and Macro Scouting system built for professional League of Legends coaches and analysts. Across Bo3 and Bo5 series, it models how an opponent's champion pool narrows from Game 1 through Game 5 and surfaces evidence-backed draft decisions within a 30-second stage clock at `$0` runtime AI cost.

- **Live Production App:** https://fearlessedge.vercel.app
- **GitHub Repository:** https://github.com/GPOLNFT/fearlessedge
- **Hackathon Track:** Cloud9 x JetBrains Sky's The Limit 2026: Category 2 (*League of Legends: Macro Scouting & Draft Management*)
- **Bonus Track Case Study:** [AI_WORKFLOW_CASE_STUDY.md](AI_WORKFLOW_CASE_STUDY.md)
- **Devpost Submission Kit:** [DEVPOST_SUBMISSION_GUIDE.md](DEVPOST_SUBMISSION_GUIDE.md)
- **Demo Video Script (< 2m30s):** [DEMO_VIDEO_SCRIPT.md](DEMO_VIDEO_SCRIPT.md)
- **Empirical & Counterfactual Docs:** [Empirical Evaluation](docs/EMPIRICAL_EVALUATION.md), [Sprint 1.1 Validation](docs/SPRINT1_1_VALIDATION.md), [Sprint 2 Architecture](docs/SPRINT2_ARCHITECTURE.md), [Counterfactual Methodology](docs/COUNTERFACTUAL_METHODOLOGY.md), [Sprint 2 Evaluation](docs/SPRINT2_EVALUATION.md)
- **2m23s Narrated Demo Video:** [frontend/public/demo/fearlessedge-demo.mp4](frontend/public/demo/fearlessedge-demo.mp4) *(VoiceBox `voice2 / am_michael` narrated 1080p walkthrough; YouTube link will also be mirrored here if uploaded)*

---

## Three Core Pillars

1. **Draft Control:** Enforces Hard (`Series-Locked`) and Soft (`Enemy Locked`) Fearless rules across a 20-step competitive pick/ban tracker, live 30-second countdown clock, legal-turn validation, and undo/reset state recovery.
2. **Opponent Intelligence & Counterfactual Decisions:** Combines per-role comfort scoring (`164` champion metadata entries), **`COUNTERFACTUAL DECISION`** (ranked #1 vs. #2/#3 alternatives with additive `utility_breakdown`, opponent pool squeeze, own-pool cost, verified flex tiers, and Hard vs. Soft downstream impact, cleanly suppressed on opponent turns), **`FLEX THREAT RADAR`**, **`745`-entry Pro Team Scout** (`lol/series.csv` search + on-demand `.jsonl.zst` streaming), and a `0-15m` Early-Game Macro Fingerprint (suppressed cleanly when sample size `< 3` games).
3. **Series Foresight:** Connects prior-game lockouts to **`G1-G5 Pool Collapse Forecast`**, the **`10-Second Coach Brief`** strip, and explainable **`HOW TO WIN PLAN`** recommendations exported cleanly to Print/PDF or Markdown.

---

## Before vs. After (Coach Workflow Comparison)

| Workflow Step | Manual Spreadsheets | FearlessEdge Workstation |
|---|---|---|
| Track locked picks across Bo3/Bo5 Games 1-5 | Cross-checking notepad lists and game logs manually | Auto-enforced `Hard Series-Locked` / `Soft Enemy Locked` pool state |
| Spot collapsing enemy roles under a 30s clock | Scanning static patch tables per player | **`10-Second Coach Brief`** + **`FLEX THREAT RADAR`** + **`HOW TO WIN PLAN`** |
| Inspect official pro match telemetry | Manual CLI Zstandard extraction + API scripts | **`1-Click Cloud9 Live`** or **`745`-Catalog Scout** or Drag & Drop `.jsonl.zst` |

---

## 30-Second Judge Quickstart (No API Key Needed)

1. **Open Live Demo:** Visit https://fearlessedge.vercel.app. The app opens in **`DEMO / SYNTHETIC DATA (10 Games / 4 Series · 7 H2H)`** mode (`8` seeded synthetic series totaling `30` synthetic games; for C9 vs TL, up to `10` team games / `4` team series are covered, including `7` direct head-to-head games).
2. **Stream Real Cloud9 Match Telemetry in 1 Click:** Click **`1-Click Cloud9 Live`** in the top bar. This streams `2` official `.jsonl.zst` series on demand from `cloud9esports/stl-hackathon-2026-grid-starter` (`3000374` 4-game Bo5 Team Liquid Alienware vs Cloud9 Kia + `2754509` 3-game Bo3 Cloud9 Kia vs FlyQuest = `7` total games cached in session; when viewing TL vs C9, the header badge reports `4 Games / 2 Series · 4 H2H`) with zero API keys and zero server-side cross-session leakage (`/api/health` stays `live_series_loaded: 0`).
3. **Walk Through All 4 Application Views:**
   - **Draft Stage (`DraftWarRoom.tsx`):** `10-Second Coach Brief` cards, 20-step pick/ban stage, live 30s clock, **`COUNTERFACTUAL DECISION`** panel with `utility_breakdown` and top-3 alternative comparison (shown on your turn, hidden on opponent prediction turns), `HOW TO WIN PLAN` with **`Copy Plan`**, `FLEX THREAT RADAR`, and Heuristic Draft Edge bar.
   - **Pool Matrix (`PoolMatrixView.tsx`):** Role-by-role (`TOP/JGL/MID/BOT/SUP`) remaining comfort counts, sample sizes, and duo threat pairs.
   - **G1-G5 Dossier (`ScoutingDossierView.tsx`):** Forward Game 1-5 collapse projection table with disclosed assumptions, **`Print / Save PDF`**, and `.md` export.
   - **Macro 0-15m & GRID Hub (`MacroView.tsx`, `GridHubView.tsx`):** Observed First Blood / Voidgrub vs. Dragon SVG map, **745-Series Pro Team Scout**, multi-file `.jsonl.zst` upload (`<= 10 MB`), and **`Raw JSONL`** telemetry preview (session-cached up to `8` LIVE series).

### Live Application & JetBrains IDE Views
- **Draft Stage:** ![Draft Stage](docs/screenshots/01-draft-stage.png)
- **Pool Matrix:** ![Pool Matrix](docs/screenshots/02-pool-matrix.png)
- **G1-G5 Dossier:** ![G1-G5 Dossier](docs/screenshots/03-g1-g5-dossier.png)
- **Macro 0-15m & GRID Hub:** ![Macro 0-15m](docs/screenshots/04-macro-map.png)
- **PyCharm Pro (captured `22/22 pytest` + `fearlessedge.http`; current suite `26/26`):** ![PyCharm pytest and HTTP Client](docs/screenshots/05-pycharm-pytest-http.jpg)
- **WebStorm (captured `16/16 vitest` + `ScoutingDossierView.tsx`; current suite `18/18`):** ![WebStorm Vitest](docs/screenshots/06-webstorm-vitest.jpg)
- **JetBrains AI + Junie (PyCharm 2026.3.1 Agent Sessions; `GPT-6.1 Terra`):** ![JetBrains Air and Junie](docs/screenshots/07-jetbrains-air-junie.png)

---

## Verified Data Scope (Catalog vs. Audit vs. Live Bundle)

To keep every metric exact and transparent:
- **Seeded Synthetic Demo Dataset (`backend/data/*.jsonl`):** **`8`** synthetic series totaling **`30`** synthetic games (`5+3+4+3+3+4+5+3`), strictly isolated inside `DEMO_STORE`.
- **Official Catalog Search (`lol/series.csv`):** Searches **`745`** official LoL series records on demand via `GET /api/starter/series` and streams any selected archive (`<= 25 MB` compressed cap) into the caller's browser session.
- **Real GRID Parser & Empirical Causal Backtest (Baseline -> Sprint 1.1 & Sprint 2):** Verified against **`118`** real `.jsonl.zst` series (**`300`** pro games, **`3,000`** player-game rows; all catalog series involving `Cloud9 Kia`, `Team Liquid Alienware`, or `FlyQuest`) with `0` failed archives and `0` unknown champions across `164` entries in `champion_meta.py` (audit additions: `Riven`, `Irelia`, `Warwick`, `Kassadin`, `Rammus`, and 2026 Mid release `Locke`). In strict causal replay (`338` `g >= 2` perspectives across `169` distinct games, zero future leakage), `g >= 3` role-collapse off-comfort is strongly monotonic (**`CRITICAL` `84.7%` vs `WARNING` `58.9%` vs `HEALTHY` `28.1%`**). While the v1 pinch-only baseline (`60.9%` target Top-3 ban recall) trailed causal meta-ban (`84.6%`) and repeat-series-ban (`92.9%`) heuristics, **Sprint 1.1 Adaptive Draft Intelligence** (`5,000`-iteration series-clustered bootstrap) raised `target` Top-3 ban recall to **`93.2%`** (`64.8%` Top-1 Any), beat the v1 baseline across `all2025` (`+32.0` Top-1 Any, `+24.2` Top-3 Any, `+0.292` NDCG@3) and the disjoint `nontarget2026` cohort (`+29.7` Top-3 Any, `+0.398` NDCG@3, while beating both `Repeat-Ban` and `Meta-Ban` on `Top-1 Any`, `Top-1 Own`, and `UNTOUCHED`), and improved Top-3 pick recall (`44.8%` in `all2025`, `42.6%` in `season2026`). **Sprint 2 Counterfactual Decision** adds `utility_breakdown` auditability, Pick-Order Blind Safety, Role Flex Tiers, Series Survival (`Hard` vs `Soft`), and Composition Intelligence (`7/7` controlled scenario checks in [docs/SPRINT2_EVALUATION.md](docs/SPRINT2_EVALUATION.md); `season2026` is explicitly disclosed as second-look validation). Full tables and baseline comparisons are in [docs/EMPIRICAL_EVALUATION.md](docs/EMPIRICAL_EVALUATION.md) and [docs/SPRINT1_1_VALIDATION.md](docs/SPRINT1_1_VALIDATION.md).
- **1-Click Cloud9 Live Bundle:** Streams **`2`** Cloud9 Kia starter series (`4` games vs Team Liquid Alienware + `3` games vs FlyQuest = **`7`** total real games in session; **`4` Games / `2` Series · `4` H2H** shown for the TL vs C9 matchup).

---

## System Architecture

```mermaid
flowchart LR
  Starter["Official Cloud9 Starter GitHub<br/>(.jsonl.zst, 745-Row CSV Index)"] -->|"On-Demand Stream or Upload"| Parser["Zstandard & GRID Parser<br/>(Quest/CS/Coord Role Inference)"]
  GridAPI["GRID Central & Series State API<br/>(Backend GRID_API_KEY Only)"] --> Parser
  Seeded["8 Seeded Synthetic Series<br/>(backend/data/*.jsonl)"] -->|"DEMO_STORE (Isolated)"| Engine
  Parser -->|"Per-Request Isolated Store + Session Cache (8 series)"| Engine["Deterministic Fearless & Counterfactual Engine<br/>(Hard/Soft Rules, Comfort, Utility Breakdown, G1-G5 PROJ)"]
  Engine --> FastAPI["FastAPI Endpoints<br/>(/simulate/fearless, /report/dossier, /macro, /live/hydrate)"]
  FastAPI --> UI["React + TypeScript Workstation<br/>(Draft Stage | Pool Matrix | G1-G5 Dossier | Macro 0-15m | GRID Hub)"]
```

---

## JetBrains Tooling Usage (PyCharm Pro, WebStorm & HTTP Client)

FearlessEdge was developed and verified with JetBrains IDEs and `.idea/runConfigurations/`:
- **PyCharm Pro:** FastAPI backend development, `.venv` Python 3.14 interpreter debugging via [FearlessEdge_Backend.xml](.idea/runConfigurations/FearlessEdge_Backend.xml), and IDE test execution of all **`26`** `pytest` cases.
- **WebStorm:** React + TypeScript component development (`DraftWarRoom`, `PoolMatrixView`, `GridHubView`, `ScoutingDossierView`), Vite dev workflow via [FearlessEdge_Frontend.xml](.idea/runConfigurations/FearlessEdge_Frontend.xml), and 1-click `18` `vitest` UI tests via [FearlessEdge_Vitest.xml](.idea/runConfigurations/FearlessEdge_Vitest.xml).
- **Native JetBrains HTTP Client ([backend/fearlessedge.http](backend/fearlessedge.http)):** Verifies `/api/health`, invalid-turn `validate-action` rejections, Game 3-5 simulations, 745-series catalog queries, and `load-starter-files` streams inside the IDE editor.
- **JetBrains Air CLI (`air 3.2.0`) + Junie (PyCharm Agent Sessions):** Verified live on the workspace (`GPT-6.1 Terra` via JetBrains AI after JetBrains Support fixed our license `HTTP 477` block; support case `#9468978`, YouTrack `IJAI-9224`, captured in [07-jetbrains-air-junie.png](docs/screenshots/07-jetbrains-air-junie.png)). Core engineering, multi-model audits, and CI remain deterministic and reproducible across Antigravity agents, PyCharm Pro, WebStorm, and GitHub Actions.

---

## Quick Local Setup (Portable)

```bash
# 1. Backend (Python 3.12+; verified on 3.12 in CI and 3.14.2 in PyCharm)
cd backend
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# 2. Frontend (Node 20+)
cd ../frontend
npm install
npm run build

# 3. Start Full-Stack App (Single Port)
cd ../backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. API docs are also live at `/docs` and `/openapi.json`.  
Run all checks:
- Backend: `cd backend && pytest -v` (`26 passed`)
- Frontend: `cd frontend && npm test && npm run build` (`18 passed`, clean `tsc -b && vite build`)

---

## Reliability & Security Hardening (Latest Audit)

- **SPA route containment:** Catch-all SPA paths are resolved and confined to `frontend/dist`; encoded `../` traversal attempts (including Windows backslash variants) and unknown `/api` routes return `404` instead of leaking repository files.
- **Archive safety:** ZIP uploads stream selected entries with a hard decompressed-byte cap instead of trusting the header's declared size, and encrypted, corrupt, or empty archives return clean `400` errors. `.jsonl.zst` decompression retains its `10 MB` upload / `80 MB` uncompressed / `25 MB` starter-archive caps.
- **Parser & upload error hygiene:** Malformed field types (non-numeric `gameNumber`, `durationSec`, `sequenceNumber`, non-iterable `assists`, etc.) and unexpected GRID API archive failures return clean `400` / `502` responses without leaking exception internals.
- **Frontend mode & clock correctness:** DEMO/LIVE mode loads use a monotonic request token so slow stale responses cannot overwrite the active mode; the 30-second Draft clock now freezes remaining time on pause and resumes from the remaining seconds.
- **Accessibility:** Team selects are explicitly labeled, status/error banners expose `role="status"` / `role="alert"`, and the mobile sidebar trigger has an accessible name.
- **Regression coverage:** Backend `26` pytest cases and frontend `18` Vitest cases cover SPA traversal, forged-size ZIP archives, malformed uploads, stale DEMO response after switching to LIVE, timer pause/resume behavior, opponent-turn counterfactual suppression, recommendation-rank sync, and runtime causality.

---

## Known Limitations & Roadmap

| Honest Limitation | Planned Next Step |
|---|---|
| Covers `164` curated pro-meta champions in `backend/app/champion_meta.py` (unlisted champions use neutral fallback tags) | Sync metadata JSON periodically from Riot Data Dragon patch manifests |
| v1 pinch-only ranking trailed causal `Meta-Ban` (`84.6%`) and `Repeat-Ban` (`92.9%`) in `target`; Sprint 1.1 `Adaptive Full` raised `target` Top-3 ban recall to `93.2%` (beating `Meta-Ban` by `+8.6` pts, while tying `Repeat-Ban` at `+0.3 [-4.4, 5.0]` NS and tying `Repeat-Ban` Top-3 in `season2026` at `-1.9 [-5.5, 1.5]` NS, though leading in `Top-1 Any`/`NDCG@3`), and Sprint 2 `counterfactual_decision` scores remain non-win-probability heuristics | Add opponent-turn counterfactual modeling and calibrated game-outcome evaluation |
| Comfort scores, Pinch scores, and Draft Edge percentages are transparent **heuristics**, not calibrated win probabilities | Calibrate empirical weights against larger tournament datasets |
| Browser upload accepts up to `10 MB` compressed per `.jsonl.zst` file (starter streaming enforces `25 MB` compressed / `80 MB` uncompressed caps) | Add chunked client-side streaming for extended marathon series |
| Stateless LIVE sessions retain up to `8` cached series in browser `sessionStorage`; clearing storage or exceeding quota drops older `Raw JSONL` preview lines | Add optional IndexedDB persistence for multi-tournament scouting packs |

---

## Data & Asset Compliance
- **GRID Starter Archives:** Real `.jsonl.zst` match files are streamed on demand from `cloud9esports/stl-hackathon-2026-grid-starter` and excluded from Git history. Any optional `GRID_API_KEY` stays strictly in `backend/.env` and never reaches frontend bundles or logs.
- **Visual Assets:** Team cards use clean typographic monogram crests rather than third-party organization logos, paired with standard Riot Data Dragon champion artwork.
- **Disclaimer:** FearlessEdge isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
- **License:** MIT ([LICENSE](LICENSE))
