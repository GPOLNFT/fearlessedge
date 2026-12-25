# FearlessEdge Empirical Evaluation — Causal GRID Backtest

To test FearlessEdge against real competitive League of Legends drafts without synthetic fallback data or future-game leakage, we run a strict chronological causal backtest over real `.jsonl.zst` archives from the official `cloud9esports/stl-hackathon-2026-grid-starter` catalog (`lol/series.csv`, `745` series).

We report **three scopes** from the same causal protocol:

| Cohort | Catalog rows selected | Evaluated series | Games | Player-game rows | `g >= 2` perspectives (distinct games) | `g >= 3` perspectives (distinct games) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Target-team scouting cohort** (`--cohort target`) | `118` series involving `Cloud9 Kia`, `Team Liquid Alienware`, or `FlyQuest` | `88` | `300` | `3,000` | `338` (`169`) | `162` (`81`) |
| **Season 2026 cohort** (`--cohort season2026`) | `207` catalog rows scheduled in `2026` | `133` | `454` | `4,540` | `474` (`237`) | `208` (`104`) |
| **Full catalog** (`--cohort all`) | `745` (all official rows) | `553` | `1,740` | `17,390` | `1,934` (`967`) | `828` (`414`) |

- The **target cohort** is the primary scouting sample: all catalog series involving the three LCS teams used in development. `88 / 118` series have both teams observed in the strictly earlier causal store and at least one game `g >= 2`; the remaining `30` are skipped because at least one team lacks prior causal history or the series has no `g >= 2` game, rather than guessed.
- The **Season 2026 cohort** replays all `2026`-scheduled rows using only earlier `2026` series as prior history; it answers whether the findings hold in the current calendar season without `2025` history.
- The **full catalog** evaluates every official `2025–2026` catalog row with every strictly earlier catalog series available as history; see Section 6 for robustness details.
- **Scopes overlap and reset history:** each cohort builds its causal store only from strictly earlier series *inside that cohort*. Target and Season 2026 are subsets of the full catalog but are not independent samples, and their history depth differs from the full replay.
- **No engine tuning:** `fearless_engine.py` was not modified for this evaluation. Changes were limited to the offline evaluator, its tests, and missing champion metadata entries (`164` total).
- **Cohort-level downloads:** `0` failed or empty archives across all three cohorts (`118/118`, `207/207`, and `745/745` parsed).
- **Metadata integrity:** the audit grew `backend/app/champion_meta.py` from `159` to **`164`** entries by adding `Irelia`, `Warwick`, `Kassadin`, `Rammus`, and the 2026 Mid release `Locke` (the earlier audit added `Riven`). With those entries, **`0` unknown champions** appear across the catalog backtest.

Reproduce locally (caches archives under the git-ignored `backend/.eval_cache/`):

```bash
cd backend
# Target-team cohort (118 series, ~1 min with cached archives)
.\.venv\Scripts\python.exe scripts\eval_pro_series.py --cohort target --max-series 0 --summary
# Season 2026-only cohort (207 series, ~2 min with cached archives)
.\.venv\Scripts\python.exe scripts\eval_pro_series.py --cohort season2026 --max-series 0 --workers 8 --summary
# Full 745-series catalog (downloads/parses every archive; ~9-11 min with cached archives, longer cold)
.\.venv\Scripts\python.exe scripts\eval_pro_series.py --cohort all --max-series 0 --workers 12 --summary
```

---

## 1. Strict Causal Protocol (Zero Future Leakage)

1. Series are sorted by their full ISO `scheduled_start` timestamp (`S_1 <= S_2 <= ...`; tie-break by series id).
2. When evaluating game `g` (`g >= 2`) of series `S`, the `FearlessDataStore` **only** contains series whose scheduled start is **strictly earlier** than `S` (excluding `S` itself, and excluding other series with the same timestamp). Game `g`'s `prior_games` contains only games `1..(g-1)` of `S`.
3. `simulate_fearless_draft` and `generate_scouting_dossier` run at draft step `0` (before any bans or picks in game `g`) under Hard Fearless rules: champions picked in games `1..(g-1)` are locked, prior-game bans are not.
4. Both perspectives of every game are evaluated: **Blue scouting Red** and **Red scouting Blue**. Because the two perspectives share one game, perspectives count twice per game; every table also reports distinct games.
5. No synthetic fallback data is ever injected; series/teams without prior observations are skipped rather than guessed; single-game series have no `g >= 2` perspective and are skipped by definition.

