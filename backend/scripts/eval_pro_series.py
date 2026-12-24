"""
Offline & live-replay empirical backtest for FearlessEdge on real Cloud9/GRID pro series.

Strict causal evaluation:
- No synthetic fallback data is ever used.
- When evaluating game `g` of series `S`, the scouting store ONLY includes series
  scheduled strictly earlier (ISO timestamp) than `S`, plus `S`'s own prior games
  `1..g-1` passed via `prior_games`.
- Compares the FearlessEdge Top-3 ban recommendations against:
    * uniform random baseline (analytic hypergeometric expectation),
    * opponent raw pick-frequency heuristic,
    * causal meta ban-frequency heuristic,
    * repeat-series-bans heuristic (previous games of the same series).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.champion_meta import CHAMPION_META
from app.draft_rules import normalize_champ_key
from app.fearless_engine import (
    FearlessDataStore,
    _build_team_pools,
    generate_scouting_dossier,
    simulate_fearless_draft,
)
from app.jsonl_parser import decode_jsonl_payload, parse_grid_jsonl_lines
from app.models import FearlessSimulationRequest, ParsedSeries, Role

STARTER_GITHUB_BASE = (
    "https://raw.githubusercontent.com/cloud9esports/stl-hackathon-2026-grid-starter/main"
)
STARTER_CSV_URL = f"{STARTER_GITHUB_BASE}/lol/series.csv"
CACHE_DIR = BACKEND_DIR / ".eval_cache"
DEFAULT_TARGET_TEAMS = (
    "Cloud9 Kia",
    "Team Liquid Alienware",
    "FlyQuest",
)
COHORT_CHOICES = ("target", "season2026", "all")
BASELINE_NAMES = ("opp_raw_pick_freq_top3", "meta_ban_freq_top3", "repeat_series_bans_top3")
_NORMALIZED_META_KEYS = {normalize_champ_key(k) for k in CHAMPION_META}


def _hypergeom_hit_prob(pool_size: int, target_count: int, k: int = 3) -> float:
    """Probability of >= 1 hit when drawing k items uniformly without replacement."""
    if pool_size <= 0 or target_count <= 0 or k <= 0:
        return 0.0
    if target_count >= pool_size or k > pool_size - target_count:
        return 1.0
    return 1.0 - (math.comb(pool_size - target_count, k) / math.comb(pool_size, k))


def wilson_ci(hits: int, n: int, z: float = 1.96) -> List[Optional[float]]:
    """95% Wilson score confidence interval in percent for a binomial proportion."""
    if n <= 0:
        return [None, None]
    p = hits / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return [round(max(0.0, center - half) * 100.0, 1), round(min(1.0, center + half) * 100.0, 1)]


def _rate(hits: int, n: int) -> Dict[str, Any]:
    return {
        "hits": hits,
        "n": n,
        "rate_pct": round((hits / n) * 100.0, 1) if n else 0.0,
        "ci95_pct": wilson_ci(hits, n),
    }


def _top_k(counter: Counter, k: int, exclude: Set[str]) -> List[str]:
    """Deterministic top-k normalized champion keys, excluding locked champions."""
    ranked = sorted(
        ((count, champ) for champ, count in counter.items() if champ and champ not in exclude),
        key=lambda item: (-item[0], item[1]),
    )
    return [champ for _, champ in ranked[:k]]


def fetch_catalog_rows(cache_dir: Path = CACHE_DIR) -> List[Dict[str, str]]:
    """Fetch or load cached official Cloud9 lol/series.csv catalog."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    csv_cache = cache_dir / "series.csv"
    if csv_cache.exists():
        text = csv_cache.read_text(encoding="utf-8")
    else:
        resp = httpx.get(STARTER_CSV_URL, timeout=30.0)
        resp.raise_for_status()
        text = resp.text
        csv_cache.write_text(text, encoding="utf-8")
    return list(csv.DictReader(io.StringIO(text)))


