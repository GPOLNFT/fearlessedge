# FearlessEdge Empirical Evaluation (36 Real GRID Pro Series)

To validate FearlessEdge against real competitive League of Legends drafts without synthetic fallback or future-game leakage, we ran a strict chronological causal backtest across **36 real official series** (`58` pro games, `580` player-game records) streamed from `cloud9esports/stl-hackathon-2026-grid-starter` (`lol/series.csv`, targeting `Cloud9 Kia`, `Team Liquid Alienware`, and `FlyQuest` playoff, bracket, and baseline series).

Reproduce locally:
```bash
cd backend
.\.venv\Scripts\python.exe scripts\eval_pro_series.py --max-series 36
```

---

## 1. Strict Causal Protocol (Zero Future Leakage)
1. Series are sorted strictly by scheduled date (`S_1 <= S_2 <= ... <= S_36`).
2. When evaluating game `g` (`g >= 2`) of series `S_k`, the `FearlessDataStore` **only** contains series played on or before `S_k.date` (excluding `S_k` itself), and `prior_games` contains only games `1..(g-1)` of `S_k`.
3. `simulate_fearless_draft` and `generate_scouting_dossier` run at draft step `0` (before any bans or picks in game `g`) under Hard Fearless rules.
4. No synthetic fallback data is ever injected; series without prior historical team observations in the causal window are skipped rather than guessed.

---

## 2. Headline Empirical Scoreboard

| Metric | Observed Result | Random Baseline | Sample Scope |
| :--- | :--- | :--- | :--- |
| **Parser & Metadata Integrity** | `36/36` series, `58` games, `580` player rows, **`0` failures**, **`0` missing champions** (after adding `Riven` caught by this audit; `159` entries) | N/A | All `36` real `.jsonl.zst` archives |
| **Top-3 Ban Target Recall** (at least 1 of Top-3 banned in actual game) | **`69.2%`** (`18 / 26` perspectives) | `19.4%` (`3.57x` lift) | `26` causal `g >= 2` perspectives |
| **Top-3 Contested Priority** (at least 1 of Top-3 banned or picked in game) | **`96.2%`** (`25 / 26` perspectives) | `36.2%` (`2.66x` lift) | `26` causal `g >= 2` perspectives |
| **Deep Fearless Pressure (`g >= 3`)** | **`50.0%`** exact ban hit, **`100.0%`** (`8 / 8`) contested | `19.4%` / `36.2%` | `8` causal `g >= 3` perspectives |
| **Role Collapse Calibration (`g >= 3`)** | `CRITICAL/HIGH`: **`80.0%`** (`20 / 25`) off-comfort vs `MODERATE/LOW`: **`73.3%`** (`11 / 15`) off-comfort | N/A | `40` role-game pairs on `g >= 3` |

---

## 3. Public Hits & Misses Log

Publishing both successful recommendations and misses openly:

### Verified Hits (Top-3 Ban Targets Matched Actual Draft Bans)
| Series ID | Game | Matchup | FearlessEdge Top-3 Targets | Actual Bans Matched |
| :--- | :--- | :--- | :--- | :--- |
| `2754509` | `G2` | Cloud9 Kia vs FlyQuest (Blue perspective) | `Neeko`, `Ashe`, `Ivern` | `Ashe`, `Ivern` |
| `2754509` | `G2` | Cloud9 Kia vs FlyQuest (Red perspective) | `Braum`, `Renekton`, `Aurora` | `Aurora` |
| `2754509` | `G3` | Cloud9 Kia vs FlyQuest (Red perspective) | `Aurora`, `Wukong`, `Braum` | `Aurora` |
| `2754511` | `G2` | FlyQuest vs Dignitas | `Rell`, `Ambessa`, `Cassiopeia` | `Rell`, `Ambessa` |

### Verified Misses (Top-3 Targets Were Not Banned in Actual Game)
| Series ID | Game | Matchup | FearlessEdge Top-3 Targets | Actual Bans Observed |
| :--- | :--- | :--- | :--- | :--- |
| `2754509` | `G3` | Cloud9 Kia vs FlyQuest (Blue perspective) | `Ivern`, `Ashe`, `Neeko` | `Aurora`, `Renekton`, `Varus`, `Gnar`, `Amumu`, `Skarner` |
| `2754511` | `G2` | FlyQuest vs Dignitas (opposite side) | `Rumble`, `Yone`, `Senna` | `Vi`, `Ambessa`, `Jayce`, `Rell`, `Rakan`, `Ivern` |
| `2764758` | `G2` | FlyQuest vs 100 Thieves | `Ezreal`, `Cassiopeia`, `Jhin` | `Ivern`, `Skarner`, `Kalista`, `Elise`, `Xayah`, `Aurora` |
| `2764758` | `G3` | FlyQuest vs 100 Thieves | `Ashe`, `Elise`, `Jax` | `Ivern`, `Lillia`, `Cassiopeia`, `Nocturne`, `Urgot`, `Skarner` |

---

## 4. Honest Limitations Observed in This Backtest
1. **Collapse Risk Separation Is Modest on Small Historical Windows (`80.0%` vs `73.3%`):** When a team only has `1-3` prior series in the causal store, `comfort_score >= 55.0` covers a narrow set of recent picks, so even `MODERATE/LOW` roles frequently pick champions outside that small-sample comfort set (`73.3%`). Wider multi-split history improves calibration.
2. **Draft Bans Depend on Red/Blue Meta & Patch Priority:** Misses like `2764758` (`FlyQuest vs 100 Thieves`) happen when teams pivot to meta-wide power bans (`Ivern`, `Skarner`) that an opponent has not recently shown in the causal window.
3. **Sample Size:** `26` `g >= 2` perspectives (`8` `g >= 3` perspectives) come from the `36`-series cohort; expanding to all `745` catalog series requires heavier offline mirroring and is left as reproducible script execution via `--max-series`.
