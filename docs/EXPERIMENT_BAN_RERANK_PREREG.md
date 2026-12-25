# Pre-registration — Causal Ban Re-Ranker Shadow Experiment (Option 1)

- **Status:** LOCKED before any 2026 feature extraction / new-model evaluation.
- **Branch/worktree:** `exp/ban-rerank` (`fearlessedge-exp`), based on `main` @ `1fb3bed`.
- **Live code under test:** `main` / `fearless_engine.py` is **not modified** by this experiment.
- **Locked at (local time):** 2026-12-25T03:58:58+03:00.
- **Script:** `backend/scripts/experiment_ban_rerank.py` (this branch only).
- **Outputs:** written outside the repo (`%TEMP%/opencode/ban_rerank_exp/`), never committed.

## 1. Research question

Does an expanded ban-candidate pool plus three causal signals — opponent/meta ban
frequency, repeat-series bans and own-team pool overlap — deliver a *practically
meaningful and statistically credible* improvement over the unchanged FearlessEdge
engine on untouched Season 2026, and does the existing pinch signal add value beyond
the two strong heuristics (`meta_ban_freq_top3`, `repeat_series_bans_top3`)?

## 2. Data and causality

All 745 cached official GRID/Cloud9 Starter archives are used read-only. 2025 = 538
catalog rows; 2026 = 207 catalog rows. Feature extraction reuses the exact evaluator
causality rules:

- For series `S`, historical series in the store are strictly earlier by full ISO
  `scheduled_start` (`<`); the current series' own prior games `1..g-1` are passed only
  through `prior_games`.
- Game 1 is never evaluated; perspectives are both teams of each `g >= 2` game.
- Hard Fearless globally locked champions (picks in earlier games of the series) are
  excluded from every candidate pool.
- Cohort histories are reset at the cohort start (matching `eval_pro_series.py`).

### Cohorts

| Role | Cohort | Definition | Expected size (from evaluator) |
| :--- | :--- | :--- | :--- |
| Tuning (already used) | `all2025` | 2025 rows only, 2025-only causal history | 538 rows → 417 evaluated series, 1,144 games, 1,454 perspectives (727 distinct games), 620 perspectives `g>=3` (310 games) |
| **Primary holdout** | `season2026` | 2026 rows only, 2026-only causal history (zero prior history at start of 2026) | 207 rows → 133 evaluated series, 454 games, 474 perspectives (237 distinct games), 208 perspectives `g>=3` (104 games) |
| Secondary control (diagnostic only) | `prodlike2026` | all 2025+2026 history, evaluate only 2026 rows | reported as secondary; not used for the accept/reject decision |

Prior public reports already contain the old engine and baseline results for 2026
(soft leakage of heuristic numbers). **No 2026 feature record or new-model output was
extracted/evaluated before this lock.** 2026 is a single-shot holdout for the locked
configuration below.

## 3. Signals and scoring (fixed)

For each perspective, the expanded candidate set is the union of:

1. **Old candidates:** every available opponent role-pool entry in `avail[:4]`
   (same construction as `simulate_fearless_draft`), with its existing `pinch_score`
   (max across duplicate role entries; append-order tie break).
2. **Meta candidates:** top `K_META = 8` available champions by ban count in
   **strictly earlier series only** (cohort-internal prefix; not the current series'
   prior games), deterministic tie-break by champion key.
3. **Repeat candidates:** every available champion banned in **strictly earlier games
   of the same series** (both teams).

Per-candidate signals:

- `pinch` = old engine pinch score for old candidates, `0.0` for candidates that only
  enter through meta/repeat expansion.
- `meta_c` = bans of the champion in strictly earlier series only (prefix).
  `meta_s = meta_c / max(prefix_ban_count)` (0 if no prior bans); in `[0, 1]`.
- `rep_c` = bans of the champion in prior games of the current series (both teams).
  `rep_s = rep_c / n_prior_games`; in `[0, 1]`.
- `own_c` = maximum `comfort_score` of the champion in my team's `AVAILABLE` pool
  entries (0 if absent).
  `own_x = max(0, own_c - 55.0) / 44.5`; in `[0, 1]`.

Combined score:

```
score = pinch + w_meta * meta_s + w_repeat * rep_s - w_own * own_x
```

Ranking key: `(-score, -pinch, old_rank or 10**9, normalized_champion_key)`.
Top-3 = first three distinct champions in that order (candidate list is already unique
per champion). `w_meta = w_repeat = w_own = 0` reproduces the unchanged engine
(evaluated 2025: identical metrics; 0 mismatches between recomputed old ranking and
`simulate_fearless_draft` Top-3).

### Pre-registered grid (all 125 combinations evaluated and reported)

