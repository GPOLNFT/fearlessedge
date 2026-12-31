from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Dict, List, Literal, Optional, Set, Tuple

from .adaptive_draft import (
    CausalMetaStats,
    compute_causal_meta_stats,
    compute_series_repeat_bans,
    rank_adaptive_bans,
    rank_adaptive_picks,
)
from .champion_meta import analyze_comp, get_champ_flex_roles, get_champ_meta
from .counterfactual_engine import build_counterfactual_decision
from .draft_rules import (
    COMPETITIVE_DRAFT_ORDER,
    compute_fearless_locks,
    normalize_champ_key,
    validate_draft_state,
)
from .models import (
    BanRecommendation,
    ChampionPoolEntry,
    CompAnalysis,
    ConfidenceLevel,
    DataMode,
    DataProvenance,
    DraftEdgeSummary,
    DraftStepAdvice,
    DuoSynergy,
    FearlessSimulationRequest,
    FearlessSimulationResponse,
    FlexThreat,
    HeatmapPoint,
    LanePressureStat,
    LockedChampionInfo,
    MacroEvent,
    MacroFingerprintResponse,
    ParsedSeries,
    PlayerGameStat,
    PlayerPoolSummary,
    Role,
    RoleCollapseCurve,
    RoleCollapsePoint,
    ScoutingDossierResponse,
    Side,
    TeamSummary,
    TimeWindowStat,
)

ROLES: List[Role] = ["TOP", "JGL", "MID", "BOT", "SUP"]

TEAM_REGIONS: Dict[str, str] = {
    "C9": "LTA North",
    "TL": "LTA North",
    "FLY": "LTA North",
    "T1": "LCK",
    "GEN": "LCK",
    "G2": "LEC",
}


class DraftRuleError(ValueError):
    """Raised when a draft action or draft state violates LoL or Fearless rules."""


class MissingDataError(LookupError):
    """Raised when requested team/data is absent in the selected data mode."""


class FearlessDataStore:
    """In-memory index over parsed GRID JSONL series for a specific data mode."""

    def __init__(self, data_mode: DataMode) -> None:
        self.data_mode: DataMode = data_mode
        self.series_by_id: Dict[str, ParsedSeries] = {}
        self.team_names: Dict[str, str] = {}
        self.last_updated: str = datetime.now(timezone.utc).isoformat()

    def add_series(self, series: ParsedSeries) -> None:
        self.series_by_id[series.series_id] = series
        self.team_names[series.blue_team_id] = series.blue_team_name
        self.team_names[series.red_team_id] = series.red_team_name
        self.last_updated = datetime.now(timezone.utc).isoformat()

    def list_series(self) -> List[ParsedSeries]:
        return sorted(
            self.series_by_id.values(),
            key=lambda s: (s.date, s.series_id),
            reverse=True,
        )

    def list_teams(self) -> List[TeamSummary]:
        team_games: Dict[str, int] = defaultdict(int)
        team_wins: Dict[str, int] = defaultdict(int)
        team_series: Dict[str, Set[str]] = defaultdict(set)
        team_rosters: Dict[str, Dict[Role, Tuple[str, str]]] = defaultdict(dict)

        for s in self.series_by_id.values():
            team_series[s.blue_team_id].add(s.series_id)
            team_series[s.red_team_id].add(s.series_id)
            for g in s.games:
                team_games[g.blue_team_id] += 1
                team_games[g.red_team_id] += 1
                if g.winner_side == "BLUE":
                    team_wins[g.blue_team_id] += 1
                elif g.winner_side == "RED":
                    team_wins[g.red_team_id] += 1

            for ps in s.player_stats:
                prev = team_rosters[ps.team_id].get(ps.role)
                if prev is None or s.date >= prev[1]:
                    team_rosters[ps.team_id][ps.role] = (ps.player_name, s.date)

        summaries: List[TeamSummary] = []
        for tid, games_played in sorted(team_games.items()):
            wins = team_wins[tid]
            roster = {r: v[0] for r, v in team_rosters[tid].items()}
            summaries.append(
                TeamSummary(
                    team_id=tid,
                    team_name=self.team_names.get(tid, tid),
                    region=TEAM_REGIONS.get(tid, "GRID Pro"),
                    games_played=games_played,
                    series_played=len(team_series[tid]),
                    win_rate_pct=round((wins / games_played * 100.0) if games_played else 0.0, 1),
                    roster=roster,
                    data_mode=self.data_mode,
                    is_synthetic=(self.data_mode == "demo"),
                )
            )
        return summaries

    def latest_series_date(self) -> Optional[date]:
        dates: List[date] = []
        for s in self.series_by_id.values():
            try:
                dates.append(date.fromisoformat(s.date[:10]))
            except ValueError:
                pass
        return max(dates) if dates else None

    def get_team_player_stats(self, team_id: str) -> List[Tuple[str, PlayerGameStat]]:
        rows: List[Tuple[str, PlayerGameStat]] = []
        for s in self.series_by_id.values():
            for ps in s.player_stats:
                if ps.team_id == team_id:
                    rows.append((s.date, ps))
        return rows

    def count_team_matches(self, team_id: str) -> Tuple[int, int]:
        games = 0
        series_ids: Set[str] = set()
        for s in self.series_by_id.values():
            for g in s.games:
                if g.blue_team_id == team_id or g.red_team_id == team_id:
                    games += 1
                    series_ids.add(s.series_id)
        return games, len(series_ids)

    def count_head_to_head(self, team_a: str, team_b: str) -> Tuple[int, int]:
        games = 0
        series_ids: Set[str] = set()
        pair = {team_a, team_b}
        for s in self.series_by_id.values():
            for g in s.games:
                if {g.blue_team_id, g.red_team_id} == pair:
                    games += 1
                    series_ids.add(s.series_id)
        return games, len(series_ids)


def _confidence_from_games(games: int) -> ConfidenceLevel:
    if games >= 8:
        return "HIGH"
    if games >= 4:
        return "MEDIUM"
    if games >= 2:
        return "LOW"
    return "INSUFFICIENT"


def _build_provenance(
    store: FearlessDataStore,
    *,
    matches_count: int,
    series_count: int,
    observations_count: int,
    basis: str,
    note: str = "",
    head_to_head_matches: int = 0,
    head_to_head_series: int = 0,
) -> DataProvenance:
    is_demo = store.data_mode == "demo"
    if is_demo:
        source = "Synthetic Demo Dataset (GRID-compatible schema, non-real pro matches)"
    else:
        sources = sorted({s.data_source for s in store.series_by_id.values()})
        source = ", ".join(sources[:3]) if sources else "Live GRID / Uploaded JSONL (No series loaded)"

    conf = _confidence_from_games(matches_count)
    return DataProvenance(
        data_mode=store.data_mode,
        is_synthetic=is_demo,
        data_source=source,
        matches_count=matches_count,
        series_count=series_count,
        head_to_head_matches=head_to_head_matches,
        head_to_head_series=head_to_head_series,
        observations_count=observations_count,
        last_updated=store.last_updated,
        basis=basis if matches_count > 0 else "insufficient_data",  # type: ignore[arg-type]
        confidence_level=conf,
        note=note,
    )


def _days_since(date_str: str, ref_date: Optional[date] = None) -> int:
    ref = ref_date or date(2026, 12, 14)
    try:
        d = date.fromisoformat(date_str[:10])
        return max(0, (ref - d).days)
    except ValueError:
        return 30


def _compute_comfort_score(
    games: int,
    wins: int,
    avg_kda: float,
    avg_gd15: float,
    most_recent_date: str,
    ref_date: Optional[date] = None,
) -> Tuple[float, float]:
    """
    Heuristic comfort & Bayesian-smoothed winrate calculation (0 AI credits).
    Scales smoothly for 1-3 series Fearless scouting while separating winning/high-KDA
    champions (>=55 comfort) from losing/unproven picks (<55).
    """
    alpha = 2.0
    prior_wr = 0.50
    smoothed_wr = (wins + alpha * prior_wr) / (games + alpha)
    wr_component = min(100.0, max(0.0, smoothed_wr * 100.0))
    volume_component = min(100.0, (math.log1p(games) / math.log1p(6)) * 100.0)
    age_days = _days_since(most_recent_date, ref_date=ref_date)
    recency_component = max(30.0, 100.0 * math.exp(-age_days / 300.0))
    kda_component = min(100.0, (avg_kda / 5.5) * 80.0 + max(-15.0, min(20.0, avg_gd15 / 50.0)))
    kda_component = max(0.0, kda_component)

    comfort = (
        0.40 * wr_component
        + 0.34 * volume_component
        + 0.14 * recency_component
        + 0.12 * kda_component
    )
    return round(smoothed_wr * 100.0, 1), round(min(99.5, max(10.0, comfort)), 1)


