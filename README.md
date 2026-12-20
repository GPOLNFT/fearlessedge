# FearlessEdge

- **What it does:** Turns official GRID `.jsonl.zst` telemetry into a forward-looking Fearless Draft & Macro Scouting War Room from Game 1 through Game 5.
- **Who it's for:** **Cloud9 LoL coaches** in Bo3/Bo5 Games 3-5 who need to spot collapsing enemy roles under a **30-second stage clock**, replacing 5 minutes of Excel guesswork with 3-second explainable recommendations.
- **Why it's different:** Models multi-game champion pool collapse ahead of time at **$0 runtime AI cost**, keeps **Demo vs. Live** data strictly isolated per session, and streams **1-click real Cloud9 pro data** (no API keys or manual downloads required).

- **Live Production App:** https://fearlessedge.vercel.app
- **GitHub Repository:** https://github.com/GPOLNFT/fearlessedge
- **Hackathon Track:** Cloud9 x JetBrains Sky's The Limit 2026: Category 2 (*League of Legends: Macro Scouting & Draft Management*)
- **Bonus Track Case Study (`Best AI-Powered Workflow Story`):** [AI_WORKFLOW_CASE_STUDY.md](AI_WORKFLOW_CASE_STUDY.md)
- **Devpost Ready-to-Paste Guide:** [DEVPOST_SUBMISSION_GUIDE.md](DEVPOST_SUBMISSION_GUIDE.md)
- **40s Preview Clip (MP4):** [frontend/public/demo/fearlessedge-demo.mp4](frontend/public/demo/fearlessedge-demo.mp4) *(full <3 min narrated walkthrough pending before submission)*

---

## Before vs. After (Cloud9 Coach Persona)

| Workflow | Before (Spreadsheets + Notes) | After (FearlessEdge) |
|---|---|---|
| Track 20-40 locked champs in Game 4-5 | Manual checklist / memory error (~5 min) | Auto-enforced `Hard Series-Locked` / `Soft Enemy Locked` (**instant**) |
| Spot which enemy role collapses next | Hunt through patch sheets (~3-5 min) | **10-Second Coach Brief** + **HOW TO WIN PLAN** + `FLEX THREAT RADAR` (**3 sec**) |
| Verify real GRID pro match data | Complex CLI script + API key setup | **1-Click Cloud9 Live** or **745-Series Pro Team Scout** or **Drag & Drop `.jsonl.zst`** |

---

