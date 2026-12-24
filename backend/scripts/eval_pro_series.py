"""
Offline & live-replay empirical backtest for FearlessEdge on real Cloud9/GRID pro series.

Strict causal evaluation:
- No synthetic fallback data is ever used.
- When evaluating game `g` of series `S`, the scouting store ONLY includes series
  with scheduled/played date strictly earlier than `S.date`, plus `S`'s own prior
  games `1..g-1` passed via `prior_games`.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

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
_NORMALIZED_META_KEYS = {normalize_champ_key(k) for k in CHAMPION_META}


def _hypergeom_hit_prob(pool_size: int, target_count: int, k: int = 3) -> float:
    """Probability of >= 1 hit when drawing k items uniformly without replacement."""
    if pool_size <= 0 or target_count <= 0 or k <= 0:
        return 0.0
    if target_count >= pool_size or k > pool_size - target_count:
        return 1.0
    return 1.0 - (math.comb(pool_size - target_count, k) / math.comb(pool_size, k))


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
) -> List[Dict[str, str]]:
    """Select chronological Bo3/Bo5-heavy series involving target teams for repeat-team scouting."""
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
    # Include all playoff/bracket series plus earliest regular-season series for historical baselines
    playoff_rows.sort(key=lambda r: (r.get("scheduled_start") or "", r.get("series_id") or ""))
    other_rows.sort(key=lambda r: (r.get("scheduled_start") or "", r.get("series_id") or ""))
    combined = playoff_rows + other_rows[: max(0, max_series - len(playoff_rows))]
    combined = combined[:max_series]
    combined.sort(key=lambda r: (r.get("scheduled_start") or "", r.get("series_id") or ""))
    return combined


def load_or_download_series(row: Dict[str, str], cache_dir: Path = CACHE_DIR) -> Optional[ParsedSeries]:
    """Download (and cache locally) a real .jsonl.zst archive and parse it."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    rel_file = (row.get("file") or "").strip()
    sid = (row.get("series_id") or "").strip()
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
    if not parsed.date and row.get("scheduled_start"):
        parsed.date = row["scheduled_start"][:10]
    return parsed