def _build_team_pools(
    store: FearlessDataStore,
    team_id: str,
    locked_games_for_team: Dict[str, int],
    locked_side_lookup: Dict[str, Side],
    current_bans_set: Set[str],
    current_picks_set: Set[str],
) -> List[PlayerPoolSummary]:
    rows = store.get_team_player_stats(team_id)
    ref_date = store.latest_series_date()
    by_role: Dict[Role, Dict[str, List[Tuple[str, PlayerGameStat]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    role_player_latest: Dict[Role, Tuple[str, str]] = {}

    for s_date, ps in rows:
        by_role[ps.role][ps.champion].append((s_date, ps))
        prev = role_player_latest.get(ps.role)
        if prev is None or s_date >= prev[1]:
            role_player_latest[ps.role] = (ps.player_name, s_date)

    summaries: List[PlayerPoolSummary] = []
    for role in ROLES:
        champ_map = by_role.get(role, {})
        player_name = role_player_latest.get(role, (f"{team_id} {role}", ""))[0]
        entries: List[ChampionPoolEntry] = []
        total_games_role = 0

        for champ, stat_rows in champ_map.items():
            games = len(stat_rows)
            total_games_role += games
            wins = sum(1 for _, st in stat_rows if st.won)
            total_k = sum(st.kills for _, st in stat_rows)
            total_d = sum(st.deaths for _, st in stat_rows)
            total_a = sum(st.assists for _, st in stat_rows)
            avg_kda = (total_k + total_a) / max(1, total_d)
            avg_gd15 = sum(st.gold_diff_at_15 for _, st in stat_rows) / max(1, games)
            last_date = max(d for d, _ in stat_rows)

            smoothed_wr, comfort = _compute_comfort_score(
                games=games,
                wins=wins,
                avg_kda=avg_kda,
                avg_gd15=avg_gd15,
                most_recent_date=last_date,
                ref_date=ref_date,
            )

            ck = normalize_champ_key(champ)
            locked_game = locked_games_for_team.get(ck)
            is_banned = ck in current_bans_set
            is_picked = ck in current_picks_set

            status: str = "AVAILABLE"
            if locked_game is not None:
                status = "LOCKED_FEARLESS"
            elif is_banned:
                status = "BANNED"
            elif is_picked:
                status = "PICKED"

            meta = get_champ_meta(champ)
            entries.append(
                ChampionPoolEntry(
                    champion=champ,
                    ddragon=str(meta["ddragon"]),
                    damage_type=meta["damage"],  # type: ignore[arg-type]
                    traits=list(meta["traits"]),
                    blind_safe=bool(meta["blind_safe"]),
                    games=games,
                    wins=wins,
                    raw_win_rate=round((wins / games) * 100.0, 1) if games else 0.0,
                    smoothed_win_rate=smoothed_wr,
                    avg_kda=round(avg_kda, 2),
                    avg_gold_diff_15=round(avg_gd15, 0),
                    comfort_score=comfort,
                    last_played_date=last_date,
                    is_locked=locked_game is not None,
                    locked_in_game=locked_game,
                    locked_by_side=locked_side_lookup.get(ck),
                    is_current_banned=is_banned,
                    is_current_picked=is_picked,
                    status=status,  # type: ignore[arg-type]
                )
            )

        entries.sort(key=lambda e: (e.status != "AVAILABLE", -e.comfort_score, -e.games))

        total_unique = len(entries)
        available_entries = [e for e in entries if e.status == "AVAILABLE"]
        remaining_count = len(available_entries)
        comfort_threshold = 55.0
        remaining_comfort = sum(1 for e in available_entries if e.comfort_score >= comfort_threshold)
        remaining_blind = sum(1 for e in available_entries if e.blind_safe)

        survival_pct = round(
            (remaining_count / total_unique * 100.0) if total_unique else 0.0, 1
        )
        role_conf = _confidence_from_games(total_games_role)
        if total_unique == 0:
            risk = "INSUFFICIENT_DATA"
        elif remaining_comfort <= 2 or remaining_count <= 2:
            risk = "CRITICAL"
        elif remaining_comfort <= 4 or survival_pct < 60.0:
            risk = "WARNING"
        else:
            risk = "HEALTHY"

        summaries.append(
            PlayerPoolSummary(
                player_name=player_name,
                role=role,
                total_games_analyzed=total_games_role,
                total_unique_champions=total_unique,
                remaining_champions=remaining_count,
                remaining_comfort_champions=remaining_comfort,
                remaining_blind_safe=remaining_blind,
                pool_survival_pct=survival_pct,
                depletion_risk=risk,  # type: ignore[arg-type]
                confidence=role_conf,
                champions=entries,
            )
        )

    return summaries


def _mine_team_duos(
    store: FearlessDataStore,
    team_id: str,
    unavailable_champs: Set[str],
) -> List[DuoSynergy]:
    pair_specs: List[Tuple[str, Role, Role]] = [
        ("JGL+MID", "JGL", "MID"),
        ("BOT+SUP", "BOT", "SUP"),
        ("TOP+JGL", "TOP", "JGL"),
    ]
    agg: Dict[Tuple[str, Role, str, str, Role, str, str], List[bool]] = defaultdict(list)

    for s in store.series_by_id.values():
        by_game_role: Dict[Tuple[int, Role], PlayerGameStat] = {}
        for ps in s.player_stats:
            if ps.team_id == team_id:
                by_game_role[(ps.game_number, ps.role)] = ps

        game_nums = {g for g, _ in by_game_role.keys()}
        for gnum in game_nums:
            for pair_label, r_a, r_b in pair_specs:
                pa = by_game_role.get((gnum, r_a))
                pb = by_game_role.get((gnum, r_b))
                if pa and pb:
                    key = (
                        pair_label,
                        r_a,
                        pa.player_name,
                        pa.champion,
                        r_b,
                        pb.player_name,
                        pb.champion,
                    )
                    agg[key].append(pa.won)

    results: List[DuoSynergy] = []
    for (pair_label, r_a, pa_name, ca, r_b, pb_name, cb), outcomes in agg.items():
        games = len(outcomes)
        if games < 1:
            continue
        wins = sum(1 for w in outcomes if w)
        wr = round((wins / games) * 100.0, 1)
        avail = (normalize_champ_key(ca) not in unavailable_champs) and (
            normalize_champ_key(cb) not in unavailable_champs
        )
        results.append(
            DuoSynergy(
                pair_type=pair_label,
                role_a=r_a,
                player_a=pa_name,
                champ_a=ca,
                role_b=r_b,
                player_b=pb_name,
                champ_b=cb,
                games=games,
                wins=wins,
                win_rate_pct=wr,
                available_now=avail,
                confidence=_confidence_from_games(games),
            )
        )

    results.sort(key=lambda d: (not d.available_now, -d.games, -d.win_rate_pct))
    return results[:6]


def _build_step_advice(
    step_index: int,
    my_side: Side,
    ban_recs: List[BanRecommendation],
    my_pools: List[PlayerPoolSummary],
    opp_pools: List[PlayerPoolSummary],
    my_filled_roles: Set[Role],
    opp_filled_roles: Set[Role],
    my_comp: CompAnalysis,
    opp_comp: CompAnalysis,
    meta_stats: Optional[CausalMetaStats] = None,
    fearless_mode: FearlessMode = "hard",
    series_format: SeriesFormat = "Bo5",
    current_game_number: int = 1,
) -> DraftStepAdvice:
    if step_index >= len(COMPETITIVE_DRAFT_ORDER):
        return DraftStepAdvice(
            step_index=20,
            phase="Draft Complete",
            action="COMPLETE",
            side=None,
            label="All 20 Picks & Bans Locked — Ready for Stage",
            recommendations=[],
        )

    phase, action, active_side, label = COMPETITIVE_DRAFT_ORDER[step_index]
    is_my_turn = active_side == my_side

    if action == "BAN":
        if is_my_turn:
            fallback = (
                "Insufficient opponent match sample (<2 games per role); recommendations carry LOW confidence."
                if all(r.confidence in ("LOW", "INSUFFICIENT") for r in ban_recs)
                else None
            )
            return DraftStepAdvice(
                step_index=step_index,
                phase=phase,
                action="BAN",
                side=active_side,
                label=f"{label} (Your Turn — Pinch Opponent)",
                recommendations=ban_recs[:4],
                fallback_note=fallback,
            )

        threat_recs: List[BanRecommendation] = []
        for mp in my_pools:
            if mp.role in my_filled_roles:
                continue
            avail = [c for c in mp.champions if c.status == "AVAILABLE"]
            if not avail:
                continue
            total_c = sum(c.comfort_score for c in avail) or 1.0
            alts = [c.champion for c in avail[1:4]]
            for c in avail[:2]:
                share = (c.comfort_score / total_c) * 100.0
                conf = _confidence_from_games(c.games)
                threat_recs.append(
                    BanRecommendation(
                        action="BAN",
                        champion=c.champion,
                        ddragon=c.ddragon,
                        target_role=mp.role,
                        target_player=mp.player_name,
                        comfort_score=c.comfort_score,
                        smoothed_win_rate=c.smoothed_win_rate,
                        games_played=c.games,
                        comfort_share_removed_pct=round(share, 1),
                        pinch_score=round(c.comfort_score * 0.7 + share * 0.4, 1),
                        reason=f"Opponent likely targets {mp.player_name}'s {c.champion} ({share:.1f}% comfort share).",
                        evidence_summary=f"{c.games}G · {c.wins}W-{c.games - c.wins}L ({c.raw_win_rate}% WR) · {c.avg_kda} KDA · last {c.last_played_date}",
                        pool_impact=f"Would drop {mp.player_name}'s {mp.role} pool to {max(0, mp.remaining_champions - 1)} champions.",
                        alternatives=alts,
                        sample_size=c.games,
                        confidence=conf,
                        basis="heuristic",
                    )
                )
        threat_recs.sort(key=lambda r: r.pinch_score, reverse=True)
        return DraftStepAdvice(
            step_index=step_index,
            phase=phase,
            action="BAN",
            side=active_side,
            label=f"{label} (Predict Opponent Ban)",
            recommendations=threat_recs[:4],
            fallback_note=None if threat_recs else "No historical picks found for your open roles in active dataset.",
        )

    # PICK turn
    target_pools = my_pools if is_my_turn else opp_pools
    other_pools = opp_pools if is_my_turn else my_pools
    filled_roles = my_filled_roles if is_my_turn else opp_filled_roles
    other_filled_roles = opp_filled_roles if is_my_turn else my_filled_roles
    comp = my_comp if is_my_turn else opp_comp
    eff_meta = meta_stats or CausalMetaStats({}, {}, 0, 0, 0)

    ranked_picks = rank_adaptive_picks(
        target_pools=target_pools,
        other_pools=other_pools,
        filled_roles=filled_roles,
        other_filled_roles=other_filled_roles,
        comp=comp,
        meta_stats=eff_meta,
        fearless_mode=fearless_mode,
        series_format=series_format,
        current_game_number=current_game_number,
    )
    pick_recs: List[BanRecommendation] = []
    for cand in ranked_picks:
        notes = list(cand["notes"])  # type: ignore[arg-type]
        note_str = f" · {', '.join(notes)}" if notes else ""
        games_n = int(cand["games"])  # type: ignore[arg-type]
        wins_n = int(cand["wins"])  # type: ignore[arg-type]
        rem_champs = int(cand["remaining_champions"])  # type: ignore[arg-type]
        champ_name = str(cand["champion"])
        role_val: Role = cand["role"]  # type: ignore[assignment]
        player_val = str(cand["player"])
        pick_recs.append(
            BanRecommendation(
                action="PICK",
                champion=champ_name,
                ddragon=str(cand["ddragon"]),
                target_role=role_val,
                target_player=player_val,
                comfort_score=float(cand["comfort_score"]),  # type: ignore[arg-type]
                smoothed_win_rate=float(cand["smoothed_win_rate"]),  # type: ignore[arg-type]
                games_played=games_n,
                comfort_share_removed_pct=0.0,
                pinch_score=float(cand["score"]),  # type: ignore[arg-type]
                priority_score=float(cand["score"]),  # type: ignore[arg-type]
                reason=f"Recommended {role_val} pick for {player_val}{note_str}.",
                evidence_summary=f"{games_n}G · {wins_n}W-{games_n - wins_n}L ({cand['raw_win_rate']}% raw WR) · {cand['avg_kda']} KDA · last {cand['last_played_date']}",
                pool_impact=f"Locks {champ_name} for remaining series games; preserves {max(0, rem_champs - 1)} alternatives.",
                counterfactual_impact=(
                    f"Hard Fearless locks {champ_name} for both teams across remaining games."
                    if fearless_mode == "hard"
                    else f"Soft Fearless locks {champ_name} only for your future games."
                ),
                alternatives=list(cand["alternatives"]),  # type: ignore[arg-type]
                sample_size=games_n,
                confidence=_confidence_from_games(games_n),
                basis=cand["basis"],  # type: ignore[assignment]
            )
        )
    return DraftStepAdvice(
        step_index=step_index,
        phase=phase,
        action="PICK",
        side=active_side,
        label=f"{label} ({'Your Pick' if is_my_turn else 'Expected Opponent Pick'})",
        recommendations=pick_recs[:4],
        fallback_note=None
        if pick_recs
        else "Insufficient historical pool data for open roles in current dataset.",
    )


def _compute_flex_threats(
    opp_current_picks: List[DraftPick],
    opp_pools: List[PlayerPoolSummary],
    opp_filled_roles: Set[Role],
) -> List[FlexThreat]:
    pool_by_role = {p.role: p for p in opp_pools}
    threats: List[FlexThreat] = []
    for pick in opp_current_picks:
        raw_flex = [r for r in get_champ_flex_roles(pick.champion) if r in ("TOP", "JGL", "MID", "BOT", "SUP")]
        open_flex: List[Role] = [
            r for r in raw_flex if r not in opp_filled_roles or r == pick.role  # type: ignore[misc]
        ]
        if len(open_flex) < 2:
            continue
        constrained = [
            r
            for r in open_flex
            if r in pool_by_role and pool_by_role[r].remaining_comfort_champions <= 2
        ]
        roles_str = " / ".join(open_flex)
        if constrained:
            c_str = ", ".join(constrained)
            summary = (
                f"{pick.champion} flexes {roles_str}; {c_str} has "
                f"<=2 comfort picks left if flexed elsewhere."
            )
        else:
            summary = f"{pick.champion} threatens {roles_str} flex: delay counter-pick or squeeze secondary role."
        threats.append(
            FlexThreat(
                champion=pick.champion,
                possible_roles=open_flex,
                constrained_roles=constrained,
                summary=summary,
            )
        )
    return threats


def _compute_draft_edge_and_win_insights(
    *,
    my_side: Side,
    my_team_name: str,
    opp_team_name: str,
    blue_picks: List[DraftPick],
    red_picks: List[DraftPick],
    blue_comp: CompAnalysis,
    red_comp: CompAnalysis,
    my_pools: List[PlayerPoolSummary],
    opp_pools: List[PlayerPoolSummary],
    ban_recs: List[BanRecommendation],
    pick_denial_recs: List[BanRecommendation],
    opponent_duos: List[DuoSynergy],
) -> Tuple[DraftEdgeSummary, List[str]]:
    """
    Compute a strictly heuristic Draft State Edge indicator and concrete 'How to Win'
    coaching insights backed by observed pools and current Fearless lockouts.
    """
    def _lookup_comfort(picks: List[DraftPick], pools: List[PlayerPoolSummary]) -> float:
        by_champ = {
            normalize_champ_key(c.champion): c.comfort_score
            for p in pools
            for c in p.champions
        }
        scores = [by_champ.get(normalize_champ_key(pk.champion), 50.0) for pk in picks]
        return (sum(scores) / len(scores)) if scores else 50.0

    blue_pools = my_pools if my_side == "BLUE" else opp_pools
    red_pools = opp_pools if my_side == "BLUE" else my_pools

    def _side_power(comp: CompAnalysis, picks: List[DraftPick], pools: List[PlayerPoolSummary]) -> float:
        if comp.picks_count == 0:
            rem_comfort = sum(p.remaining_comfort_champions for p in pools)
            return 50.0 + min(6.0, rem_comfort * 0.2)
        comp_quality = (
            comp.engage_score * 0.25
            + comp.frontline_score * 0.25
            + comp.waveclear_score * 0.20
            + (comp.early_score + comp.scaling_score) * 0.15
        )
        damage_penalty = 0.0
        if comp.picks_count >= 3 and (comp.ap_count == 0 or (comp.ad_count == 0 and comp.mixed_count == 0)):
            damage_penalty = 7.5
        comfort_avg = _lookup_comfort(picks, pools)
        return comp_quality * 0.35 + comfort_avg * 0.55 - damage_penalty

    blue_raw = _side_power(blue_comp, blue_picks, blue_pools)
    red_raw = _side_power(red_comp, red_picks, red_pools)
    diff = max(-14.0, min(14.0, (blue_raw - red_raw) * 0.65))
    blue_pct = round(50.0 + diff, 1)
    red_pct = round(100.0 - blue_pct, 1)

    if abs(diff) < 1.5:
        favored: Literal["BLUE", "RED", "EVEN"] = "EVEN"  # type: ignore[name-defined]
        headline = "Even Draft State (Heuristic)"
    elif diff > 0:
        favored = "BLUE"
        headline = f"Blue +{diff:.1f}% Draft Edge (Heuristic)"
    else:
        favored = "RED"
        headline = f"Red +{abs(diff):.1f}% Draft Edge (Heuristic)"

    if blue_comp.picks_count == 0 and red_comp.picks_count == 0:
        blue_rem = sum(p.remaining_comfort_champions for p in blue_pools)
        red_rem = sum(p.remaining_comfort_champions for p in red_pools)
        rationale = f"Pre-draft comfort depth: Blue {blue_rem} vs Red {red_rem} open comfort picks."
    else:
        rationale = (
            f"Combines comp engage/frontline/damage mix (Blue {blue_comp.picks_count}p vs Red {red_comp.picks_count}p) "
            f"with observed player comfort. Not a calibrated win probability."
        )

    edge = DraftEdgeSummary(
        blue_edge_pct=blue_pct,
        red_edge_pct=red_pct,
        favored_side=favored,
        headline=headline,
        rationale=rationale,
        is_heuristic=True,
    )

    insights: List[str] = []
    if ban_recs:
        top_ban = ban_recs[0]
        sample_note = f" [{top_ban.sample_size}G sample]" if top_ban.sample_size < 4 else ""
        insights.append(
            f"Pinch {top_ban.target_player} ({top_ban.target_role}): Ban {top_ban.champion} to strip "
            f"{top_ban.comfort_share_removed_pct}% of their remaining comfort pool{sample_note}."
        )

    opp_comp = red_comp if my_side == "BLUE" else blue_comp
    if opp_comp.picks_count >= 2 and opp_comp.ap_count == 0:
        insights.append(
            f"Punish AD-Heavy Draft: {opp_team_name} has 0 AP carries locked — stack armor & frontline."
        )
    elif opp_comp.picks_count >= 3 and opp_comp.engage_score < 25:
        insights.append(
            f"Punish Low Engage: {opp_team_name} lacks reliable initiation ({opp_comp.engage_score}%) — control side-waves & Dragon setups."
        )
    elif pick_denial_recs:
        top_deny = pick_denial_recs[0]
        insights.append(
            f"Flex / Deny Angle: Pick {top_deny.champion} for {my_team_name} to deny "
            f"{top_deny.target_player}'s top {top_deny.target_role} fallback."
        )

    pinched_roles = [
        p for p in opp_pools if p.depletion_risk in ("CRITICAL", "WARNING") and p.total_unique_champions > 0
    ]
    if pinched_roles:
        tightest = min(pinched_roles, key=lambda p: (p.remaining_comfort_champions, p.remaining_champions))
        insights.append(
            f"Fearless Chokepoint: {tightest.player_name} ({tightest.role}) has only "
            f"{tightest.remaining_comfort_champions} comfort / {tightest.remaining_champions} total champions left."
        )
    elif opponent_duos and opponent_duos[0].available_now:
        duo = opponent_duos[0]
        insights.append(
            f"Break Open Duo ({duo.pair_type}): {duo.champ_a} + {duo.champ_b} "
            f"({duo.win_rate_pct}% WR across {duo.games}G) is still open."
        )

    if not insights:
        insights.append(
            "Insufficient observed match history for counter-plans — import more GRID series in LIVE DATA."
        )

    return edge, insights[:3]


def _series_matches_active_prior(series: ParsedSeries, req: FearlessSimulationRequest) -> bool:
    """Detect whether a stored series is the active series being replayed via prior_games."""
    if not req.prior_games:
        return False
    if {series.blue_team_id, series.red_team_id} != {req.my_team_id, req.opponent_team_id}:
        return False
    g1_req = next((g for g in req.prior_games if g.game_number == 1), None)
    g1_ser = next((g for g in series.games if g.game_number == 1), None)
    if g1_req is None or g1_ser is None:
        return False
    req_picks = {normalize_champ_key(p.champion) for p in g1_req.blue_picks + g1_req.red_picks if p.champion}
    ser_picks = {normalize_champ_key(p.champion) for p in g1_ser.blue_picks + g1_ser.red_picks if p.champion}
    return bool(req_picks) and req_picks == ser_picks


def simulate_fearless_draft(
    store: FearlessDataStore,
    req: FearlessSimulationRequest,
) -> FearlessSimulationResponse:
    """
    Simulate Hard or Soft Fearless Draft rules across Bo3/Bo5, enforcing strict validation
    and returning full provenance and explainable recommendations.
    """
    if req.my_team_id not in store.team_names or req.opponent_team_id not in store.team_names:
        raise MissingDataError(
            f"Team data unavailable in '{store.data_mode.upper()}' mode. "
            + (
                "Import real GRID series or upload a .jsonl file first."
                if store.data_mode == "live"
                else "Select valid seeded teams."
            )
        )

    validation = validate_draft_state(
        series_format=req.series_format,
        fearless_mode=req.fearless_mode,
        current_game_number=req.current_game_number,
        my_team_id=req.my_team_id,
        opponent_team_id=req.opponent_team_id,
        my_side_current_game=req.my_side_current_game,
        prior_games=req.prior_games,
        current_bans=req.current_bans,
        current_blue_picks=req.current_blue_picks,
        current_red_picks=req.current_red_picks,
    )
    if not validation.valid:
        raise DraftRuleError(validation.reason)

    locked_global_games: Dict[str, LockedChampionInfo] = {}
    all_locked_list: List[LockedChampionInfo] = []
    locked_side_lookup: Dict[str, Side] = {}

    for game in sorted(req.prior_games, key=lambda g: g.game_number):
        if game.game_number >= req.current_game_number:
            continue
        for side_label, tid, picks in (
            ("BLUE", game.blue_team_id, game.blue_picks),
            ("RED", game.red_team_id, game.red_picks),
        ):
            for pick in picks:
                ck = normalize_champ_key(pick.champion)
                if not ck:
                    continue
                if ck not in locked_global_games:
                    info = LockedChampionInfo(
                        champion=pick.champion,
                        game_number=game.game_number,
                        team_id=tid,
                        side=side_label,  # type: ignore[arg-type]
                        player_name=pick.player_name,
                        role=pick.role,
                    )
                    locked_global_games[ck] = info
                    all_locked_list.append(info)
                    locked_side_lookup[ck] = side_label  # type: ignore[assignment]

    _, my_locked_games, opp_locked_games = compute_fearless_locks(
        req.prior_games,
        req.current_game_number,
        req.fearless_mode,
        req.my_team_id,
        req.opponent_team_id,
    )

    current_bans_set = {normalize_champ_key(b) for b in req.current_bans if b.strip()}
    current_picks_list = req.current_blue_picks + req.current_red_picks
    current_picks_set = {
        normalize_champ_key(p.champion) for p in current_picks_list if p.champion.strip()
    }

    opponent_side: Side = "RED" if req.my_side_current_game == "BLUE" else "BLUE"
    opp_current_picks = (
        req.current_red_picks if opponent_side == "RED" else req.current_blue_picks
    )
    my_current_picks = (
        req.current_blue_picks if req.my_side_current_game == "BLUE" else req.current_red_picks
    )
    def _infer_filled_roles(picks: List[DraftPick]) -> Set[Role]:
        filled: Set[Role] = {p.role for p in picks if p.role}
        for p in picks:
            if not p.role:
                flex = [r for r in get_champ_flex_roles(p.champion) if r in ROLES]
                if len(flex) == 1:
                    filled.add(flex[0])  # type: ignore[arg-type]
        return filled

    opp_filled_roles = _infer_filled_roles(opp_current_picks)
    my_filled_roles = _infer_filled_roles(my_current_picks)

    opponent_pools = _build_team_pools(
        store,
        req.opponent_team_id,
        opp_locked_games,
        locked_side_lookup,
        current_bans_set,
        current_picks_set,
    )
    my_pools = _build_team_pools(
        store,
        req.my_team_id,
        my_locked_games,
        locked_side_lookup,
        current_bans_set,
        current_picks_set,
    )

    ban_recs: List[BanRecommendation] = []
    my_available_by_champ: Dict[str, List[Tuple[Role, float, int]]] = defaultdict(list)
    for mp in my_pools:
        if mp.role in my_filled_roles:
            continue
        for c in mp.champions:
            if c.status == "AVAILABLE":
                my_available_by_champ[normalize_champ_key(c.champion)].append(
                    (mp.role, c.comfort_score, c.games)
                )

    pick_denial_recs: List[BanRecommendation] = []

    causal_series = [
        s for s in store.series_by_id.values()
        if not _series_matches_active_prior(s, req)
    ]
    meta_stats = compute_causal_meta_stats(causal_series)
    repeat_ban_counts, n_prior_series_games = compute_series_repeat_bans(
        req.prior_games, req.current_game_number
    )
    champ_display_names: Dict[str, str] = {}
    for s in store.series_by_id.values():
        for g in s.games:
            for b in g.blue_bans + g.red_bans:
                ck = normalize_champ_key(b)
                if ck and ck not in champ_display_names:
                    champ_display_names[ck] = b
            for p in g.blue_picks + g.red_picks:
                ck = normalize_champ_key(p.champion)
                if ck and ck not in champ_display_names:
                    champ_display_names[ck] = p.champion
    for pg in req.prior_games:
        for b in pg.blue_bans + pg.red_bans:
            ck = normalize_champ_key(b)
            if ck and ck not in champ_display_names:
                champ_display_names[ck] = b

    unavailable_keys = set(opp_locked_games.keys()) | current_bans_set | current_picks_set
    adaptive_ban_cands = rank_adaptive_bans(
        opponent_pools=opponent_pools,
        opp_filled_roles=opp_filled_roles,
        my_available_by_champ=my_available_by_champ,
        meta_stats=meta_stats,
        repeat_ban_counts=repeat_ban_counts,
        n_prior_series_games=n_prior_series_games,
        unavailable_keys=unavailable_keys,
        champ_display_names=champ_display_names,
        series_format=req.series_format,
        fearless_mode=req.fearless_mode,
        current_game_number=req.current_game_number,
    )
    for cand in adaptive_ban_cands:
        ban_recs.append(
            BanRecommendation(
                action="BAN",
                champion=cand.champion,
                ddragon=cand.ddragon,
                target_role=cand.target_role,
                target_player=cand.target_player,
                comfort_score=cand.comfort_score,
                smoothed_win_rate=cand.smoothed_win_rate,
                games_played=cand.games_played,
                comfort_share_removed_pct=cand.comfort_share_removed_pct,
                pinch_score=cand.pinch_score,
                priority_score=cand.priority_score,
                opportunity_cost=cand.opportunity_cost,
                counterfactual_impact=cand.counterfactual_impact,
                reason=cand.reason,
                evidence_summary=cand.evidence_summary,
                pool_impact=cand.pool_impact,
                alternatives=cand.alternatives,
                sample_size=cand.confidence_games,
                confidence=_confidence_from_games(cand.confidence_games),
                basis="heuristic",
            )
        )

    for opp_pool in opponent_pools:
        if opp_pool.role in opp_filled_roles:
            continue
        avail = [c for c in opp_pool.champions if c.status == "AVAILABLE"]
        if not avail:
            continue
        total_avail_comfort = sum(c.comfort_score for c in avail)
        pinch_multiplier = 1.45 if opp_pool.remaining_comfort_champions <= 3 else (
            1.2 if opp_pool.remaining_comfort_champions <= 5 else 1.0
        )
        for entry in avail[:4]:
            share_removed = (
                (entry.comfort_score / total_avail_comfort) * 100.0
                if total_avail_comfort > 0
                else 0.0
            )
            pinch_score = round(
                (entry.comfort_score * 0.6 + share_removed * 0.8) * pinch_multiplier, 1
            )
            alts = [a.champion for a in avail if a.champion != entry.champion][:3]
            n_rem = opp_pool.remaining_comfort_champions
            pool_impact_str = (
                f"Removes {share_removed:.1f}% of remaining {opp_pool.role} comfort; "
                f"comfort picks drop {n_rem} -> {max(0, n_rem - (1 if entry.comfort_score >= 55.0 else 0))}."
            )
            my_matches = my_available_by_champ.get(normalize_champ_key(entry.champion), [])
            if my_matches:
                best_my_role, my_comfort, my_games = max(my_matches, key=lambda x: x[1])
                if my_comfort >= 55.0:
                    denial_score = round(pinch_score * 0.65 + my_comfort * 0.45, 1)
                    pick_denial_recs.append(
                        BanRecommendation(
                            action="PICK",
                            champion=entry.champion,
                            ddragon=entry.ddragon,
                            target_role=opp_pool.role,
                            target_player=opp_pool.player_name,
                            comfort_score=my_comfort,
                            smoothed_win_rate=entry.smoothed_win_rate,
                            games_played=my_games + entry.games,
                            comfort_share_removed_pct=round(share_removed, 1),
                            pinch_score=denial_score,
                            reason=f"Dual-value Flex/Deny for your {best_my_role} while stripping {opp_pool.player_name}.",
                            evidence_summary=f"Yours: {my_games}G ({my_comfort:.0f} comfort) · Opp: {entry.games}G ({entry.raw_win_rate}% WR)",
                            pool_impact=pool_impact_str,
                            alternatives=alts,
                            sample_size=min(my_games, entry.games),
                            confidence=_confidence_from_games(min(my_games, entry.games)),
                            basis="heuristic",
                        )
                    )

    pick_denial_recs.sort(key=lambda r: r.pinch_score, reverse=True)

    alerts: List[str] = []
    for p in opponent_pools:
        if p.depletion_risk == "INSUFFICIENT_DATA":
            alerts.append(
                f"INSUFFICIENT DATA [{p.role} - {p.player_name}]: No historical match observations in active dataset."
            )
            continue
        if p.depletion_risk == "CRITICAL":
            alerts.append(
                f"CRITICAL PINCH [{p.role} - {p.player_name}]: Only {p.remaining_comfort_champions} comfort "
                f"champions left ({p.remaining_champions}/{p.total_unique_champions} total). 1-2 bans force off-comfort."
            )
        elif p.depletion_risk == "WARNING":
            alerts.append(
                f"POOL PRESSURE [{p.role} - {p.player_name}]: {p.pool_survival_pct:.0f}% pool remaining "
                f"({p.remaining_comfort_champions} comfort picks)."
            )

        avail = [c for c in p.champions if c.status == "AVAILABLE"]
        if p.role in ("MID", "TOP") and 1 <= len(avail) <= 4:
            ap_left = sum(1 for c in avail if c.damage_type == "AP")
            if ap_left == 0:
                alerts.append(
                    f"DAMAGE SKEW [{p.role} - {p.player_name}]: 0 AP champions left in observed pool — enemy comp skews AD."
                )
        if p.remaining_blind_safe <= 1 and p.total_unique_champions >= 3:
            alerts.append(
                f"BLIND-PICK TRAP [{p.role} - {p.player_name}]: Only {p.remaining_blind_safe} blind-safe pick remaining."
            )

    blue_comp_dict = analyze_comp([p.champion for p in req.current_blue_picks])
    red_comp_dict = analyze_comp([p.champion for p in req.current_red_picks])
    blue_comp = CompAnalysis(**blue_comp_dict)  # type: ignore[arg-type]
    red_comp = CompAnalysis(**red_comp_dict)  # type: ignore[arg-type]

    opp_unavailable = set(opp_locked_games.keys()) | current_bans_set | current_picks_set
    my_unavailable = set(my_locked_games.keys()) | current_bans_set | current_picks_set
    opp_duos = _mine_team_duos(store, req.opponent_team_id, opp_unavailable)
    opponent_duos = opp_duos
    my_duos = _mine_team_duos(store, req.my_team_id, my_unavailable)
    flex_threats = _compute_flex_threats(opp_current_picks, opponent_pools, opp_filled_roles)

    step_advice = _build_step_advice(
        step_index=req.active_draft_step,
        my_side=req.my_side_current_game,
        ban_recs=ban_recs,
        my_pools=my_pools,
        opp_pools=opponent_pools,
        my_filled_roles=my_filled_roles,
        opp_filled_roles=opp_filled_roles,
        my_comp=blue_comp if req.my_side_current_game == "BLUE" else red_comp,
        opp_comp=red_comp if req.my_side_current_game == "BLUE" else blue_comp,
        meta_stats=meta_stats,
        fearless_mode=req.fearless_mode,
        series_format=req.series_format,
        current_game_number=req.current_game_number,
    )

    draft_edge, how_to_win = _compute_draft_edge_and_win_insights(
        my_side=req.my_side_current_game,
        my_team_name=store.team_names.get(req.my_team_id, req.my_team_id),
        opp_team_name=store.team_names.get(req.opponent_team_id, req.opponent_team_id),
        blue_picks=req.current_blue_picks,
        red_picks=req.current_red_picks,
        blue_comp=blue_comp,
        red_comp=red_comp,
        my_pools=my_pools,
        opp_pools=opponent_pools,
        ban_recs=ban_recs,
        pick_denial_recs=pick_denial_recs,
        opponent_duos=opponent_duos,
    )
    if flex_threats:
        ft = flex_threats[0]
        how_to_win = [*how_to_win[:2], f"Flex Radar: Respect {ft.champion} ({'/'.join(ft.possible_roles)}) flex threat."][:3]

    opp_games, opp_series = store.count_team_matches(req.opponent_team_id)
    my_games, my_series = store.count_team_matches(req.my_team_id)
    h2h_games, h2h_series = store.count_head_to_head(req.my_team_id, req.opponent_team_id)
    total_obs = sum(p.total_games_analyzed for p in opponent_pools) + sum(
        p.total_games_analyzed for p in my_pools
    )
    provenance = _build_provenance(
        store,
        matches_count=min(opp_games, my_games),
        series_count=max(opp_series, my_series),
        head_to_head_matches=h2h_games,
        head_to_head_series=h2h_series,
        observations_count=total_obs,
        basis="heuristic",
        note=(
            "Comfort & Pinch scores are heuristic indices derived from observed team match history "
            "(not just head-to-head), NOT calibrated win probabilities."
        ),
    )

    my_picks_cur = req.current_blue_picks if req.my_side_current_game == "BLUE" else req.current_red_picks
    opp_picks_cur = req.current_red_picks if req.my_side_current_game == "BLUE" else req.current_blue_picks
    counterfactual = build_counterfactual_decision(
        step_index=req.active_draft_step,
        my_side=req.my_side_current_game,
        series_format=req.series_format,
        fearless_mode=req.fearless_mode,
        current_game_number=req.current_game_number,
        ban_recs=ban_recs,
        step_advice=step_advice,
        my_pools=my_pools,
        opp_pools=opponent_pools,
        my_filled_roles=my_filled_roles,
        opp_filled_roles=opp_filled_roles,
        my_picks=my_picks_cur,
        opp_picks=opp_picks_cur,
    )

    if counterfactual is not None:
        cf_order = [counterfactual.recommended, *counterfactual.alternatives]
        cf_util_by_key = {
            normalize_champ_key(item.champion): item.strategic_utility
            for item in cf_order
        }
        if step_advice.action == "BAN" and step_advice.side == req.my_side_current_game:
            for idx_b, rec in enumerate(ban_recs):
                ck = normalize_champ_key(rec.champion)
                if ck in cf_util_by_key:
                    ban_recs[idx_b] = rec.model_copy(update={"priority_score": cf_util_by_key[ck]})
            ban_recs.sort(
                key=lambda r: (
                    -(r.priority_score if r.priority_score is not None else r.pinch_score),
                    -r.pinch_score,
                    normalize_champ_key(r.champion),
                )
            )
            step_advice = step_advice.model_copy(update={"recommendations": ban_recs[:4]})
        elif step_advice.action == "PICK" and step_advice.side == req.my_side_current_game:
            synced_picks = list(step_advice.recommendations)
            for idx_p, rec in enumerate(synced_picks):
                ck = normalize_champ_key(rec.champion)
                if ck in cf_util_by_key:
                    synced_picks[idx_p] = rec.model_copy(update={"priority_score": cf_util_by_key[ck]})
            synced_picks.sort(
                key=lambda r: (
                    -(r.priority_score if r.priority_score is not None else r.pinch_score),
                    -r.pinch_score,
                    normalize_champ_key(r.champion),
                )
            )
            step_advice = step_advice.model_copy(update={"recommendations": synced_picks[:4]})

    return FearlessSimulationResponse(
        provenance=provenance,
        my_team_id=req.my_team_id,
        my_team_name=store.team_names.get(req.my_team_id, req.my_team_id),
        opponent_team_id=req.opponent_team_id,
        opponent_team_name=store.team_names.get(req.opponent_team_id, req.opponent_team_id),
        series_format=req.series_format,
        fearless_mode=req.fearless_mode,
        current_game_number=req.current_game_number,
        locked_champions=all_locked_list,
        opponent_locked_count=len(opp_locked_games),
        total_locked_count=len(all_locked_list),
        opponent_pools=opponent_pools,
        my_pools=my_pools,
        ban_recommendations=ban_recs[:6],
        pick_denial_recommendations=pick_denial_recs[:4],
        critical_pinch_alerts=alerts,
        blue_comp=blue_comp,
        red_comp=red_comp,
        opponent_duos=opponent_duos,
        my_duos=my_duos,
        draft_step_advice=step_advice,
        draft_edge=draft_edge,
        how_to_win_insights=how_to_win,
        flex_threats=flex_threats,
        counterfactual_decision=counterfactual,
    )


def compute_macro_fingerprint(
    store: FearlessDataStore,
    team_id: str,
) -> MacroFingerprintResponse:
    """
    Compute Early-Game Macro Fingerprint with explicit separation of observed metrics
    versus heuristic indices, zero-division safety, and insufficient-sample guards.
    """
    if team_id not in store.team_names:
        raise MissingDataError(f"Team '{team_id}' not found in '{store.data_mode.upper()}' dataset.")

    games_analyzed = 0
    series_ids: Set[str] = set()
    wins = 0
    blue_games = 0
    blue_wins = 0
    red_games = 0
    red_wins = 0
    durations: List[int] = []

    fb_games_observed = 0
    fb_count = 0
    fb_times: List[float] = []
    drag_games_observed = 0
    first_dragon_count = 0
    first_dragon_times: List[float] = []
    grub_games_observed = 0
    first_voidgrub_count = 0
    first_voidgrub_times: List[float] = []
    voidgrub_first_over_dragon = 0
    both_contested_games = 0
    tower_games_observed = 0
    first_tower_count = 0
    first_tower_times: List[float] = []

    windows = [
        ("0-5m", 0.0, 300.0),
        ("5-10m", 300.0, 600.0),
        ("10-15m", 600.0, 900.0),
        ("15m+", 900.0, 99999.0),
    ]
    win_kills: Dict[str, int] = defaultdict(int)
    win_deaths: Dict[str, int] = defaultdict(int)
    win_objs: Dict[str, int] = defaultdict(int)

    lane_kills: Dict[str, int] = defaultdict(int)
    lane_fb: Dict[str, int] = defaultdict(int)
    lane_tower: Dict[str, int] = defaultdict(int)
    lane_gd15: Dict[str, List[int]] = defaultdict(list)
    heatmap_points: List[HeatmapPoint] = []
    observations = 0

    for s in store.series_by_id.values():
        events_by_game: Dict[int, List[MacroEvent]] = defaultdict(list)
        for ev in s.macro_events:
            events_by_game[ev.game_number].append(ev)

        for ps in s.player_stats:
            if ps.team_id == team_id:
                lane_key = "BOT" if ps.role in ("BOT", "SUP") else ps.role
                if ps.gold_diff_at_15 != 0:
                    lane_gd15[lane_key].append(ps.gold_diff_at_15)

        for g in s.games:
            if g.blue_team_id != team_id and g.red_team_id != team_id:
                continue
            games_analyzed += 1
            series_ids.add(s.series_id)
            team_side: Side = "BLUE" if g.blue_team_id == team_id else "RED"
            won = g.winner_side == team_side
            if won:
                wins += 1
            if team_side == "BLUE":
                blue_games += 1
                if won:
                    blue_wins += 1
            else:
                red_games += 1
                if won:
                    red_wins += 1
            if g.duration_seconds and g.duration_seconds > 0:
                durations.append(g.duration_seconds)

            gevs = sorted(events_by_game.get(g.game_number, []), key=lambda e: e.timestamp_sec)
            observations += len(gevs)

            fbs = [e for e in gevs if e.event_type == "first_blood"]
            if fbs:
                fb_games_observed += 1
                fb = fbs[0]
                if fb.team_id == team_id:
                    fb_count += 1
                    fb_times.append(fb.timestamp_sec)
                    lane = fb.lane or "MID"
                    if lane in ("TOP", "JGL", "MID", "BOT"):
                        lane_fb[lane] += 1

            drags = [e for e in gevs if e.event_type == "dragon"]
            grubs = [e for e in gevs if e.event_type == "voidgrub"]
            towers = [e for e in gevs if e.event_type == "tower"]

            if drags:
                drag_games_observed += 1
                if drags[0].team_id == team_id:
                    first_dragon_count += 1
                    first_dragon_times.append(drags[0].timestamp_sec)

            if grubs:
                grub_games_observed += 1
                if grubs[0].team_id == team_id:
                    first_voidgrub_count += 1
                    first_voidgrub_times.append(grubs[0].timestamp_sec)

            team_drags = [e for e in drags if e.team_id == team_id]
            team_grubs = [e for e in grubs if e.team_id == team_id]
            if team_drags or team_grubs:
                both_contested_games += 1
                first_team_drag = team_drags[0].timestamp_sec if team_drags else 99999.0
                first_team_grub = team_grubs[0].timestamp_sec if team_grubs else 99999.0
                if first_team_grub < first_team_drag:
                    voidgrub_first_over_dragon += 1

            if towers:
                tower_games_observed += 1
                if towers[0].team_id == team_id:
                    first_tower_count += 1
                    first_tower_times.append(towers[0].timestamp_sec)
                    tlane = towers[0].lane or "BOT"
                    if tlane in ("TOP", "JGL", "MID", "BOT"):
                        lane_tower[tlane] += 1

            for ev in gevs:
                wname = next(
                    (w[0] for w in windows if w[1] <= ev.timestamp_sec < w[2]), "15m+"
                )
                if ev.event_type == "kill":
                    if ev.team_id == team_id:
                        win_kills[wname] += 1
                        lane_key = ev.lane if ev.lane in ("TOP", "JGL", "MID", "BOT") else "MID"
                        lane_kills[lane_key] += 1
                        if ev.timestamp_sec <= 900.0 and ev.x is not None and ev.y is not None:
                            heatmap_points.append(
                                HeatmapPoint(
                                    x=ev.x,
                                    y=ev.y,
                                    event_type="kill",
                                    timestamp_sec=ev.timestamp_sec,
                                    lane=ev.lane or "MID",
                                )
                            )
                    else:
                        win_deaths[wname] += 1
                elif ev.event_type in ("dragon", "voidgrub", "herald", "baron", "tower"):
                    if ev.team_id == team_id:
                        win_objs[wname] += 1
                        if ev.timestamp_sec <= 900.0 and ev.x is not None and ev.y is not None:
                            heatmap_points.append(
                                HeatmapPoint(
                                    x=ev.x,
                                    y=ev.y,
                                    event_type=ev.event_type,
                                    timestamp_sec=ev.timestamp_sec,
                                    lane=ev.lane or "RIVER",
                                )
                            )

    sample_sufficient = games_analyzed >= 3
    total_team_kills = sum(win_kills.values())
    total_lane_kills = sum(lane_kills.values())

    time_window_stats = [
        TimeWindowStat(
            window=w[0],
            avg_kills=round(win_kills[w[0]] / games_analyzed, 2) if games_analyzed else 0.0,
            avg_deaths=round(win_deaths[w[0]] / games_analyzed, 2) if games_analyzed else 0.0,
            kill_share_pct=round((win_kills[w[0]] / total_team_kills) * 100.0, 1)
            if total_team_kills
            else 0.0,
            objective_count=round(win_objs[w[0]] / games_analyzed, 2) if games_analyzed else 0.0,
        )
        for w in windows
    ]

    lane_stats: List[LanePressureStat] = []
    for lane in ("TOP", "JGL", "MID", "BOT"):
        kp_pct = (lane_kills[lane] / total_lane_kills) * 100.0 if total_lane_kills else 0.0
        fb_pct = (lane_fb[lane] / fb_count) * 100.0 if fb_count else 0.0
        tw_pct = (lane_tower[lane] / first_tower_count) * 100.0 if first_tower_count else 0.0
        gd_vals = lane_gd15[lane]
        gd15 = round(sum(gd_vals) / len(gd_vals), 0) if gd_vals else None

        if sample_sufficient and (total_lane_kills > 0 or gd15 is not None):
            gd_term = max(-10.0, min(25.0, (gd15 or 0.0) / 35.0))
            pressure_idx = round(min(99.0, max(15.0, kp_pct * 0.8 + fb_pct * 0.4 + tw_pct * 0.3 + gd_term)), 1)
        else:
            pressure_idx = None

        lane_stats.append(
            LanePressureStat(
                lane=lane,  # type: ignore[arg-type]
                early_kill_participation_pct=round(kp_pct, 1),
                first_blood_share_pct=round(fb_pct, 1),
                first_tower_share_pct=round(tw_pct, 1),
                avg_gold_diff_15=gd15,
                pressure_index=pressure_idx,
            )
        )

    fb_rate = round((fb_count / fb_games_observed) * 100.0, 1) if fb_games_observed else None
    early_kills_per_game = (
        (win_kills["0-5m"] + win_kills["5-10m"] + win_kills["10-15m"]) / games_analyzed
        if games_analyzed
        else 0.0
    )
    if sample_sufficient and fb_rate is not None:
        grub_ratio = (voidgrub_first_over_dragon / both_contested_games) if both_contested_games else 0.0
        early_aggression: Optional[float] = round(
            min(99.0, max(20.0, fb_rate * 0.45 + early_kills_per_game * 7.5 + grub_ratio * 20.0)),
            1,
        )
    else:
        early_aggression = None

    provenance = _build_provenance(
        store,
        matches_count=games_analyzed,
        series_count=len(series_ids),
        observations_count=observations,
        basis="observed" if sample_sufficient else "insufficient_data",
        note=(
            "Observed rates and timestamps come directly from JSONL events. "
            "Early Aggression Index and Pressure Index are heuristic composite scores."
            if sample_sufficient
            else f"Insufficient sample ({games_analyzed}G < 3G minimum). Heuristic indices suppressed."
        ),
    )

    return MacroFingerprintResponse(
        provenance=provenance,
        team_id=team_id,
        team_name=store.team_names.get(team_id, team_id),
        games_analyzed=games_analyzed,
        series_analyzed=len(series_ids),
        sample_sufficient=sample_sufficient,
        win_rate_pct=round((wins / games_analyzed) * 100.0, 1) if games_analyzed else None,
        blue_win_rate_pct=round((blue_wins / blue_games) * 100.0, 1) if blue_games else None,
        red_win_rate_pct=round((red_wins / red_games) * 100.0, 1) if red_games else None,
        first_blood_rate_pct=fb_rate,
        avg_first_blood_sec=round(sum(fb_times) / len(fb_times), 1) if fb_times else None,
        first_dragon_rate_pct=round((first_dragon_count / drag_games_observed) * 100.0, 1)
        if drag_games_observed
        else None,
        avg_first_dragon_sec=round(sum(first_dragon_times) / len(first_dragon_times), 1)
        if first_dragon_times
        else None,
        first_voidgrub_rate_pct=round((first_voidgrub_count / grub_games_observed) * 100.0, 1)
        if grub_games_observed
        else None,
        avg_first_voidgrub_sec=round(sum(first_voidgrub_times) / len(first_voidgrub_times), 1)
        if first_voidgrub_times
        else None,
        voidgrub_over_dragon_priority_pct=round(
            (voidgrub_first_over_dragon / both_contested_games) * 100.0, 1
        )
        if both_contested_games
        else None,
        first_tower_rate_pct=round((first_tower_count / tower_games_observed) * 100.0, 1)
        if tower_games_observed
        else None,
        avg_first_tower_sec=round(sum(first_tower_times) / len(first_tower_times), 1)
        if first_tower_times
        else None,
        avg_game_duration_sec=round(sum(durations) / len(durations), 0) if durations else None,
        early_aggression_index=early_aggression,
        calculation_notes={
            "first_blood_rate_pct": "Observed: team First Blood count / games with FB event.",
            "voidgrub_over_dragon_priority_pct": "Observed: games team took Voidgrub before Dragon / contested objective games.",
            "early_aggression_index": "Heuristic (0-99): weighted blend of FB%, 0-15m kills/game, and Voidgrub priority (suppressed when <3 games).",
            "pressure_index": "Heuristic (15-99): weighted blend of lane kill share, FB share, first tower share, and GD@15 (suppressed when <3 games).",
        },
        time_windows=time_window_stats,
        lane_pressure=lane_stats,
        early_heatmap_points=heatmap_points[:80],
    )


def generate_scouting_dossier(
    store: FearlessDataStore,
    req: FearlessSimulationRequest,
) -> ScoutingDossierResponse:
    """
    Generate an automated Coach Scouting Dossier & Game 1->N Pool Collapse Forecast
    with transparent assumptions and explicit separation between observed games and projections.
    """
    sim = simulate_fearless_draft(store, req)
    opp_macro = compute_macro_fingerprint(store, req.opponent_team_id)
    my_macro = compute_macro_fingerprint(store, req.my_team_id)

    max_games = 3 if req.series_format == "Bo3" else 5
    base_pools = _build_team_pools(store, req.opponent_team_id, {}, {}, set(), set())
    my_base_pools = _build_team_pools(store, req.my_team_id, {}, {}, set(), set())
    my_top_by_role = {p.role: [c.champion for c in p.champions] for p in my_base_pools}

    collapse_curves: List[RoleCollapseCurve] = []

    # Build deterministic replay of prior games up to current_game_number, then transparent projections
    for bp in base_pools:
        points: List[RoleCollapsePoint] = []
        avail_champs = list(bp.champions)
        baseline_comfort = sum(1 for c in avail_champs if c.comfort_score >= 55.0)
        locked_so_far: Set[str] = set()

        for gnum in range(1, max_games + 1):
            assumed_picks: List[str] = []
            if gnum < req.current_game_number:
                # Use actual prior game picks if supplied
                matching_game = next(
                    (g for g in req.prior_games if g.game_number == gnum), None
                )
                if matching_game:
                    for p in matching_game.blue_picks + matching_game.red_picks:
                        if req.fearless_mode == "hard" or (
                            (p.side == "BLUE" and matching_game.blue_team_id == req.opponent_team_id)
                            or (p.side == "RED" and matching_game.red_team_id == req.opponent_team_id)
                        ):
                            locked_so_far.add(normalize_champ_key(p.champion))
                is_proj = False
            elif gnum == req.current_game_number:
                sim_pool = next(p for p in sim.opponent_pools if p.role == bp.role)
                locked_so_far = {
                    normalize_champ_key(c.champion)
                    for c in sim_pool.champions
                    if c.status == "LOCKED_FEARLESS"
                }
                is_proj = False
            else:
                # Transparent future projection: assume opponent picks highest remaining comfort champ
                # and under Hard Fearless, my team picks highest remaining non-locked champ for same role.
                is_proj = True
                opp_candidate = next(
                    (c.champion for c in avail_champs if normalize_champ_key(c.champion) not in locked_so_far),
                    None,
                )
                if opp_candidate:
                    locked_so_far.add(normalize_champ_key(opp_candidate))
                    opp_tag = opp_macro.team_name.split("(")[0].strip() if opp_macro.team_id.isdigit() else opp_macro.team_id
                    assumed_picks.append(f"{opp_tag}: {opp_candidate}")
                if req.fearless_mode == "hard":
                    my_candidate = next(
                        (
                            ch
                            for ch in my_top_by_role.get(bp.role, [])
                            if normalize_champ_key(ch) not in locked_so_far
                        ),
                        None,
                    )
                    if my_candidate:
                        locked_so_far.add(normalize_champ_key(my_candidate))
                        my_tag = my_macro.team_name.split("(")[0].strip() if my_macro.team_id.isdigit() else my_macro.team_id
                        assumed_picks.append(f"{my_tag}: {my_candidate}")

            rem_entries = [
                c for c in avail_champs if normalize_champ_key(c.champion) not in locked_so_far
            ]
            rem_total = len(rem_entries)
            rem_comfort = sum(1 for c in rem_entries if c.comfort_score >= 55.0)
            surv = round((rem_total / max(1, bp.total_unique_champions)) * 100.0, 1) if bp.total_unique_champions else 0.0
            if bp.total_unique_champions == 0:
                risk = "INSUFFICIENT_DATA"
            elif rem_comfort <= 2 or rem_total <= 2:
                risk = "CRITICAL"
            elif rem_comfort <= 4 or surv < 60.0:
                risk = "WARNING"
            else:
                risk = "HEALTHY"

            points.append(
                RoleCollapsePoint(
                    game_number=gnum,
                    is_projection=is_proj,
                    remaining_comfort=rem_comfort,
                    remaining_total=rem_total,
                    survival_pct=surv,
                    assumed_picks=assumed_picks,
                    risk=risk,  # type: ignore[arg-type]
                )
            )

        collapse_curves.append(
            RoleCollapseCurve(
                role=bp.role,
                player_name=bp.player_name,
                baseline_comfort=baseline_comfort,
                baseline_total=bp.total_unique_champions,
                historical_evidence_games=bp.total_games_analyzed,
                points=points,
            )
        )

    proj_start = min(max_games, req.current_game_number + 1)
    proj_range = f"G{proj_start}" if proj_start == max_games else f"G{proj_start}–G{max_games}"
    assumptions = [
        f"Fearless Mode: {req.fearless_mode.upper()} Fearless ({'both teams lock picked champions' if req.fearless_mode == 'hard' else 'each team locks only its own prior picks'}).",
        f"Observed baseline: Games 1–{req.current_game_number} reflect supplied prior drafts and {opp_macro.games_analyzed} historical matches.",
        f"Projected games ({proj_range}): assume opponent selects their highest-comfort remaining champion per role"
        + (" and your team denies/picks its top remaining champion in Hard Fearless." if req.fearless_mode == "hard" else "."),
        "Forecasts do not model stage bans, flex swaps, or patch shifts — treat projected games as directional stress tests.",
    ]

    if not my_macro.sample_sufficient or not opp_macro.sample_sufficient:
        rec_side: Optional[Side] = None
        side_reason = (
            f"Insufficient sample for confident side recommendation "
            f"({my_macro.team_id}: {my_macro.games_analyzed}G, {opp_macro.team_id}: {opp_macro.games_analyzed}G; minimum 3G required)."
        )
    else:
        my_blue = my_macro.blue_win_rate_pct or 0.0
        my_red = my_macro.red_win_rate_pct or 0.0
        opp_blind_shortage = [p for p in sim.opponent_pools if p.remaining_blind_safe <= 1]
        if (my_blue - my_red) >= 4.0 or len(opp_blind_shortage) >= 2:
            rec_side = "BLUE"
            side_reason = (
                f"Observed BLUE WR {my_blue}% vs RED WR {my_red}% ({my_macro.games_analyzed}G); "
                f"first-pick pressure stresses {opp_macro.team_name}'s {len(opp_blind_shortage)} blind-constrained role(s)."
            )
        else:
            rec_side = "RED"
            side_reason = (
                f"Observed RED WR {my_red}% vs BLUE WR {my_blue}% ({my_macro.games_analyzed}G); "
                f"R5 counterpick maximizes leverage against {opp_macro.team_name}."
            )

    weakest_role = min(
        sim.opponent_pools, key=lambda p: (p.remaining_comfort_champions, p.pool_survival_pct)
    )
    verdict = (
        f"Entering Game {req.current_game_number} ({req.fearless_mode.upper()} Fearless, {sim.provenance.confidence_level} confidence over "
        f"{opp_macro.games_analyzed}G), {opp_macro.team_name}'s tightest observed pool is {weakest_role.role} ({weakest_role.player_name}: "
        f"{weakest_role.remaining_comfort_champions} comfort / {weakest_role.remaining_champions} total remaining)."
    )

    macro_bullets: List[str] = []
    if not opp_macro.sample_sufficient:
        macro_bullets.append(
            f"Insufficient macro sample for {opp_macro.team_name} ({opp_macro.games_analyzed}G < 3G minimum). Collect additional GRID series before relying on macro tendencies."
        )
    else:
        top_lane = max(opp_macro.lane_pressure, key=lambda l: l.pressure_index or 0.0)
        if opp_macro.first_blood_rate_pct is not None:
            fb_sec = f"{int(opp_macro.avg_first_blood_sec)}s" if opp_macro.avg_first_blood_sec else "N/A"
            macro_bullets.append(
                f"Observed First Blood: {opp_macro.first_blood_rate_pct}% ({opp_macro.games_analyzed}G, avg {fb_sec}), highest share in {top_lane.lane} ({top_lane.first_blood_share_pct}%)."
            )
        if opp_macro.voidgrub_over_dragon_priority_pct is not None:
            macro_bullets.append(
                f"Observed Objective Priority: Voidgrubs before First Dragon in {opp_macro.voidgrub_over_dragon_priority_pct}% of contested games."
            )
        if top_lane.pressure_index is not None:
            gd_str = f"{top_lane.avg_gold_diff_15:+.0f}g" if top_lane.avg_gold_diff_15 is not None else "N/A"
            macro_bullets.append(
                f"Primary Pressure Lane (heuristic index {top_lane.pressure_index}): {top_lane.lane} (observed GD@15 {gd_str})."
            )
        if opp_macro.blue_win_rate_pct is not None and opp_macro.red_win_rate_pct is not None:
            macro_bullets.append(
                f"Observed Side Split: {opp_macro.blue_win_rate_pct}% Blue WR vs {opp_macro.red_win_rate_pct}% Red WR."
            )

    md_lines = [
        f"# FearlessEdge Scouting Dossier: {sim.my_team_name} vs {sim.opponent_team_name}",
        f"- **Data Mode:** `{sim.provenance.data_mode.upper()}` (`is_synthetic={sim.provenance.is_synthetic}`)",
        f"- **Source:** {sim.provenance.data_source}",
        f"- **Sample Size:** {opp_macro.games_analyzed} opponent games / {opp_macro.series_analyzed} series · **Confidence:** `{sim.provenance.confidence_level}`",
        f"- **Format:** {req.series_format} ({req.fearless_mode.title()} Fearless) · **Game {req.current_game_number}**",
        "",
        "## 1. Executive Verdict & Side Selection",
        verdict,
        f"- **Side Recommendation:** **{rec_side or 'INSUFFICIENT DATA'}** — {side_reason}",
        "",
        "## 2. Priority Ban Plan (Explainable Recommendations)",
    ]
    for idx, b in enumerate(sim.ban_recommendations[:5], 1):
        md_lines.append(
            f"{idx}. **{b.champion}** ({b.target_role} · {b.target_player}) [{b.confidence} / {b.basis}] — {b.reason} | Evidence: {b.evidence_summary} | Impact: {b.pool_impact}"
        )

    md_lines.extend(["", f"## 3. Game 1 → Game {max_games} Pool Collapse Forecast"])
    for a in assumptions:
        md_lines.append(f"> Assumption: {a}")
    for curve in collapse_curves:
        pts_str = " | ".join(
            f"G{pt.game_number}{' (proj)' if pt.is_projection else ''}: {pt.remaining_comfort} comfort ({pt.risk})"
            for pt in curve.points
        )
        md_lines.append(f"- **{curve.role} ({curve.player_name}, {curve.historical_evidence_games}G evidence):** {pts_str}")

    md_lines.extend(["", "## 4. Observed Macro Blueprint"])
    for b in macro_bullets:
        md_lines.append(f"- {b}")

    return ScoutingDossierResponse(
        provenance=sim.provenance,
        matchup_title=f"{sim.my_team_name} vs {sim.opponent_team_name} — Game {req.current_game_number} Dossier",
        generated_by="FearlessEdge Deterministic Engine (0 AI Credits)",
        series_format=req.series_format,
        fearless_mode=req.fearless_mode,
        recommended_side=rec_side,
        side_rationale=side_reason,
        executive_verdict=verdict,
        assumptions_summary=assumptions,
        opponent_collapse_curves=collapse_curves,
        priority_ban_plan=sim.ban_recommendations[:5],
        duo_threats=sim.opponent_duos[:4],
        macro_counter_bullets=macro_bullets,
        markdown_report="\n".join(md_lines),
    )
