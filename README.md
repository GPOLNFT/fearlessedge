# FearlessEdge — Pro LoL Fearless Draft War Room & Macro Scouting Engine

Built for the **Cloud9 × JetBrains "Sky's The Limit" Hackathon** (Category 2: *League of Legends — Macro Scouting, Draft Management & Automated Scouting Reports*).

- **GitHub Repository:** https://github.com/GPOLNFT/fearlessedge
- **Hackathon Page:** https://cloud9.devpost.com
- **Live Public Demo:** *(Deploy in 1 click via `vercel.json` / `render.yaml` and paste your public URL here)*
- **Demo Video (< 3 min):** *(Paste your YouTube / Loom walkthrough link here)*

**FearlessEdge** is a **100% deterministic, zero-AI-credit** tactical scouting and Fearless Draft simulation workstation powered by official **GRID** telemetry (`Central Data GraphQL`, `Series State GraphQL`, and `File Download JSONL`).

---

## Problem Statement & Target Users
- **Target Users:** Professional League of Legends head coaches, strategic coaches, and draft analysts preparing for Best-of-3 (Bo3) and Best-of-5 (Bo5) series.
- **Real Problem:** Under **Fearless Draft** rules, champions picked in earlier games of a series become unavailable for subsequent games. Under 30-second stage draft clocks, coaching staff struggle to track multi-game lockouts, shrinking opponent comfort pools, emerging AD/AP damage skews, and 0–15 minute early-game macro tendencies across 5 enemy roles.
- **Value Proposition:** FearlessEdge computes Hard/Soft Fearless lockouts, explainable pick/ban recommendations, Game 1→5 pool collapse projections, and early-game macro fingerprints locally in milliseconds with **zero runtime AI API costs**.

---

## Why Zero-AI Runtime + AI-Accelerated JetBrains Engineering?
FearlessEdge separates **engineering velocity** from **runtime stage reliability**:
- **Zero-AI Runtime (For Stage Coaches):** During a live 30-second pick/ban phase, coaches cannot afford LLM latency, hallucinations, or per-token API costs. Every draft validation, comfort score, marginal pinch calculation, and macro aggregation runs deterministically in Python/TypeScript.
- **JetBrains + AI-Assisted Development Workflow:** The codebase was engineered and verified inside **JetBrains PyCharm / WebStorm** using:
  - Preconfigured `.idea/runConfigurations/` (`FearlessEdge Backend (FastAPI)` and `FearlessEdge Frontend (Vite)`).
  - Native **JetBrains HTTP Client** test suite ([backend/fearlessedge.http](backend/fearlessedge.http)) for 1-click API inspection inside the IDE.
  - AI-assisted specification auditing, backend/frontend rule-engine parity generation (`draft_rules.py` ↔ `draftRules.ts`), and automated `pytest` + `vitest` test authoring.

---

## Architecture
- **Backend (`backend/app/`):** Python 3.12+ / FastAPI + Pydantic + HTTPX
  - `draft_rules.py`: Single source of truth for the 20-step competitive draft order (`B1–B3 | P1–P3 | B4–B5 | P4–P5`), Hard/Soft Fearless lockouts, and invalid-action rejection.
  - `champion_meta.py`: Damage type (`AD`/`AP`/`MIXED`/`UTIL`), traits, and blind-pick safety metadata across **125+ LoL champions** including Fearless Game 4/5 pocket picks.
  - `fearless_engine.py`: Isolated `DEMO` and `LIVE` data stores, Bayesian-smoothed comfort & pinch heuristics, explainable recommendations with sample sizes & confidence levels, observed vs. heuristic macro metrics, and transparent G1→G5 forecasts.
  - `grid_client.py`: Backend-only `GRID_API_KEY` authentication, bounded retries, strict GraphQL/JSON payload validation, and explicit connection verification.
  - `jsonl_parser.py`: Size-bounded (`10 MB` raw / `25 MB` extracted) `.jsonl` and `.zip` telemetry parser.
