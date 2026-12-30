"""
Sprint 1.1 Independent Validation, Series-Clustered Bootstrap, Cohort Audit,
Weight Sensitivity & Pick Engine Audit.

Parses cached official GRID archives once in memory, then runs:
1. Exact reproduction of all2025, season2026, target metrics.
2. 5,000-iteration series-clustered bootstrap (95% CIs & paired differences).
3. Cohort independence, exact IDs/dates/overlaps, and non-target 2026 split.
4. Leave-one-out + candidate-expansion + +/-10/20/30% weight sensitivity.
5. Pick engine ablation (comfort vs synergy vs meta vs hard-deny) & role/sample breakdown.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.adaptive_draft import (
    DEFAULT_BAN_WEIGHTS,
    DEFAULT_PICK_WEIGHTS,
    CausalMetaStats,
    compute_causal_meta_stats,
    compute_series_repeat_bans,
    rank_adaptive_bans,
    rank_adaptive_picks,
)
from app.draft_rules import normalize_champ_key
from app.fearless_engine import FearlessDataStore, simulate_fearless_draft
from app.models import CompAnalysis, FearlessSimulationRequest, ParsedSeries, Role
from scripts.backtest_sprint1 import _build_champ_display_map, _ndcg_at_k
from scripts.eval_pro_series import (
    CACHE_DIR,
    DEFAULT_TARGET_TEAMS,
    fetch_catalog_rows,
    load_or_download_series,
)


def parse_all_catalog_once(workers: int = 8) -> Tuple[List[Dict[str, str]], Dict[str, ParsedSeries]]:
    rows = fetch_catalog_rows(CACHE_DIR)
    parsed_by_id: Dict[str, ParsedSeries] = {}

    def _load(row: Dict[str, str]) -> Tuple[str, Optional[ParsedSeries]]:
        sid = (row.get("series_id") or "").strip()
        return sid, load_or_download_series(row, CACHE_DIR)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for sid, ps in pool.map(_load, rows):
            if ps is not None:
                parsed_by_id[sid] = ps
    return rows, parsed_by_id


def series_cluster_bootstrap(
    per_series_records: Dict[str, List[Dict[str, float]]],
    n_boot: int = 5000,
    seed: int = 20261231,
) -> Dict[str, Any]:
    """
    Resample complete series with replacement (keeping all perspectives of a series together).
    Returns 95% CIs for each metric and paired differences vs baselines.
    """
    sids = sorted(per_series_records.keys())
    n_s = len(sids)
    if n_s == 0:
        return {}
    rng = random.Random(seed)

    # Pre-aggregate per-series sums for fast vectorized bootstrap
    keys = list(next(iter(per_series_records.values()))[0].keys())
    series_sums: List[Dict[str, float]] = []
    series_counts: List[int] = []
    for sid in sids:
        recs = per_series_records[sid]
        series_counts.append(len(recs))
        sdict = {k: sum(r[k] for r in recs) for k in keys}
        series_sums.append(sdict)

    # Point estimates
    total_persp = sum(series_counts)
    point: Dict[str, float] = {
        k: sum(s[k] for s in series_sums) / total_persp for k in keys
    }

    boot_vals: Dict[str, List[float]] = {k: [] for k in keys}
    for _ in range(n_boot):
        tot_p = 0
        acc = {k: 0.0 for k in keys}
        for _ in range(n_s):
            i = rng.randrange(n_s)
            tot_p += series_counts[i]
            si = series_sums[i]
            for k in keys:
                acc[k] += si[k]
        for k in keys:
            boot_vals[k].append(acc[k] / tot_p)

    ci_out: Dict[str, Any] = {}
    lo_idx = int(0.025 * n_boot)
    hi_idx = int(0.975 * n_boot) - 1
    for k in keys:
        vals = sorted(boot_vals[k])
        ci_out[k] = {
            "point": round(point[k] * 100 if "ndcg" not in k else point[k], 3 if "ndcg" in k else 1),
            "ci95": [
                round(vals[lo_idx] * 100 if "ndcg" not in k else vals[lo_idx], 3 if "ndcg" in k else 1),
                round(vals[hi_idx] * 100 if "ndcg" not in k else vals[hi_idx], 3 if "ndcg" in k else 1),
            ],
        }

    # Paired differences: adaptive_full vs repeat_ban, meta_ban, old_engine, adaptive_no_pinch
    paired_specs = [
        ("adaptive_full_vs_repeat_ban", "adaptive_full", "repeat_ban"),
        ("adaptive_full_vs_meta_ban", "adaptive_full", "meta_ban"),
        ("adaptive_full_vs_old_engine", "adaptive_full", "old_engine"),
        ("adaptive_full_vs_no_pinch", "adaptive_full", "adaptive_no_pinch"),
    ]
    paired_out: Dict[str, Any] = {}
    for label, m_a, m_b in paired_specs:
        paired_out[label] = {}
        for metric in ("top1_any", "top3_any", "top1_own", "top3_own", "ndcg3", "untouched", "my_pick"):
            ka = f"{m_a}__{metric}"
            kb = f"{m_b}__{metric}"
            diffs = sorted(a - b for a, b in zip(boot_vals[ka], boot_vals[kb]))
            p_diff = point[ka] - point[kb]
            scale = 1.0 if metric == "ndcg3" else 100.0
            dec = 3 if metric == "ndcg3" else 1
            lo = round(diffs[lo_idx] * scale, dec)
            hi = round(diffs[hi_idx] * scale, dec)
            paired_out[label][metric] = {
                "diff": round(p_diff * scale, dec),
                "ci95": [lo, hi],
                "excludes_zero": (lo > 0 and hi > 0) or (lo < 0 and hi < 0),
            }

    return {"n_series": n_s, "n_perspectives": total_persp, "n_boot": n_boot, "metrics": ci_out, "paired_diffs": paired_out}


def collect_cohort_audit(
    series_list: Sequence[ParsedSeries],
    ban_weight_variants: Optional[Dict[str, Dict[str, float]]] = None,
) -> Dict[str, Any]:
    """Run full perspective-level capture + weight sensitivity + pick role/sample audit."""
    ordered = sorted(
        series_list,
        key=lambda s: (getattr(s, "scheduled_start", "") or s.date or "", s.series_id),
    )
    champ_display = _build_champ_display_map(ordered)
    store = FearlessDataStore("live")

    per_series_records: Dict[str, List[Dict[str, float]]] = defaultdict(list)

    # Weight sensitivity accumulators
    variants = ban_weight_variants or {}
    var_stats: Dict[str, Counter[str]] = {v: Counter() for v in variants}
    var_ndcg: Dict[str, float] = {v: 0.0 for v in variants}

    # Pick ablation & role/sample breakdown
    pick_ablation_names = ("old_pick", "comfort_plus_synergy", "comfort_synergy_meta", "adaptive_pick_full")
    pick_abl_stats: Dict[str, Counter[str]] = {p: Counter() for p in pick_ablation_names}
    pick_abl_ndcg: Dict[str, float] = {p: 0.0 for p in pick_ablation_names}
    role_acc: Dict[str, Counter[str]] = {r: Counter() for r in ("TOP", "JGL", "MID", "BOT", "SUP")}
    sample_acc: Dict[str, Counter[str]] = {b: Counter() for b in ("lt3", "3to7", "ge8")}

    idx = 0
    total_persp = 0
    evaluated_sids: List[str] = []

    while idx < len(ordered):
        ts = getattr(ordered[idx], "scheduled_start", "") or ordered[idx].date or ""
        end = idx + 1
        while end < len(ordered):
            ts_end = getattr(ordered[end], "scheduled_start", "") or ordered[end].date or ""
            if ts_end != ts:
                break
            end += 1

        meta_stats: CausalMetaStats = compute_causal_meta_stats(store.series_by_id.values())

        for series in ordered[idx:end]:
            if series.blue_team_id not in store.team_names or series.red_team_id not in store.team_names:
                continue
            series_format = "Bo5" if len(series.games) >= 4 or series.format == "Bo5" else "Bo3"
            has_eval = False

            for game in sorted(series.games, key=lambda g: g.game_number):
                gnum = game.game_number
                if gnum < 2:
                    continue
                has_eval = True
                prior_games = [pg for pg in series.games if pg.game_number < gnum]
                repeat_counts, n_prior = compute_series_repeat_bans(prior_games, gnum)

                locked_keys: Set[str] = set()
                for pg in prior_games:
                    for p in pg.blue_picks + pg.red_picks:
                        ck = normalize_champ_key(p.champion)
                        if ck:
                            locked_keys.add(ck)

                for my_id, opp_id, my_side, my_bans, opp_bans, my_picks, opp_picks in (
                    (
                        series.blue_team_id, series.red_team_id, "BLUE",
                        game.blue_bans, game.red_bans, game.blue_picks, game.red_picks,
                    ),
                    (
                        series.red_team_id, series.blue_team_id, "RED",
                        game.red_bans, game.blue_bans, game.red_picks, game.blue_picks,
                    ),
                ):
                    total_persp += 1
                    req = FearlessSimulationRequest(
                        data_mode="live",
                        series_format=series_format,
                        fearless_mode="hard",
                        current_game_number=gnum,
                        my_team_id=my_id,
                        opponent_team_id=opp_id,
                        my_side_current_game=my_side,  # type: ignore[arg-type]
                        prior_games=prior_games,
                        current_bans=[], current_blue_picks=[], current_red_picks=[],
                    )
                    sim = simulate_fearless_draft(store, req)
                    opp_pools = sim.opponent_pools
                    my_pools = sim.my_pools
                    my_avail_by_champ: Dict[str, List[Tuple[Role, float, int]]] = {}
                    for mp in my_pools:
                        for c in mp.champions:
                            if c.status == "AVAILABLE":
                                my_avail_by_champ.setdefault(normalize_champ_key(c.champion), []).append(
                                    (mp.role, c.comfort_score, c.games)
                                )

                    actual_all_bans = {normalize_champ_key(b) for b in (my_bans + opp_bans) if b}
                    actual_my_bans = {normalize_champ_key(b) for b in my_bans if b}
                    actual_my_picks = {normalize_champ_key(p.champion) for p in my_picks if p.champion}
                    actual_opp_picks = {normalize_champ_key(p.champion) for p in opp_picks if p.champion}

                    # 1. Old engine top-3 (recompute pure pinch ranking without meta/repeat/own expansion)
                    old_only_cands = rank_adaptive_bans(
                        opponent_pools=opp_pools, opp_filled_roles=set(),
                        my_available_by_champ=my_avail_by_champ, meta_stats=CausalMetaStats({}, {}, 0, 0, 0),
                        repeat_ban_counts={}, n_prior_series_games=0, unavailable_keys=locked_keys,
                        champ_display_names=champ_display, series_format=series_format,
                        fearless_mode="hard", current_game_number=gnum,
                        weights={"w_pinch": 1.0, "w_meta": 0.0, "w_repeat": 0.0, "w_own": 0.0, "w_flex": 0.0},
                        k_meta=0,
                    )
                    old_keys = [normalize_champ_key(c.champion) for c in old_only_cands[:3]]

                    # 2. Meta-ban & Repeat-ban baselines
                    combined_meta = Counter(meta_stats.ban_counts)
                    for ck_r, cnt_r in repeat_counts.items():
                        combined_meta[ck_r] += cnt_r
                    meta_keys = [
                        ck for ck, _ in sorted(
                            ((k, v) for k, v in combined_meta.items() if k not in locked_keys and v > 0),
                            key=lambda x: (-x[1], x[0]),
                        )[:3]
                    ]
                    rep_keys = [
                        ck for ck, _ in sorted(
                            ((k, v) for k, v in repeat_counts.items() if k not in locked_keys and v > 0),
                            key=lambda x: (-x[1], x[0]),
                        )[:3]
                    ]
                    for mk in meta_keys:
                        if len(rep_keys) >= 3:
                            break
                        if mk not in rep_keys:
                            rep_keys.append(mk)

                    # 3. Adaptive No-Pinch & Adaptive Full
                    no_pinch_cands = rank_adaptive_bans(
                        opponent_pools=opp_pools, opp_filled_roles=set(),
                        my_available_by_champ=my_avail_by_champ, meta_stats=meta_stats,
                        repeat_ban_counts=repeat_counts, n_prior_series_games=n_prior,
                        unavailable_keys=locked_keys, champ_display_names=champ_display,
                        series_format=series_format, fearless_mode="hard", current_game_number=gnum,
                        weights={"w_pinch": 0.0, "w_meta": 160.0, "w_repeat": 35.0, "w_own": 55.0, "w_flex": 8.0},
                    )
                    no_pinch_keys = [normalize_champ_key(c.champion) for c in no_pinch_cands[:3]]
                    full_keys = [normalize_champ_key(r.champion) for r in sim.ban_recommendations[:3]]

                    rec: Dict[str, float] = {}
                    for mname, mkeys in (
                        ("old_engine", old_keys),
                        ("meta_ban", meta_keys),
                        ("repeat_ban", rep_keys),
                        ("adaptive_no_pinch", no_pinch_keys),
                        ("adaptive_full", full_keys),
                    ):
                        rec[f"{mname}__top1_any"] = 1.0 if any(k in actual_all_bans for k in mkeys[:1]) else 0.0
                        rec[f"{mname}__top3_any"] = 1.0 if any(k in actual_all_bans for k in mkeys[:3]) else 0.0
                        rec[f"{mname}__top1_own"] = 1.0 if any(k in actual_my_bans for k in mkeys[:1]) else 0.0
                        rec[f"{mname}__top3_own"] = 1.0 if any(k in actual_my_bans for k in mkeys[:3]) else 0.0
                        rec[f"{mname}__ndcg3"] = _ndcg_at_k(mkeys[:3], actual_all_bans, 3)
                        denom = max(1, len(mkeys[:3]))
                        untouched = sum(
                            1 for k in mkeys[:3]
                            if k not in actual_all_bans and k not in actual_my_picks and k not in actual_opp_picks
                        )
                        my_pk = sum(1 for k in mkeys[:3] if k in actual_my_picks)
                        rec[f"{mname}__untouched"] = untouched / denom
                        rec[f"{mname}__my_pick"] = my_pk / denom
                    per_series_records[series.series_id].append(rec)

                    # Weight sensitivity variants
                    for vname, vw in variants.items():
                        vcands = rank_adaptive_bans(
                            opponent_pools=opp_pools, opp_filled_roles=set(),
                            my_available_by_champ=my_avail_by_champ, meta_stats=meta_stats,
                            repeat_ban_counts=repeat_counts, n_prior_series_games=n_prior,
                            unavailable_keys=locked_keys, champ_display_names=champ_display,
                            series_format=series_format, fearless_mode="hard", current_game_number=gnum,
                            weights=vw,
                        )
                        vkeys = [normalize_champ_key(c.champion) for c in vcands[:3]]
                        if any(k in actual_all_bans for k in vkeys[:1]):
                            var_stats[vname]["top1_any"] += 1
                        if any(k in actual_all_bans for k in vkeys[:3]):
                            var_stats[vname]["top3_any"] += 1
                        if any(k in actual_my_bans for k in vkeys[:1]):
                            var_stats[vname]["top1_own"] += 1
                        if any(k in actual_my_bans for k in vkeys[:3]):
                            var_stats[vname]["top3_own"] += 1
                        var_ndcg[vname] += _ndcg_at_k(vkeys[:3], actual_all_bans, 3)

                    # Pick Engine Ablation + Role & Sample Size Audit
                    empty_comp = CompAnalysis(
                        picks_count=0, ad_count=0, ap_count=0, mixed_count=0,
                        engage_score=0, frontline_score=0, waveclear_score=0,
                        early_score=0, scaling_score=0,
                    )
                    pick_weight_map = {
                        "old_pick": {"w_comfort": 1.0, "w_meta": 0.0, "w_deny": 0.0, "w_synergy": 0.0, "w_downstream": 0.0},
                        "comfort_plus_synergy": {"w_comfort": 1.0, "w_meta": 0.0, "w_deny": 0.0, "w_synergy": 1.0, "w_downstream": 0.0},
                        "comfort_synergy_meta": {"w_comfort": 1.0, "w_meta": 45.0, "w_deny": 0.0, "w_synergy": 1.0, "w_downstream": 0.0},
                        "adaptive_pick_full": DEFAULT_PICK_WEIGHTS,
                    }
                    for pname, pw in pick_weight_map.items():
                        pcands = rank_adaptive_picks(
                            target_pools=my_pools, other_pools=opp_pools,
                            filled_roles=set(), other_filled_roles=set(),
                            comp=empty_comp, meta_stats=meta_stats,
                            fearless_mode="hard", series_format=series_format,
                            current_game_number=gnum, weights=pw,
                        )
                        pkeys: List[str] = []
                        for c in pcands:
                            ck = normalize_champ_key(str(c["champion"]))
                            if ck not in pkeys:
                                pkeys.append(ck)
                        if any(k in actual_my_picks for k in pkeys[:1]):
                            pick_abl_stats[pname]["top1"] += 1
                        if any(k in actual_my_picks for k in pkeys[:3]):
                            pick_abl_stats[pname]["top3"] += 1
                        if any(k in actual_my_picks for k in pkeys[:5]):
                            pick_abl_stats[pname]["top5"] += 1
                        pick_abl_ndcg[pname] += _ndcg_at_k(pkeys[:3], actual_my_picks, 3)

                    # Role-specific & sample-size pick accuracy for adaptive_pick_full
                    pool_by_role = {mp.role: mp for mp in my_pools}
                    for mp_pick in my_picks:
                        if mp_pick.role is None or not mp_pick.champion:
                            continue
                        r = mp_pick.role
                        actual_ck = normalize_champ_key(mp_pick.champion)
                        mpool = pool_by_role.get(r)
                        if mpool is None:
                            continue
                        role_top3 = [normalize_champ_key(c.champion) for c in [x for x in mpool.champions if x.status == "AVAILABLE"][:3]]
                        role_acc[r]["total"] += 1
                        if actual_ck in role_top3:
                            role_acc[r]["top3_hit"] += 1
                        if mpool.total_games_analyzed < 3:
                            sb = "lt3"
                        elif mpool.total_games_analyzed <= 7:
                            sb = "3to7"
                        else:
                            sb = "ge8"
                        sample_acc[sb]["total"] += 1
                        if actual_ck in role_top3:
                            sample_acc[sb]["top3_hit"] += 1

            if has_eval:
                evaluated_sids.append(series.series_id)

        for series in ordered[idx:end]:
            store.add_series(series)
        idx = end

    boot = series_cluster_bootstrap(per_series_records, n_boot=5000, seed=20261231)

    var_out = {
        vname: {
            "top1_any_pct": round((var_stats[vname]["top1_any"] / total_persp) * 100, 1) if total_persp else 0.0,
            "top3_any_pct": round((var_stats[vname]["top3_any"] / total_persp) * 100, 1) if total_persp else 0.0,
            "top1_own_pct": round((var_stats[vname]["top1_own"] / total_persp) * 100, 1) if total_persp else 0.0,
            "top3_own_pct": round((var_stats[vname]["top3_own"] / total_persp) * 100, 1) if total_persp else 0.0,
            "ndcg_at_3": round(var_ndcg[vname] / total_persp, 3) if total_persp else 0.0,
        }
        for vname in variants
    }

    pick_abl_out = {
        pname: {
            "top1_pct": round((pick_abl_stats[pname]["top1"] / total_persp) * 100, 1) if total_persp else 0.0,
            "top3_pct": round((pick_abl_stats[pname]["top3"] / total_persp) * 100, 1) if total_persp else 0.0,
            "top5_pct": round((pick_abl_stats[pname]["top5"] / total_persp) * 100, 1) if total_persp else 0.0,
            "ndcg_at_3": round(pick_abl_ndcg[pname] / total_persp, 3) if total_persp else 0.0,
        }
        for pname in pick_ablation_names
    }

    return {
        "evaluated_series_ids": evaluated_sids,
        "evaluated_series_count": len(evaluated_sids),
        "perspectives": total_persp,
        "bootstrap": boot,
        "weight_sensitivity": var_out,
        "pick_ablation": pick_abl_out,
        "pick_by_role": {
            r: {"total": role_acc[r]["total"], "top3_pct": round((role_acc[r]["top3_hit"] / max(1, role_acc[r]["total"])) * 100, 1)}
            for r in ("TOP", "JGL", "MID", "BOT", "SUP")
        },
        "pick_by_sample": {
            b: {"total": sample_acc[b]["total"], "top3_pct": round((sample_acc[b]["top3_hit"] / max(1, sample_acc[b]["total"])) * 100, 1)}
            for b in ("lt3", "3to7", "ge8")
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json-out", type=str, default=str(BACKEND_DIR / ".eval_cache" / "sprint1_1_audit.json"))
    args = parser.parse_args()

    rows, parsed_by_id = parse_all_catalog_once(workers=8)

    def _rows_for(cohort: str) -> List[Dict[str, str]]:
        if cohort == "all2025":
            return [r for r in rows if (r.get("scheduled_start") or "").startswith("2025")]
        if cohort == "season2026":
            return [r for r in rows if (r.get("scheduled_start") or "").startswith("2026")]
        if cohort == "target":
            return [r for r in rows if any(t in (r.get("teams") or "") for t in DEFAULT_TARGET_TEAMS)]
        if cohort == "nontarget2026":
            return [
                r for r in rows
                if (r.get("scheduled_start") or "").startswith("2026")
                and not any(t in (r.get("teams") or "") for t in DEFAULT_TARGET_TEAMS)
            ]
        return rows

    cohort_series: Dict[str, List[ParsedSeries]] = {}
    cohort_meta: Dict[str, Any] = {}
    for cname in ("all2025", "season2026", "target", "nontarget2026"):
        crows = _rows_for(cname)
        sids = [r["series_id"].strip() for r in crows if r["series_id"].strip() in parsed_by_id]
        dates = sorted((r.get("scheduled_start") or "") for r in crows if r.get("scheduled_start"))
        cohort_series[cname] = [parsed_by_id[sid] for sid in sids]
        cohort_meta[cname] = {
            "catalog_rows": len(crows),
            "unique_series_ids": len(set(sids)),
            "duplicate_ids": len(sids) - len(set(sids)),
            "min_date": dates[0] if dates else "",
            "max_date": dates[-1] if dates else "",
            "series_ids_set": set(sids),
        }

    overlaps = {
        "target_in_all2025": len(cohort_meta["target"]["series_ids_set"] & cohort_meta["all2025"]["series_ids_set"]),
        "target_in_season2026": len(cohort_meta["target"]["series_ids_set"] & cohort_meta["season2026"]["series_ids_set"]),
        "all2025_in_season2026": len(cohort_meta["all2025"]["series_ids_set"] & cohort_meta["season2026"]["series_ids_set"]),
    }
    for k in cohort_meta:
        cohort_meta[k].pop("series_ids_set", None)

    # Sensitivity variants: LOO + candidate expansion only + +/-10/20/30%
    variants: Dict[str, Dict[str, float]] = {
        "baseline_default": dict(DEFAULT_BAN_WEIGHTS),
        "expansion_only_no_weights": {"w_pinch": 1.0, "w_meta": 0.0, "w_repeat": 0.0, "w_own": 0.0, "w_flex": 0.0},
        "loo_no_pinch": {**DEFAULT_BAN_WEIGHTS, "w_pinch": 0.0},
        "loo_no_meta": {**DEFAULT_BAN_WEIGHTS, "w_meta": 0.0},
        "loo_no_repeat": {**DEFAULT_BAN_WEIGHTS, "w_repeat": 0.0},
        "loo_no_own": {**DEFAULT_BAN_WEIGHTS, "w_own": 0.0},
        "loo_no_flex": {**DEFAULT_BAN_WEIGHTS, "w_flex": 0.0},
    }
    for pct_label, mult in (("m10", 0.9), ("p10", 1.1), ("m20", 0.8), ("p20", 1.2), ("m30", 0.7), ("p30", 1.3)):
        for param in ("w_meta", "w_repeat", "w_own"):
            vw = dict(DEFAULT_BAN_WEIGHTS)
            vw[param] = round(DEFAULT_BAN_WEIGHTS[param] * mult, 2)
            variants[f"{param}_{pct_label}"] = vw

    results = {
        "cohort_metadata": cohort_meta,
        "overlaps": overlaps,
        "all2025": collect_cohort_audit(cohort_series["all2025"], ban_weight_variants=variants),
        "season2026": collect_cohort_audit(cohort_series["season2026"], ban_weight_variants=variants),
        "target": collect_cohort_audit(cohort_series["target"], ban_weight_variants=None),
        "nontarget2026": collect_cohort_audit(cohort_series["nontarget2026"], ban_weight_variants=None),
    }

    Path(args.json_out).write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Wrote audit to {args.json_out}")


if __name__ == "__main__":
    main()