- `w_meta ∈ {0, 50, 100, 150, 200}`
- `w_repeat ∈ {0, 10, 20, 30, 40}`
- `w_own ∈ {0, 30, 60, 90, 120}`

Design note: the signal definitions, constants (`K_META=8`, thresholds) and coarse
grid were chosen using 2025 only. All 125 configurations are reported; the 2025
selection is treated as optimistic and additionally checked by nested grouped CV.
Bootstrap: paired **series-cluster** bootstrap (resample 2025/2026 series clusters,
4,000 reps, fixed seed `20261225`), because both perspectives of a game share a series
and outcomes are correlated within a series.

## 4. Selection rule on 2025 (already executed; results fixed before 2026)

1. Evaluate all 125 configurations on the full 2025 cohort (1,454 perspectives).
2. Keep configurations that pass the full acceptance rule below on 2025 (paired
   cluster bootstrap with 4,000 reps).
3. Among those, choose lexicographically highest:
   `own_team Top-3 recall, Top-1 own ban, any-ban recall, -left_up_punish, -(weight sum)`.
4. If no configuration passes on 2025: no configuration is locked and 2026 is not tested.

**2025 outcome (recorded before lock):** 9 of 125 configurations pass. Locked weights:
`w_meta = 200.0, w_repeat = 30.0, w_own = 90.0`.

2025 metrics for the locked configuration (descriptive; not the holdout):
old engine → locked: any-ban `70.4% → 92.5%`, own-team `39.5% → 64.3%`
(paired diff +24.8 pts, 95% CI [21.3, 28.5]), Top-1 own `16.0% → 30.2%`
(+14.2 pts, [11.2, 17.3]), contested `93.4% → 99.1%`, `g>=3` ban `73.1% → 92.4%`,
left-up punish `19.7% → 20.5%` (+0.7 pts, [-1.3, 2.8]), MY_PICK share `14.3% → 9.8%`.
Versus 2025 strong baselines: meta-ban own-team `59.3%`, own Top-1 `24.3%`;
repeat-series own-team `64.2%`, own Top-1 `27.7%`. Locked model beats meta-ban
significantly on own-team recall (+5.0 pts, [2.1, 7.9]); versus repeat-series it is
statistically tied on own-team recall (+0.1 pts, [-3.8, 3.8]) with lower MY_PICK and
lower left-up punish.

Nested 5-fold grouped-by-series CV (chronological round-robin folds; point-estimate
gate for speed, disclosed as such): pooled held-out own-team `66.7%`, Top-1 own
`32.4%`, any-ban `94.2%`, left-up punish `22.9%`. Folds mostly picked
`w_repeat = 40` configurations, which the full CI guardrail rejected on 2025;
this is reported as selection-optimism / instability evidence.

## 5. Acceptance rule (applied once to the primary holdout `season2026`)

All differences are `new − comparator`, computed on the same perspectives with paired
series-cluster bootstrap (4,000 reps, seed `20261225`).

**Core checks (all must pass):**

1. Own-team Top-3 ban recall: `new − old >= +10.0 pts` AND paired 95% CI lower > 0.
2. Top-1 own ban: `new − old >= +5.0 pts` AND paired 95% CI lower > 0.
3. Guardrail left-up punish: paired 95% CI **upper** bound of `new − old` < `+3.0 pts`.
4. Any-ban recall: `new >= old` (point estimate).
5. `g>=3` any-ban recall: `new >= old` (point estimate).
6. Mechanism check: MY_PICK share `new < old` (point estimate).

**Baseline added value (against `meta_ban_freq_top3` OR `repeat_series_bans_top3`):**

- own-team recall significantly superior (paired CI lower > 0), **OR**
- own-team recall non-inferior (paired CI lower > `-3.0 pts`) **AND** at least one of:
  Top-1 own ban significantly superior (CI lower > 0), MY_PICK share significantly
  lower (CI upper < 0), left-up punish significantly lower (CI upper < 0).

**Structural checks:** new Top-3 contains no globally locked champion; always three
distinct champions when ≥3 candidates exist; deterministic ranking; role-collapse
calibration mechanics remain unchanged (offline script does not touch them).

**Decision:** accepted on `season2026` = eligible for a separate engine promotion
change (with tests, UI reasons, docs); rejected = keep `1fb3bed` and report the
negative result honestly.

## 6. What will be reported

- All 125 2025 configurations (including failures), the locked selection, nested CV.
- Primary 2026 (`season2026`): old engine, locked model, 3 baselines, paired diffs and
  CIs for all key metrics (any-ban, own-team, Top-1 own, contested, `g>=3`, all
  dispositions, left-up punish, MY_PICK), acceptance checks pass/fail.
- Secondary `prodlike2026` results labelled diagnostic.
- Any deviation from this document (target: none).
