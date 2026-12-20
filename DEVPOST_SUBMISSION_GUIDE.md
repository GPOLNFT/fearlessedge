# FearlessEdge: Devpost Submission Kit

- **Hackathon:** Cloud9 x JetBrains: Sky's The Limit Hackathon 2026
- **Track:** Category 2 (League of Legends: Macro Scouting & Draft Management)
- **Bonus Track:** Best AI-Powered Workflow Story
- **Submission Portal:** https://devpost.com/submit-to/31571-cloud9-x-jetbrains-sky-s-the-limit-hackathon-2026/manage/submissions
- **Deadline (from Devpost portal):** January 12, 2027 at 11:00 AM PT (22:00 GMT+3)

---

## Ready-to-Paste Devpost Form Fields

### Project Name
`FearlessEdge`

### Elevator Pitch (1 Sentence, Max 200 Chars)
`For Cloud9 LoL coaches on a 30s clock: tracks Game 1-5 Fearless lockouts and pinpoints collapsing enemy roles from real GRID match data with zero runtime AI credits.`

### Built With (Tags)
`python`, `fastapi`, `react`, `typescript`, `vite`, `pycharm`, `webstorm`, `grid`, `league-of-legends`

### Try It Out Links
- Live App: `https://fearlessedge.vercel.app`
- GitHub Repo: `https://github.com/GPOLNFT/fearlessedge`
- Bonus Track Case Study URL: `https://github.com/GPOLNFT/fearlessedge/blob/main/AI_WORKFLOW_CASE_STUDY.md`

### Project Story (Copy-Paste into Devpost Description)

#### Inspiration
In Fearless Draft Games 3, 4, and 5, anywhere from 20 to 40 champions are locked out across a Bo3 or Bo5 series. On stage, a League of Legends coach only has **30 seconds** before a pick or ban times out. Looking up past picks is easy; figuring out in real time how one ban or pick squeezes an opponent's **next game** options while watching AD/AP balance and early-game Voidgrub vs. Dragon habits is almost impossible from static spreadsheets.

We built **FearlessEdge** to turn real GRID match telemetry into a forward-looking Fearless Draft decision room that computes in milliseconds with zero LLM latency or runtime API cost.

#### What makes FearlessEdge different (Game 1 to Game 5)
Instead of only showing a static pick/ban board or past box scores, FearlessEdge models how a series narrows from Game 1 through Game 5:
- **10-Second Coach Brief:** Right above the draft board, three high-contrast cards surface the opponent's tightest role (`CRITICAL` / `WARNING` comfort depth), highest-impact opening ban target, and live `Series-Locked` (Hard) vs. `Enemy Locked` (Soft) cascade count.
- **20-Step Broadcast Draft Engine & Real 30s Clock:** Parallel Python and TypeScript rule engines enforce competitive pick/ban turn order, prevent illegal duplicate or Fearless-locked picks, and trigger a documented auto-action on timeout.
- **Explainable Recommendations & `HOW TO WIN PLAN`:** Every pick/ban suggestion shows target player, match sample size, comfort share removed, flex threat warnings (`FLEX THREAT RADAR`), and one-click plan copy.
- **G1-G5 Pool Collapse Forecast & PDF Dossier:** Projects remaining role depth across Games 1 to 5 with disclosed simulation assumptions and prints cleanly to PDF or Markdown.
- **1-Click Cloud9 Live Data & 745-Series Pro Team Scout:** Judges can test immediately in clearly badged Demo mode OR click **`1-Click Cloud9 Live`** to stream real `.jsonl.zst` series directly from `cloud9esports/stl-hackathon-2026-grid-starter`, search 745 official LoL series by team (`Cloud9`, `FlyQuest`, `Gen.G`, `T1`, `G2`), or drag and drop local files with strict stateless session isolation and zero synthetic fallback.
- **Early-Game Macro Fingerprint (0-15m):** Maps observed First Blood rates, Voidgrub vs. Dragon priority, and lane gold differences at 15 minutes, suppressing heuristic indices cleanly whenever sample size is below 3 games.

