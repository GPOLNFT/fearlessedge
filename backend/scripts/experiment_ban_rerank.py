"""
Offline shadow experiment for FearlessEdge ban reranking (Option 1).

Read-only research script that lives on the experimental branch only. It never
modifies ``fearless_engine.py``. For each causal perspective (series S, game g>=2,
my team scouting the opponent) it extracts:
  * the unchanged FearlessEdge Top-3 (via ``simulate_fearless_draft``),
  * the unchanged causal baseline Top-3 lists (meta-ban, repeat-series, opp raw pick),
  * the full old opponent top-4-per-role candidate list with old pinch scores,
  * expanded causal candidates (top-K meta bans over strictly earlier series,
    champions banned in strictly earlier games of the same series),
  * own-team available comfort for each candidate (own-pool overlap signal),
  * the actual game outcomes (bans/picks) needed for the evaluator metrics.

Feature extraction is strictly causal: for series S only series scheduled strictly
earlier are in the store/prefix counters, and repeat/meta tie-in from the same
series only uses games 1..g-1 passed through ``prior_games``.

Subcommands:
  extract  -> build a per-perspective record file for one cohort
  show2025 -> evaluate all pre-registered grid configs on the 2025 records
  test     -> evaluate ONE locked config on a holdout record file + paired bootstrap

The 2026 holdout records must only be extracted after the pre-registration file is
committed.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import eval_pro_series as ev  # noqa: E402
from app.champion_meta import CHAMPION_META  # noqa: E402
from app.draft_rules import normalize_champ_key  # noqa: E402
from app.fearless_engine import FearlessDataStore, simulate_fearless_draft  # noqa: E402
from app.models import FearlessSimulationRequest  # noqa: E402

# ---------------------------------------------------------------------------
# Pre-registered modelling constants (see docs/EXPERIMENT_BAN_RERANK_PREREG.md)
# ---------------------------------------------------------------------------
K_META = 8
OWN_COMFORT_FLOOR = 55.0
OWN_COMFORT_SPAN = 44.5
# Coarse grid locked in the pre-registration before 2026 extraction.
GRID_W_META = (0.0, 50.0, 100.0, 150.0, 200.0)
GRID_W_REPEAT = (0.0, 10.0, 20.0, 30.0, 40.0)
GRID_W_OWN = (0.0, 30.0, 60.0, 90.0, 120.0)
BOOTSTRAP_REPS = 4000
BOOTSTRAP_SEED = 20261225
N_FOLDS = 5

BASELINE_NAMES = ("opp_raw_pick_freq_top3", "meta_ban_freq_top3", "repeat_series_bans_top3")
OUTCOME_KEYS = ("all_bans", "own_bans", "opp_bans", "contested", "my_picks", "opp_picks")


def _norm_set(values: Iterable[str]) -> Set[str]:
    return {normalize_champ_key(v) for v in values if v and normalize_champ_key(v)}


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------
def _cohort_plan(cohort: str) -> Tuple[str, Optional[str]]:
    """Return (history_scope, eval_year_filter)."""
    if cohort == "all2025":
        return "2025", "2025"
    if cohort == "season2026":
        return "2026", "2026"
    if cohort == "prodlike2026":
        return "all", "2026"
    raise ValueError(f"Unknown cohort: {cohort}")


def load_series_for_cohort(cohort: str, cache_dir: Path, workers: int = 8) -> List[Any]:
    history_scope, _ = _cohort_plan(cohort)
    rows = ev.fetch_catalog_rows(cache_dir)
    rows = [r for r in rows if (r.get("series_id") or "").strip()]
    if history_scope == "2025":
        rows = [r for r in rows if (r.get("scheduled_start") or "").startswith("2025")]
    elif history_scope == "2026":
        rows = [r for r in rows if (r.get("scheduled_start") or "").startswith("2026")]
    else:
        rows = [r for r in rows if (r.get("scheduled_start") or "").startswith(("2025", "2026"))]

    def loader(row: Dict[str, str]) -> Any:
        return ev.load_or_download_series(row, cache_dir=cache_dir)

    if workers > 1 and len(rows) > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            parsed = list(pool.map(loader, rows))
    else:
        parsed = [loader(r) for r in rows]
    return [p for p in parsed if p is not None and p.games]


def _old_entries_from_pools(opponent_pools: Sequence[Any]) -> List[Tuple[str, float, int]]:
    """Reproduce the old engine's ban_recs ordering from returned opponent pools.

    Returns list of (normalized_key, pinch_score, append_index) in append order.
    """
    out: List[Tuple[str, float, int]] = []
    idx = 0
    for opp_pool in opponent_pools:
        avail = [c for c in opp_pool.champions if c.status == "AVAILABLE"]
        if not avail:
            continue
        total_avail_comfort = sum(c.comfort_score for c in avail)
        mult = 1.45 if opp_pool.remaining_comfort_champions <= 3 else (
            1.2 if opp_pool.remaining_comfort_champions <= 5 else 1.0
        )
        for entry in avail[:4]:
            share_removed = (
                (entry.comfort_score / total_avail_comfort) * 100.0
                if total_avail_comfort > 0
                else 0.0
            )
            pinch = round((entry.comfort_score * 0.6 + share_removed * 0.8) * mult, 1)
            out.append((normalize_champ_key(entry.champion), pinch, idx))
            idx += 1
    return out


def _unique_old_ranking(entries: Sequence[Tuple[str, float, int]]) -> List[Tuple[str, float, int]]:
    """Collapse flexible duplicates the way evaluator dedupe sees them.

    For each champion keep the entry with the highest pinch; tie -> earliest append.
    Returns (key, pinch, first_append_index) sorted by (-pinch, append_index).
    """
    best: Dict[str, Tuple[float, int]] = {}
    for key, pinch, idx in entries:
        prev = best.get(key)
        if prev is None or pinch > prev[0] or (pinch == prev[0] and idx < prev[1]):
            best[key] = (pinch, idx)
    ranked = sorted(((k, p, i) for k, (p, i) in best.items()), key=lambda t: (-t[1], t[2]))
    return ranked


def _eval_top3_from_sim(sim_any: Any) -> List[str]:
    top3: List[str] = []
    for rec in sim_any.ban_recommendations:
        key = normalize_champ_key(rec.champion)
        if key and key not in top3:
            top3.append(key)
        if len(top3) == 3:
            break
    return top3


def extract_records(cohort: str, cache_dir: Path, workers: int = 8) -> Dict[str, Any]:
    t0 = time.time()
    _, eval_year = _cohort_plan(cohort)
    ordered = sorted(load_series_for_cohort(cohort, cache_dir, workers), key=lambda s: (s.date or "", s.series_id))

    # Line up series_id -> catalog row stage/event is not needed; records keep ParsedSeries ids.
    prefix_idx = 0
    prefix_ban_counts: Counter = Counter()
    prefix_games = 0
    records: List[Dict[str, Any]] = []
    skipped_no_prior = 0
    skipped_no_g2 = 0
    skipped_unknown_team = 0
    old_mismatch = 0
    extracted_series = 0
    sim_failures: List[str] = []
    all_meta_keys = {normalize_champ_key(k) for k in CHAMPION_META}

    for idx, series in enumerate(ordered):
        s_date = series.date or ""
        while prefix_idx < idx and (ordered[prefix_idx].date or "") < s_date:
            prev = ordered[prefix_idx]
            for g in prev.games:
                prefix_games += 1
                for b in g.blue_bans + g.red_bans:
                    if b:
                        prefix_ban_counts[normalize_champ_key(b)] += 1
            prefix_idx += 1

        # Only evaluate series in the eval year (prodlike2026 evaluates 2026 with 2025 history).
        if eval_year and not s_date.startswith(eval_year):
            continue

        prior_series = ordered[:prefix_idx]
        if not prior_series:
            skipped_no_prior += 1
            continue
        games_sorted = sorted(series.games, key=lambda g: g.game_number)
        if not any(g.game_number >= 2 for g in games_sorted):
            skipped_no_g2 += 1
            continue

        store = FearlessDataStore("live")
        for ps in prior_series:
            store.add_series(ps)
        if series.blue_team_id not in store.team_names or series.red_team_id not in store.team_names:
            skipped_unknown_team += 1
            continue

        series_format = "Bo5" if len(series.games) >= 4 or series.format == "Bo5" else "Bo3"
        extracted_series += 1
        meta_max = max(prefix_ban_counts.values()) if prefix_ban_counts else 0

        for game in games_sorted:
            gnum = game.game_number
            if gnum < 2:
                continue
            prior_games = [pg for pg in games_sorted if pg.game_number < gnum]
            locked = _norm_set(
                p.champion for pg in prior_games for p in (pg.blue_picks + pg.red_picks) if p.champion
            )
            repeat_ban_counts: Counter = Counter()
            for pg in prior_games:
                for b in pg.blue_bans + pg.red_bans:
                    if b:
                        repeat_ban_counts[normalize_champ_key(b)] += 1
            n_prior_games = len(prior_games)

            # Baselines that do not depend on perspective except opp raw pick.
            meta_counts_with_current = prefix_ban_counts.copy()
            for pg in prior_games:
                for b in pg.blue_bans + pg.red_bans:
                    if b:
                        meta_counts_with_current[normalize_champ_key(b)] += 1
            meta_top3 = ev._top_k(meta_counts_with_current, 3, locked)
            repeat_top3 = ev._top_k(repeat_ban_counts, 3, locked)
            if len(repeat_top3) < 3:
                fill = [c for c in meta_top3 if c not in repeat_top3]
                repeat_top3 = (repeat_top3 + fill)[:3]

            perspectives = (
                (series.blue_team_id, series.red_team_id, "BLUE", game.red_picks, game.red_bans, game.blue_bans, game.blue_picks),
                (series.red_team_id, series.blue_team_id, "RED", game.blue_picks, game.blue_bans, game.red_bans, game.red_picks),
            )
            for my_id, opp_id, my_side, opp_picks, opp_bans, my_bans, my_picks in perspectives:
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
                try:
                    sim = simulate_fearless_draft(store, req)
                except Exception as exc:  # pragma: no cover
                    sim_failures.append(f"{series.series_id} g{gnum} {my_side}: {exc}")
                    continue

                old_top3 = _eval_top3_from_sim(sim)

                # ---- recompute the old candidate list from returned pools ----
                old_entries = _old_entries_from_pools(sim.opponent_pools)
                old_unique = _unique_old_ranking(old_entries)
                old_full_top3 = [k for k, _, _ in old_unique[:3]]
                if old_full_top3 != old_top3:
                    # Same order except when evaluator truncated top6 before dedupe.
                    if old_top3 != old_full_top3[: len(old_top3)] or len(old_top3) == 3:
                        old_mismatch += 1

                # ---- own-team available comfort ----
                my_comfort: Dict[str, float] = {}
                for mp in sim.my_pools:
                    for c in mp.champions:
                        if c.status != "AVAILABLE":
                            continue
                        ck = normalize_champ_key(c.champion)
                        if ck and c.comfort_score > my_comfort.get(ck, -1.0):
                            my_comfort[ck] = c.comfort_score

                # ---- perspective-scoped baselines ----
                opp_pick_counts: Counter = Counter()
                for ps in prior_series:
                    for pg in ps.games:
                        picks = pg.blue_picks if pg.blue_team_id == opp_id else pg.red_picks
                        for p in picks:
                            if p.champion:
                                opp_pick_counts[normalize_champ_key(p.champion)] += 1
                for pg in prior_games:
                    picks = pg.blue_picks if pg.blue_team_id == opp_id else pg.red_picks
                    for p in picks:
                        if p.champion:
                            opp_pick_counts[normalize_champ_key(p.champion)] += 1
                opp_raw_top3 = ev._top_k(opp_pick_counts, 3, locked)

                # ---- expanded candidate pool ----
                # key -> feature dict
                cand: Dict[str, Dict[str, Any]] = {}
                for rank, (key, pinch, append_idx) in enumerate(old_unique):
                    cand[key] = {
                        "k": key,
                        "pinch": pinch,
                        "old_rank": rank,
                        "meta_c": int(prefix_ban_counts.get(key, 0)),
                        "rep_c": int(repeat_ban_counts.get(key, 0)),
                    }
                # top-K meta candidates over strictly earlier series only
                meta_available = sorted(
                    (
                        (count, key)
                        for key, count in prefix_ban_counts.items()
                        if count > 0 and key not in locked and key in all_meta_keys
                    ),
                    key=lambda item: (-item[0], item[1]),
                )[:K_META]
                for count, key in meta_available:
                    if key not in cand:
                        cand[key] = {
                            "k": key,
                            "pinch": 0.0,
                            "old_rank": None,
                            "meta_c": int(count),
                            "rep_c": int(repeat_ban_counts.get(key, 0)),
                        }
                # all repeat-series candidates (prior games of this series only)
                for key, count in sorted(repeat_ban_counts.items()):
                    if count <= 0 or key in locked or key in cand:
                        continue
                    cand[key] = {
                        "k": key,
                        "pinch": 0.0,
                        "old_rank": None,
                        "meta_c": int(prefix_ban_counts.get(key, 0)),
                        "rep_c": int(count),
                    }

                candidates: List[Dict[str, Any]] = []
                for key, data in cand.items():
                    if key not in all_meta_keys:
                        # Unknown champion: keep out of the model candidate pool.
                        continue
                    own_comfort = round(my_comfort.get(key, 0.0), 2)
                    own_conflict = max(0.0, own_comfort - OWN_COMFORT_FLOOR) / OWN_COMFORT_SPAN
                    meta_c = data["meta_c"]
                    candidates.append(
                        {
                            "k": key,
                            "pinch": data["pinch"],
                            "old_rank": data["old_rank"],
                            "meta_c": meta_c,
                            "meta_s": round(meta_c / meta_max, 6) if meta_max > 0 else 0.0,
                            "rep_c": data["rep_c"],
                            "rep_s": round(data["rep_c"] / n_prior_games, 6) if n_prior_games > 0 else 0.0,
                            "own_c": own_comfort,
                            "own_x": round(own_conflict, 6),
                        }
                    )

                # ---- outcomes ----
                all_bans = _norm_set(b for b in (my_bans + opp_bans) if b)
                own_bans_norm = _norm_set(b for b in my_bans if b)
                opp_bans_norm = _norm_set(b for b in opp_bans if b)
                my_picks_norm = _norm_set(p.champion for p in my_picks if p.champion)
                opp_picks_norm = _norm_set(p.champion for p in opp_picks if p.champion)
                records.append(
                    {
                        "series_id": series.series_id,
                        "date": s_date,
                        "game": gnum,
                        "perspective": my_side,
                        "my_id": my_id,
                        "opp_id": opp_id,
                        "g3": gnum >= 3,
                        "old_top3": old_top3,
                        "old_full_top3": old_full_top3,
                        "baselines": {
                            "opp_raw_pick_freq_top3": opp_raw_top3,
                            "meta_ban_freq_top3": meta_top3,
                            "repeat_series_bans_top3": repeat_top3,
                        },
                        "candidates": candidates,
                        "outcomes": {
                            "all_bans": sorted(all_bans),
                            "own_bans": sorted(own_bans_norm),
                            "opp_bans": sorted(opp_bans_norm),
                            "contested": sorted(all_bans | my_picks_norm | opp_picks_norm),
                            "my_picks": sorted(my_picks_norm),
                            "opp_picks": sorted(opp_picks_norm),
                        },
                        "n_prior_games": n_prior_games,
                        "n_prior_series": prefix_idx,
                        "locked": sorted(locked),
                        "total_locked_count": sim.total_locked_count,
                    }
                )

    meta = {
        "cohort": cohort,
        "history_scope": _cohort_plan(cohort)[0],
        "eval_year": eval_year,
        "ordered_series": len(ordered),
        "evaluated_series": extracted_series,
        "perspectives": len(records),
        "distinct_games": len({(r["series_id"], r["game"]) for r in records}),
        "g3_perspectives": sum(1 for r in records if r["g3"]),
        "g3_distinct_games": len({(r["series_id"], r["game"]) for r in records if r["g3"]}),
        "old_top3_mismatch_from_full": old_mismatch,
        "skipped_no_prior": skipped_no_prior,
        "skipped_no_g2": skipped_no_g2,
        "skipped_unknown_team": skipped_unknown_team,
        "sim_failures": sim_failures[:10],
        "sim_failure_count": len(sim_failures),
        "prefix_games_final": prefix_games,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    return {"meta": meta, "records": records}


# ---------------------------------------------------------------------------
# Scoring and metrics
# ---------------------------------------------------------------------------
def rank_candidates(
    candidates: Sequence[Dict[str, Any]],
    w_meta: float,
    w_repeat: float,
    w_own: float,
) -> List[str]:
    scored = []
    for c in candidates:
        score = (
            float(c["pinch"])
            + w_meta * float(c["meta_s"])
            + w_repeat * float(c["rep_s"])
            - w_own * float(c["own_x"])
        )
        old_rank = c["old_rank"]
        scored.append(
            (
                -score,
                -float(c["pinch"]),
                old_rank if old_rank is not None else 10**9,
                c["k"],
            )
        )
    scored.sort()
    return [item[3] for item in scored[:3]]


def top3_for_method(rec: Dict[str, Any], method: str, weights: Optional[Tuple[float, float, float]] = None) -> List[str]:
    if method == "old":
        return list(rec["old_top3"])
    if method in BASELINE_NAMES:
        return list(rec["baselines"][method])
    if method == "new":
        assert weights is not None
        return rank_candidates(rec["candidates"], *weights)
    raise ValueError(method)


def _disposition(champ: str, out: Dict[str, Set[str]]) -> str:
    if champ in out["own_bans"]:
        return "MY_BAN"
    if champ in out["opp_bans"]:
        return "OPP_BAN"
    if champ in out["my_picks"]:
        return "MY_PICK"
    if champ in out["opp_picks"]:
        return "OPP_PICK"
    return "UNTOUCHED"


def _per_record_contrib(top3: Sequence[str], outcomes: Dict[str, List[str]], g3: bool) -> Dict[str, float]:
    """Return additive sufficient statistics for one perspective."""
    o = {k: set(v) for k, v in outcomes.items()}
    contrib: Dict[str, float] = {}
    if top3:
        contrib["ban_n"] = 1.0
        contrib["ban_hit"] = 1.0 if any(ch in o["all_bans"] for ch in top3) else 0.0
        contrib["contested_hit"] = 1.0 if any(ch in o["contested"] for ch in top3) else 0.0
        contrib["own_ban_hit"] = 1.0 if any(ch in o["own_bans"] for ch in top3) else 0.0
        contrib["top1_ban_hit"] = 1.0 if top3[0] in o["all_bans"] else 0.0
        contrib["own_top1_hit"] = 1.0 if top3[0] in o["own_bans"] else 0.0
        if g3:
            contrib["g3_n"] = 1.0
            contrib["g3_ban_hit"] = contrib["ban_hit"]
            contrib["g3_contested_hit"] = contrib["contested_hit"]
    contrib["disp_n"] = float(len(top3))
    contrib["disp_left_up"] = 0.0
    for ch in top3:
        disp = _disposition(ch, o)
        contrib["disp_" + disp] = contrib.get("disp_" + disp, 0.0) + 1.0
        if disp in ("OPP_PICK", "MY_PICK", "UNTOUCHED"):
            contrib["disp_left_up"] += 1.0
    return contrib


def aggregate_metrics(per_record: Sequence[Dict[str, float]]) -> Dict[str, Any]:
    sums: Dict[str, float] = defaultdict(float)
    for c in per_record:
        for k, v in c.items():
            sums[k] += v

    def rate(num: str, den: str) -> Dict[str, Any]:
        n = int(sums.get(den, 0))
        h = int(sums.get(num, 0))
        return {
            "hits": h,
            "n": n,
            "rate_pct": round(h / n * 100.0, 1) if n else 0.0,
            "ci95_pct": ev.wilson_ci(h, n),
        }

    disp_n = int(sums.get("disp_n", 0))
    disp = {cat: int(sums.get("disp_" + cat, 0)) for cat in ("MY_BAN", "OPP_BAN", "MY_PICK", "OPP_PICK", "UNTOUCHED")}
    disp_pct = {cat: round(disp[cat] / disp_n * 100.0, 1) if disp_n else 0.0 for cat in disp}
    left_up = disp["OPP_PICK"] + disp["MY_PICK"] + disp["UNTOUCHED"]
    return {
        "ban": rate("ban_hit", "ban_n"),
        "contested": rate("contested_hit", "ban_n"),
        "own_ban": rate("own_ban_hit", "ban_n"),
        "top1_ban": rate("top1_ban_hit", "ban_n"),
        "own_top1_ban": rate("own_top1_hit", "ban_n"),
        "g3_ban": rate("g3_ban_hit", "g3_n"),
        "g3_contested": rate("g3_contested_hit", "g3_n"),
        "disposition_total": disp_n,
        "disposition_counts": disp,
        "disposition_pct": disp_pct,
        "left_up_punish_rate_pct": round(disp["OPP_PICK"] / left_up * 100.0, 1) if left_up else 0.0,
        "left_up_denominator": left_up,
    }


def evaluate_records(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    def method_contrib(top3_fn: Callable[[Dict[str, Any]], List[str]]) -> List[Dict[str, float]]:
        return [_per_record_contrib(top3_fn(r), r["outcomes"], bool(r["g3"])) for r in records]

    out: Dict[str, Any] = {
        "perspectives": len(records),
        "series_count": len({r["series_id"] for r in records}),
        "distinct_games": len({(r["series_id"], r["game"]) for r in records}),
        "g3_perspectives": sum(1 for r in records if r["g3"]),
    }
    out["old_engine"] = aggregate_metrics(method_contrib(lambda r: top3_for_method(r, "old")))
    for name in BASELINE_NAMES:
        out[name] = aggregate_metrics(method_contrib(lambda r, n=name: top3_for_method(r, n)))
    return out


# ---------------------------------------------------------------------------
# Cluster bootstrap on paired differences (resample series clusters)
# ---------------------------------------------------------------------------
def _bootstrap_diff(
    records: Sequence[Dict[str, Any]],
    contrib_a: Sequence[Dict[str, float]],
    contrib_b: Sequence[Dict[str, float]],
    num: str,
    den: str,
    reps: int = BOOTSTRAP_REPS,
    seed: int = BOOTSTRAP_SEED,
) -> Dict[str, Any]:
    """Paired cluster bootstrap: A - B in percentage points, clusters = series."""
    by_series: Dict[str, List[int]] = defaultdict(list)
    for i, r in enumerate(records):
        by_series[r["series_id"]].append(i)
    clusters = list(by_series.values())
    # Precompute per-cluster sums: method-specific numerator and denominator.
    cl_an: List[float] = []
    cl_ad: List[float] = []
    cl_bn: List[float] = []
    cl_bd: List[float] = []
    for idxs in clusters:
        cl_an.append(sum(contrib_a[i].get(num, 0.0) for i in idxs))
        cl_ad.append(sum(contrib_a[i].get(den, 0.0) for i in idxs))
        cl_bn.append(sum(contrib_b[i].get(num, 0.0) for i in idxs))
        cl_bd.append(sum(contrib_b[i].get(den, 0.0) for i in idxs))
    na, da = sum(cl_an), sum(cl_ad)
    nb, db = sum(cl_bn), sum(cl_bd)
    ra = (na / da * 100.0) if da else 0.0
    rb = (nb / db * 100.0) if db else 0.0
    point = ra - rb
    rng = random.Random(seed)
    n_clusters = len(clusters)
    diffs: List[float] = []
    if n_clusters == 0:
        return {"diff_pts": 0.0, "ci95_pts": [0.0, 0.0], "a_rate_pct": 0.0, "b_rate_pct": 0.0}
    for _ in range(reps):
        san = sad = sbn = sbd = 0.0
        for _ in range(n_clusters):
            j = rng.randrange(n_clusters)
            san += cl_an[j]
            sad += cl_ad[j]
            sbn += cl_bn[j]
            sbd += cl_bd[j]
        if sad > 0 and sbd > 0:
            diffs.append(san / sad * 100.0 - sbn / sbd * 100.0)
    diffs.sort()
    lo = diffs[int(0.025 * len(diffs))] if diffs else 0.0
    hi = diffs[min(len(diffs) - 1, int(0.975 * len(diffs)))] if diffs else 0.0
    return {
        "diff_pts": round(point, 2),
        "ci95_pts": [round(lo, 2), round(hi, 2)],
        "a_rate_pct": round(ra, 2),
        "b_rate_pct": round(rb, 2),
        "a_hits": int(na),
        "b_hits": int(nb),
        "a_den": int(da),
        "b_den": int(db),
        "clusters": n_clusters,
    }


def paired_report(
    records: Sequence[Dict[str, Any]],
    top3_a: Callable[[Dict[str, Any]], List[str]],
    top3_b: Callable[[Dict[str, Any]], List[str]],
    label_a: str,
    label_b: str,
) -> Dict[str, Any]:
    ca = [_per_record_contrib(top3_a(r), r["outcomes"], bool(r["g3"])) for r in records]
    cb = [_per_record_contrib(top3_b(r), r["outcomes"], bool(r["g3"])) for r in records]
    out: Dict[str, Any] = {"comparison": f"{label_a} - {label_b}", "metrics": {}}
    specs = [
        ("own_ban", "own_ban_hit", "ban_n"),
        ("own_top1_ban", "own_top1_hit", "ban_n"),
        ("any_ban", "ban_hit", "ban_n"),
        ("top1_ban", "top1_ban_hit", "ban_n"),
        ("contested", "contested_hit", "ban_n"),
        ("g3_ban", "g3_ban_hit", "g3_n"),
    ]
    for name, num, den in specs:
        out["metrics"][name] = _bootstrap_diff(records, ca, cb, num, den)
    # disposition share differences (per Top-3 slot)
    for cat in ("MY_BAN", "OPP_BAN", "MY_PICK", "OPP_PICK", "UNTOUCHED"):
        out["metrics"]["disp_" + cat] = _bootstrap_diff(
            records, ca, cb, "disp_" + cat, "disp_n"
        )
    out["metrics"]["left_up_punish"] = _bootstrap_diff(records, ca, cb, "disp_OPP_PICK", "disp_left_up")
    return out


def apply_acceptance(
    new_metrics: Dict[str, Any],
    old_metrics: Dict[str, Any],
    vs_old: Dict[str, Any],
    vs_baselines: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Apply the pre-registered acceptance rule."""
    m = vs_old["metrics"]

    def pct(block: Dict[str, Any], key: str) -> float:
        return float(block[key]["rate_pct"])

    own_old, own_new = pct(old_metrics, "own_ban"), pct(new_metrics, "own_ban")
    t1_old, t1_new = pct(old_metrics, "own_top1_ban"), pct(new_metrics, "own_top1_ban")
    any_old, any_new = pct(old_metrics, "ban"), pct(new_metrics, "ban")
    g3_old, g3_new = pct(old_metrics, "g3_ban"), pct(new_metrics, "g3_ban")
    lu_old = float(old_metrics["left_up_punish_rate_pct"])
    lu_new = float(new_metrics["left_up_punish_rate_pct"])
    mypick_old = float(old_metrics["disposition_pct"]["MY_PICK"])
    mypick_new = float(new_metrics["disposition_pct"]["MY_PICK"])

    checks: Dict[str, Any] = {}
    checks["primary_own_recall_gain_ge_10"] = {
        "pass": (own_new - own_old) >= 10.0 and m["own_ban"]["ci95_pts"][0] > 0.0,
        "old_pct": own_old,
        "new_pct": own_new,
        "diff": round(own_new - own_old, 2),
        "diff_ci95": m["own_ban"]["ci95_pts"],
    }
    checks["primary_top1_own_gain_ge_5"] = {
        "pass": (t1_new - t1_old) >= 5.0 and m["own_top1_ban"]["ci95_pts"][0] > 0.0,
        "old_pct": t1_old,
        "new_pct": t1_new,
        "diff": round(t1_new - t1_old, 2),
        "diff_ci95": m["own_top1_ban"]["ci95_pts"],
    }
    checks["guardrail_left_up_upper_ci_lt_plus3"] = {
        "pass": m["left_up_punish"]["ci95_pts"][1] < 3.0,
        "old_pct": lu_old,
        "new_pct": lu_new,
        "diff": m["left_up_punish"]["diff_pts"],
        "diff_ci95": m["left_up_punish"]["ci95_pts"],
    }
    checks["guardrail_any_ban_not_below_old"] = {
        "pass": any_new >= any_old,
        "old_pct": any_old,
        "new_pct": any_new,
        "diff": round(any_new - any_old, 2),
    }
    checks["guardrail_g3_ban_not_below_old"] = {
        "pass": g3_new >= g3_old,
        "old_pct": g3_old,
        "new_pct": g3_new,
        "diff": round(g3_new - g3_old, 2),
    }
    checks["mechanism_my_pick_share_lower"] = {
        "pass": mypick_new < mypick_old,
        "old_pct": mypick_old,
        "new_pct": mypick_new,
    }

    # Baseline added-value tests: new vs each strong baseline on own_ban, own_top1, MY_PICK, left_up.
    baseline_added: Dict[str, Any] = {}
    for bname, comp in vs_baselines.items():
        bm = comp["metrics"]
        own_sup = bm["own_ban"]["ci95_pts"][0] > 0.0
        non_inferior_own = bm["own_ban"]["ci95_pts"][0] > -3.0
        top1_sup = bm["own_top1_ban"]["ci95_pts"][0] > 0.0
        mypick_better = bm["disp_MY_PICK"]["ci95_pts"][1] < 0.0
        leftup_better = bm["left_up_punish"]["ci95_pts"][1] < 0.0
        baseline_added[bname] = {
            "own_recall_superior": own_sup,
            "own_recall_non_inferior_3pts": non_inferior_own,
            "own_recall_diff": bm["own_ban"],
            "top1_own_superior": top1_sup,
            "top1_own_diff": bm["own_top1_ban"],
            "my_pick_lower_sig": mypick_better,
            "left_up_lower_sig": leftup_better,
            "pass_added_value": bool(
                own_sup or (non_inferior_own and (top1_sup or mypick_better or leftup_better))
            ),
        }
    checks["baseline_added_value_any"] = {
        "pass": any(v["pass_added_value"] for v in baseline_added.values()),
        "detail": baseline_added,
    }

    core_keys = [k for k in checks if k != "baseline_added_value_any"]
    core_pass = all(checks[k]["pass"] for k in core_keys)
    return {
        "core_checks_pass": core_pass,
        "baseline_added_value_pass": checks["baseline_added_value_any"]["pass"],
        "accepted": bool(core_pass and checks["baseline_added_value_any"]["pass"]),
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Tuning on 2025 (grouped CV + full selection)
# ---------------------------------------------------------------------------
def _selection_key(metrics: Dict[str, Any], weights: Tuple[float, float, float]) -> Tuple[Any, ...]:
    """Pre-registered lexicographic selection key (higher is better)."""
    return (
        float(metrics["own_ban"]["rate_pct"]),
        float(metrics["own_top1_ban"]["rate_pct"]),
        float(metrics["ban"]["rate_pct"]),
        -float(metrics["left_up_punish_rate_pct"]),
        -(weights[0] + weights[1] + weights[2]),
    )


def _grid() -> List[Tuple[float, float, float]]:
    return [(wm, wr, wo) for wm in GRID_W_META for wr in GRID_W_REPEAT for wo in GRID_W_OWN]


ACCEPT_BOOT_METRICS: Dict[str, Tuple[str, str]] = {
    "own_ban": ("own_ban_hit", "ban_n"),
    "own_top1_ban": ("own_top1_hit", "ban_n"),
    "left_up_punish": ("disp_OPP_PICK", "disp_left_up"),
    "disp_MY_PICK": ("disp_MY_PICK", "disp_n"),
}
STRONG_BASELINES = ("meta_ban_freq_top3", "repeat_series_bans_top3")


def _point_added_value_ok(new_m: Dict[str, Any], bm: Dict[str, Any]) -> bool:
    own_diff = float(new_m["own_ban"]["rate_pct"]) - float(bm["own_ban"]["rate_pct"])
    top1_diff = float(new_m["own_top1_ban"]["rate_pct"]) - float(bm["own_top1_ban"]["rate_pct"])
    mypick_diff = float(new_m["disposition_pct"]["MY_PICK"]) - float(bm["disposition_pct"]["MY_PICK"])
    lu_diff = float(new_m["left_up_punish_rate_pct"]) - float(bm["left_up_punish_rate_pct"])
    return own_diff > 0.0 or (own_diff > -3.0 and (top1_diff > 0.0 or mypick_diff < 0.0 or lu_diff < 0.0))


def _point_acceptance_eligible(new_m: Dict[str, Any], old_m: Dict[str, Any], base_m: Dict[str, Dict[str, Any]]) -> bool:
    """Cheap necessary conditions used before running bootstrap / for nested CV."""
    if float(new_m["own_ban"]["rate_pct"]) - float(old_m["own_ban"]["rate_pct"]) < 10.0:
        return False
    if float(new_m["own_top1_ban"]["rate_pct"]) - float(old_m["own_top1_ban"]["rate_pct"]) < 5.0:
        return False
    if float(new_m["ban"]["rate_pct"]) < float(old_m["ban"]["rate_pct"]):
        return False
    if float(new_m["g3_ban"]["rate_pct"]) < float(old_m["g3_ban"]["rate_pct"]):
        return False
    if float(new_m["disposition_pct"]["MY_PICK"]) >= float(old_m["disposition_pct"]["MY_PICK"]):
        return False
    if float(new_m["left_up_punish_rate_pct"]) - float(old_m["left_up_punish_rate_pct"]) >= 3.0:
        return False
    return any(_point_added_value_ok(new_m, base_m[b]) for b in STRONG_BASELINES)


def _acceptance_with_bootstraps(
    records: Sequence[Dict[str, Any]],
    new_c: Sequence[Dict[str, float]],
    new_m: Dict[str, Any],
    old_c: Sequence[Dict[str, float]],
    old_m: Dict[str, Any],
    base_c: Dict[str, Sequence[Dict[str, float]]],
    base_m: Dict[str, Dict[str, Any]],
    reps: int = BOOTSTRAP_REPS,
) -> Dict[str, Any]:
    vs_old = {
        "metrics": {
            k: _bootstrap_diff(records, new_c, old_c, ACCEPT_BOOT_METRICS[k][0], ACCEPT_BOOT_METRICS[k][1], reps=reps)
            for k in ("own_ban", "own_top1_ban", "left_up_punish")
        }
    }
    vs_baselines = {
        b: {
            "metrics": {
                k: _bootstrap_diff(
                    records, new_c, base_c[b], ACCEPT_BOOT_METRICS[k][0], ACCEPT_BOOT_METRICS[k][1], reps=reps
                )
                for k in ("own_ban", "own_top1_ban", "left_up_punish", "disp_MY_PICK")
            }
        }
        for b in STRONG_BASELINES
    }
    return apply_acceptance(new_m, old_m, vs_old, vs_baselines)


def tune_on_2025(records: Sequence[Dict[str, Any]], reps: int = BOOTSTRAP_REPS) -> Dict[str, Any]:
    grid = _grid()
    full = evaluate_records(records)
    old_m = full["old_engine"]
    base_m = {b: full[b] for b in STRONG_BASELINES}
    old_c = [_per_record_contrib(r["old_top3"], r["outcomes"], bool(r["g3"])) for r in records]
    base_c = {
        b: [_per_record_contrib(r["baselines"][b], r["outcomes"], bool(r["g3"])) for r in records]
        for b in STRONG_BASELINES
    }

    results: List[Dict[str, Any]] = []
    for wm, wr, wo in grid:
        contribs = [
            _per_record_contrib(rank_candidates(r["candidates"], wm, wr, wo), r["outcomes"], bool(r["g3"]))
            for r in records
        ]
        m = aggregate_metrics(contribs)
        w = (wm, wr, wo)
        row: Dict[str, Any] = {
            "weights": {"w_meta": wm, "w_repeat": wr, "w_own": wo},
            "metrics": m,
            "selection_key": list(_selection_key(m, w)),
        }
        if _point_acceptance_eligible(m, old_m, base_m):
            acc = _acceptance_with_bootstraps(records, contribs, m, old_c, old_m, base_c, base_m, reps=reps)
            row["accepted_2025"] = acc["accepted"]
            row["core_checks_pass_2025"] = acc["core_checks_pass"]
            row["baseline_added_value_pass_2025"] = acc["baseline_added_value_pass"]
            row["acceptance_2025"] = acc
        else:
            row["accepted_2025"] = False
            row["core_checks_pass_2025"] = False
            row["baseline_added_value_pass_2025"] = False
        results.append(row)

    results.sort(
        key=lambda x: (bool(x["accepted_2025"]), tuple(x["selection_key"])), reverse=True
    )
    accepted = [r for r in results if r["accepted_2025"]]
    best = accepted[0] if accepted else None

    # Grouped 5-fold CV by series: selection on 4 folds (point-estimate gate), evaluated on held-out fold.
    series_ids = sorted({r["series_id"] for r in records})
    first_date = {}
    for r in records:
        first_date.setdefault(r["series_id"], (r["date"], r["series_id"]))
    series_sorted = sorted(series_ids, key=lambda sid: first_date[sid])
    fold_of = {sid: i % N_FOLDS for i, sid in enumerate(series_sorted)}
    fold_records = [[r for r in records if fold_of[r["series_id"]] == f] for f in range(N_FOLDS)]

    def eval_cfg(recs: Sequence[Dict[str, Any]], w: Tuple[float, float, float]) -> Tuple[Dict[str, Any], List[Dict[str, float]]]:
        cs = [
            _per_record_contrib(rank_candidates(r["candidates"], *w), r["outcomes"], bool(r["g3"]))
            for r in recs
        ]
        return aggregate_metrics(cs), cs

    fold_selected: List[Dict[str, Any]] = []
    for f in range(N_FOLDS):
        train_recs = [r for i, fr in enumerate(fold_records) if i != f for r in fr]
        test_recs = fold_records[f]
        tr_full = evaluate_records(train_recs)
        tr_old = tr_full["old_engine"]
        tr_base = {b: tr_full[b] for b in STRONG_BASELINES}
        best_key = None
        best_w = None
        for wm, wr, wo in grid:
            m, _ = eval_cfg(train_recs, (wm, wr, wo))
            if not _point_acceptance_eligible(m, tr_old, tr_base):
                continue
            key = _selection_key(m, (wm, wr, wo))
            if best_key is None or key > best_key:
                best_key, best_w = key, (wm, wr, wo)
        if best_w is None:
            # No config passed the point gate in this training split: record a miss, no selection.
            fold_selected.append({"fold": f, "selected_weights": None, "heldout_metrics": None})
            continue
        m_test, _ = eval_cfg(test_recs, best_w)
        fold_selected.append(
            {
                "fold": f,
                "selected_weights": {"w_meta": best_w[0], "w_repeat": best_w[1], "w_own": best_w[2]},
                "heldout_metrics": {
                    "own_ban": m_test["own_ban"],
                    "own_top1_ban": m_test["own_top1_ban"],
                    "ban": m_test["ban"],
                    "left_up_punish_rate_pct": m_test["left_up_punish_rate_pct"],
                },
                "heldout_n": m_test["ban"]["n"],
            }
        )

    # Aggregate nested estimate over held-out folds that had a selection.
    nested_contribs: List[Dict[str, float]] = []
    for f in range(N_FOLDS):
        w = fold_selected[f]["selected_weights"]
        if w is None:
            continue
        w_tuple = (w["w_meta"], w["w_repeat"], w["w_own"])
        for r in fold_records[f]:
            nested_contribs.append(
                _per_record_contrib(rank_candidates(r["candidates"], *w_tuple), r["outcomes"], bool(r["g3"]))
            )
    nested = aggregate_metrics(nested_contribs)

    return {
        "cohort": "all2025",
        "grid_size": len(grid),
        "grid_axes": {"w_meta": list(GRID_W_META), "w_repeat": list(GRID_W_REPEAT), "w_own": list(GRID_W_OWN)},
        "selection_rule": (
            "Among configs accepted by the full pre-registered acceptance rule on 2025 "
            "(core checks + baseline added value, paired series-cluster bootstrap 4000 reps), "
            "maximize lexicographically: own_ban recall, own_top1 recall, any_ban recall, "
            "-left_up_punish, -(weight sum). If none accepted: no config is locked and 2026 is not tested."
        ),
        "accepted_config_count": len(accepted),
        "locked_weights": best["weights"] if best else None,
        "best_metrics": best["metrics"] if best else None,
        "best_acceptance_2025": best.get("acceptance_2025") if best else None,
        "nested_grouped_cv": {
            "n_folds": N_FOLDS,
            "note": "Nested CV selection uses the point-estimate gate (same directions/thresholds as acceptance rule without bootstrap CIs) to stay computationally feasible.",
            "folds": fold_selected,
            "pooled_heldout_metrics": {
                "own_ban": nested["own_ban"],
                "own_top1_ban": nested["own_top1_ban"],
                "ban": nested["ban"],
                "left_up_punish_rate_pct": nested["left_up_punish_rate_pct"],
                "disposition_pct": nested["disposition_pct"],
            },
        },
        "old_engine": old_m,
        "baselines": {n: full[n] for n in BASELINE_NAMES},
        "all_configs": results,
    }


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def cmd_extract(args: argparse.Namespace) -> None:
    cache_dir = Path(args.cache_dir).resolve()
    out = extract_records(args.cohort, cache_dir, workers=args.workers)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out["meta"], indent=2))


