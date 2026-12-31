# AI-Assisted Build Workflow Case Study: FearlessEdge

**Bonus Track Submission:** *Best AI-Powered Workflow Story* (Cloud9 x JetBrains: Sky's The Limit Hackathon 2026)  
**Repository:** `https://github.com/GPOLNFT/fearlessedge`

> **Core Thesis:** **AI accelerated implementation and discovery. JetBrains supported engineering and verification. Human review and deterministic tests established correctness.**

---

## Why Stage-Time Runtime Stays 100% Deterministic (`$0` AI Cost)

During competitive League of Legends drafts, coaches work under a **30-second pick/ban clock**. Wrapping live draft logic in LLM API calls introduces 3-6 seconds of latency, ongoing API token costs, and hallucination risk around legal picks or prior-game Fearless locks.

FearlessEdge strictly separates **engineering-time AI acceleration** from **runtime deterministic execution**:
- **At Runtime (On Stage):** Pure deterministic Python and TypeScript solvers compute Hard/Soft Fearless lockouts, Bayesian comfort scores, `10-Second Coach Brief` cards, `FLEX THREAT RADAR`, `G1-G5` pool collapse projections, and `HOW TO WIN PLAN` tips locally with `$0` AI API cost.
- **During Engineering (In IDE & CI):** Coding agents accelerated schema discovery, full-stack edits, and adversarial testing inside a workflow anchored by **JetBrains PyCharm Pro**, **WebStorm**, `.idea/runConfigurations/`, and `backend/fearlessedge.http`, plus `26` `pytest` and `18` `vitest` tests.

---

## JetBrains Tooling Contributions

- **PyCharm Pro:** Primary Python environment for FastAPI backend engineering, breakpoint inspection of Zstandard parsing (`jsonl_parser.py`) and Season 2026 role resolution, and IDE-integrated execution of `FearlessEdge Tests (pytest)` (`26/26` current suite; the captured IDE screenshot showed `22/22` prior to Sprint 1/2 and P1 counterfactual regression tests).
- **WebStorm:** Frontend TypeScript/React development for `DraftWarRoom.tsx`, `PoolMatrixView.tsx`, `ScoutingDossierView.tsx`, and `GridHubView.tsx`, Vite server orchestration ([FearlessEdge_Frontend.xml](.idea/runConfigurations/FearlessEdge_Frontend.xml)), and 1-click `vitest` test debugging ([FearlessEdge_Vitest.xml](.idea/runConfigurations/FearlessEdge_Vitest.xml), `18/18` current suite; `16/16` in the captured IDE screenshot).
- **Native JetBrains HTTP Client (`backend/fearlessedge.http`):** Reproducible endpoint verification directly inside the IDE covering `/api/health`, `validate-action` rule rejections, Game 3-5 simulations, `745`-entry starter catalog search, and `load-starter-files` streaming.
- **JetBrains Air CLI (`air 3.2.0`) + Junie (PyCharm Agent Sessions):** Verified live on the workspace (`GPT-6.1 Terra` via JetBrains AI after JetBrains Support fixed our license `HTTP 477` block; support case `#9468978`, YouTrack `IJAI-9224`, captured in [07-jetbrains-air-junie.png](docs/screenshots/07-jetbrains-air-junie.png)). Throughout development, deterministic engineering, browser verification, and adversarial audits ran via Antigravity agents alongside PyCharm Pro, WebStorm, DeepSeek, ChatGPT, and OpenCode.

---

## Seven Engineering Challenges Solved Through This Workflow

### 1. Official Cloud9 `.jsonl.zst` Telemetry Reverse-Engineering (`6` Series / `24` Pro Games)
- **Before:** Initial JSONL ingestion only parsed uncompressed `.jsonl` / `.zip` feeds with simplified synthetic event schemas (`team-picked-champion`, `team-killed-dragon`), failing on Cloud9's official `stl-hackathon-2026-grid-starter` `.jsonl.zst` archives.
- **AI-Assisted Discovery:** Antigravity schema-inspection scripts decompressed and audited six real Bo3/Bo5 archives (`2754509` Cloud9 vs FlyQuest, `3000374` Team Liquid vs Cloud9 Kia, `3000378`, `2964616`, `2847265`, `2950569`), revealing Zstandard streams (`22-40 MB` uncompressed), `team-picked-character`, elemental drake types (`slayHextechDrake`, Infernal, Cloud, Mountain, Ocean), `!` rollback events, and `@900s` `netWorth` snapshots.
- **Engineering Decision:** Reject silent dummy fallbacks on unknown fields; expand curated metadata to cover every observed champion and bound streaming decompression (`25 MB` compressed / `80 MB` uncompressed caps).
- **Implementation:** Added Zstandard streaming (`decode_jsonl_payload`), `@15m` lane gold-diff parsing, rollback skipping, and `164` curated champion metadata entries in `backend/app/champion_meta.py` (including audit additions `Riven`, `Irelia`, `Warwick`, `Kassadin`, `Rammus`, and 2026 Mid release `Locke`).
- **Verification:** Verified `0` missing champions across `24` initial parsed pro games and added malformed/oversized payload assertions in `test_jsonl_parser_and_malformed_guards` and `test_official_starter_zst_upload_and_draft_edge`; the expanded audit later parsed all `118` target series (`300` games) and the full `745`-series catalog with `0` missing champions across `164` curated entries.

### 2. Fixing Scrambled Season 2026 Player Role Ordering
- **Before:** Inspecting LCS 2026 Playoff series `3000374` (`Team Liquid Alienware vs Cloud9 Kia`) showed Support (`Vulcan`) and Bot (`Tactical`) mapped to swapped lanes in the player pool matrix because Season 2026 feeds do not always order `players[]` arrays as `[TOP, JGL, MID, BOT, SUP]`.
- **AI-Assisted Discovery:** Automated inspection of raw player objects surfaced Season 2026 Role Quest inventory rewards (`Top Lane Quest Reward`, `Mid Lane Quest Reward`, `Jungle Quest Reward`, `Celestial Opposition`), early lane coordinates (`110s-260s`), and `neutralMinion` vs `minion` `unitKills`.
- **Engineering Decision:** Build a deterministic multi-signal role resolver with series-level consensus smoothing (preserving lane-swap edge cases) instead of trusting raw array indices.
- **Implementation:** Implemented `_infer_team_roles_for_game` with `>5`-player roster `StopIteration` guards and series consensus aggregation in `backend/app/jsonl_parser.py`.
- **Verification:** Backed by `test_scrambled_grid_roster_role_inference_by_quest_and_position` and `test_session_isolation_parser_six_players_and_unknown_comp`.

### 3. Eliminating Serverless 404s & Multi-User `LIVE_STORE` Leakage
- **Before:** Cold serverless Vercel workers caused HTTP `404` errors across uploaded requests, and adversarial prod probing (`GET /api/health`, empty `POST /api/live/hydrate`) proved shared global `LIVE_STORE` state leaked starter/uploaded series between concurrent visitors.
- **AI-Assisted Discovery:** Live production curl probes and independent DeepSeek/OpenCode reviews pinpointed every shared read/write path in `_resolve_store_for_request`, `_get_store`, `load_official_starter_live`, `load_selected_starter_files`, `upload_jsonl`, and `import_grid_series`.
- **Engineering Decision:** Enforce strict per-request stateless isolation in `LIVE` mode (`live_series` scoped solely to the caller session, capped at `8` series in browser `sessionStorage`) and never persist visitor uploads in process-global memory.
- **Implementation:** Refactored `_get_store("live")` and `_resolve_store_for_request` to create ephemeral request stores, stripped bulky `raw_preview_lines` from outgoing API payloads (`slimSimPayload`), and isolated `cacheNotice` banners from `loadModeData` error clears.
- **Verification:** Verified `/api/health` stays `live_series_loaded: 0` / `live_teams_loaded: 0` in production even after `1-Click Cloud9 Live`, backed by pytest isolation tests and Vitest `<App />` cache-trim + `QuotaExceededError` integration tests.

### 4. Python & TypeScript Draft Rule Parity
- **Before:** Frontend UI validation and backend simulation checks risked diverging on Hard vs. Soft Fearless lock rules, 20-step competitive draft order, and timeout edge cases.
- **AI-Assisted Discovery:** Adversarial testing highlighted mismatched turn-order errors and transient `Hard -> Soft` mode flash while async requests were in flight.
- **Engineering Decision:** Maintain mirrored rule engines in Python and TypeScript, drive coach banner badges from `simResult.fearless_mode` (preventing transient stale labels), and validate both `Hard` (`Series-Locked`) and `Soft` (`Enemy Locked`) states independently.
- **Implementation:** Parallel `draft_rules.py` and `draftRules.ts` validators, mode-synced `Fearless Cascade` cards in `DraftWarRoom.tsx`, and clipboard failure error handling (`Copy Blocked`).
- **Verification:** Verified via `26` `pytest` tests, `18` `vitest` tests, `.github/workflows/ci.yml`, and live Draft Stage toggle checks.

### 5. Multi-Model Adversarial Review Loop (Antigravity, DeepSeek, ChatGPT & OpenCode)
- **Before:** Early drafts suffered from ambiguous provenance badges (`10G` next to `8 series`), silent `allSeries[0]` fallback when mismatched teams lacked head-to-head series, zero-score comp mislabeling (`Teamfight Engage`), and unclear `745`-catalog vs parsed-match metrics.
- **AI-Assisted Discovery:** Running independent reviews through **DeepSeek**, **ChatGPT**, and **OpenCode** alongside **Antigravity** browser DOM checks exposed UX friction, misleading `"30 Enemy Locked"` Hard-mode copy, and unmeasured marketing timing claims.
- **Engineering Decision:** Treat external audit findings as prioritized engineering tickets: fix real data provenance (`matches_count` / `series_count` + `head_to_head_matches`), remove unmeasured speed claims, and center product storytelling on `Game 1 -> Game 5` series foresight.
- **Implementation:** Shipped `10-Second Coach Brief`, explicit `H2H` provenance counts, `Loaded Session Series` labeling, clean `"Unclassified / Balanced"` fallback for unknown comps, and aligned `README.md` + `DEVPOST_SUBMISSION_GUIDE.md`.
- **Verification:** Full local `pytest` (`26/26`), `vitest` (`18/18`), `tsc -b && vite build`, plus zero-console-error / zero-4xx Playwright verification on `https://fearlessedge.vercel.app`.

### 6. Turning the Evaluation on Itself (Causal Baselines & Honest Negative Result)
- **Before:** An earlier revision reported `69.2%` Top-3 ban recall (`18/26`) versus a `19.4%` random baseline from the first `36` target series and framed it as strong evidence, but it lacked deterministic draft-history baselines and had wide confidence intervals.
- **AI-Assisted Discovery:** Independent review challenged the small sample and random-only comparison. The evaluator was expanded to all `118` target-team series (`88` evaluated; `300` games) and later the full `745`-series catalog, adding strictly causal baselines (opponent raw pick frequency, meta ban frequency, repeat-series bans), Wilson 95% intervals, distinct-game counts, own-team ban recall, Top-1 own ban, and a disposition taxonomy for every recommended target.
- **Engineering Decision:** Do not tune `fearless_engine.py` to chase the benchmark. Keep the engine unchanged, disclose the negative result, and add only missing champion metadata (`Irelia`, `Warwick`, `Kassadin`, `Rammus`, `Locke`) plus evaluator and test coverage.
- **Implementation:** `backend/scripts/eval_pro_series.py` now supports `--cohort target|season2026|all`, `--max-series 0`, parallel archive loading, JSON output, and `--summary`; `test_empirical_pro_series_evaluator_causal_metrics` asserts baseline/disposition/CI invariants.
- **Verification:** On the `338` causal target-cohort perspectives (`169` distinct games), Top-3 ban recall is `60.9%` (`95% CI 55.7-66.0`) versus `19.2%` random and `49.7%` for the raw opponent-pick heuristic, while causal meta-ban (`84.6%`) and repeat-series-ban (`92.9%`) heuristics score higher. `g >= 3` role-collapse risk labels are monotonic (`CRITICAL 84.7%`, `WARNING 58.9%`, `HEALTHY 28.1%` off-comfort picks). The full `745`-series catalog (`553` evaluated, `1,934` perspectives, `0` unknown champions) reproduces the same ranking: engine Top-3 ban recall `66.4%` versus `85.6%` meta-ban and `91.7%` repeat-series heuristics, with monotonic collapse labels (`84.1%` / `57.9%` / `32.5%`); the Season 2026-only scope (`133/207` evaluated, `474` perspectives) repeats it (`65.2%` vs `92.0%` / `95.8%`; labels `83.6%` / `52.2%` / `38.3%`), and all `26` `pytest` tests pass.

### 7. Comprehensive Adversarial Audit Before Submission (Hardening Pass)
- **Before:** A full pre-submission code audit probed the locally built SPA, upload parser, GRID client, and React state flows for edge cases not covered by the original happy-path tests.
- **AI-Assisted Discovery:** Reproducible probes found that: (1) the local/Render SPA catch-all served repository files via encoded `..%2F..%2F` paths; (2) ZIP decoding trusted the entry's declared uncompressed size before reading; (3) malformed numeric/iterable fields leaked raw Python exception strings in `400` responses; (4) rapid DEMO↔LIVE switching could let a stale DEMO response overwrite the LIVE state; and (5) pausing the Draft clock reset remaining time to `30s` on resume.
- **Engineering Decision:** Fix the confirmed defects without touching the deterministic engine rules, LIVE/DEMO isolation model, or the pre-registered rejected ban re-ranker experiment; add one regression test per defect.
- **Implementation:** Resolved and confined SPA paths inside `frontend/dist`; streamed ZIP entries with a hard uncompressed-byte cap and wrapped corrupt/encrypted/empty archives; mapped malformed parser structures to clean `JsonlParseError` messages; added a monotonic request token to `loadModeData`; and froze/resumed the remaining clock seconds in `DraftWarRoom.tsx`.
- **Verification:** Backend `pytest` grew from `15` to `22` passing cases (SPA traversal, forged-size ZIP, malformed field types, upload error hygiene, GRID import `502`); frontend `vitest` grew from `14` to `16` passing cases (stale DEMO response ignored after switching to LIVE; timer pause/resume preserves remaining seconds); `tsc -b && vite build` passes cleanly.

### 8. Sprint 1 & 1.1: Adaptive Draft Intelligence, Series-Clustered Bootstrap & Leakage Audit
- **Before:** The v1 pinch-only ban ranking trailed simple causal meta-ban (`84.6%`) and repeat-series-ban (`92.9%`) heuristics on Top-3 ban recall (`60.9%`), and our pre-registered `exp/ban-rerank` experiment was rejected by its left-up guardrail.
- **AI-Assisted Discovery:** Multi-model adversarial review highlighted that candidate generation only considered the top 4 comfort picks per role, and that perspective-level confidence intervals overstated certainty within Bo3/Bo5 series. We isolated `sprint1/adaptive-draft-intelligence`, expanded candidate generation with causal meta-ban, repeat-series-ban, verified flex, and own-pool cost signals (`adaptive_draft.py`), and audited causality line by line ([docs/SPRINT1_1_LEAKAGE_AUDIT.md](docs/SPRINT1_1_LEAKAGE_AUDIT.md)).
- **Engineering Decision:** Audit with `5,000`-iteration **series-clustered bootstrap**, test against the disjoint `nontarget2026` cohort (`82` evaluated series, zero overlap with `target` or `all2025`), and explicitly label `season2026` as second-look temporal validation rather than a blind holdout ([docs/SPRINT1_1_VALIDATION.md](docs/SPRINT1_1_VALIDATION.md)).
- **Verification:** `Adaptive Full` raised `target` Top-3 ban recall to `93.2%` (`64.8%` Top-1 Any) and beat the v1 baseline across `all2025` (`+32.0` Top-1 Any, `+24.2` Top-3 Any, `+0.292` NDCG@3) and `nontarget2026` (`+29.7` Top-3 Any, `+0.398` NDCG@3, while beating both `Repeat-Ban` and `Meta-Ban` on `Top-1 Any`, `Top-1 Own`, and `UNTOUCHED`). Pick ablation (`adaptive_pick_full`) also improved Top-3 pick recall (`44.8%` `all2025`, `42.6%` `season2026`).

### 9. Sprint 2 & P1 Audit: Counterfactual Decision Engine, `utility_breakdown` & Turn/Causality Hardening
- **Before:** Coaches saw ranked recommendations, but could not compare #1 vs. #2/#3 legal alternatives side by side with an auditable score breakdown or Hard vs. Soft downstream impact.
- **AI-Assisted Discovery:** Built [backend/app/counterfactual_engine.py](backend/app/counterfactual_engine.py) and the `COUNTERFACTUAL DECISION` panel in [DraftWarRoom.tsx](frontend/src/components/DraftWarRoom.tsx) ([docs/SPRINT2_ARCHITECTURE.md](docs/SPRINT2_ARCHITECTURE.md), [docs/COUNTERFACTUAL_METHODOLOGY.md](docs/COUNTERFACTUAL_METHODOLOGY.md)). A subsequent live production re-audit caught three P1 edge cases: (1) the CF panel still rendered on opponent prediction turns using inverted `opp_*` maps; (2) Sprint 2 modifiers could rank a different #1 pick/ban than the primary recommendation card; and (3) runtime `meta_stats` could include games from the currently replayed series.
- **Engineering Decision:** Return `None` from `build_counterfactual_decision` when `step_advice.side != my_side` and gate the UI panel identically; synchronize `ban_recommendations` and `draft_step_advice.recommendations` order with `counterfactual_decision`; and exclude the active series via `_series_matches_active_prior` before computing runtime `meta_stats`. Preserve `basis="heuristic"` non-win-probability labeling everywhere.
- **Verification:** `7/7` controlled scenario checks pass in [docs/SPRINT2_EVALUATION.md](docs/SPRINT2_EVALUATION.md), `26/26` `pytest` and `18/18` `vitest` tests pass (`tsc -b && vite build` clean), GitHub Actions CI (`frontend-checks` & `backend-tests`) is green, and live production browser checks on `https://fearlessedge.vercel.app` confirm Step 1 CF/Ban sync, Step 2 opponent-turn CF suppression, and clean `1-Click Cloud9 Live` isolation.

---

## Engineering Philosophy: AI Accelerates, Tests Decide

FearlessEdge demonstrates a deliberate separation between AI-assisted engineering and runtime decision-making.

AI agents helped investigate complex telemetry, identify hidden data defects, review implementation choices, and accelerate development. JetBrains tools provided the engineering environment for implementation, debugging, and repeatable verification.

However, AI-generated suggestions were never treated as proof of correctness. Critical changes were validated against real GRID match data, deterministic Python and TypeScript rule engines, regression tests, and production behavior. The result is a coaching system that requires no runtime LLM calls, introduces no AI inference delay during competitive draft decisions, and keeps its stage-time calculations deterministic.
