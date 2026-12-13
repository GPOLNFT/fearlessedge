# Cloud9 × JetBrains "Sky's The Limit" Hackathon — Submission & Demo Guide

**Track:** Category 2 — *League of Legends (Macro Scouting, Draft Management & Automated Scouting Reports)*  
**Official Page:** https://cloud9.devpost.com  
**Submission Deadline:** **January 12, 2027 at 11:00 AM PT**  

---

## Pre-Submission Checklist
- [x] **Zero Paid AI Credits:** 100% deterministic statistical & rule-based engine.
- [x] **Explicit Data Integrity:** Unmistakable `DEMO / SYNTHETIC DATA` vs. `LIVE GRID DATA` modes; GRID failures never silently fall back to demo data.
- [x] **Backend-Only Credentials:** `GRID_API_KEY` read strictly from `backend/.env` (never in frontend or query params).
- [x] **Draft Rule Engine & Real 30s Timer:** 20-step competitive draft validation + Hard/Soft Fearless rules + wall-clock synced timer with single timeout action.
- [x] **Automated Scouting Dossier & G1–G5 Forecast:** Transparent assumptions, observed vs. projected separation, PDF print, and `.md` export.
- [x] **Public GitHub Repo & MIT License:** https://github.com/GPOLNFT/fearlessedge
- [x] **GitHub Actions CI:** `.github/workflows/ci.yml` running `pytest`, `vitest`, `tsc -b`, and `vite build`.
- [ ] **JetBrains IDE Demo Recording:** Record a `< 3 minute` video showing PyCharm / WebStorm usage + live app walkthrough.
- [ ] **Devpost Form Submission:** Submit repo link + video + write-up on https://cloud9.devpost.com.

---

## Under-3-Minute Demo Video Script
1. **0:00 – 0:25 | The Problem & JetBrains Workflow**
   - Show the repository open in **JetBrains PyCharm / WebStorm** (`.idea/runConfigurations/` and `backend/fearlessedge.http`).
   - Explain the stage problem: in Bo5 Fearless Draft Games 3–5, coaches have 30 seconds to track 20–40 locked champions, role depletion, AD/AP skews, and early macro tendencies.
2. **0:25 – 0:50 | Starting the Product & Demo vs. Live Mode**
   - Launch backend (`uvicorn app.main:app --host 127.0.0.1 --port 8000`) and open `http://127.0.0.1:8000`.
   - Highlight the unmistakable `DEMO / SYNTHETIC DATA` banner, switch to `LIVE GRID DATA` to show zero synthetic fallback (guided empty state + GRID backend verification / `.jsonl` upload), then switch back to Demo or real imported match data.
3. **0:50 – 1:45 | Live 20-Step Draft, Fearless Enforcement & Explainable Advice**
   - Select `Cloud9 vs Team Liquid`, `Bo5`, `Game 3`, `Hard Fearless`.
   - Start the **30s Clock** and demonstrate turn validation + Hard Fearless lockout badges (`LOCKED G1`/`G2`).
   - Show an explainable recommendation card (`Reason`, `Evidence (sample size)`, `Pool Impact`, `Alternatives`, `Confidence`, `HEURISTIC` badge) and click **Execute Ban** / **Lock Pick**.
4. **1:45 – 2:25 | Scouting Dossier, G1–G5 Forecast & Macro Fingerprint**
   - Open **Scouting Dossier & G1–G5** to show observed games vs. `PROJ` forecast cells with explicit `assumed_picks`, side recommendation, and `.md`/PDF export.
   - Open **Macro Fingerprint (0–15m)** to show observed First Blood / Voidgrub priority vs. heuristic aggression indices and the filterable Summoner's Rift SVG map.
5. **2:25 – 2:50 | Value to a Pro Coach**
   - Summarize: zero AI token cost, sub-millisecond deterministic answers on stage, and transparent data provenance.