def select_cohort_rows(
    rows: List[Dict[str, str]],
    target_teams: Tuple[str, ...] = DEFAULT_TARGET_TEAMS,
    max_series: int = 36,
    cohort: str = "target",
) -> List[Dict[str, str]]:
    """Select chronological series cohort for the causal backtest.

    cohort:
      - "target": Bo3/Bo5-heavy series involving the target teams (playoff first).
      - "season2026": every catalog series scheduled in the 2026 season.
      - "all": the full official catalog (all seasons).
    """
    if cohort == "all":
        combined = [r for r in rows if (r.get("series_id") or "").strip()]
    elif cohort == "season2026":
        combined = [
            r
            for r in rows
            if (r.get("series_id") or "").strip()
            and (r.get("scheduled_start") or "").startswith("2026")
        ]
    else:
        playoff_rows: List[Dict[str, str]] = []
        other_rows: List[Dict[str, str]] = []
        seen_ids: Set[str] = set()
        for row in rows:
            sid = (row.get("series_id") or "").strip()
            teams_str = row.get("teams") or ""
            stage = (row.get("stage") or "").lower()
            if not sid or sid in seen_ids:
                continue
            if any(t in teams_str for t in target_teams):
                seen_ids.add(sid)
                if any(k in stage for k in ("playoff", "final", "qualifier", "bracket", "round")):
                    playoff_rows.append(row)
                else:
                    other_rows.append(row)
        playoff_rows.sort(key=lambda r: (r.get("scheduled_start") or "", r.get("series_id") or ""))
        other_rows.sort(key=lambda r: (r.get("scheduled_start") or "", r.get("series_id") or ""))
        if max_series and max_series > 0:
            combined = playoff_rows + other_rows[: max(0, max_series - len(playoff_rows))]
            combined = combined[:max_series]
        else:
            combined = playoff_rows + other_rows
    combined.sort(key=lambda r: (r.get("scheduled_start") or "", r.get("series_id") or ""))
    if cohort != "target" and max_series and max_series > 0:
        combined = combined[:max_series]
    return combined