def evaluate_cohort(series_list: List[ParsedSeries]) -> Dict[str, Any]:
    """
    Run strict chronological causal backtest across a list of ParsedSeries.

    For each series S with prior historical series strictly earlier than S.date:
    - Evaluates Top-3 ban target recall and contested-priority rate on games g >= 2.
    - Evaluates G1-G5 role collapse risk calibration (off-comfort rate) on games g >= 3.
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

    ban_eval_games = 0
    ban_exact_hits = 0
    contested_hits = 0
    g3plus_ban_eval = 0
    g3plus_ban_hits = 0
    g3plus_contested_hits = 0
    random_ban_baseline_sum = 0.0
    random_contested_baseline_sum = 0.0

    collapse_buckets: Dict[str, Dict[str, int]] = {
        "CRITICAL_OR_HIGH": {"total": 0, "off_comfort": 0},
        "MODERATE_OR_LOW": {"total": 0, "off_comfort": 0},
    }

    example_hits: List[Dict[str, Any]] = []
    example_misses: List[Dict[str, Any]] = []

    for idx, series in enumerate(ordered):
        prior_series = [p for p in ordered[:idx] if (p.date or "") <= (series.date or "") and p.series_id != series.series_id]
        if not prior_series:
            continue

        store = FearlessDataStore("live")
        for ps in prior_series:
            store.add_series(ps)

        if series.blue_team_id not in store.team_names or series.red_team_id not in store.team_names:
            continue

        series_format = "Bo5" if len(series.games) >= 4 or series.format == "Bo5" else "Bo3"

        for game in sorted(series.games, key=lambda g: g.game_number):
            gnum = game.game_number
            if gnum < 2:
                continue

            prior_games = [pg for pg in series.games if pg.game_number < gnum]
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
                top3 = [normalize_champ_key(r.champion) for r in sim.ban_recommendations[:3]]
                if not top3:
                    continue

                actual_all_bans = {normalize_champ_key(b) for b in (my_bans + opp_bans) if b}
                actual_all_picks = {normalize_champ_key(p.champion) for p in (my_picks + opp_picks) if p.champion}
                actual_contested = actual_all_bans | actual_all_picks

                ban_hit = any(ch in actual_all_bans for ch in top3)
                contested_hit = any(ch in actual_contested for ch in top3)

                avail_pool = max(20, 158 - sim.total_locked_count)
                random_ban_baseline_sum += _hypergeom_hit_prob(avail_pool, len(actual_all_bans), 3)
                random_contested_baseline_sum += _hypergeom_hit_prob(avail_pool, len(actual_contested), 3)

                ban_eval_games += 1
                if ban_hit:
                    ban_exact_hits += 1
                    if len(example_hits) < 4:
                        matched_champs = [r.champion for r in sim.ban_recommendations[:3] if normalize_champ_key(r.champion) in actual_all_bans]
                        example_hits.append(
                            {
                                "series_id": series.series_id,
                                "game": gnum,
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
                                "matchup": f"{series.blue_team_name} vs {series.red_team_name}",
                                "top3": [r.champion for r in sim.ban_recommendations[:3]],
                                "actual_bans": (my_bans + opp_bans)[:6],
                            }
                        )

                if contested_hit:
                    contested_hits += 1

                if gnum >= 3:
                    g3plus_ban_eval += 1
                    if ban_hit:
                        g3plus_ban_hits += 1
                    if contested_hit:
                        g3plus_contested_hits += 1

                # Role Collapse Calibration on Game >= 3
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
                        bucket = "CRITICAL_OR_HIGH" if pt.risk in ("CRITICAL", "HIGH") else "MODERATE_OR_LOW"
                        collapse_buckets[bucket]["total"] += 1
                        if actual_by_role[curve.role] not in comfort_set:
                            collapse_buckets[bucket]["off_comfort"] += 1

    crit_total = collapse_buckets["CRITICAL_OR_HIGH"]["total"]
    crit_off = collapse_buckets["CRITICAL_OR_HIGH"]["off_comfort"]
    low_total = collapse_buckets["MODERATE_OR_LOW"]["total"]
    low_off = collapse_buckets["MODERATE_OR_LOW"]["off_comfort"]

    return {
        "series_count": len(ordered),
        "games_count": total_games,
        "player_game_records": total_player_games,
        "unknown_champions_count": len(unknown_champs),
        "unknown_champions": sorted(unknown_champs),
        "ban_eval_perspectives": ban_eval_games,
        "ban_exact_hits": ban_exact_hits,
        "ban_hit_rate_pct": round((ban_exact_hits / ban_eval_games) * 100, 1) if ban_eval_games else 0.0,
        "random_ban_baseline_pct": round((random_ban_baseline_sum / ban_eval_games) * 100, 1) if ban_eval_games else 0.0,
        "contested_hits": contested_hits,
        "contested_hit_rate_pct": round((contested_hits / ban_eval_games) * 100, 1) if ban_eval_games else 0.0,
        "random_contested_baseline_pct": round((random_contested_baseline_sum / ban_eval_games) * 100, 1) if ban_eval_games else 0.0,
        "g3plus_eval_perspectives": g3plus_ban_eval,
        "g3plus_ban_hit_rate_pct": round((g3plus_ban_hits / g3plus_ban_eval) * 100, 1) if g3plus_ban_eval else 0.0,
        "g3plus_contested_rate_pct": round((g3plus_contested_hits / g3plus_ban_eval) * 100, 1) if g3plus_ban_eval else 0.0,
        "collapse_calibration": {
            "critical_or_high_total": crit_total,
            "critical_or_high_off_comfort": crit_off,
            "critical_or_high_off_comfort_pct": round((crit_off / crit_total) * 100, 1) if crit_total else 0.0,
            "moderate_or_low_total": low_total,
            "moderate_or_low_off_comfort": low_off,
            "moderate_or_low_off_comfort_pct": round((low_off / low_total) * 100, 1) if low_total else 0.0,
        },
        "example_hits": example_hits,
        "example_misses": example_misses,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate FearlessEdge on real Cloud9/GRID pro series.")
    parser.add_argument("--max-series", type=int, default=24, help="Max series to download and evaluate")
    parser.add_argument("--json-out", type=str, default="", help="Optional path to write JSON metrics")
    args = parser.parse_args()

    rows = fetch_catalog_rows()
    selected = select_cohort_rows(rows, max_series=args.max_series)
    parsed_series: List[ParsedSeries] = []
    failed_series: List[str] = []

    for row in selected:
        sid = row.get("series_id", "?")
        try:
            ps = load_or_download_series(row)
            if ps is not None:
                parsed_series.append(ps)
            else:
                failed_series.append(sid)
        except Exception as exc:  # pragma: no cover - network/parse audit logging
            failed_series.append(f"{sid} ({exc})")

    report = evaluate_cohort(parsed_series)
    report["catalog_total_rows"] = len(rows)
    report["selected_series_attempted"] = len(selected)
    report["failed_or_empty_series"] = failed_series

    print(json.dumps(report, indent=2))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