#### How we built it
- **Backend (PyCharm Pro + FastAPI):** Deterministic solver covering 158 champions, Zstandard streaming decompression for `.jsonl.zst` telemetry, Season 2026 Role Quest / coordinate / CS role inference, and a 14-test `pytest` suite validated with `.idea/runConfigurations/` and `backend/fearlessedge.http`.
- **Frontend (WebStorm + React + TypeScript):** Responsive workstation built with Vite, typographic team monogram crests, DDragon champion portraits, collapsible left match controls, and a 12-test `vitest` suite.
- **JetBrains + Multi-AI Build Loop (Bonus Story):** All runtime draft math uses `$0` AI API credits so coaches never wait on LLM calls during a 30-second clock. During engineering, we used **JetBrains PyCharm Pro**, **WebStorm**, **JetBrains Air**, and coding/browser verification agents alongside independent adversarial audits to close real edge cases (`LIVE_STORE` session isolation, Season 2026 role ordering, Hard vs. Soft cascade clarity, and stateless cache limits). Details are documented in `AI_WORKFLOW_CASE_STUDY.md`.

#### Data & Asset Compliance
- Official GRID `.jsonl.zst` files from `cloud9esports/stl-hackathon-2026-grid-starter` are streamed on demand from Cloud9's hackathon repository and excluded from Git redistribution.
- Team headers use clean typographic monogram crests rather than third-party organization logos, paired with Riot Data Dragon champion art and the Riot Games non-endorsement notice in the app footer and README.

#### Challenges we ran into
Reconciling real GRID Season 2026 `.jsonl.zst` event feeds (where player arrays are not ordered by lane, archives decompress to 20-50 MB, and teams swap Blue/Red sides across games) while keeping every `LIVE` user session strictly isolated on stateless Vercel functions.

#### Accomplishments that we're proud of
- Native browser upload and 1-click streaming of official Cloud9 Kia / LCK / LEC / LCS `.jsonl.zst` series (`< 1 MB` compressed).
- Sub-millisecond deterministic coaching advice across 158 champions (`0` runtime AI cost).
- Verified `14/14` backend `pytest` tests, `12/12` frontend `vitest` tests, strict Demo/Live separation, and public CI.

#### What's next for FearlessEdge
Multi-match tournament filtering from scrim blocks and direct coach-customizable comfort weight presets for regional meta shifts.

---

## Pre-Submit Checklist
- [x] **Public Live Demo:** https://fearlessedge.vercel.app
- [x] **Public GitHub Repo + MIT License:** https://github.com/GPOLNFT/fearlessedge
- [x] **Official GRID Starter `.jsonl.zst` Streaming & Upload:** Verified on `Cloud9 Kia vs Team Liquid Alienware` (`3000374`) and `Cloud9 Kia vs FlyQuest` (`2754509`) with zero `.zst` files committed to Git
- [x] **CI Passing:** `.github/workflows/ci.yml` (`14` `pytest` + `12` `vitest` + `tsc -b && vite build`)
- [x] **JetBrains IDEs Active:** Repo configured and verified in **PyCharm Pro**, **WebStorm**, and **JetBrains Air** (`.idea/runConfigurations/` + `backend/fearlessedge.http`)
- [x] **Bonus Track Case Study Published:** [AI_WORKFLOW_CASE_STUDY.md](AI_WORKFLOW_CASE_STUDY.md)
- [ ] **JetBrains & App Screenshots in Devpost Gallery:** Attach PyCharm `pytest` pass, WebStorm run view, and live `Draft Stage` / `G1-G5 Dossier` screenshots
- [ ] **YouTube Demo Video (< 3 min, Public/Unlisted):** Record walkthrough centered on the Game 1 to Game 5 narrowing flow with real Cloud9 `.jsonl.zst` data plus JetBrains IDE proof, then add URL to `README.md` and Devpost
- [ ] **Submit on Devpost** before January 12, 2027 (22:00 GMT+3)
