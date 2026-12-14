# Cloud9 × JetBrains "Sky's The Limit" Hackathon — Submission & Demo Guide

**Track:** Category 2 — *League of Legends (Macro Scouting, Draft Management & Automated Scouting Reports)*  
**Bonus Track:** *Best AI-Powered Workflow Story* (how JetBrains + AI coding tools accelerated building a zero-AI-runtime esports engine)  
**Official Page:** https://cloud9.devpost.com  
**Submission Deadline:** **January 12, 2027 at 11:00 AM PT**  

---

## Pre-Submission Checklist
- [x] **Zero Paid AI Credits at Runtime:** 100% deterministic statistical & rule-based engine.
- [x] **Explicit Data Integrity:** Unmistakable `DEMO / SYNTHETIC DATA` vs. `LIVE GRID DATA` modes; 1-click Sample `.jsonl` download for 30s Live testing without a GRID key.
- [x] **Backend-Only Credentials:** `GRID_API_KEY` read strictly from `backend/.env` (never in frontend or query params).
- [x] **Draft Rule Engine & Real 30s Timer:** 20-step competitive draft validation + Hard/Soft Fearless rules + wall-clock synced timer with single timeout action.
- [x] **125+ Champion Coverage & G1–G5 Forecast:** Transparent assumptions, observed vs. projected separation, PDF print, and `.md` export.
- [x] **Cloud Deploy Ready:** `vercel.json` + `api/index.py` and `render.yaml` included.
- [x] **Public GitHub Repo & MIT License:** https://github.com/GPOLNFT/fearlessedge
- [x] **GitHub Actions CI:** `.github/workflows/ci.yml` running `pytest`, `vitest`, `tsc -b`, and `vite build`.
- [ ] **Deploy Public Demo URL:** Import `GPOLNFT/fearlessedge` at https://vercel.com/new -> Deploy -> paste URL at top of `README.md`.
- [ ] **JetBrains IDE Demo Recording:** Record a `< 3 minute` video showing PyCharm / WebStorm + Junie/AI workflow + live app walkthrough, then paste YouTube link at top of `README.md`.
- [ ] **Devpost Form Submission:** Submit repo link + live demo URL + video + write-up on https://cloud9.devpost.com.

---

## Bonus Category Angle: "AI-Accelerated Engineering for a Zero-AI Runtime"
- **Why judges love this story:** Most teams blindly wrap an LLM around match stats, creating slow, expensive, hallucination-prone tools. We used **AI coding agents inside JetBrains PyCharm / WebStorm** during development to build, audit, and test a **deterministic, zero-AI-runtime** product—so coaches get sub-millisecond answers on stage with `$0` inference cost.
- Show in your video (or Devpost write-up):
  1. Opening `fearlessedge` in PyCharm / WebStorm (`.idea/runConfigurations/` + `backend/fearlessedge.http`).
  2. Showing how AI-assisted code review & rule-parity testing caught edge cases (Hard vs. Soft Fearless, mode-switch isolation, 30s wall-clock timer drift).

---

## Under-3-Minute Demo Video Script
1. **0:00 – 0:25 | The Problem & JetBrains Workflow**
   - Show the repository open in **JetBrains PyCharm / WebStorm** (`.idea/runConfigurations/` and `backend/fearlessedge.http`) and explain how AI coding assistance accelerated building a deterministic zero-AI-runtime engine.
2. **0:25 – 0:55 | Live Public Demo + 30-Second Demo vs. Live Switch**
   - Open the deployed URL (or `http://127.0.0.1:8000`).
   - Show the `DEMO / SYNTHETIC DATA` banner, switch to `GRID API & JSONL`, click **Download Sample `.jsonl`** and upload it to demonstrate `LIVE GRID DATA` mode working in 15 seconds with zero synthetic fallback.
3. **0:55 – 1:45 | Live 20-Step Draft, Fearless Enforcement & Explainable Advice**
   - Select `Cloud9 vs Team Liquid`, `Bo5`, `Game 3`, `Hard Fearless`.
   - Start the **30s Clock** and demonstrate turn validation + Hard Fearless lockout badges.
   - Show an explainable recommendation card (`Reason`, `Evidence`, `Pool Impact`, `Alternatives`, `Confidence`, `HEURISTIC` badge) and click **Execute Ban** / **Lock Pick**.
4. **1:45 – 2:25 | Scouting Dossier, G1–G5 Forecast & Macro Fingerprint**
   - Open **Scouting Dossier & G1–G5** (`PROJ` forecast cells + explicit `assumed_picks` + `.md`/PDF export).
   - Open **Macro Fingerprint (0–15m)** (observed First Blood / Voidgrub priority vs. heuristic indices + Summoner's Rift SVG map).
5. **2:25 – 2:50 | Value to a Pro Coach**
   - Summarize: zero AI token cost, sub-millisecond deterministic answers on stage, and full data provenance.
