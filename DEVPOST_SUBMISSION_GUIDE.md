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
- Bonus Track Case Study URL: `https://github.com/GPOLNFT/fearlessedge/blob/main/AI_WORKFLOW_CASE_STUDY.md`

### Project Story (Copy-Paste into Devpost Description)

#### Inspiration
In Fearless Draft Games 3, 4, and 5, 20 to 40 champions are locked out from earlier games. When a League of Legends coach only has **30 seconds on stage**, trying to remember which enemy players are running out of comfort picks — while checking AD/AP balance and early-game Voidgrub vs. Dragon habits — is nearly impossible in your head. We built **FearlessEdge** so coaches get instant, crystal-clear answers during live drafts without paying for or waiting on LLM APIs.

#### What it does
FearlessEdge turns official GRID match JSONL telemetry into a clean, single-screen coaching workstation:
- **Tracks Hard & Soft Fearless Lockouts:** Automatically greys out champions picked in earlier games and prevents illegal draft selections.
- **Real 30-Second Broadcast Stage:** Mirrors the 20-step competitive pick/ban order with a live 30s countdown clock, champion splash art, and AD/AP/Engage composition meters.
- **Plain-English Pick & Ban Advice:** Shows the best next ban or pick, exactly which enemy player's pool it shrinks, and the match evidence behind it.
- **G1–G5 Pool Forecast & Macro Map:** Projects which enemy roles will collapse by Game 4–5, exports a printable PDF / Markdown scouting dossier, and maps 0–15 minute First Blood and Voidgrub/Dragon priorities.
- **Honest Demo vs. Live Data Modes + Cloud9 `.jsonl.zst` Support:** Judges can test immediately in labeled Demo mode OR drag-and-drop real `.jsonl.zst` match archives directly from `cloud9esports/stl-hackathon-2026-grid-starter` with zero API keys and zero synthetic fallback.
- **How-to-Win Insights & Heuristic Draft Edge:** Surfaces actionable counter-plans (*"Ban X to strip Y% comfort"*) alongside a transparent heuristic draft balance bar as picks lock in.

#### How we built it
- **Backend:** Python + FastAPI deterministic draft rule engine, Bayesian comfort/pinch solver, Zstandard `.jsonl.zst` + official GRID Series Events parser (`team-picked-character`, elemental drakes, `@15m` `netWorth` diffs, `!` rollback guards), and `pytest` suite.
- **Frontend:** React + TypeScript + Vite workstation with a collapsible left tool sidebar, custom SVG FearlessEdge logo, SVG role icons, and `vitest` test suite.
- **JetBrains + Multi-AI Audit Workflow (Bonus Story):** Rather than shipping an expensive LLM wrapper to end users, we built a **zero-AI-runtime** engine backed by **JetBrains PyCharm / WebStorm** (`.idea/runConfigurations/` + `fearlessedge.http`), **Antigravity** implementation/browser verification agents, and independent **DeepSeek / ChatGPT / OpenCode** adversarial audits that uncovered real UX clarity and data-flow gaps ([AI_WORKFLOW_CASE_STUDY.md](https://github.com/GPOLNFT/fearlessedge/blob/main/AI_WORKFLOW_CASE_STUDY.md)).

#### Challenges we ran into
Keeping Hard vs. Soft Fearless rules, 20-step turn validation, and the 30-second countdown clock completely consistent between backend and browser — AND reconciling real GRID `.jsonl.zst` streams that decompress up to 20–50 MB per series and swap team sides between games — while keeping the UI clean enough to read under 30-second stage pressure.

#### Accomplishments that we're proud of
- Native `.jsonl.zst` ingestion of official Cloud9 Kia / LCK / LEC / LCS starter series directly in browser upload (`< 1 MB` compressed).
- Sub-millisecond deterministic coaching advice & "How to Win" counter-plans with **$0 runtime AI cost**.
- Clear visual separation between Demo data and Live GRID/JSONL imports.
- Deployed publicly on Vercel with automated GitHub Actions CI (`pytest` + `vitest` + `tsc`).

#### What's next for FearlessEdge
Multi-series tournament aggregation directly from `lol/series.csv` tournament filters and scrim-block VoD timestamp links.

---

## Pre-Submit & Welcome-Email Action Checklist
- [x] **Public Live Demo:** https://fearlessedge.vercel.app
- [x] **Public GitHub Repo + MIT License:** https://github.com/GPOLNFT/fearlessedge
- [x] **Official GRID Starter `.jsonl.zst` Compatible:** Tested on `Cloud9 Kia vs FlyQuest` (`stl-hackathon-2026-grid-starter`, zero `.zst` committed to git per license)
- [x] **CI Passing:** `.github/workflows/ci.yml`
- [ ] **JetBrains Codes Email (within 5 business days):** Redeem codes -> open this repo in **JetBrains PyCharm / WebStorm** + **JetBrains Air** (`https://www.jetbrains.com/air/`)
- [ ] **Cloud9 Discord (Optional Support):** Join `https://c9.gg/discord`
- [ ] **YouTube Demo Video (<= 3 min, Public):** Record walkthrough showing Demo + uploading a real Cloud9 `.jsonl.zst` file -> paste YouTube URL into `README.md` and Devpost
- [x] **Bonus Track Case Study Published:** [AI_WORKFLOW_CASE_STUDY.md](AI_WORKFLOW_CASE_STUDY.md) (`https://github.com/GPOLNFT/fearlessedge/blob/main/AI_WORKFLOW_CASE_STUDY.md`)
- [ ] **Submit on Devpost** before January 12, 2027 (22:00 GMT+3)