- **Frontend (`frontend/src/`):** React 19 + TypeScript + Vite + Vitest
  - `App.tsx`: Explicit `DEMO / SYNTHETIC` vs. `LIVE GRID DATA` mode isolation and provenance banner.
  - `utils/draftRules.ts`: Client-side parity mirror of `draft_rules.py`.
  - `components/DraftWarRoom.tsx`: 20-step broadcast stage simulator, wall-clock synced 30-second timer (`visibilitychange` safe, single timeout execution), explainable advice cards, and opponent pool depletion matrix.
  - `components/ScoutingDossierView.tsx`: Automated coach dossier with G1→G5 pool collapse forecast, side selection analysis, PDF print layout, and `.md` export.
  - `components/MacroView.tsx`: Observed vs. heuristic early-game macro comparison and filterable Summoner's Rift SVG map.
  - `components/GridHubView.tsx`: Backend GRID verification status, live series import, 1-click sample JSONL download, and `.jsonl`/`.zip` upload.

---

## Data Modes: Demo vs. Live
FearlessEdge enforces strict separation between synthetic evaluation data and real match telemetry:
1. **`DEMO / SYNTHETIC DATA` Mode:** Uses 8 seeded GRID-compatible `.jsonl` series files in `backend/data/`. Every screen displays an unmistakable `DEMO / SYNTHETIC DATA` banner noting that these are synthetic demonstration statistics, not real pro matches.
2. **`LIVE GRID DATA` Mode:** Populated exclusively via verified GRID API imports (`backend/.env` `GRID_API_KEY`) or user-uploaded real `.jsonl` match files. **LIVE mode never silently falls back to synthetic data.**

### 30-Second LIVE Mode Walkthrough (No GRID API Key Required)
Judges can test the complete LIVE ingestion pipeline in under 30 seconds without configuring any API key:
1. Open the **GRID API & JSONL** tab in FearlessEdge.
2. Click **Download Sample `.jsonl`** (or download [backend/data/grid-c9-tl-bo5-01.jsonl](backend/data/grid-c9-tl-bo5-01.jsonl) directly from this repo).
3. Click **Select `.jsonl` or `.zip` File** and upload the downloaded file.
4. FearlessEdge validates the payload, parses all games/drafts/macro events, and switches to **LIVE GRID DATA** mode with `is_synthetic: false`.

---

## Installation & Startup (Portable)

### Prerequisites
- Python 3.12+
- Node.js 20+ & npm

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
```
Activate the virtual environment:
- **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
- **macOS / Linux:** `source .venv/bin/activate`

Install dependencies and configure environment variables:
```bash
pip install -r requirements.txt
cp .env.example .env
```
Edit `backend/.env` to optionally add your `GRID_API_KEY` (never stored or exposed in frontend code) and adjust `ALLOWED_ORIGINS` if needed.

### 2. Frontend Build
```bash
cd frontend
npm install
npm run build
```

### 3. Run Locally or Deploy One-Click
From `backend/` with `.venv` active:
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your browser. On Windows, you can also run `start_fearlessedge.bat` from the repository root after setup.

- **One-Click Cloud Deploy:** Repository includes [vercel.json](vercel.json) + [api/index.py](api/index.py) for Vercel and [render.yaml](render.yaml) for Render.

---

## Running Tests
### Backend (`pytest`)
```bash
cd backend
pytest -v
```
### Frontend (`vitest` + TypeScript + Production Build)
```bash
cd frontend
npm test
npm run build
```

---

## Known Limitations
- **Champion Metadata Scope:** `backend/app/champion_meta.py` covers 125+ competitive and pocket-pick champions; unlisted/brand-new champions fall back to neutral trait tags (`Flex`, `AD`).
- **Heuristic Scores vs. Win Probabilities:** Comfort and Pinch scores are deterministic coaching heuristics, not statistically calibrated match win probabilities (see [METHODOLOGY.md](METHODOLOGY.md)).
- **Forecast Assumptions:** Game 1→5 projections assume greedy top-comfort selection and do not model mid-series ban adaptations or role flex swaps.
- **In-Memory Live Store:** Uploaded or GRID-imported live series persist for the lifetime of the backend/serverless worker instance.

---

## Legal & Riot Games Disclaimer
FearlessEdge isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.

Before any public production deployment serving live Riot/GRID data externally, ensure compliance with applicable Riot Developer Portal registration policies and GRID API data terms.

## License
MIT License ([LICENSE](LICENSE)).
