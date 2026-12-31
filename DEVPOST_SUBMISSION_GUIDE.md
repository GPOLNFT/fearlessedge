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

### Elevator Pitch
`FearlessEdge helps League of Legends coaches predict how enemy champion pools collapse from Game 1 to Game 5 and make evidence-backed draft decisions before the 30-second clock runs out.`

### Built With (Tags)
`python`, `fastapi`, `react`, `typescript`, `vite`, `pycharm`, `webstorm`, `grid`, `league-of-legends`

### Try It Out Links
- Live App: `https://fearlessedge.vercel.app`
- GitHub Repo: `https://github.com/GPOLNFT/fearlessedge`
- Bonus Track Case Study URL: `https://github.com/GPOLNFT/fearlessedge/blob/main/AI_WORKFLOW_CASE_STUDY.md`

### Project Story (Copy-Paste into Devpost Description)

#### Inspiration
In Fearless Draft series, champions picked in early games disappear for the rest of the match set. By Game 3, 4, or 5, 20 to 40 champions can be locked off the board, leaving coaches and analysts with just **30 seconds per turn** on stage. Recording past picks is easy; seeing ahead of time how a single ban or trade squeezes an enemy role in the *next* game is hard to hold in your head during live broadcast pressure.

We built **FearlessEdge** so professional League of Legends coaches can look forward across a Bo3 or Bo5 series, spot collapsing roles instantly, and make explainable decisions without LLM delays or runtime API costs.

#### What Makes FearlessEdge Different (Game 1 to Game 5 Series Foresight)
Rather than acting as another generic pick/ban tracker or past box-score viewer, FearlessEdge focuses on how strategic options narrow across an entire series:
- **G1-G5 Pool Collapse Forecast:** Projects remaining comfortable picks per enemy role across future games in a Bo3 or Bo5 under Hard (`Series-Locked`) or Soft (`Enemy Locked`) rules, clearly separating observed history from simulated future assumptions.
- **Counterfactual Decision Engine (`utility_breakdown`) & 10-Second Coach Brief:** Three summary cards at the top of Draft Stage highlight the opponent's tightest role (`CRITICAL` / `WARNING`), highest-pinch opening target, and live Fearless cascade count. Below them, the **`COUNTERFACTUAL DECISION`** panel compares the #1 legal Ban/Pick against #2/#3 alternatives with an auditable additive `utility_breakdown` (`base_priority`, `flex_modifier`, `survival_modifier`, `blind_order_modifier`, `hard_deny_modifier`, `series_lock_modifier`), Hard vs. Soft downstream impact, and uncertainty badges (cleanly suppressed on opponent turns so enemy ban predictions stay consistent), paired with **`FLEX THREAT RADAR`** and **`HOW TO WIN PLAN`** (`Copy Plan`, Print/PDF, Markdown).
- **1-Click Cloud9 Live & 745-Series Pro Team Scout:** Judges can explore immediately in clearly badged **`DEMO / SYNTHETIC DATA`** mode or click **`1-Click Cloud9 Live`** to stream real `.jsonl.zst` series from `cloud9esports/stl-hackathon-2026-grid-starter` without needing any API key. Coaches can also search `745` official series records in `lol/series.csv`, stream matches on demand, or drop local `.jsonl.zst` files with strict per-session stateless isolation.
- **Secondary Early-Game Macro View (`0-15m`):** Summarizes observed First Blood timing, Voidgrub vs. Dragon priority, and lane gold differences at 15 minutes, cleanly suppressing heuristic indices whenever sample size is under 3 games.

