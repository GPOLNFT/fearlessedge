# FearlessEdge v2.0 — Pro LoL Fearless Draft War Room & Macro Scouting Engine

Built for the **Cloud9 × JetBrains "Sky's The Limit" Hackathon** (Category 2: *League of Legends — Macro Scouting, Draft Management & Automated Scouting Reports*).

**FearlessEdge** is a **100% deterministic, zero-AI-credit** tactical scouting workstation powered by official **GRID** telemetry (`Central Data GraphQL`, `Series State GraphQL`, and `File Download JSONL`).

## Why FearlessEdge Wins Category 2
In Bo3 and Bo5 **Fearless Draft** series, every picked champion is locked out for subsequent games. Under strict 30-second stage clocks, coaching staff cannot manually compute multi-game pool collapse, AD/AP damage skews, broken duo synergies, and marginal ban values across 5 enemy roles.

FearlessEdge solves this end-to-end with **zero AI API calls**:
1. **Live 20-Step Competitive Draft War Room**: Full Riot competitive draft sequence (`B1–B3 | P1–P3 | B4–B5 | P4–P5`) with an interactive 30-second stage timer, step-aware Turn Coach recommendations, and real-time Blue/Red composition meters (`AD/AP/Mixed`, `Engage`, `Frontline`, `Waveclear`).
2. **Hard & Soft Fearless Pool Depletion Matrix**: Tracks prior game lockouts (`G1–G4`), scores every player's champion pool (`0–100`) using Bayesian-smoothed win rate ($\alpha=3, p_0=0.50$), log-scaled experience, recency decay, and KDA/GD@15, and triggers `CRITICAL`, `DAMAGE SKEW`, and `BLIND-PICK TRAP` alerts.
3. **Automated Coach Scouting Dossier & G1→G5 Pool Collapse Forecast**: Generates a complete executive scouting report with side-selection advice (`BLUE` vs `RED`), Game 1–5 survival curves per role, historical duo synergy tracking (`JGL+MID`, `BOT+SUP`, `TOP+JGL`), and one-click **PDF Print** / **Markdown (.md)** export.
4. **Early-Game Macro Fingerprint (0–15m)**: Extracts First Blood %, Voidgrub vs. Dragon priority %, `0-5m / 5-10m / 10-15m / 15m+` tempo tables, Lane Pressure Index, and a filterable **Summoner's Rift SVG Spatial Map**.
5. **Full GRID API + Offline JSONL Support**: Connects to `api-op.grid.gg/central-data/graphql`, `live-data-feed/series-state/graphql`, and `api.grid.gg/file-download` via `x-api-key`, and ships with 8 GRID-schema-compatible `.jsonl` series files for instant offline evaluation.

## JetBrains IDE Integration
Opened directly in **JetBrains PyCharm / WebStorm**:
- Preconfigured [.idea/runConfigurations/](.idea/runConfigurations/) for both FastAPI backend and Vite React frontend.
- Native **JetBrains HTTP Client** suite at [backend/fearlessedge.http](backend/fearlessedge.http) to execute and inspect every API endpoint directly inside the IDE.

## Quick Start (Single-Port Production Mode)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your browser.

## Running Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## License
MIT License ([LICENSE](LICENSE)).
