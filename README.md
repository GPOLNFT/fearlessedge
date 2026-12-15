# FearlessEdge

**FearlessEdge helps League of Legends coaches see which champions are locked out in a Bo3/Bo5 Fearless Draft series and decide who to ban or pick next in under 30 seconds — using real match data, with zero AI cost.**

- **Live Demo:** https://fearlessedge.vercel.app
- **GitHub Repository:** https://github.com/GPOLNFT/fearlessedge
- **Hackathon Submission:** https://cloud9.devpost.com *(Category 2: League of Legends)*
- **Built-In Walkthrough Video (40s MP4):** [frontend/public/demo/fearlessedge-demo.mp4](frontend/public/demo/fearlessedge-demo.mp4) *(playable inside the **How to Use** tab on https://fearlessedge.vercel.app)*

---

## The Problem (In One Sentence)
In Fearless Draft Games 3–5, 20 to 40 champions are permanently locked out, and coaches only have **30 seconds on stage** to figure out which enemy players are running out of champions to play.

## How FearlessEdge Solves It
1. **Locks Past Picks Automatically:** Tracks Games 1–4 under Hard or Soft Fearless rules so illegal champions can never be picked by mistake.
2. **Spots Enemy Weak Points:** Shows exactly how many playable champions each opponent player has left (`TOP`, `JGL`, `MID`, `BOT`, `SUP`) and flags roles about to run dry.
3. **Suggests the Next Ban or Pick (with Clear Evidence):** Recommends the highest-impact ban or pick for the active 30-second draft turn, explaining *why* in plain English.
4. **Generates a 1-Click Coach Report & Early-Game Map:** Forecasts pool collapse from Game 1 to Game 5 and visualizes 0–15 minute First Blood and Voidgrub/Dragon tendencies.

---

## Data Modes: Demo vs. Live
- **`DEMO / SYNTHETIC DATA`:** Instant offline-ready experience using 8 seeded GRID-format sample series (`backend/data/`) covering 6 pro teams (showing e.g. `10 Games / 8 Series` when inspecting Cloud9 vs Team Liquid). Clearly labeled synthetic.
- **`LIVE GRID DATA`:** Uses real **`.jsonl.zst`** match archives from Cloud9's official starter repository ([`stl-hackathon-2026-grid-starter`](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/tree/main/lol)), user-uploaded `.jsonl`/`.zip` files, or live `GRID_API_KEY` queries (`backend/.env`). Never mixes or fakes live data.

### 30-Second LIVE Mode Test with Real Cloud9 Kia Data (No API Key Needed)
1. Download any real `.jsonl.zst` LoL series (e.g., `events_2754509_grid.jsonl.zst` — *Cloud9 Kia vs FlyQuest*) from [`cloud9esports/stl-hackathon-2026-grid-starter`](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/tree/main/lol). *(Per the starter data license, raw `.zst` archives are uploaded dynamically at runtime and excluded from this repository.)*
2. Open the **GRID & JSONL** tab on https://fearlessedge.vercel.app.
3. Click **Select `.jsonl.zst` / `.jsonl` / `.zip`** and upload the archive — FearlessEdge decompresses Zstandard, parses picks/bans/roles/`@15m` gold diffs/objectives, and switches to **LIVE GRID DATA** mode automatically.

---

## Why Zero-AI Runtime + JetBrains AI-Assisted Build
- **At Runtime (Zero AI Credits):** On stage with 30 seconds on the clock, coaches need instant, reproducible answers — not slow LLM calls or token fees. All calculations run deterministically in Python and TypeScript.
- **During Development (JetBrains + AI Workflow):** Built and verified in **JetBrains PyCharm / WebStorm** with `.idea/runConfigurations/`, native [backend/fearlessedge.http](backend/fearlessedge.http) tests, and AI-assisted rule-parity testing (`pytest` + `vitest`).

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

# 3. Start App (Single Port)
cd ../backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000`. On Windows, you can also run `start_fearlessedge.bat` after initial setup.

### Tests & Architecture
- **Backend tests:** `cd backend && pytest -v`
- **Frontend tests & build:** `cd frontend && npm test && npm run build`
- **Statistical & Rule Methodology:** See [METHODOLOGY.md](METHODOLOGY.md).
- **One-Click Cloud Deploy:** Includes [vercel.json](vercel.json) + [api/index.py](api/index.py) and [render.yaml](render.yaml).

---

## Known Limitations & Disclaimer
- Covers 153 competitive/pocket-pick LoL champions in `backend/app/champion_meta.py` (unlisted champions default to neutral tags).
- Comfort and Pinch scores are heuristic coaching rankings, not calibrated win probabilities ([METHODOLOGY.md](METHODOLOGY.md)).
- FearlessEdge isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.

**License:** MIT ([LICENSE](LICENSE))
