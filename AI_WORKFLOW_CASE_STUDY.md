# AI-Assisted Build Workflow Case Study — FearlessEdge
**Bonus Track Submission:** *Best AI-Powered Workflow Story* (Cloud9 × JetBrains: Sky's The Limit Hackathon 2026)  
**Direct URL for Devpost:** `https://github.com/GPOLNFT/fearlessedge/blob/main/AI_WORKFLOW_CASE_STUDY.md`

---

## Core Thesis: Deterministic at Stage Time (`$0` AI Cost), AI-Accelerated During Engineering

A common pitfall in esports hackathon tools is wrapping every draft decision in an LLM API call. On stage with a **30-second pick/ban clock**, coaches cannot wait 3–6 seconds for non-deterministic API responses or risk hallucinated champion lockouts.

FearlessEdge separates **build-time AI leverage** from **runtime determinism**:
- **At Runtime (On Stage):** 100% deterministic Python + TypeScript solvers compute Fearless lockouts, Bayesian comfort scores, G1–G5 collapse projections, and `HOW TO WIN PLAN` tips in milliseconds with **$0 API cost**.
- **During Build & Verification:** **Antigravity** coding/browser-verification agents implemented and end-to-end tested the stack alongside JetBrains IDE run configs (`.idea/runConfigurations/` + `backend/fearlessedge.http`), while **DeepSeek**, **ChatGPT**, and **OpenCode** served as independent adversarial code & judge-readiness reviewers (`pytest` `14/14` + `vitest` `12/12`).

---

## 4 Concrete Engineering Challenges Solved with AI-Assisted Workflows

### 1. Official Cloud9 `.jsonl.zst` Telemetry Reverse-Engineering (`24` Pro Games Tested)
- **Before:** Initial JSONL ingestion only supported uncompressed `.jsonl`/`.zip` files and simplified event names (`team-picked-champion`, `team-killed-dragon`), which failed on Cloud9's official `stl-hackathon-2026-grid-starter` `.jsonl.zst` archives.
- **Workflow Action:** Automated schema-inspection scripts decompressed and audited real Bo3 & Bo5 archives (`2754509` Cloud9 vs FlyQuest, `3000374` Team Liquid vs Cloud9 Kia, `3000378` LYON vs Cloud9 Kia, `2964616` Cloud9 vs Shopify, `2847265` T1 vs Gen.G, `2950569` Karmine Corp vs G2) decompressing `22–40 MB` each.
- **Result:** Added Zstandard streaming (`decode_jsonl_payload` with an `80 MB` decompression cap), elemental drakes (`slayHextechDrake`, `Infernal`, `Cloud`, `Mountain`, `Ocean`), `!` rollback skipping, `@900s` `netWorth` lane gold-diff snapshots, and expanded `champion_meta.py` to **158 champions** (`0` neutral fallbacks across all 24 real pro games).

### 2. Fixing Scrambled Season 2026 Player Role Ordering
- **Before:** Live visual verification of LCS 2026 Playoff series `3000374` (`Team Liquid Alienware vs Cloud9 Kia`) surfaced a hidden data defect: Season 2026 feeds list `players[]` in non-positional order rather than `[TOP, JGL, MID, BOT, SUP]`, causing Support (`Vulcan`) and Bot (`Tactical`) to display under wrong lanes in the G1–G5 matrix.
- **Workflow Action:** Agent-assisted telemetry inspection revealed 2026 Role Quest inventory rewards (`Top Lane Quest Reward`, `Mid Lane Quest Reward`, `Jungle Quest Reward`, `Celestial Opposition`) plus early laning coordinates (`110s–260s`) and `unitKills` (`neutralMinion` vs `minion`).
- **Result:** Implemented a deterministic multi-signal role resolver + series-consensus smoothing (handling 2025 Game-1 lane swaps too) backed by regression test `test_scrambled_grid_roster_role_inference_by_quest_and_position`.

### 3. Eliminating Stateless Serverless 404s Across Cold Instances
- **Before:** End-to-end production testing on Vercel caught HTTP `404` responses after uploading `.jsonl.zst` files when `/api/upload-jsonl` populated Lambda Worker A while `/api/simulate/fearless` and `/api/macro/*` routed to cold Lambda Worker B.
- **Workflow Action:** Architected stateless live-session hydration (`POST /api/live/hydrate`, `POST /api/macro/{team_id}`, `live_series` payload carrying real-only non-synthetic series) plus `liveSeriesRef` race-condition elimination and a 1-click GitHub raw stream loader (`POST /api/live/load-starter`).
- **Result:** Judges can click **`1-Click Cloud9 Live`** right in the top bar without API keys or file uploads, verified by regression tests rejecting synthetic injection into LIVE mode.

### 4. Client/Server Rule Parity & JetBrains IDE Integration
- **Rule Parity:** Parallel Python ([draft_rules.py](backend/app/draft_rules.py)) and TypeScript ([draftRules.ts](frontend/src/utils/draftRules.ts)) validators enforce identical Hard vs. Soft Fearless rules and the 20-step competitive turn order (`14` `pytest` tests + `12` `vitest` tests + `.github/workflows/ci.yml`).
- **JetBrains Tooling:** Pre-configured `.idea/runConfigurations/` ([FearlessEdge_Backend.xml](.idea/runConfigurations/FearlessEdge_Backend.xml), [FearlessEdge_Frontend.xml](.idea/runConfigurations/FearlessEdge_Frontend.xml)), PyCharm's `pytest` runner (`14/14` passing), and [backend/fearlessedge.http](backend/fearlessedge.http) enable 1-click backend/frontend launching, test verification, and HTTP endpoint debugging directly inside PyCharm/WebStorm.

### 5. Multi-Model Adversarial Review Loop (DeepSeek, ChatGPT & OpenCode)
- **Before:** Self-review alone missed friction points a hackathon judge sees in the first 60 seconds: cryptic `10G` badge wording (ambiguous alongside `"8 synthetic series"`), `Dossier`/`Macro`/`Upload` tools tucked in the sidebar on first load, and LIVE mode requiring either an API key or a manual file upload unless an empty store triggered.
- **Workflow Action:** We ran the live repository and deployment through independent external audits across **DeepSeek**, **ChatGPT**, and **OpenCode** to challenge UX clarity, error paths, and Category 2 competitive positioning, feeding each concrete finding directly back into Antigravity's build-and-test loop.
- **Result:** Replaced `· 10G` with explicit **`Games / Series`** counts, promoted **`Dossier / PDF`**, **`Macro Map`**, and **`Upload .zst`** shortcuts directly onto the Draft Stage toolbar, embedded a **40-second HD walkthrough video** inside `How to Use`, and placed a permanent **`1-Click Cloud9 Live`** loader in the top header.

---

## Verified Quantitative Outcomes

| Metric | Verified Result |
|---|---|
| Runtime AI API cost | **$0.00** (pure deterministic Python & TypeScript) |
| Backend test suite (`pytest`) | **14 / 14 passing** |
| Frontend test & build (`vitest` + `tsc -b && vite build`) | **12 / 12 passing**, zero TypeScript errors |
| Real official `.jsonl.zst` stress test | **6 Bo3/Bo5 series (`24` pro games)** parsed cleanly, **0** missing champions across `158` entries |
| Judge time to test real Cloud9 pro data | **1 click** (`1-Click Cloud9 Live` in top bar — no API key or download needed) |
