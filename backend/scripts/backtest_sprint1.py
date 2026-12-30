"""
Strict causal backtest for Sprint 1 Adaptive Draft Intelligence.

Evaluates both BAN and PICK recommendations across cached official GRID archives:
- all2025 (417 evaluated series / 1,454 causal perspectives)
- season2026 (133 evaluated series / 474 causal perspectives; disclosed as 2nd-look validation)
- target (88 evaluated series / 338 causal perspectives)

Zero future leakage:
- Series sorted by full ISO scheduled_start.
- Causal store contains only series strictly earlier than S.scheduled_start.
- Game 1 skipped; Games g >= 2 evaluated at draft step 0 (before bans/picks).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Sequence, Set, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.adaptive_draft import (
    CausalMetaStats,
    compute_causal_meta_stats,
    compute_series_repeat_bans,
    rank_adaptive_bans,
    rank_adaptive_picks,
)
from app.draft_rules import normalize_champ_key
from app.fearless_engine import (
    FearlessDataStore,
    _build_team_pools,
    simulate_fearless_draft,
)
from app.models import CompAnalysis, FearlessSimulationRequest, ParsedSeries, Role
from scripts.eval_pro_series import (
    CACHE_DIR,
    fetch_catalog_rows,
    load_or_download_series,
    select_cohort_rows,
)


def _ndcg_at_k(ranked_keys: Sequence[str], relevant: Set[str], k: int = 3) -> float:
    """Compute binary-relevance NDCG@k."""
    if not relevant:
        return 0.0
    dcg = 0.0
    for idx, ck in enumerate(ranked_keys[:k]):
        if ck in relevant:
            dcg += 1.0 / math.log2(idx + 2)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0


def _wilson_ci(hits: int, total: int, z: float = 1.96) -> Tuple[float, float]:
    if total <= 0:
        return 0.0, 0.0
    p = hits / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return round(max(0.0, center - half) * 100.0, 1), round(min(1.0, center + half) * 100.0, 1)


def _load_cohort_series(cohort: str) -> List[ParsedSeries]:
    rows = fetch_catalog_rows(CACHE_DIR)
    if cohort == "all2025":
        selected = [r for r in rows if (r.get("scheduled_start") or "").startswith("2025")]
    else:
        selected = select_cohort_rows(rows, cohort=cohort, max_series=0)
    parsed: List[ParsedSeries] = []
    for row in selected:
        ps = load_or_download_series(row, CACHE_DIR)
        if ps is not None:
            parsed.append(ps)
    parsed.sort(key=lambda s: (getattr(s, "scheduled_start", "") or s.date or "", s.series_id))
    return parsed


def _build_champ_display_map(series_list: Sequence[ParsedSeries]) -> Dict[str, str]:
    names: Dict[str, str] = {}
    for s in series_list:
        for g in s.games:
            for b in g.blue_bans + g.red_bans:
                ck = normalize_champ_key(b)
                if ck and ck not in names:
                    names[ck] = b
            for p in g.blue_picks + g.red_picks:
                ck = normalize_champ_key(p.champion)
                if ck and ck not in names:
                    names[ck] = p.champion
    return names


def evaluate_sprint1_cohort(series_list: Sequence[ParsedSeries]) -> Dict[str, Any]:
    """Evaluate Old Engine, Baselines, No-Pinch Adaptive, and Full Adaptive."""
    ordered = sorted(
        series_list,
        key=lambda s: (getattr(s, "scheduled_start", "") or s.date or "", s.series_id),
    )
    champ_display = _build_champ_display_map(ordered)

    # Precompute strictly-earlier prefix stores grouped by timestamp
    methods = ("old_engine", "meta_ban", "repeat_ban", "adaptive_no_pinch", "adaptive_full")
    stats: Dict[str, Counter[str]] = {m: Counter() for m in methods}
    ndcg_sums: Dict[str, float] = {m: 0.0 for m in methods}
    prec3_sums: Dict[str, float] = {m: 0.0 for m in methods}
    pick_stats: Dict[str, Counter[str]] = {
        m: Counter() for m in ("old_pick", "opp_raw_pick", "adaptive_pick")
    }
    pick_ndcg_sums: Dict[str, float] = {
        m: 0.0 for m in ("old_pick", "opp_raw_pick", "adaptive_pick")
    }

    store = FearlessDataStore("live")
    # Group by timestamp so equal-timestamp series never leak into each other
    idx = 0
    n_persp = 0
    n_g2 = 0
    n_g3 = 0
    n_g45 = 0
    eval_series = 0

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
            has_eval_game = False

            for game in sorted(series.games, key=lambda g: g.game_number):
                gnum = game.game_number
                if gnum < 2:
                    continue
                has_eval_game = True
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
                        series.blue_team_id,
                        series.red_team_id,
                        "BLUE",
                        game.blue_bans,
                        game.red_bans,
                        game.blue_picks,
                        game.red_picks,
                    ),
                    (
                        series.red_team_id,
                        series.blue_team_id,
                        "RED",
                        game.red_bans,
                        game.blue_bans,
                        game.red_picks,
                        game.blue_picks,
                    ),
                ):
                    n_persp += 1
                    if gnum == 2:
                        n_g2 += 1
                    elif gnum == 3:
                        n_g3 += 1
                    else:
                        n_g45 += 1

                    req = FearlessSimulationRequest(
                        data_mode="live",
                        series_format=series_format,
                        fearless_mode="hard",
                        current_game_number=gnum,
                        my_team_id=my_id,
                        opponent_team_id=opp_id,
                        my_side_current_game=my_side,  # type: ignore[arg-type]
                        prior_games=prior_games,
                        current_bans=[],
                        current_blue_picks=[],
                        current_red_picks=[],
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
                    actual_opp_bans = {normalize_champ_key(b) for b in opp_bans if b}
                    actual_my_picks = {normalize_champ_key(p.champion) for p in my_picks if p.champion}
                    actual_opp_picks = {normalize_champ_key(p.champion) for p in opp_picks if p.champion}
                    actual_contested = actual_all_bans | actual_my_picks | actual_opp_picks

                    # 1. Old engine top-5
                    old_keys: List[str] = []
                    for r in sim.ban_recommendations:
                        ck = normalize_champ_key(r.champion)
                        if ck not in old_keys:
                            old_keys.append(ck)

                    # 2. Causal Meta Ban baseline (includes prior games in series like eval_pro_series)
                    combined_meta = Counter(meta_stats.ban_counts)
                    for ck_r, cnt_r in repeat_counts.items():
                        combined_meta[ck_r] += cnt_r
                    meta_keys = [
                        ck
                        for ck, _ in sorted(
                            ((k, v) for k, v in combined_meta.items() if k not in locked_keys and v > 0),
                            key=lambda x: (-x[1], x[0]),
                        )[:5]
                    ]

                    # 3. Repeat-series baseline
                    rep_keys = [
                        ck
                        for ck, _ in sorted(
                            ((k, v) for k, v in repeat_counts.items() if k not in locked_keys and v > 0),
                            key=lambda x: (-x[1], x[0]),
                        )[:5]
                    ]
                    for mk in meta_keys:
                        if len(rep_keys) >= 5:
                            break
                        if mk not in rep_keys:
                            rep_keys.append(mk)

                    # 4. Adaptive No-Pinch ablation (w_pinch = 0)
                    no_pinch_cands = rank_adaptive_bans(
                        opponent_pools=opp_pools,
                        opp_filled_roles=set(),
                        my_available_by_champ=my_avail_by_champ,
                        meta_stats=meta_stats,
                        repeat_ban_counts=repeat_counts,
                        n_prior_series_games=n_prior,
                        unavailable_keys=locked_keys,
                        champ_display_names=champ_display,
                        series_format=series_format,
                        fearless_mode="hard",
                        current_game_number=gnum,
                        weights={"w_pinch": 0.0, "w_meta": 160.0, "w_repeat": 35.0, "w_own": 55.0, "w_flex": 8.0},
                    )
                    no_pinch_keys = [normalize_champ_key(c.champion) for c in no_pinch_cands[:5]]

                    # 5. Full Adaptive Ban Engine (Pinch + Meta + Repeat + Flex + Own-Pool Cost)
                    full_cands = rank_adaptive_bans(
                        opponent_pools=opp_pools,
                        opp_filled_roles=set(),
                        my_available_by_champ=my_avail_by_champ,
                        meta_stats=meta_stats,
                        repeat_ban_counts=repeat_counts,
                        n_prior_series_games=n_prior,
                        unavailable_keys=locked_keys,
                        champ_display_names=champ_display,
                        series_format=series_format,
                        fearless_mode="hard",
                        current_game_number=gnum,
                    )
                    full_keys = [normalize_champ_key(c.champion) for c in full_cands[:5]]

                    for mname, mkeys in (
                        ("old_engine", old_keys),
                        ("meta_ban", meta_keys),
                        ("repeat_ban", rep_keys),
                        ("adaptive_no_pinch", no_pinch_keys),
                        ("adaptive_full", full_keys),
                    ):
                        top1 = mkeys[:1]
                        top3 = mkeys[:3]
                        top5 = mkeys[:5]
                        st = stats[mname]
                        if any(k in actual_all_bans for k in top1):
                            st["top1_any"] += 1
                        if any(k in actual_all_bans for k in top3):
                            st["top3_any"] += 1
                        if any(k in actual_all_bans for k in top5):
                            st["top5_any"] += 1
                        if any(k in actual_my_bans for k in top1):
                            st["top1_own"] += 1
                        if any(k in actual_my_bans for k in top3):
                            st["top3_own"] += 1
                        if any(k in actual_contested for k in top3):
                            st["top3_contested"] += 1

                        if gnum == 2 and any(k in actual_all_bans for k in top3):
                            st["g2_any"] += 1
                        elif gnum == 3 and any(k in actual_all_bans for k in top3):
                            st["g3_any"] += 1
                        elif gnum >= 4 and any(k in actual_all_bans for k in top3):
                            st["g45_any"] += 1

                        ndcg_sums[mname] += _ndcg_at_k(top3, actual_all_bans, 3)
                        hits_in_3 = sum(1 for k in top3 if k in actual_all_bans)
                        prec3_sums[mname] += (hits_in_3 / len(top3)) if top3 else 0.0

                        for k in top3:
                            st["slots"] += 1
                            if k in actual_my_picks:
                                st["my_pick"] += 1
                            elif k in actual_opp_picks:
                                st["opp_pick"] += 1
                            elif k not in actual_all_bans:
                                st["untouched"] += 1

                    # Pick Recommendation Evaluation (own-team picks at step 0)
                    empty_comp = CompAnalysis(
                        picks_count=0, ad_count=0, ap_count=0, mixed_count=0,
                        engage_score=0, frontline_score=0, waveclear_score=0,
                        early_score=0, scaling_score=0,
                    )
                    # Old engine pick ranking (comfort-only)
                    old_pick_list: List[Tuple[float, str]] = []
                    for mp in my_pools:
                        for c in [x for x in mp.champions if x.status == "AVAILABLE"][:3]:
                            old_pick_list.append((c.comfort_score + (6.0 if c.blind_safe else 0.0), normalize_champ_key(c.champion)))
                    old_pick_list.sort(key=lambda x: (-x[0], x[1]))
                    old_pick_keys: List[str] = []
                    for _, ck in old_pick_list:
                        if ck not in old_pick_keys:
                            old_pick_keys.append(ck)

                    # Raw pick frequency baseline
                    raw_pick_counts: Counter[str] = Counter()
                    for mp in my_pools:
                        for c in mp.champions:
                            if c.status == "AVAILABLE":
                                raw_pick_counts[normalize_champ_key(c.champion)] += c.games
                    raw_pick_keys = [ck for ck, _ in sorted(raw_pick_counts.items(), key=lambda x: (-x[1], x[0]))[:5]]

                    # Adaptive pick ranker
                    adap_picks = rank_adaptive_picks(
                        target_pools=my_pools,
                        other_pools=opp_pools,
                        filled_roles=set(),
                        other_filled_roles=set(),
                        comp=empty_comp,
                        meta_stats=meta_stats,
                        fearless_mode="hard",
                        series_format=series_format,
                        current_game_number=gnum,
                    )
                    adap_pick_keys: List[str] = []
                    for ap in adap_picks:
                        ck = normalize_champ_key(str(ap["champion"]))
                        if ck not in adap_pick_keys:
                            adap_pick_keys.append(ck)

                    for pname, pkeys in (
                        ("old_pick", old_pick_keys),
                        ("opp_raw_pick", raw_pick_keys),
                        ("adaptive_pick", adap_pick_keys),
                    ):
                        ps = pick_stats[pname]
                        if any(k in actual_my_picks for k in pkeys[:1]):
                            ps["top1"] += 1
                        if any(k in actual_my_picks for k in pkeys[:3]):
                            ps["top3"] += 1
                        if any(k in actual_my_picks for k in pkeys[:5]):
                            ps["top5"] += 1
                        pick_ndcg_sums[pname] += _ndcg_at_k(pkeys[:3], actual_my_picks, 3)

            if has_eval_game:
                eval_series += 1

        for series in ordered[idx:end]:
            store.add_series(series)
        idx = end

    ban_table: Dict[str, Any] = {}
    for m in methods:
        st = stats[m]
        slots = max(1, st["slots"])
        ban_table[m] = {
            "top1_any_pct": round((st["top1_any"] / n_persp) * 100, 1) if n_persp else 0.0,
            "top3_any_pct": round((st["top3_any"] / n_persp) * 100, 1) if n_persp else 0.0,
            "top3_any_ci": _wilson_ci(st["top3_any"], n_persp),
            "top5_any_pct": round((st["top5_any"] / n_persp) * 100, 1) if n_persp else 0.0,
            "top1_own_pct": round((st["top1_own"] / n_persp) * 100, 1) if n_persp else 0.0,
            "top3_own_pct": round((st["top3_own"] / n_persp) * 100, 1) if n_persp else 0.0,
            "top3_own_ci": _wilson_ci(st["top3_own"], n_persp),
            "contested_pct": round((st["top3_contested"] / n_persp) * 100, 1) if n_persp else 0.0,
            "precision_at_3": round((prec3_sums[m] / n_persp) * 100, 1) if n_persp else 0.0,
            "ndcg_at_3": round(ndcg_sums[m] / n_persp, 3) if n_persp else 0.0,
            "my_pick_pct": round((st["my_pick"] / slots) * 100, 1),
            "opp_pick_pct": round((st["opp_pick"] / slots) * 100, 1),
            "untouched_pct": round((st["untouched"] / slots) * 100, 1),
            "g2_any_pct": round((st["g2_any"] / n_g2) * 100, 1) if n_g2 else 0.0,
            "g3_any_pct": round((st["g3_any"] / n_g3) * 100, 1) if n_g3 else 0.0,
            "g45_any_pct": round((st["g45_any"] / n_g45) * 100, 1) if n_g45 else 0.0,
        }

    pick_table: Dict[str, Any] = {}
    for p in ("old_pick", "opp_raw_pick", "adaptive_pick"):
        ps = pick_stats[p]
        pick_table[p] = {
            "top1_pct": round((ps["top1"] / n_persp) * 100, 1) if n_persp else 0.0,
            "top3_pct": round((ps["top3"] / n_persp) * 100, 1) if n_persp else 0.0,
            "top3_ci": _wilson_ci(ps["top3"], n_persp),
            "top5_pct": round((ps["top5"] / n_persp) * 100, 1) if n_persp else 0.0,
            "ndcg_at_3": round(pick_ndcg_sums[p] / n_persp, 3) if n_persp else 0.0,
        }

    return {
        "evaluated_series": eval_series,
        "perspectives": n_persp,
        "g2_perspectives": n_g2,
        "g3_perspectives": n_g3,
        "g45_perspectives": n_g45,
        "ban_methods": ban_table,
        "pick_methods": pick_table,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cohorts", nargs="+", default=["all2025", "season2026", "target"])
    args = parser.parse_args()

    out: Dict[str, Any] = {}
    for cohort in args.cohorts:
        series = _load_cohort_series(cohort)
        out[cohort] = evaluate_sprint1_cohort(series)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