def load_or_download_series(row: Dict[str, str], cache_dir: Path = CACHE_DIR) -> Optional[ParsedSeries]:
    """Download (and cache locally) a real .jsonl.zst archive and parse it."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    rel_file = (row.get("file") or "").strip()
    if not rel_file:
        return None
    local_zst = cache_dir / Path(rel_file).name
    if local_zst.exists():
        raw_bytes = local_zst.read_bytes()
    else:
        url = f"{STARTER_GITHUB_BASE}/{rel_file}"
        resp = httpx.get(url, timeout=45.0, follow_redirects=True)
        resp.raise_for_status()
        raw_bytes = resp.content
        local_zst.write_bytes(raw_bytes)

    raw_text = decode_jsonl_payload(raw_bytes)
    lines = raw_text.splitlines()
    parsed = parse_grid_jsonl_lines(
        lines,
        source_file=local_zst.name,
        data_source=f"Official Cloud9 Starter GitHub ({local_zst.name})",
        is_synthetic=False,
    )
    if not parsed.games:
        return None
    # Use the catalog's full ISO scheduled timestamp when available so the causal
    # ordering is strict by kickoff time rather than collapsing to a calendar day.
    scheduled = (row.get("scheduled_start") or "").strip()
    if scheduled:
        parsed.date = scheduled
    return parsed


def _load_row_safe(row: Dict[str, str]) -> Tuple[Dict[str, str], Optional[ParsedSeries], Optional[str]]:
    try:
        return row, load_or_download_series(row), None
    except Exception as exc:  # pragma: no cover - network/parse audit logging
        return row, None, str(exc)


def evaluate_cohort(series_list: Sequence[ParsedSeries]) -> Dict[str, Any]:
    """
    Run strict chronological causal backtest across a list of ParsedSeries.

    For each series S with prior historical series strictly earlier than S.date
    (full ISO timestamp when available): evaluates FearlessEdge Top-3 ban targets,
    four causal baselines, and G1-G5 role collapse calibration with Wilson 95% CIs.
    """
    ordered = sorted(series_list, key=lambda s: (s.date or "", s.series_id))

    total_games = sum(len(s.games) for s in ordered)
    total_player_games = sum(len(s.player_stats) for s in ordered)
    unknown_champs: Set[str] = set()
    for s in ordered:
        for g in s.games:
            for ch in g.blue_bans + g.red_bans:
                if ch and normalize_champ_key(ch) not in _NORMALIZED_META_KEYS:
                    unknown_champs.add(ch)
            for p in g.blue_picks + g.red_picks:
                if p.champion and normalize_champ_key(p.champion) not in _NORMALIZED_META_KEYS:
                    unknown_champs.add(p.champion)

    evaluated_series = 0
    eval_distinct_games: Set[Tuple[str, int]] = set()
    g3_distinct_games: Set[Tuple[str, int]] = set()
    ban_eval_games = 0
    ban_exact_hits = 0
    contested_hits = 0
    own_ban_hits = 0
    top1_ban_hits = 0
    own_top1_ban_hits = 0
    disposition_counts: Counter = Counter()
    top1_disposition_counts: Counter = Counter()
    g3plus_ban_eval = 0
    g3plus_ban_hits = 0
    g3plus_contested_hits = 0
    random_ban_baseline_sum = 0.0
    random_contested_baseline_sum = 0.0

    baseline_acc: Dict[str, Dict[str, int]] = {
        name: {
            "ban_n": 0,
            "ban_hits": 0,
            "contested_hits": 0,
            "own_ban_hits": 0,
            "top1_ban_hits": 0,
            "own_top1_ban_hits": 0,
            "g3_ban_n": 0,
            "g3_ban_hits": 0,
            "g3_contested_hits": 0,
        }
        for name in BASELINE_NAMES
    }

    baseline_dispositions: Dict[str, Counter] = {name: Counter() for name in BASELINE_NAMES}

    collapse_buckets: Dict[str, Dict[str, int]] = {
        "critical": {"total": 0, "off_comfort": 0},
        "warning_or_healthy": {"total": 0, "off_comfort": 0},
    }
    collapse_risk_counts: Counter = Counter()
    collapse_by_risk: Dict[str, Dict[str, int]] = {
        "CRITICAL": {"total": 0, "off_comfort": 0},
        "WARNING": {"total": 0, "off_comfort": 0},
        "HEALTHY": {"total": 0, "off_comfort": 0},
    }
    collapse_skipped_insufficient = 0

    example_hits: List[Dict[str, Any]] = []
    example_misses: List[Dict[str, Any]] = []

    # Incremental causal meta-ban counter over strictly earlier series only.
    prefix_idx = 0
    prefix_ban_counts: Counter = Counter()

    for idx, series in enumerate(ordered):
        s_date = series.date or ""
        while prefix_idx < idx and (ordered[prefix_idx].date or "") < s_date:
            prev = ordered[prefix_idx]
            for g in prev.games:
                for b in g.blue_bans + g.red_bans:
                    if b:
                        prefix_ban_counts[normalize_champ_key(b)] += 1
            prefix_idx += 1

        prior_series = ordered[:prefix_idx]
        if not prior_series:
            continue

        games_sorted = sorted(series.games, key=lambda g: g.game_number)
        if not any(g.game_number >= 2 for g in games_sorted):
            continue

        store = FearlessDataStore("live")
        for ps in prior_series:
            store.add_series(ps)

        if series.blue_team_id not in store.team_names or series.red_team_id not in store.team_names:
            continue

        series_format = "Bo5" if len(series.games) >= 4 or series.format == "Bo5" else "Bo3"
        evaluated_series += 1

        for game in games_sorted:
            gnum = game.game_number
            if gnum < 2:
                continue

            prior_games = [pg for pg in games_sorted if pg.game_number < gnum]
            locked = {
                normalize_champ_key(p.champion)
                for pg in prior_games
                for p in (pg.blue_picks + pg.red_picks)
                if p.champion
            }

            repeat_ban_counts: Counter = Counter()
            for pg in prior_games:
                for b in pg.blue_bans + pg.red_bans:
                    if b:
                        repeat_ban_counts[normalize_champ_key(b)] += 1

            # Evaluate from Blue's perspective scouting Red, and Red's perspective scouting Blue
            for my_id, opp_id, my_side, opp_picks, opp_bans, my_bans, my_picks in (
                (
                    series.blue_team_id,
                    series.red_team_id,
                    "BLUE",
                    game.red_picks,
                    game.red_bans,
                    game.blue_bans,
                    game.blue_picks,
                ),
                (
                    series.red_team_id,
                    series.blue_team_id,
                    "RED",
                    game.blue_picks,
                    game.blue_bans,
                    game.red_bans,
                    game.red_picks,
                ),
            ):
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
                # Preserve rank order but collapse duplicate champions (e.g. a flex pick
                # surfaced under two role pools) so Top-3 means three distinct targets.
                top3: List[str] = []
                for r in sim.ban_recommendations:
                    key = normalize_champ_key(r.champion)
                    if key and key not in top3:
                        top3.append(key)
                    if len(top3) == 3:
                        break
                if not top3:
                    continue

                actual_all_bans = {normalize_champ_key(b) for b in (my_bans + opp_bans) if b}
                actual_all_picks = {normalize_champ_key(p.champion) for p in (my_picks + opp_picks) if p.champion}
                actual_contested = actual_all_bans | actual_all_picks
                own_bans_norm = {normalize_champ_key(b) for b in my_bans if b}
                opp_bans_norm = {normalize_champ_key(b) for b in opp_bans if b}
                own_picks_norm = {normalize_champ_key(p.champion) for p in my_picks if p.champion}
                opp_picks_norm = {normalize_champ_key(p.champion) for p in opp_picks if p.champion}

                def _disposition(ch: str) -> str:
                    if ch in own_bans_norm:
                        return "MY_BAN"
                    if ch in opp_bans_norm:
                        return "OPP_BAN"
                    if ch in own_picks_norm:
                        return "MY_PICK"
                    if ch in opp_picks_norm:
                        return "OPP_PICK"
                    return "UNTOUCHED"

                for ch in top3:
                    disposition_counts[_disposition(ch)] += 1
                top1_disposition_counts[_disposition(top3[0])] += 1

                ban_hit = any(ch in actual_all_bans for ch in top3)
                contested_hit = any(ch in actual_contested for ch in top3)
                own_ban_hit = any(ch in own_bans_norm for ch in top3)
                top1_hit = top3[0] in actual_all_bans
                own_top1_hit = top3[0] in own_bans_norm

                avail_pool = max(20, len(CHAMPION_META) - sim.total_locked_count)
                random_ban_baseline_sum += _hypergeom_hit_prob(avail_pool, len(actual_all_bans), 3)
                random_contested_baseline_sum += _hypergeom_hit_prob(avail_pool, len(actual_contested), 3)

                ban_eval_games += 1
                eval_distinct_games.add((series.series_id, gnum))
                if own_ban_hit:
                    own_ban_hits += 1
                if own_top1_hit:
                    own_top1_ban_hits += 1
                if top1_hit:
                    top1_ban_hits += 1
                if ban_hit:
                    ban_exact_hits += 1
                    if len(example_hits) < 4:
                        matched_champs = [
                            r.champion
                            for r in sim.ban_recommendations[:3]
                            if normalize_champ_key(r.champion) in actual_all_bans
                        ]
                        example_hits.append(
                            {
                                "series_id": series.series_id,
                                "game": gnum,
                                "perspective": my_side,
                                "matchup": f"{series.blue_team_name} vs {series.red_team_name}",
                                "top3": [r.champion for r in sim.ban_recommendations[:3]],
                                "actual_bans_matched": matched_champs,
                            }
                        )
                else:
                    if len(example_misses) < 4:
                        example_misses.append(
                            {
                                "series_id": series.series_id,
                                "game": gnum,
                                "perspective": my_side,
                                "matchup": f"{series.blue_team_name} vs {series.red_team_name}",
                                "top3": [r.champion for r in sim.ban_recommendations[:3]],
                                "actual_bans": (my_bans + opp_bans)[:6],
                            }
                        )

                if contested_hit:
                    contested_hits += 1

                if gnum >= 3:
                    g3plus_ban_eval += 1
                    g3_distinct_games.add((series.series_id, gnum))
                    if ban_hit:
                        g3plus_ban_hits += 1
                    if contested_hit:
                        g3plus_contested_hits += 1

                # ---- Causal heuristic baselines (same perspective / same outcome) ----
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

                # Meta-ban frequency over prior series PLUS prior games of this series
                # (symmetric with how the engine uses prior_games for comfort).
                meta_counts: Counter = prefix_ban_counts.copy()
                for pg in prior_games:
                    for b in pg.blue_bans + pg.red_bans:
                        if b:
                            meta_counts[normalize_champ_key(b)] += 1
                meta_top3 = _top_k(meta_counts, 3, locked)
                repeat_top3 = _top_k(repeat_ban_counts, 3, locked)
                if len(repeat_top3) < 3:
                    fill = [c for c in meta_top3 if c not in repeat_top3]
                    repeat_top3 = (repeat_top3 + fill)[:3]
                heuristics = {
                    "opp_raw_pick_freq_top3": _top_k(opp_pick_counts, 3, locked),
                    "meta_ban_freq_top3": meta_top3,
                    "repeat_series_bans_top3": repeat_top3,
                }
                for name, picks3 in heuristics.items():
                    if len(picks3) < 3:
                        continue
                    acc = baseline_acc[name]
                    acc["ban_n"] += 1
                    b_hit = any(ch in actual_all_bans for ch in picks3)
                    c_hit = any(ch in actual_contested for ch in picks3)
                    if b_hit:
                        acc["ban_hits"] += 1
                    if c_hit:
                        acc["contested_hits"] += 1
                    if any(ch in own_bans_norm for ch in picks3):
                        acc["own_ban_hits"] += 1
                    if picks3[0] in actual_all_bans:
                        acc["top1_ban_hits"] += 1
                    if picks3[0] in own_bans_norm:
                        acc["own_top1_ban_hits"] += 1
                    for ch in picks3:
                        baseline_dispositions[name][_disposition(ch)] += 1
                    if gnum >= 3:
                        acc["g3_ban_n"] += 1
                        if b_hit:
                            acc["g3_ban_hits"] += 1
                        if c_hit:
                            acc["g3_contested_hits"] += 1

                # ---- Role Collapse Calibration on Game >= 3 ----
                if gnum >= 3:
                    dossier = generate_scouting_dossier(store, req)
                    base_pools = _build_team_pools(store, opp_id, {}, {}, set(), set())
                    comfort_by_role: Dict[Role, Set[str]] = {
                        bp.role: {
                            normalize_champ_key(c.champion)
                            for c in bp.champions
                            if c.comfort_score >= 55.0
                        }
                        for bp in base_pools
                    }
                    actual_by_role: Dict[Role, str] = {
                        p.role: normalize_champ_key(p.champion)
                        for p in opp_picks
                        if p.role is not None and p.champion
                    }
                    for curve in dossier.opponent_collapse_curves:
                        pt = next((pt for pt in curve.points if pt.game_number == gnum), None)
                        if pt is None or curve.role not in actual_by_role:
                            continue
                        comfort_set = comfort_by_role.get(curve.role, set())
                        if not comfort_set:
                            continue
                        collapse_risk_counts[pt.risk] += 1
                        if pt.risk == "INSUFFICIENT_DATA":
                            collapse_skipped_insufficient += 1
                            continue
                        bucket = "critical" if pt.risk == "CRITICAL" else "warning_or_healthy"
                        off_comfort = actual_by_role[curve.role] not in comfort_set
                        collapse_buckets[bucket]["total"] += 1
                        if off_comfort:
                            collapse_buckets[bucket]["off_comfort"] += 1
                        if pt.risk in collapse_by_risk:
                            collapse_by_risk[pt.risk]["total"] += 1
                            if off_comfort:
                                collapse_by_risk[pt.risk]["off_comfort"] += 1

    crit = collapse_buckets["critical"]
    low = collapse_buckets["warning_or_healthy"]

    def _bucket(b: Dict[str, int]) -> Dict[str, Any]:
        return {
            "total": b["total"],
            "off_comfort": b["off_comfort"],
            "off_comfort_pct": round((b["off_comfort"] / b["total"]) * 100.0, 1) if b["total"] else 0.0,
            "off_comfort_ci95_pct": wilson_ci(b["off_comfort"], b["total"]),
        }

    def _disposition_report(counts: Counter) -> Dict[str, Any]:
        cats = ("MY_BAN", "OPP_BAN", "MY_PICK", "OPP_PICK", "UNTOUCHED")
        total = sum(counts.values())
        left_up = counts["OPP_PICK"] + counts["MY_PICK"] + counts["UNTOUCHED"]
        return {
            "total": total,
            "counts": {c: counts[c] for c in cats},
            "pct": {c: round((counts[c] / total) * 100.0, 1) if total else 0.0 for c in cats},
            "left_up_punish_rate_pct": round((counts["OPP_PICK"] / left_up) * 100.0, 1) if left_up else 0.0,
        }

    baselines_report: Dict[str, Any] = {
        "random_uniform": {
            "ban_rate_pct_expected": round((random_ban_baseline_sum / ban_eval_games) * 100.0, 1)
            if ban_eval_games
            else 0.0,
            "contested_rate_pct_expected": round((random_contested_baseline_sum / ban_eval_games) * 100.0, 1)
            if ban_eval_games
            else 0.0,
            "basis": "hypergeometric: 3 uniform picks from remaining unlocked champion pool",
        }
    }
    for name in BASELINE_NAMES:
        acc = baseline_acc[name]
        baselines_report[name] = {
            "ban": _rate(acc["ban_hits"], acc["ban_n"]),
            "contested": _rate(acc["contested_hits"], acc["ban_n"]),
            "own_ban": _rate(acc["own_ban_hits"], acc["ban_n"]),
            "top1_ban": _rate(acc["top1_ban_hits"], acc["ban_n"]),
            "own_top1_ban": _rate(acc["own_top1_ban_hits"], acc["ban_n"]),
            "g3_ban": _rate(acc["g3_ban_hits"], acc["g3_ban_n"]),
            "g3_contested": _rate(acc["g3_contested_hits"], acc["g3_ban_n"]),
            "disposition": _disposition_report(baseline_dispositions[name]),
        }

    return {
        "series_count": len(ordered),
        "evaluated_series_count": evaluated_series,
        "games_count": total_games,
        "player_game_records": total_player_games,
        "unknown_champions_count": len(unknown_champs),
        "unknown_champions": sorted(unknown_champs),
        "ban_eval_perspectives": ban_eval_games,
        "ban_eval_distinct_games": len(eval_distinct_games),
        "ban_exact_hits": ban_exact_hits,
        "ban_hit_rate_pct": round((ban_exact_hits / ban_eval_games) * 100.0, 1) if ban_eval_games else 0.0,
        "ban_hit_ci95_pct": wilson_ci(ban_exact_hits, ban_eval_games),
        "random_ban_baseline_pct": round((random_ban_baseline_sum / ban_eval_games) * 100.0, 1)
        if ban_eval_games
        else 0.0,
        "contested_hits": contested_hits,
        "contested_hit_rate_pct": round((contested_hits / ban_eval_games) * 100.0, 1) if ban_eval_games else 0.0,
        "contested_hit_ci95_pct": wilson_ci(contested_hits, ban_eval_games),
        "random_contested_baseline_pct": round((random_contested_baseline_sum / ban_eval_games) * 100.0, 1)
        if ban_eval_games
        else 0.0,
        "own_ban_hits": own_ban_hits,
        "own_ban_rate_pct": round((own_ban_hits / ban_eval_games) * 100.0, 1) if ban_eval_games else 0.0,
        "own_ban_ci95_pct": wilson_ci(own_ban_hits, ban_eval_games),
        "top1_ban_hits": top1_ban_hits,
        "top1_ban_rate_pct": round((top1_ban_hits / ban_eval_games) * 100.0, 1) if ban_eval_games else 0.0,
        "top1_ban_ci95_pct": wilson_ci(top1_ban_hits, ban_eval_games),
        "own_top1_ban_hits": own_top1_ban_hits,
        "own_top1_ban_rate_pct": round((own_top1_ban_hits / ban_eval_games) * 100.0, 1) if ban_eval_games else 0.0,
        "own_top1_ban_ci95_pct": wilson_ci(own_top1_ban_hits, ban_eval_games),
        "recommendation_disposition": _disposition_report(disposition_counts),
        "top1_disposition": _disposition_report(top1_disposition_counts),
        "g3plus_eval_perspectives": g3plus_ban_eval,
        "g3plus_distinct_games": len(g3_distinct_games),
        "g3plus_ban_hits": g3plus_ban_hits,
        "g3plus_ban_hit_rate_pct": round((g3plus_ban_hits / g3plus_ban_eval) * 100.0, 1) if g3plus_ban_eval else 0.0,
        "g3plus_ban_ci95_pct": wilson_ci(g3plus_ban_hits, g3plus_ban_eval),
        "g3plus_contested_hits": g3plus_contested_hits,
        "g3plus_contested_rate_pct": round((g3plus_contested_hits / g3plus_ban_eval) * 100.0, 1)
        if g3plus_ban_eval
        else 0.0,
        "g3plus_contested_ci95_pct": wilson_ci(g3plus_contested_hits, g3plus_ban_eval),
        "baselines": baselines_report,
        "collapse_calibration": {
            "critical": _bucket(crit),
            "warning_or_healthy": _bucket(low),
            "by_risk": {risk: _bucket(b) for risk, b in collapse_by_risk.items()},
            "insufficient_data_skipped": collapse_skipped_insufficient,
            "risk_distribution": dict(sorted(collapse_risk_counts.items())),
        },
        "example_hits": example_hits,
        "example_misses": example_misses,
    }


def _print_summary(report: Dict[str, Any]) -> None:
    print(
        f"cohort={report.get('cohort', '?')} series={report['series_count']} "
        f"evaluated_series={report['evaluated_series_count']} games={report['games_count']} "
        f"unknown_champs={report['unknown_champions_count']}"
    )
    print(
        f"Top-3 ban recall (g>=2): {report['ban_hit_rate_pct']}% "
        f"({report['ban_exact_hits']}/{report['ban_eval_perspectives']}, "
        f"distinct_games={report['ban_eval_distinct_games']}, CI95={report['ban_hit_ci95_pct']}) "
        f"| random={report['random_ban_baseline_pct']}%"
    )
    print(
        f"Top-3 contested (g>=2): {report['contested_hit_rate_pct']}% "
        f"({report['contested_hits']}/{report['ban_eval_perspectives']}, "
        f"CI95={report['contested_hit_ci95_pct']}) | random={report['random_contested_baseline_pct']}%"
    )
    for name, data in report["baselines"].items():
        if name == "random_uniform":
            continue
        print(
            f"  baseline {name}: ban={data['ban']['rate_pct']}% ({data['ban']['hits']}/{data['ban']['n']}) "
            f"| own_ban={data['own_ban']['rate_pct']}% ({data['own_ban']['hits']}/{data['own_ban']['n']}) "
            f"| top1_own={data['own_top1_ban']['rate_pct']}% "
            f"| contested={data['contested']['rate_pct']}% ({data['contested']['hits']}/{data['contested']['n']})"
            f" | left-up_pick={data['disposition']['left_up_punish_rate_pct']}%"
            f" | untouched={data['disposition']['pct']['UNTOUCHED']}%"
        )
    print(
        f"engine own_ban={report['own_ban_rate_pct']}% ({report['own_ban_hits']}/{report['ban_eval_perspectives']}) "
        f"CI95={report['own_ban_ci95_pct']} | top1_own={report['own_top1_ban_rate_pct']}% "
        f"CI95={report['own_top1_ban_ci95_pct']}"
    )
    rd = report["recommendation_disposition"]
    print(
        f"top-3 disposition: {rd['pct']} (total {rd['total']}) | "
        f"left-up punish (opponent picked when not banned)={rd['left_up_punish_rate_pct']}%"
    )
    td = report["top1_disposition"]
    print(f"top-1 disposition: {td['pct']} | left-up punish={td['left_up_punish_rate_pct']}%")
    print(
        f"g>=3: {report['g3plus_eval_perspectives']} perspectives "
        f"(distinct_games={report['g3plus_distinct_games']}) | "
        f"ban={report['g3plus_ban_hit_rate_pct']}% CI95={report['g3plus_ban_ci95_pct']} | "
        f"contested={report['g3plus_contested_rate_pct']}% CI95={report['g3plus_contested_ci95_pct']}"
    )
    cc = report["collapse_calibration"]
    print(
        f"collapse calibration: CRITICAL={cc['critical']['off_comfort_pct']}% "
        f"({cc['critical']['off_comfort']}/{cc['critical']['total']}) vs "
        f"WARNING/HEALTHY={cc['warning_or_healthy']['off_comfort_pct']}% "
        f"({cc['warning_or_healthy']['off_comfort']}/{cc['warning_or_healthy']['total']}) | "
        f"risk_distribution={cc['risk_distribution']} skipped_insufficient={cc['insufficient_data_skipped']}"
    )
    by_risk = cc.get("by_risk", {})
    if by_risk:
        print(
            "collapse by risk: "
            + " | ".join(
                f"{risk}={data['off_comfort_pct']}% ({data['off_comfort']}/{data['total']})"
                for risk, data in by_risk.items()
            )
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate FearlessEdge on real Cloud9/GRID pro series.")
    parser.add_argument("--cohort", choices=COHORT_CHOICES, default="target", help="Series cohort to evaluate")
    parser.add_argument(
        "--max-series",
        type=int,
        default=24,
        help="Max series to download and evaluate (0 = entire cohort)",
    )
    parser.add_argument("--workers", type=int, default=8, help="Parallel download workers")
    parser.add_argument("--json-out", type=str, default="", help="Optional path to write JSON metrics")
    parser.add_argument("--summary", action="store_true", help="Print a human-readable summary after the JSON report")
    args = parser.parse_args()

    rows = fetch_catalog_rows()
    selected = select_cohort_rows(
        rows, max_series=args.max_series, cohort=args.cohort
    )
    parsed_series: List[ParsedSeries] = []
    failed_series: List[str] = []

    if args.workers > 1 and len(selected) > 1:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            results = list(pool.map(_load_row_safe, selected))
    else:
        results = [_load_row_safe(r) for r in selected]

    for row, ps, err in results:
        sid = row.get("series_id", "?")
        if ps is not None:
            parsed_series.append(ps)
        elif err:
            failed_series.append(f"{sid} ({err})")
        else:
            failed_series.append(sid)

    report = evaluate_cohort(parsed_series)
    report["cohort"] = args.cohort
    report["catalog_total_rows"] = len(rows)
    report["selected_series_attempted"] = len(selected)
    report["failed_or_empty_series"] = failed_series

    print(json.dumps(report, indent=2))
    if args.summary:
        _print_summary(report)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