### Baselines (all strictly causal, same perspective and same outcome)

- **Uniform random (analytic):** probability that 3 distinct champions drawn uniformly from the remaining unlocked pool (`164` minus series-locked picks) include at least one actual ban (or contested champion). Expected value under the hypergeometric distribution; no RNG.
- **Opponent raw pick frequency Top-3:** the opponent's 3 most-picked champions across strictly earlier series plus games `1..(g-1)` of `S` (locked champions excluded).
- **Causal meta ban frequency Top-3:** the 3 most-banned champions across strictly earlier series plus games `1..(g-1)` of `S` (locked champions excluded).
- **Repeat-series bans Top-3:** the 3 most-banned champions in games `1..(g-1)` of `S` (for game 2 this is simply three of game 1's ten bans; if fewer than 3 distinct bans exist, filled from the meta ranking; locked champions excluded).
- Baselines never see `actual_all_bans` or any other outcome of game `g` when choosing their three champions.

All proportions report a 95% **Wilson score confidence interval**.

---

## 2. Target-Team Cohort — Headline Scoreboard

`118` catalog series → `88` evaluated series, `300` games, `338` causal `g >= 2` perspectives (`169` distinct games).

| Metric | Observed Result | Random Baseline | Scope |
| :--- | :--- | :--- | :--- |
| **Parser & Metadata Integrity** | `118/118` series, `300` games, `3,000` player rows, **`0` failures**, **`0` unknown champions** (`164` metadata entries) | N/A | All `118` real `.jsonl.zst` archives |
| **Engine Top-3 Ban Recall** (at least 1 of 3 distinct targets in either team's bans) | **`60.9%`** (`206 / 338`, 95% CI `55.7–66.0`) | `19.2%` (`3.17x`) | `338` perspectives / `169` games |
| **Engine Top-3 Contested Priority** (at least 1 target banned or picked) | **`88.8%`** (`300 / 338`, CI `84.9–91.7`) | `35.7%` (`2.49x`) | `338` perspectives / `169` games |
| **Engine Top-3 Own-Team Ban Recall** (at least 1 target in the scouting team's own bans) | **`34.3%`** (`116 / 338`, CI `29.5–39.5`) | N/A (not defined for random Top-3) | `338` perspectives |
| **Engine Top-1 Own-Team Ban Recall** | **`15.7%`** (`53 / 338`, CI `12.2–19.9`) | N/A | `338` perspectives |
| **Deep Fearless Pressure (`g >= 3`)** | ban recall **`61.1%`** (`99 / 162`, CI `53.4–68.3`), contested **`91.4%`** (`148 / 162`, CI `86.0–94.8`) | `19.2%` / `35.7%`* | `162` perspectives / `81` games |
| **Role Collapse Calibration (`g >= 3`)** | `CRITICAL`: **`84.7%`** off-comfort (`127 / 150`, CI `78.0–89.6`); `WARNING`: **`58.9%`** (`89 / 151`, CI `51.0–66.5`); `HEALTHY`: **`28.1%`** (`128 / 456`, CI `24.1–32.4`) | N/A | `757` role-game observations |

\* Analytic random reference is the overall rate across all `338` perspectives; it is not recomputed separately for the `162` `g >= 3` perspectives.

**Role collapse calibration** defines off-comfort as: the opponent's actual pick for that role was not in that role's `comfort_score >= 55.0` set computed from strictly earlier series only. The three risk labels are monotonically ordered (`CRITICAL 84.7% > WARNING 58.9% > HEALTHY 28.1%`), which is the strongest empirical support in this backtest for the `G1–G5` collapse forecast labels. `0` role observations were skipped as `INSUFFICIENT_DATA` in this cohort.

---

## 3. Baselines — Does the Engine Beat Simple Causal Heuristics?

Same `338` perspectives, same outcome windows:

| Method | Top-3 Ban Recall (any ban) | Own-Team Ban Recall | Top-1 Own Ban | Contested | `g >= 3` Ban Recall | Untouched share (lower better) | Opponent picked it when left up (lower better) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **FearlessEdge Engine** | `60.9%` (`206/338`) CI `55.7–66.0` | `34.3%` | `15.7%` | `88.8%` | `61.1%` (`99/162`) | `48.8%` | `16.6%` |
| Uniform random (analytic) | `19.2%` expected | — | — | `35.7%` expected | — | — | — |
| Opponent raw pick frequency Top-3 | `49.7%` (`168/338`) CI `44.4–55.0` | `28.4%` | `9.2%` | `91.1%` | `47.5%` (`77/162`) | `46.0%` | `20.9%` |
| Causal meta ban frequency Top-3 | `84.6%` (`286/338`) CI `80.4–88.1` | `56.5%` | `24.3%` | `95.9%` | `87.7%` (`142/162`) | `36.5%` | **`15.6%`** |
| Repeat-series bans Top-3 | **`92.9%`** (`314/338`) CI `89.7–95.2` | **`61.5%`** | **`28.4%`** | **`98.8%`** | **`98.8%`** (`160/162`) | **`21.5%`** | `25.6%` |

Column definitions:
- **Top-3 Ban Recall (any ban):** at least one of the method's 3 distinct recommendations appears among the game's bans by either team (typically 10 bans total).
- **Own-Team Ban Recall:** at least one appears among the scouting team's own bans (typically 5 bans).
- **Top-1 Own Ban:** the method's highest-ranked champion is among the scouting team's own bans.
- **Contested:** at least one appears among all bans + picks in the game.
- **Untouched share:** share of the method's `1,014` recommendation slots (`338 × 3`) that were neither banned nor picked by either team.
- **Opponent picked it when left up:** among recommendation slots not banned by either team, the share the opponent actually picked.

**Bold = best observed value in each column** (higher is better for recall and contested; lower is better for untouched share and opponent-pick rate). Reading the table honestly:
- The engine **beats random** decisively and **beats the raw opponent-pick-frequency heuristic** on ban recall (`+11.2` pts), own-team ban recall (`+5.9` pts), Top-1 own ban (`+6.5` pts), `g >= 3` ban recall (`+13.6` pts), and opponent-pick-when-left-up (`16.6%` vs `20.9%`, lower is better); its contested rate is `2.3` points lower (`88.8%` vs `91.1%`) and its untouched share is higher (`48.8%` vs `46.0%`, worse).
- The engine **does not beat** the two simplest causal draft-history heuristics (`meta ban frequency` and `repeat-series bans`): both score higher on ban recall, own-team ban recall, Top-1 own ban, contested rate, and `g >= 3` ban recall, and leave fewer recommendations untouched.
- The engine has the **highest untouched share (`48.8%`)**: almost half of its ranked targets are neither banned nor picked in the actual game.

---

## 4. What Happens to the Engine's Top-3 Targets?

Disposition of all `1,014` ranked Top-3 slots (`338` perspectives × `3` distinct targets):

| Disposition in actual game | Top-3 slots | Share | Top-1 share |
| :--- | :--- | :--- | :--- |
| Banned by scouting team (`MY_BAN`) | `137` | `13.5%` | `15.7%` (`53/338`) |
| Banned by opponent (`OPP_BAN`) | `128` | `12.6%` | `12.4%` (`42/338`) |
| Picked by scouting team (`MY_PICK`) | `130` | `12.8%` | `14.8%` (`50/338`) |
| Picked by opponent (`OPP_PICK`) | `124` | `12.2%` | `10.1%` (`34/338`) |
| Neither banned nor picked (`UNTOUCHED`) | `495` | `48.8%` | `47.0%` (`159/338`) |
| **Left-up punish rate** (opponent picked it among non-banned targets) | — | **`16.6%`** | **`14.0%`** |

Two observations matter for product interpretation:
1. **High priority signal but low uniqueness:** targets are contested in `88.8%` of perspectives, yet nearly half of individual slots go untouched and only `13.5%` are actually banned by the scouting team. The engine is recommending plausible priority targets, not reliably predicting the ban phase.
2. **Own-pool overlap:** `12.8%` of recommended bans are champions the scouting team itself ends up picking (and `12.2%` are picked by the opponent). The pinch score ranks the opponent's comfort but does not subtract the scouting team's own desire for the same champion; whether that explains the overlap is a hypothesis for the next iteration, not proven by this backtest.

---

## 5. Honest Verdict and Limitations

**What the evidence supports:**
- **Role-collapse risk labels are calibrated on this larger sample:** `CRITICAL` roles picked off-comfort `84.7%` of the time versus `28.1%` for `HEALTHY` roles (`57` points apart, non-overlapping 95% CIs). This supports the `G1–G5` collapse forecast / pool-pressure labels as a prioritization signal.
- **Ban recommendations are draft-relevant at the perspective level:** at least one Top-3 target is contested in `88.8%` of perspectives, Top-3 ban recall is `3.17x` the analytic random rate, and `16.6%` of non-banned Top-3 slots are picked by the opponent (a single random non-banned champion would be picked roughly `5/154 ≈ 3%` of the time). The `Pinch` explanation surfaces opponent comfort picks that draft rooms actually use, even though individual slot precision is limited.

**What the evidence does not support:**
- **Superiority over simple causal heuristics for ban prediction:** ranking by meta ban frequency or by repeating the series' prior bans beats the engine on every ban-recall and contested measure in all three cohorts (Section 6). The engine's Top-3 ordering should not be marketed as "better than a simple ban list".
- **Nearly half (`48.8%`) of engine targets go untouched** in the actual game, and `12.8%` are picked by the scouting team itself.
- **Pick recommendations, `pick_denial_recommendations`, `Draft Edge`, `FLEX THREAT RADAR`, and macro fingerprints are not evaluated by this backtest.** Only Top-3 ban recommendations and `g >= 3` role-collapse calibration are measured.
- **Counterfactual value is unobserved:** "own-team ban recall" measures agreement with what teams actually banned, not whether following the engine's advice would win more games.
- **Perspective correlation:** every game contributes two correlated perspectives; distinct-game counts are reported next to every perspective count. The target cohort covers three LCS teams across `2025–2026`; patch-level splits and cross-region generalization are not asserted.
- **Earlier 36-series slice:** an earlier revision of this document reported `69.2%` ban recall (`18/26`) and `96.2%` contested from the first `36` target series, with only `80.0%` vs `73.3%` risk separation on `40` role-game observations. Expanding the selected target sample `3.3x` (`36` → `118` series; `26` → `338` causal perspectives) and adding causal baselines revised both conclusions: ban recall settles at `60.9%` and loses to naive heuristics, while risk-label separation becomes large and monotonic.

**Concrete next improvements (not implemented in this commit):**
1. Blend `pinch_score` with a causal draft-priority term (meta ban frequency / opponent pick priority) and de-prioritize champions the scouting team itself values, then re-run this exact backtest.
2. Evaluate pick recommendations and `Draft Edge` against actual picks/outcomes; add Wilson intervals and a pick-frequency baseline.
3. Report per-team and per-patch breakdowns; extend calibration to soft-rule and `game = 2` observations.

---

## 6. Robustness Checks — Season 2026 and Full Catalog

The same evaluator was run on the Season 2026-only cohort (`207` selected, `2026`-only history) and the full `745`-series catalog (all available history). Neither scope changes the engine or evaluator; each replays chronologically within its own cohort, so the scopes overlap and have different history depth.

| Cohort | Selected → evaluated | Games | `g >= 2` perspectives (distinct games) | Engine Top-3 ban recall (95% CI) | Engine contested | Engine own-team ban | Engine Top-1 own ban | `g >= 3` perspectives (distinct games) | `g >= 3` ban recall | `g >= 3` contested |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Target (reference) | `118` → `88` | `300` | `338` (`169`) | `60.9%` (`55.7–66.0`) | `88.8%` | `34.3%` | `15.7%` | `162` (`81`) | `61.1%` | `91.4%` |
| Season 2026 | `207` → `133` | `454` | `474` (`237`) | `65.2%` (`60.8–69.3`) | `92.8%` | `37.3%` | `16.0%` | `208` (`104`) | `71.2%` | `93.8%` |
| Full catalog | `745` → `553` | `1,740` | `1,934` (`967`) | `66.4%` (`64.3–68.5`) | `91.7%` | `37.3%` | `14.6%` | `828` (`414`) | `69.4%` | `93.1%` |

**Causal baselines in the two new scopes** (same outcome windows; random is the analytic hypergeometric expectation):

| Cohort | Method | Top-3 ban recall (95% CI) | Own-team ban recall | Top-1 own ban | Contested | `g >= 3` ban recall | Untouched share | Opponent picked when left up |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Season 2026 | **FearlessEdge Engine** | `65.2%` (`309/474`, `60.8–69.3`) | `37.3%` | `16.0%` | `92.8%` | `71.2%` (`148/208`) | `43.3%` | `19.6%` |
| Season 2026 | Uniform random (analytic) | `19.1%` expected | — | — | `35.5%` expected | — | — | — |
| Season 2026 | Opponent raw pick frequency Top-3 | `63.3%` (`300/474`, `58.9–67.5`) | `36.9%` | `19.2%` | `92.2%` | `62.5%` (`130/208`) | `43.0%` | `20.5%` |
| Season 2026 | Causal meta ban frequency Top-3 | `92.0%` (`436/474`, `89.2–94.1`) | `65.2%` | `31.4%` | `98.7%` | `90.4%` (`188/208`) | `18.8%` | `27.0%` |
| Season 2026 | Repeat-series bans Top-3 | `95.8%` (`454/474`, `93.6–97.3`) | `64.8%` | `27.8%` | `99.2%` | `99.0%` (`206/208`) | `21.4%` | `25.5%` |
| Full catalog | **FearlessEdge Engine** | `66.4%` (`1,285/1,934`, `64.3–68.5`) | `37.3%` | `14.6%` | `91.7%` | `69.4%` (`575/828`) | `43.2%` | `18.5%` |
| Full catalog | Uniform random (analytic) | `19.0%` expected | — | — | `35.4%` expected | — | — | — |
| Full catalog | Opponent raw pick frequency Top-3 | `60.6%` (`1,172/1,934`, `58.4–62.8`) | `33.4%` | `14.3%` | `94.7%` | `62.1%` (`514/828`) | `38.5%` | `23.7%` |
| Full catalog | Causal meta ban frequency Top-3 | `85.6%` (`1,656/1,934`, `84.0–87.1`) | `56.1%` | `25.7%` | `95.2%` | `85.3%` (`706/828`) | `35.1%` | `16.6%` |
| Full catalog | Repeat-series bans Top-3 | `91.7%` (`1,774/1,934`, `90.4–92.9`) | `64.4%` | `27.8%` | `99.3%` | `98.3%` (`814/828`) | `18.9%` | `28.3%` |

**Role-collapse calibration in all three scopes** (`g >= 3`; off-comfort means the opponent's actual pick for that role was outside its causal `comfort_score >= 55.0` set):

| Cohort | `CRITICAL` off-comfort (95% CI) | `WARNING` off-comfort (95% CI) | `HEALTHY` off-comfort (95% CI) | Role-game observations | Skipped `INSUFFICIENT_DATA` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Target | `84.7%` (`127/150`, `78.0–89.6`) | `58.9%` (`89/151`, `51.0–66.5`) | `28.1%` (`128/456`, `24.1–32.4`) | `757` | `0` |
| Season 2026 | `83.6%` (`183/219`, `78.1–87.9`) | `52.2%` (`179/343`, `46.9–57.4`) | `38.3%` (`181/473`, `34.0–42.7`) | `1,035` | `0` |
| Full catalog | `84.1%` (`381/453`, `80.5–87.2`) | `57.9%` (`558/963`, `54.8–61.0`) | `32.5%` (`868/2,669`, `30.8–34.3`) | `4,085` | `0` |

**Disposition of engine Top-3 slots in all three scopes:**

| Cohort | `MY_BAN` | `OPP_BAN` | `MY_PICK` | `OPP_PICK` | `UNTOUCHED` | Opponent picked when left up | Top-3 slots |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Target | `13.5%` | `12.6%` | `12.8%` | `12.2%` | `48.8%` | `16.6%` | `1,014` |
| Season 2026 | `14.6%` | `13.5%` | `14.5%` | `14.1%` | `43.3%` | `19.6%` | `1,421` |
| Full catalog | `14.2%` | `15.9%` | `13.8%` | `12.9%` | `43.2%` | `18.5%` | `5,801` |

In one Season 2026 perspective and one full-catalog perspective, the deduped Top-3 list contained only two distinct champions (all other perspectives had three), so slot totals are `1,421` and `5,801` rather than `1,422` and `5,802`; those perspectives remain in all recall and contested denominators.

**Reading the robustness checks honestly:**
- **The collapse labels are the robust finding:** in every scope, `CRITICAL` > `WARNING` > `HEALTHY` off-comfort rates are monotonically ordered, and all three 95% CIs are non-overlapping within each scope. The separation is smallest in Season 2026 (`CRITICAL` `83.6%`, `WARNING` `52.2%`, `HEALTHY` `38.3%`), but the ordering holds.
- **The engine beats random decisively in every scope:** Top-3 ban recall is `60.9–66.4%` and contested priority `88.8–92.8%` versus `19.0–19.2%` / `35.4–35.7%` analytic random.
- **Against the raw opponent-pick-frequency heuristic, results are mixed:** the engine leads on Top-3 ban recall in all three scopes, but by only `1.9` points in Season 2026 (`65.2%` vs `63.3%`); it trails that heuristic on Top-1 own ban in Season 2026 (`16.0%` vs `19.2%`) and on contested priority in the target (`88.8%` vs `91.1%`) and full-catalog (`91.7%` vs `94.7%`) scopes.
- **Causal meta-ban and repeat-series-ban heuristics still beat the engine in every scope** on Top-3 ban recall, own-team ban recall, Top-1 own ban, contested rate, and `g >= 3` ban recall. The gaps are double digits throughout: Season 2026 `92.0%` / `95.8%` vs `65.2%`, target `84.6%` / `92.9%` vs `60.9%`, and full catalog `85.6%` / `91.7%` vs `66.4%` (`19.2` and `25.3` points behind). The engine's untouched share remains the highest in every scope (`43.2–48.8%`), and in Season 2026 it is essentially tied with the raw opponent-pick heuristic (`43.3%` vs `43.0%`).
- **Overall:** across `4,085` full-catalog role-game observations and `1,934` causal perspectives, the evidence supports the calibrated role-collapse risk signal, not a claim that the current pinch-ranked Top-3 beats simple causal ban heuristics. No engine weights were tuned to these benchmarks.

---

## 7. Public Hits & Misses Log (Target Cohort)

Publishing both successful and missed recommendations (first examples emitted in chronological order by the evaluator):

### Example Hits (at least one Top-3 target matched an actual ban)

| Series ID | Game | Perspective & Matchup | Engine Top-3 Targets | Actual Bans Matched |
| :--- | :--- | :--- | :--- | :--- |
| `2754509` | `G2` | BLUE — Cloud9 Kia vs FlyQuest | `Neeko`, `Ashe`, `Ivern` | `Ashe`, `Ivern` |
| `2754509` | `G2` | RED — Cloud9 Kia vs FlyQuest | `Braum`, `Renekton`, `Aurora` | `Aurora` |
| `2754509` | `G3` | RED — Cloud9 Kia vs FlyQuest | `Aurora`, `Wukong`, `Braum` | `Aurora` |
| `2754512` | `G2` | BLUE — Team Liquid Honda vs Shopify Rebellion | `Caitlyn`, `Leona`, `Viktor` | `Leona` |

### Example Misses (no Top-3 target was banned)

| Series ID | Game | Perspective & Matchup | Engine Top-3 Targets | Actual Bans Observed |
| :--- | :--- | :--- | :--- | :--- |
| `2754509` | `G3` | BLUE — Cloud9 Kia vs FlyQuest | `Ivern`, `Ashe`, `Neeko` | `Aurora`, `Renekton`, `Varus`, `Gnar`, `Amumu`, `Skarner` |
| `2754511` | `G2` | BLUE — FlyQuest vs Dignitas | `Rumble`, `Yone`, `Senna` | `Vi`, `Ambessa`, `Jayce`, `Rell`, `Rakan`, `Ivern` |
| `2764758` | `G2` | RED — FlyQuest vs 100 Thieves | `Ezreal`, `Cassiopeia`, `Jhin` | `Ivern`, `Skarner`, `Kalista`, `Elise`, `Xayah`, `Aurora` |
| `2764758` | `G3` | BLUE — FlyQuest vs 100 Thieves | `Ashe`, `Elise`, `Jax` | `Ivern`, `Lillia`, `Cassiopeia`, `Nocturne`, `Urgot`, `Skarner` |

In these misses, the actual bans include recurring meta-wide power bans (`Ivern`, `Skarner`, `Kalista`) that the current pinch-ranked Top-3 did not contain — the pattern that the causal meta-ban-frequency baseline captures and the current pinch ranking does not.

---

## 8. Pre-Registered Ban Re-Ranker Experiment (Not Accepted)

To test whether expanding the candidate pool (`avail[:4]` union `K_META = 8` causal meta bans union prior-game series bans) and blending `meta_ban`, `repeat_ban`, and `own_comfort` could beat both the current engine and naive baselines, we ran a separate pre-registered shadow experiment on branch [`exp/ban-rerank`](https://github.com/GPOLNFT/fearlessedge/tree/exp/ban-rerank) without modifying `main` or `fearless_engine.py`:

- **Pre-registration (`53689ed`) before any 2026 extraction:** `125`-config grid tuned on `all2025` only (`417` series, `1,144` games, `1,454` perspectives); locked weights `w_meta = 200, w_repeat = 30, w_own = 90` ([EXPERIMENT_BAN_RERANK_PREREG.md](https://github.com/GPOLNFT/fearlessedge/blob/exp/ban-rerank/docs/EXPERIMENT_BAN_RERANK_PREREG.md)).
- **Single-shot `season2026` holdout (`133` series, `454` games, `474` perspectives):**
  - Raw gains over the current engine: own-team recall `37.3% -> 66.0%` (`+28.7` pts, 95% CI `[22.7, 34.7]`), Top-1 own `16.0% -> 35.0%` (`+19.0`), any-ban `65.2% -> 93.7%`, `UNTOUCHED` `43.3% -> 13.2%`, and `MY_PICK` `14.5% -> 11.9%` (`OPP_PICK` absolute share fell `14.1% -> 12.0%`).
  - **Why it was NOT accepted (`b014921`):** The pre-registered conditional left-up punish guardrail failed (`19.6% -> 32.4%`, `+12.8` pts, 95% CI `[9.4, 16.2]` vs required upper CI `< +3.0`), and the blend did not clear the statistical added-value gate over `meta_ban_freq_top3` (`+0.8` own-team, CI `[-3.1, 4.6]`) and `repeat_series_bans_top3` (`+1.3` own-team, CI `[-4.0, 6.7]`; `g >= 3` `-5.3`).
- **Decision:** Rejected by our pre-registered rule; `exp/ban-rerank` remains unmerged for auditability and the live engine stays unchanged ([EXPERIMENT_BAN_RERANK_RESULT.md](https://github.com/GPOLNFT/fearlessedge/blob/exp/ban-rerank/docs/EXPERIMENT_BAN_RERANK_RESULT.md)).
