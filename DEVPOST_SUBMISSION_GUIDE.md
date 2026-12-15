# FearlessEdge — Devpost Ready-to-Paste Submission Kit

**Hackathon:** Cloud9 × JetBrains: Sky's The Limit Hackathon 2026  
**Track:** Category 2 — *League of Legends (Macro Scouting & Draft Management)*  
**Bonus Track:** *Best AI-Powered Workflow Story*  
**Submission Portal:** https://devpost.com/submit-to/31571-cloud9-x-jetbrains-sky-s-the-limit-hackathon-2026/manage/submissions  
**Deadline:** January 12, 2027 @ 11:00 AM PT (22:00 GMT+3)  

---

## Ready-to-Paste Devpost Form Fields (Plain, Clear English)

### Project Name
`FearlessEdge`

### Elevator Pitch (1 Sentence — Max 200 chars)
`A live Fearless Draft assistant that tracks locked champions across Bo3/Bo5 series and tells LoL coaches who to ban or pick next in under 30 seconds — zero AI cost.`

### Built With (Tags)
`python`, `fastapi`, `react`, `typescript`, `vite`, `pycharm`, `webstorm`, `grid`, `league-of-legends`

### Try It Out Links
- Live App: `https://fearlessedge.vercel.app`
- GitHub Repo: `https://github.com/GPOLNFT/fearlessedge`

### Project Story (Copy-Paste into Devpost Description)

#### Inspiration
In Fearless Draft Games 3, 4, and 5, 20 to 40 champions are locked out from earlier games. When a League of Legends coach only has **30 seconds on stage**, trying to remember which enemy players are running out of comfort picks — while checking AD/AP balance and early-game Voidgrub vs. Dragon habits — is nearly impossible in your head. We built **FearlessEdge** so coaches get instant, crystal-clear answers during live drafts without paying for or waiting on LLM APIs.

#### What it does
FearlessEdge turns official GRID match JSONL telemetry into a clean, single-screen coaching workstation:
- **Tracks Hard & Soft Fearless Lockouts:** Automatically greys out champions picked in earlier games and prevents illegal draft selections.
- **Real 30-Second Broadcast Stage:** Mirrors the 20-step competitive pick/ban order with a live 30s countdown clock, champion splash art, and AD/AP/Engage composition meters.
- **Plain-English Pick & Ban Advice:** Shows the best next ban or pick, exactly which enemy player's pool it shrinks, and the match evidence behind it.
- **G1–G5 Pool Forecast & Macro Map:** Projects which enemy roles will collapse by Game 4–5, exports a printable PDF / Markdown scouting dossier, and maps 0–15 minute First Blood and Voidgrub/Dragon priorities.
- **Honest Demo vs. Live Data Modes:** Lets judges test immediately with clearly labeled Demo data or upload real GRID `.jsonl` match files with zero synthetic fallback.

#### How we built it
- **Backend:** Python + FastAPI deterministic draft rule engine, Bayesian comfort/pinch solver, GRID GraphQL + JSONL parser, and `pytest` suite.
- **Frontend:** React + TypeScript + Vite workstation with a collapsible left tool sidebar, custom SVG FearlessEdge logo, SVG role icons, and `vitest` test suite.
- **JetBrains + AI-Assisted Workflow (Bonus Story):** Rather than shipping an expensive LLM wrapper to end users, we used AI coding tools inside **JetBrains PyCharm / WebStorm** (with `.idea/runConfigurations/` and native `fearlessedge.http` requests) to build, audit, and test a **zero-AI-runtime** product with strict client/server rule parity.

#### Challenges we ran into
Keeping Hard vs. Soft Fearless rules, 20-step turn validation, and the 30-second countdown clock completely consistent between the backend and browser — even if a coach switches tabs — while keeping the UI clean enough to read under stage pressure.

#### Accomplishments that we're proud of
- Sub-millisecond deterministic coaching advice with **$0 runtime AI cost**.
- Clear visual separation between Demo data and Live GRID/JSONL imports.
- Deployed publicly on Vercel with automated GitHub Actions CI (`pytest` + `vitest` + `tsc`).

#### What's next for FearlessEdge
Adding direct `.jsonl.zst` streaming support for the official Cloud9 × JetBrains starter dataset (`stl-hackathon-2026-grid-starter`) and one-click live series scouting directly from tournament IDs.

---

## Pre-Submit Checklist
- [x] **Public Live Demo:** https://fearlessedge.vercel.app
- [x] **Public GitHub Repo + MIT License:** https://github.com/GPOLNFT/fearlessedge
- [x] **CI Passing:** `.github/workflows/ci.yml`
- [ ] **JetBrains IDE + Live Demo Video (< 3 min):** Record walkthrough & add YouTube link to Devpost + `README.md`
- [ ] **Submit on Devpost** before January 12, 2027 (22:00 GMT+3)