## 30-Second Judge Quickstart (No API Key Needed)
1. **Open Live Demo:** Visit https://fearlessedge.vercel.app (`DEMO / SYNTHETIC DATA (10 Games / 4 Series · 7 H2H)` showing up to 10 games / 4 series per team across 8 seeded series, including 7 direct C9 vs TL head-to-head games).
2. **Switch to Real Pro Data in 1 Click:** Click **`1-Click Cloud9 Live`** in the top bar (streams real `events_3000374_grid.jsonl.zst` & `events_2754509_grid.jsonl.zst` directly from Cloud9's official starter repo with zero API keys and zero global store spillover).
3. **Follow the Game 1 to Game 5 Story Across All 4 Views:**
   - **Draft Stage:** **10-Second Coach Brief**, 20-step competitive pick/ban tracker, live 30s clock, **`Copy Plan`**, `FLEX THREAT RADAR`, and Heuristic Draft Edge bar.
   - **Pool Matrix:** Per-role remaining comfort counts (`TOP/JGL/MID/BOT/SUP`) and duo threats.
   - **G1-G5 Dossier:** Multi-game collapse projection matrix + **`Print / Save PDF`** & `.md` export.
   - **Macro 0-15m & GRID Hub:** First Blood / Voidgrub vs. Dragon SVG mini-map, **745-Series Pro Team Scout**, and **`Raw JSONL`** preview (held in browser session cache for up to 8 LIVE series).

---

## System Architecture

```mermaid
flowchart LR
  Starter["Official Cloud9 Starter GitHub<br/>(.jsonl.zst, No API Key)"] -->|"1-Click HTTPS Stream or Drag & Drop"| Parser["Zstandard & GRID Parser<br/>(Quest/CS/Coord Role Inference)"]
  GridAPI["GRID Central & Series State API<br/>(Backend GRID_API_KEY Only)"] --> Parser
  Seeded["8 Seeded Synthetic Series<br/>(backend/data/*.jsonl)"] -->|"DEMO_STORE (Isolated)"| Engine
  Parser -->|"Per-Request Store + Browser Session Cache (8 series)"| Engine["Deterministic Fearless Engine<br/>(Hard/Soft Rules, Comfort, Macro, G1-G5 PROJ)"]
  Engine --> FastAPI["FastAPI Endpoints<br/>(/simulate/fearless, /report/dossier, /macro, /live/hydrate)"]
  FastAPI --> UI["React + TypeScript Workstation<br/>(Draft Stage | Pool Matrix | G1-G5 PDF | Macro SVG | How to Use)"]
```

---

## JetBrains Tooling Usage (PyCharm, WebStorm & HTTP Client)
FearlessEdge is structured cleanly for JetBrains IDEs and **JetBrains Air / Junie** workflows:
- **Run & Debug Configurations (`.idea/runConfigurations/`):**
  - [FearlessEdge_Backend.xml](.idea/runConfigurations/FearlessEdge_Backend.xml) - Launches FastAPI (`uvicorn app.main:app --reload`) for breakpoint debugging in **PyCharm**.
  - [FearlessEdge_Frontend.xml](.idea/runConfigurations/FearlessEdge_Frontend.xml) - Runs the Vite React/TS dev server inside **WebStorm**.
  - **PyCharm `pytest` Runner:** Configure `backend/tests` with the repo `.venv` interpreter to execute all `14` backend tests in 1 click inside PyCharm.
- **Native JetBrains HTTP Client ([backend/fearlessedge.http](backend/fearlessedge.http)):** Verifies `/api/health`, draft validation rejection, Game 3-5 simulations, starter catalog search, and scouting dossiers directly inside the IDE editor without external tools.
- **Deterministic Product + Multi-AI Build & Review ([AI_WORKFLOW_CASE_STUDY.md](AI_WORKFLOW_CASE_STUDY.md)):** All stage-time calculations run deterministically at `$0` runtime AI cost, while **Antigravity** build/browser agents + independent **DeepSeek**, **ChatGPT**, and **OpenCode** adversarial audits caught real UX/data defects (`LIVE_STORE` session isolation, `Games / Series · H2H` provenance accuracy, Season 2026 `.jsonl.zst` role inference, `1-Click Cloud9 Live`) alongside PyCharm/WebStorm run configs and `14` `pytest` + `12` `vitest` checks.

---

## Quick Local Setup (Portable)
```bash
# 1. Backend (Python 3.12+)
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
Open `http://127.0.0.1:8000`. Run tests with `cd backend && pytest -v` and `cd frontend && npm test && npm run build`.

---

## Known Limitations & Roadmap

| Honest Limitation | Planned Next Step |
|---|---|
| Covers **158** champions in `backend/app/champion_meta.py` (unlisted champions use neutral AD/Flex fallback tags) | Sync metadata JSON nightly from Riot Data Dragon patch manifests |
| Comfort scores and Draft Edge percentages are transparent **heuristics**, not calibrated win probabilities | Calibrate regression weights once 200+ Bo5 tournament series are indexed |
| Direct file upload accepts up to `10 MB` compressed per `.jsonl.zst` file (covers standard Bo3/Bo5 ~0.6-1.2 MB feeds) | Add client-side chunked streaming for multi-hour marathon formats |
| Real `.zst` starter archives are streamed on demand and excluded from Git history per the hackathon data license | Add region-grouped quick tournament filters on `lol/series.csv` |

- **Data & Asset Compliance:** Real `.jsonl.zst` match archives are streamed on demand from `cloud9esports/stl-hackathon-2026-grid-starter` without Git redistribution, team crests use typographic monograms rather than copyrighted org logos, and champion portraits use standard Riot Data Dragon URLs.
> **Disclaimer:** FearlessEdge isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.  
> **License:** MIT ([LICENSE](LICENSE))
