# Result — Causal Ban Re-Ranker Shadow Experiment (Option 1)

- **Protocol lock:** commit `53689ed` on `exp/ban-rerank` (based on `main` @ `1fb3bed`).
- **Locked configuration:** `w_meta = 200, w_repeat = 30, w_own = 90` (chosen on 2025 only).
- **Live code changed:** none. `main` / `fearless_engine.py` remain at `1fb3bed`.
- **Verdict:** **NOT ACCEPTED** by the pre-registered rule. Keep `1fb3bed` as the shipped engine.
- Raw run artifacts live outside the repo in
  `%TEMP%/opencode/ban_rerank_exp/` (`tune_2025_dryrun.json`,
  `test_2026_holdout_locked.json`, `test_2026_prodlike_locked.json`).

## 1. 2025 tuning summary (training, optimistic)

- 125 grid configurations evaluated; 9 passed the full 2025 acceptance gate.
- Locked config 2025 (1,454 perspectives / 417 series): any-ban `70.4% → 92.5%`,
  own-team `39.5% → 64.3%` (+24.8 pts, CI [21.3, 28.5]), Top-1 own `16.0% → 30.2%`
  (+14.2, [11.2, 17.3]), contested `93.4% → 99.1%`, `g>=3` `73.1% → 92.4%`,
  left-up punish `19.7% → 20.5%` (+0.7, [-1.3, 2.8]), MY_PICK `14.3% → 9.8%`.
- Nested 5-fold grouped-by-series CV (point-estimate gate): pooled held-out own-team
  `66.7%`, Top-1 own `32.4%`, any-ban `94.2%`, left-up punish `22.9%`; folds mostly
  chose `w_repeat = 40`, which the full CI guardrail rejected.

## 2. Primary holdout — `season2026` (2026-only history; 133 series / 454 games / 474 perspectives / 237 distinct games)

| Method | Any-ban | Own-team | Top-1 own | Contested | `g>=3` | Left-up punish | MY_PICK | UNTOUCHED |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Old FearlessEdge engine | `65.2%` (309/474) | `37.3%` (177/474) | `16.0%` | `92.8%` | `71.2%` (148/208) | `19.6%` | `14.5%` | `43.3%` |
| **Locked reranker** | `93.7%` (444/474) | `66.0%` (313/474) | `35.0%` | `99.8%` | `93.8%` (195/208) | `32.4%` | `11.9%` | `13.2%` |
| `meta_ban_freq_top3` | `92.0%` (436/474) | `65.2%` (309/474) | `31.4%` | `98.7%` | `90.4%` (188/208) | `27.0%` | `11.0%` | `18.8%` |
| `repeat_series_bans_top3` | `95.8%` (454/474) | `64.8%` (307/474) | `27.8%` | `99.2%` | `99.0%` (206/208) | `25.5%` | `11.1%` | `21.4%` |
| `opp_raw_pick_freq_top3` | `63.3%` (300/474) | `36.9%` (175/474) | `19.2%` | `92.2%` | `62.5%` (130/208) | `20.5%` | `14.6%` | `43.0%` |

Paired series-cluster bootstrap (4,000 reps, seed `20261225`):

| Comparison | Own-team Δ [95% CI] | Top-1 own Δ [95% CI] | Any-ban Δ [95% CI] | `g>=3` Δ [95% CI] | Left-up Δ [95% CI] |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Locked − old | **+28.7** [22.7, 34.7] | **+19.0** [13.8, 23.8] | +28.5 [23.1, 33.6] | +22.6 [14.4, 30.5] | **+12.8** [9.4, 16.2] |
| Locked − meta | +0.8 [-3.1, 4.6] | +3.6 [-0.2, 7.2] | +1.7 [-1.3, 4.8] | +3.4 [-1.0, 8.3] | +5.4 [2.1, 8.7] |
| Locked − repeat | +1.3 [-4.0, 6.7] | **+7.2** [2.2, 12.2] | -2.1 [-5.8, 1.6] | **-5.3** [-9.0, -2.4] | +6.9 [2.6, 11.3] |