#### How We Built It
- **Backend (PyCharm Pro + FastAPI):** Deterministic Fearless & Counterfactual rule engine (`164` champion metadata entries), Bayesian-smoothed comfort and pinch scoring, Sprint 2 counterfactual alternative scoring (`utility_breakdown`, Pick-Order Blind Safety, Role Flex Tiers, Series Survival, Composition Intelligence), streaming Zstandard decompression for GRID `.jsonl.zst` feeds, Season 2026 Role Quest and coordinate-based role inference, and a **`26`-test `pytest` suite** verified with `.idea/runConfigurations/` and `backend/fearlessedge.http`. Evaluated across a **`118`-series / `300`-game target cohort** (`88` evaluated, `338` perspectives; Sprint 1.1 raised Top-3 ban recall from `60.9%` to **`93.2%`** with `CRITICAL` roles picked off-comfort `84.7%` vs `28.1%` `HEALTHY`), the **full `745`-series catalog** (`553` evaluated, `1,934` perspectives), and the disjoint **`82`-series `nontarget2026` cohort** (`+29.7 pts` Top-3 Any, `+0.398` NDCG@3 over v1 baseline; full `5,000`-iteration series-clustered bootstrap tables in [docs/SPRINT1_1_VALIDATION.md](https://github.com/GPOLNFT/fearlessedge/blob/main/docs/SPRINT1_1_VALIDATION.md) and [docs/EMPIRICAL_EVALUATION.md](https://github.com/GPOLNFT/fearlessedge/blob/main/docs/EMPIRICAL_EVALUATION.md)).
- **Frontend (WebStorm + React + TypeScript):** Workstation UI built with Vite, responsive stage draft board with a real 30-second countdown timer, Data Dragon champion portraits, typographic team monograms, and an **`18`-test `vitest` suite**.
- **JetBrains + Multi-AI Engineering Story (Bonus Track):** All stage-time calculations run deterministically at `$0` runtime AI cost. During development, **PyCharm Pro** and **WebStorm** handled implementation, IDE run configs, debugging, and test parity, while **Antigravity** agents plus independent **DeepSeek**, **ChatGPT**, and **OpenCode** reviews audited telemetry edge cases and session isolation ([AI_WORKFLOW_CASE_STUDY.md](https://github.com/GPOLNFT/fearlessedge/blob/main/AI_WORKFLOW_CASE_STUDY.md)).

#### Data & Asset Compliance
- Real `.jsonl.zst` archives from `cloud9esports/stl-hackathon-2026-grid-starter` are streamed on demand at runtime and excluded from Git redistribution (`<= 25 MB` compressed stream limit).
- Any optional `GRID_API_KEY` stays strictly on the backend environment and is never sent to browser clients.
- Team cards render typographic monogram crests rather than third-party organization trademarks, paired with Riot Data Dragon champion art and the Riot Games non-endorsement notice in the app footer and README.

#### Challenges We Ran Into
Real Season 2026 `.jsonl.zst` feeds from GRID reorder `players[]` arrays non-positionally, decompress to 20-50 MB per match, and swap Blue/Red team sides between games. Reconciling those telemetry quirks while keeping `LIVE` user sessions strictly isolated on stateless serverless functions required systematic regression testing and multiple adversarial audits.

#### Accomplishments That We're Proud Of
- Verified the Zstandard parser and metadata pipeline across the **`118`-series / `300`-game / `3,000`-player-row target cohort** (`Cloud9 Kia`, `Team Liquid Alienware`, `FlyQuest`) and the **full `745`-series catalog** (`0` failed archives, `0` unknown champions across `164` curated entries). In strict causal replay (`338` `g >= 2` perspectives in the target cohort, zero future leakage), FearlessEdge Top-3 targets achieved `60.9%` ban recall (`206/338`, 95% CI `55.7–66.0`) vs `19.2%` random and `88.8%` contested priority, while `g >= 3` role-collapse `CRITICAL` roles were picked off-comfort `84.7%` (`127/150`) vs `28.1%` for `HEALTHY`; simple causal meta-ban and repeat-series-ban heuristics scored higher on ban recall, disclosed in [docs/EMPIRICAL_EVALUATION.md](docs/EMPIRICAL_EVALUATION.md). The full catalog (`745` rows, `553` evaluated, `1,934` perspectives; `0` failed archives, `0` unknown champions) reproduces the same picture: `66.4%` engine Top-3 ban recall vs `85.6%` meta-ban and `91.7%` repeat-series heuristics, with `CRITICAL`/`WARNING`/`HEALTHY` off-comfort `84.1%`/`57.9%`/`32.5%`. The Season 2026-only scope (`207` rows, `133` evaluated, `474` perspectives) gives `65.2%` engine Top-3 ban recall vs `19.1%` random, while meta-ban (`92.0%`) and repeat-series (`95.8%`) heuristics again rank higher; collapse labels stay monotonic (`83.6%`/`52.2%`/`38.3%`). Also includes **`8` seeded synthetic demo series (`30` demo games)** and **`2` bundled Cloud9 Kia starter series** (`4G` vs TL + `3G` vs FLY = `7` total session games) accessible in 1 click.
- Deterministic G1-G5 collapse projections, `Hard` vs. `Soft` parity between Python and TypeScript, and honest disclosure of every heuristic assumption.
- Strict Demo vs. Live separation verified in production with `26` passing `pytest` tests, `18` passing `vitest` tests, and zero cross-session `LIVE_STORE` leakage. A pre-submission audit also hardened SPA path containment, capped ZIP entry streaming against forged headers, clean parser/upload error handling, stale mode-load rejection, and Draft clock pause/resume behavior.

#### What's Next
Tournament-block multi-series aggregation from scrim feeds and customizable coach comfort weighting for patch transitions.

---

### Official Devpost "Submission Specifics" Quick Fields

#### Methodology Write-up (Paste if separate box is shown)
FearlessEdge keeps draft computation deterministic at `$0` runtime AI cost: a shared Python/TypeScript engine locks prior-game picks under Hard or Soft rules, scores per-role comfort with Bayesian smoothing (`alpha=2.0`, `p0=0.50`) over real GRID `.jsonl.zst` telemetry (Season 2026 Role Quest + CS + early coordinate lane inference), and projects Game 1 to Game 5 pool collapse while clearly labeling every heuristic index vs. observed stat (`METHODOLOGY.md`).

#### Tooling Explanation (JetBrains)
- **PyCharm Pro:** FastAPI backend engineering, Zstandard `.jsonl.zst` parser & role-resolver debugging (`.idea/runConfigurations/FearlessEdge_Backend.xml`), `26/26` `pytest` execution, and endpoint testing with native JetBrains HTTP Client (`backend/fearlessedge.http`).
- **WebStorm:** React + TypeScript UI implementation (`DraftWarRoom`, `PoolMatrixView`, `ScoutingDossierView`, `MacroView`, `GridHubView`), Vite dev server (`.idea/runConfigurations/FearlessEdge_Frontend.xml`), and `18/18` `vitest` UI test execution (`.idea/runConfigurations/FearlessEdge_Vitest.xml`).
- **JetBrains Air CLI (`air 3.2.0`) + Junie (PyCharm Agent Sessions):** Verified live on the project workspace (`GPT-6.1 Terra` via JetBrains AI after JetBrains Support fixed our license `HTTP 477` block; support case `#9468978`, YouTrack `IJAI-9224`, captured in `docs/screenshots/07-jetbrains-air-junie.png`), alongside deterministic Antigravity agents, PyCharm Pro, WebStorm, and GitHub Actions CI.

---

## Pre-Submit Checklist
- [x] **Public Live Demo:** https://fearlessedge.vercel.app
- [x] **Public GitHub Repo + MIT License:** https://github.com/GPOLNFT/fearlessedge
- [x] **Official Starter `.jsonl.zst` Streaming Verified:** `Cloud9 Kia vs Team Liquid Alienware` (`3000374`) & `Cloud9 Kia vs FlyQuest` (`2754509`) cleanly parsed on demand
- [x] **CI & Local Suites Green:** `.github/workflows/ci.yml` (`26/26` `pytest`, `18/18` `vitest`, `tsc -b && vite build`) verified green on GitHub Actions
- [x] **JetBrains Tooling Ready:** Active in **PyCharm Pro**, **WebStorm**, `.idea/runConfigurations/`, and `backend/fearlessedge.http` (`10/10` HTTP endpoints verified `200`)
- [x] **Methodology & Bonus Case Study Ready:** [METHODOLOGY.md](METHODOLOGY.md) & [AI_WORKFLOW_CASE_STUDY.md](AI_WORKFLOW_CASE_STUDY.md)
- [x] **Devpost Account Authenticated:** Verified logged in as `GPOLNFT` on Devpost portal (deadline: `January 12, 2027 at 22:00 GMT+3`)
- [x] **Devpost Screenshot Gallery:** `docs/screenshots/01..04` + PyCharm (`05-pycharm-pytest-http.jpg`, `22/22 pytest` at capture time; current suite `26/26`), WebStorm (`06-webstorm-vitest.jpg`, `16/16 vitest` at capture time; current suite `18/18`), & JetBrains Air + Junie (`07-jetbrains-air-junie.png`) ready in `docs/screenshots/`
- [ ] **YouTube Demo Video (< 2m30s, Public or Unlisted):** Narrate `Game 1 -> Game 5` walkthrough with [DEMO_VIDEO_SCRIPT.md](DEMO_VIDEO_SCRIPT.md) using VoiceBox voice #2, upload, and paste link into `README.md` + Devpost
- [ ] **Final Submit on Devpost** before January 12, 2027 (22:00 GMT+3)