def _load_records(path: str) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["meta"], data["records"]


def cmd_tune(args: argparse.Namespace) -> None:
    meta, records = _load_records(args.records)
    report = tune_on_2025(records)
    report["record_meta"] = meta
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "meta": meta,
        "old_engine_own_ban": report["old_engine"]["own_ban"],
        "old_engine_own_top1": report["old_engine"]["own_top1_ban"],
        "old_engine_ban": report["old_engine"]["ban"],
        "accepted_config_count": report["accepted_config_count"],
        "best_weights": report["locked_weights"],
        "best_own_ban": report["best_metrics"]["own_ban"] if report["best_metrics"] else None,
        "best_own_top1": report["best_metrics"]["own_top1_ban"] if report["best_metrics"] else None,
        "best_ban": report["best_metrics"]["ban"] if report["best_metrics"] else None,
        "best_left_up": report["best_metrics"]["left_up_punish_rate_pct"] if report["best_metrics"] else None,
        "nested_pooled": report["nested_grouped_cv"]["pooled_heldout_metrics"],
    }, indent=2, ensure_ascii=False))


def cmd_test(args: argparse.Namespace) -> None:
    meta, records = _load_records(args.records)
    weights = (args.w_meta, args.w_repeat, args.w_own)
    full = evaluate_records(records)
    new_contribs = [
        _per_record_contrib(rank_candidates(r["candidates"], *weights), r["outcomes"], bool(r["g3"]))
        for r in records
    ]
    new_metrics = aggregate_metrics(new_contribs)
    vs_old = paired_report(records, lambda r: rank_candidates(r["candidates"], *weights), lambda r: top3_for_method(r, "old"), "new", "old_engine")
    vs_baselines = {
        b: paired_report(records, lambda r: rank_candidates(r["candidates"], *weights), lambda r, n=b: top3_for_method(r, n), "new", b)
        for b in ("meta_ban_freq_top3", "repeat_series_bans_top3")
    }
    acceptance = apply_acceptance(new_metrics, full["old_engine"], vs_old, vs_baselines)
    report = {
        "record_meta": meta,
        "locked_weights": {"w_meta": weights[0], "w_repeat": weights[1], "w_own": weights[2]},
        "new_model": new_metrics,
        "old_engine": full["old_engine"],
        "baselines": {b: full[b] for b in BASELINE_NAMES},
        "paired_vs_old": vs_old,
        "paired_vs_baselines": vs_baselines,
        "acceptance": acceptance,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "cohort": meta["cohort"],
        "weights": report["locked_weights"],
        "new": {
            "ban": new_metrics["ban"]["rate_pct"],
            "own_ban": new_metrics["own_ban"]["rate_pct"],
            "own_top1": new_metrics["own_top1_ban"]["rate_pct"],
            "contested": new_metrics["contested"]["rate_pct"],
            "g3_ban": new_metrics["g3_ban"]["rate_pct"],
            "disp": new_metrics["disposition_pct"],
            "left_up": new_metrics["left_up_punish_rate_pct"],
        },
        "old": {
            "ban": full["old_engine"]["ban"]["rate_pct"],
            "own_ban": full["old_engine"]["own_ban"]["rate_pct"],
            "own_top1": full["old_engine"]["own_top1_ban"]["rate_pct"],
            "contested": full["old_engine"]["contested"]["rate_pct"],
            "g3_ban": full["old_engine"]["g3_ban"]["rate_pct"],
            "disp": full["old_engine"]["disposition_pct"],
            "left_up": full["old_engine"]["left_up_punish_rate_pct"],
        },
        "baselines": {
            b: {
                "ban": full[b]["ban"]["rate_pct"],
                "own_ban": full[b]["own_ban"]["rate_pct"],
                "own_top1": full[b]["own_top1_ban"]["rate_pct"],
                "left_up": full[b]["left_up_punish_rate_pct"],
            }
            for b in BASELINE_NAMES
        },
        "paired_vs_old": {
            k: {"diff": v["diff_pts"], "ci95": v["ci95_pts"]}
            for k, v in vs_old["metrics"].items()
        },
        "acceptance": acceptance,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="FearlessEdge ban rerank shadow experiment")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ex = sub.add_parser("extract")
    p_ex.add_argument("--cohort", choices=["all2025", "season2026", "prodlike2026"], required=True)
    p_ex.add_argument("--cache-dir", required=True)
    p_ex.add_argument("--out", required=True)
    p_ex.add_argument("--workers", type=int, default=8)
    p_ex.set_defaults(func=cmd_extract)

    p_tune = sub.add_parser("tune")
    p_tune.add_argument("--records", required=True)
    p_tune.add_argument("--out", required=True)
    p_tune.set_defaults(func=cmd_tune)

    p_test = sub.add_parser("test")
    p_test.add_argument("--records", required=True)
    p_test.add_argument("--w-meta", type=float, required=True)
    p_test.add_argument("--w-repeat", type=float, required=True)
    p_test.add_argument("--w-own", type=float, required=True)
    p_test.add_argument("--out", required=True)
    p_test.set_defaults(func=cmd_test)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