Acceptance checks on `season2026`:

| Check | Result |
| :--- | :--- |
| Own-team recall ≥ old + 10 pts and CI lower > 0 | PASS (+28.7, CI [22.7, 34.7]) |
| Top-1 own ≥ old + 5 pts and CI lower > 0 | PASS (+19.0, CI [13.8, 23.8]) |
| Left-up punish CI upper < +3 pts | **FAIL** (+12.8, CI [9.4, 16.2]) |
| Any-ban ≥ old (point) | PASS (93.7 vs 65.2) |
| `g>=3` ban ≥ old (point) | PASS (93.8 vs 71.2) |
| MY_PICK share lower (point) | PASS (11.9 vs 14.5) |
| Baseline added value (meta or repeat) | **FAIL** (vs meta own CI lower -3.06 misses -3.0 non-inferiority; Top-1 own +3.6 CI includes 0; vs repeat own CI lower -4.01; Top-1 own +7.2 significant but non-inferiority fails) |

**Primary holdout: REJECTED** (core guardrail + baseline added value both fail).

## 3. Secondary diagnostic — `prodlike2026` (2025 + earlier 2026 history; 136 series / 480 perspectives / 240 games)

| Method | Any-ban | Own-team | Top-1 own | `g>=3` | Left-up punish | MY_PICK | UNTOUCHED |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Old engine | `54.4%` | `30.6%` | `10.4%` | `58.7%` | `15.0%` | `12.3%` | `52.8%` |
| Locked reranker | `86.5%` | `54.0%` | `29.2%` | `84.1%` | `17.8%` | `10.0%` | `37.4%` |
| Meta-ban | `80.8%` | `46.5%` | `30.0%` | `78.8%` | `14.4%` | `9.4%` | `46.8%` |
| Repeat-series | `95.8%` | `64.8%` | `28.1%` | `99.0%` | `25.2%` | `11.0%` | `21.7%` |

Locked − old: own-team `+23.3` [17.2, 29.4], Top-1 own `+18.8` [14.3, 23.4], any-ban
`+32.1` [26.1, 38.0], `g>=3` `+25.5` [17.8, 33.5], left-up `+2.8` [0.1, 5.45].
Core guardrail **FAIL** (upper CI 5.45 > 3.0) and baseline added value passes only
against meta-ban (own-team `+7.5` [3.3, 11.6]); it loses significantly to repeat-series
on own-team (`-10.8` [-16.4, -5.5]) and `g>=3` (`-14.9` [-20.6, -9.7]). Diagnostic only;
does not change the primary reject.

## 4. Structural checks and observations

- Structural checks (both 2026 record sets): 0 locked champions in new Top-3, all Top-3
  unique, 3 distinct champions whenever candidates exist; deterministic re-run of the
  primary test produced byte-identical JSON (SHA-256 `88F9782D...C974235`).
- Role-collapse calibration was not touched by the offline script; the shipped engine
  remains `1fb3bed`.
- Interpretation: the locked blend delivers large raw gains over the old engine and
  beats both strong baselines on own-team recall / Top-1 own **point estimates**, but
  it is statistically indistinguishable from meta/repeat heuristics on own-team recall
  (Top-1 own significantly better than repeat only), and the pre-registered left-up
  guardrail is decisively violated (`19.6% → 32.4%`). Note the conditional left-up
  metric rises partly because UNTOUCHED recommendations collapse (`43.3% → 13.2%`);
  the absolute OPP_PICK share actually falls from `14.1%` to `12.0%`. That nuance does
  not override the pre-registered rule, which was locked before 2026 extraction.
- Because 2026 has now been observed for this hypothesis, any further iteration on 2026
  would be validation, not a blind test. The clean next step is either to stop at
  `1fb3bed` (video/Devpost) or to design a new pre-registered experiment on a truly
  unseen data slice if one becomes available.
