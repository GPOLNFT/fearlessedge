from __future__ import annotations

import math
from collections import defaultdict
from datetime import date
from typing import Dict, List, Optional, Set, Tuple

from .champion_meta import analyze_comp, get_champ_meta
from .models import (
    BanRecommendation,
    ChampionPoolEntry,
    CompAnalysis,
    DraftStepAdvice,
    DuoSynergy,
    FearlessSimulationRequest,
    FearlessSimulationResponse,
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

# Official Riot 20-step competitive draft order
COMPETITIVE_DRAFT_ORDER: List[Tuple[str, str, Side, str]] = [
    ("Ban Phase 1", "BAN", "BLUE", "Blue Ban 1"),
    ("Ban Phase 1", "BAN", "RED", "Red Ban 1"),
    ("Ban Phase 1", "BAN", "BLUE", "Blue Ban 2"),
    ("Ban Phase 1", "BAN", "RED", "Red Ban 2"),
    ("Ban Phase 1", "BAN", "BLUE", "Blue Ban 3"),
    ("Ban Phase 1", "BAN", "RED", "Red Ban 3"),
    ("Pick Phase 1", "PICK", "BLUE", "Blue Pick 1"),
    ("Pick Phase 1", "PICK", "RED", "Red Pick 1"),
    ("Pick Phase 1", "PICK", "RED", "Red Pick 2"),
    ("Pick Phase 1", "PICK", "BLUE", "Blue Pick 2"),
    ("Pick Phase 1", "PICK", "BLUE", "Blue Pick 3"),
    ("Pick Phase 1", "PICK", "RED", "Red Pick 3"),
    ("Ban Phase 2", "BAN", "RED", "Red Ban 4"),
    ("Ban Phase 2", "BAN", "BLUE", "Blue Ban 4"),
    ("Ban Phase 2", "BAN", "RED", "Red Ban 5"),
    ("Ban Phase 2", "BAN", "BLUE", "Blue Ban 5"),
    ("Pick Phase 2", "PICK", "RED", "Red Pick 4"),
    ("Pick Phase 2", "PICK", "BLUE", "Blue Pick 4"),
    ("Pick Phase 2", "PICK", "BLUE", "Blue Pick 5"),
    ("Pick Phase 2", "PICK", "RED", "Red Pick 5"),
]


class FearlessDataStore:
    """In-memory index over parsed GRID JSONL series."""

    def __init__(self) -> None:
        self.series_by_id: Dict[str, ParsedSeries] = {}
        self.team_names: Dict[str, str] = {}

    def add_series(self, series: ParsedSeries) -> None:
        self.series_by_id[series.series_id] = series
        self.team_names[series.blue_team_id] = series.blue_team_name
        self.team_names[series.red_team_id] = series.red_team_name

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
                )
            )
        return summaries

    def get_team_player_stats(self, team_id: str) -> List[Tuple[str, PlayerGameStat]]:
        """Return (series_date, PlayerGameStat) tuples for the specified team."""
        rows: List[Tuple[str, PlayerGameStat]] = []
        for s in self.series_by_id.values():
            for ps in s.player_stats:
                if ps.team_id == team_id:
                    rows.append((s.date, ps))
        return rows


def _days_since(date_str: str, ref_date: Optional[date] = None) -> int:
    ref = ref_date or date(2026, 12, 13)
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
) -> Tuple[float, float]:
    """
    Pure statistical Bayesian-smoothed comfort & winrate calculation (0 AI credits).

    Returns (smoothed_win_rate_pct, comfort_score_0_100).
    """
    alpha = 3.0
    prior_wr = 0.50
    smoothed_wr = (wins + alpha * prior_wr) / (games + alpha)
    wr_component = min(100.0, max(0.0, smoothed_wr * 100.0))

    volume_component = min(100.0, (math.log1p(games) / math.log1p(12)) * 100.0)

    age_days = _days_since(most_recent_date)
    recency_component = 100.0 * math.exp(-age_days / 110.0)

    kda_component = min(100.0, (avg_kda / 6.0) * 80.0 + max(-15.0, min(20.0, avg_gd15 / 50.0)))
    kda_component = max(0.0, kda_component)

    comfort = (
        0.38 * wr_component
        + 0.36 * volume_component
        + 0.14 * recency_component
        + 0.12 * kda_component
    )
    return round(smoothed_wr * 100.0, 1), round(min(99.5, max(10.0, comfort)), 1)


def _build_team_pools(
    store: FearlessDataStore,
    team_id: str,
    locked_champions_for_team: Dict[str, LockedChampionInfo],
    current_bans_set: Set[str],
    current_picks_set: Set[str],
) -> List[PlayerPoolSummary]:
    rows = store.get_team_player_stats(team_id)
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
            avg_gd15 = sum(st.gold_diff_at_15 for _, st in stat_rows) / games
            last_date = max(d for d, _ in stat_rows)

            smoothed_wr, comfort = _compute_comfort_score(
                games=games,
                wins=wins,
                avg_kda=avg_kda,
                avg_gd15=avg_gd15,
                most_recent_date=last_date,
            )

            lock_info = locked_champions_for_team.get(champ.lower())
            is_banned = champ.lower() in current_bans_set
            is_picked = champ.lower() in current_picks_set

            status: str = "AVAILABLE"
            if lock_info is not None:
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
                    raw_win_rate=round((wins / games) * 100.0, 1),
                    smoothed_win_rate=smoothed_wr,
                    avg_kda=round(avg_kda, 2),
                    avg_gold_diff_15=round(avg_gd15, 0),
                    comfort_score=comfort,
                    last_played_date=last_date,
                    is_locked=lock_info is not None,
                    locked_in_game=lock_info.game_number if lock_info else None,
                    locked_by_side=lock_info.side if lock_info else None,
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
        if remaining_comfort <= 2 or remaining_count <= 2:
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
                champions=entries,
            )
        )

    return summaries


def _mine_team_duos(
    store: FearlessDataStore,
    team_id: str,
    unavailable_champs: Set[str],
) -> List[DuoSynergy]:
    """Extract historical JGL+MID, BOT+SUP, and TOP+JGL duo pairings from GRID JSONL."""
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
        avail = (ca.lower() not in unavailable_champs) and (cb.lower() not in unavailable_champs)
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
            return DraftStepAdvice(
                step_index=step_index,
                phase=phase,
                action="BAN",
                side=active_side,
                label=f"{label} (Your Turn — Pinch Opponent)",
                recommendations=ban_recs[:4],
            )
        # Opponent ban turn: anticipate what they will target from OUR pools
        threat_recs: List[BanRecommendation] = []
        for mp in my_pools:
            if mp.role in my_filled_roles:
                continue
            avail = [c for c in mp.champions if c.status == "AVAILABLE"]
            if not avail:
                continue
            total_c = sum(c.comfort_score for c in avail) or 1.0
            for c in avail[:2]:
                share = (c.comfort_score / total_c) * 100.0
                threat_recs.append(
                    BanRecommendation(
                        champion=c.champion,
                        ddragon=c.ddragon,
                        target_role=mp.role,
                        target_player=mp.player_name,
                        comfort_score=c.comfort_score,
                        smoothed_win_rate=c.smoothed_win_rate,
                        games_played=c.games,
                        comfort_share_removed_pct=round(share, 1),
                        pinch_score=round(c.comfort_score * 0.7 + share * 0.4, 1),
                        reason=f"High ban threat against {mp.player_name} ({c.comfort_score:.0f} comfort, {c.games}G).",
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
        )

    # PICK turn
    target_pools = my_pools if is_my_turn else opp_pools
    filled_roles = my_filled_roles if is_my_turn else opp_filled_roles
    comp = my_comp if is_my_turn else opp_comp
    need_ap = comp.picks_count >= 2 and comp.ap_count == 0
    need_engage = comp.picks_count >= 2 and comp.engage_score == 0

    pick_recs: List[BanRecommendation] = []
    for pool in target_pools:
        if pool.role in filled_roles:
            continue
        avail = [c for c in pool.champions if c.status == "AVAILABLE"]
        for c in avail[:3]:
            synergy_bonus = 0.0
            notes: List[str] = []
            if need_ap and c.damage_type == "AP":
                synergy_bonus += 14.0
                notes.append("fixes AP damage gap")
            if need_engage and "Engage" in c.traits:
                synergy_bonus += 12.0
                notes.append("adds hard Engage")
            if c.blind_safe and comp.picks_count < 3:
                synergy_bonus += 6.0
                notes.append("blind-safe")

            score = round(c.comfort_score + synergy_bonus, 1)
            note_str = f" · {', '.join(notes)}" if notes else ""
            pick_recs.append(
                BanRecommendation(
                    champion=c.champion,
                    ddragon=c.ddragon,
                    target_role=pool.role,
                    target_player=pool.player_name,
                    comfort_score=c.comfort_score,
                    smoothed_win_rate=c.smoothed_win_rate,
                    games_played=c.games,
                    comfort_share_removed_pct=0.0,
                    pinch_score=score,
                    reason=f"{pool.player_name} {pool.role} ({c.comfort_score:.0f} comfort, {c.smoothed_win_rate:.0f}% WR{note_str})",
                )
            )
    pick_recs.sort(key=lambda r: r.pinch_score, reverse=True)
    return DraftStepAdvice(
        step_index=step_index,
        phase=phase,
        action="PICK",
        side=active_side,
        label=f"{label} ({'Your Pick' if is_my_turn else 'Expected Opponent Pick'})",
        recommendations=pick_recs[:4],
    )


def simulate_fearless_draft(
    store: FearlessDataStore,
    req: FearlessSimulationRequest,
) -> FearlessSimulationResponse:
    """
    Simulate Hard or Soft Fearless Draft rules across Bo3/Bo5 and compute
    opponent champion pool depletion, comp balance, duo synergies, and optimal picks/bans.
    """
    locked_global: Dict[str, LockedChampionInfo] = {}
    locked_by_team: Dict[str, Dict[str, LockedChampionInfo]] = defaultdict(dict)
    all_locked_list: List[LockedChampionInfo] = []

    for game in req.prior_games:
        if game.game_number >= req.current_game_number:
            continue
        for side_label, tid, picks in (
            ("BLUE", game.blue_team_id, game.blue_picks),
            ("RED", game.red_team_id, game.red_picks),
        ):
            for pick in picks:
                key = pick.champion.strip().lower()
                if not key:
                    continue
                info = LockedChampionInfo(
                    champion=pick.champion,
                    game_number=game.game_number,
                    team_id=tid,
                    side=side_label,  # type: ignore[arg-type]
                    player_name=pick.player_name,
                    role=pick.role,
                )
                if key not in locked_global:
                    locked_global[key] = info
                    all_locked_list.append(info)
                locked_by_team[tid][key] = info

    if req.fearless_mode == "hard":
        opp_locks = locked_global
        my_locks = locked_global
    else:
        opp_locks = locked_by_team[req.opponent_team_id]
        my_locks = locked_by_team[req.my_team_id]

    current_bans_set = {b.strip().lower() for b in req.current_bans if b.strip()}
    current_picks_list = req.current_blue_picks + req.current_red_picks
    current_picks_set = {p.champion.strip().lower() for p in current_picks_list if p.champion.strip()}

    opponent_side: Side = "RED" if req.my_side_current_game == "BLUE" else "BLUE"
    opp_current_picks = (
        req.current_red_picks if opponent_side == "RED" else req.current_blue_picks
    )
    my_current_picks = (
        req.current_blue_picks if req.my_side_current_game == "BLUE" else req.current_red_picks
    )
    opp_filled_roles = {p.role for p in opp_current_picks if p.role}
    my_filled_roles = {p.role for p in my_current_picks if p.role}

    opponent_pools = _build_team_pools(
        store, req.opponent_team_id, opp_locks, current_bans_set, current_picks_set
    )
    my_pools = _build_team_pools(
        store, req.my_team_id, my_locks, current_bans_set, current_picks_set
    )

    ban_recs: List[BanRecommendation] = []
    my_available_by_champ: Dict[str, List[Tuple[Role, float]]] = defaultdict(list)
    for mp in my_pools:
        if mp.role in my_filled_roles:
            continue
        for c in mp.champions:
            if c.status == "AVAILABLE":
                my_available_by_champ[c.champion.lower()].append((mp.role, c.comfort_score))

    pick_denial_recs: List[BanRecommendation] = []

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
            reason = (
                f"Removes {share_removed:.1f}% of {opp_pool.player_name}'s remaining {opp_pool.role} comfort "
                f"({entry.games}G, {entry.smoothed_win_rate:.1f}% smoothed WR"
                + (
                    f"; only {opp_pool.remaining_comfort_champions} comfort picks left!"
                    if opp_pool.remaining_comfort_champions <= 3
                    else ")"
                )
            )
            ban_recs.append(
                BanRecommendation(
                    champion=entry.champion,
                    ddragon=entry.ddragon,
                    target_role=opp_pool.role,
                    target_player=opp_pool.player_name,
                    comfort_score=entry.comfort_score,
                    smoothed_win_rate=entry.smoothed_win_rate,
                    games_played=entry.games,
                    comfort_share_removed_pct=round(share_removed, 1),
                    pinch_score=pinch_score,
                    reason=reason,
                )
            )

            my_matches = my_available_by_champ.get(entry.champion.lower(), [])
            if my_matches:
                best_my_role, my_comfort = max(my_matches, key=lambda x: x[1])
                if my_comfort >= 55.0:
                    denial_score = round(pinch_score * 0.65 + my_comfort * 0.45, 1)
                    pick_denial_recs.append(
                        BanRecommendation(
                            champion=entry.champion,
                            ddragon=entry.ddragon,
                            target_role=opp_pool.role,
                            target_player=opp_pool.player_name,
                            comfort_score=my_comfort,
                            smoothed_win_rate=entry.smoothed_win_rate,
                            games_played=entry.games,
                            comfort_share_removed_pct=round(share_removed, 1),
                            pinch_score=denial_score,
                            reason=(
                                f"Flex/Deny for {best_my_role} ({my_comfort:.0f} comfort) while stripping "
                                f"{share_removed:.1f}% of {opp_pool.player_name}'s {opp_pool.role} pool."
                            ),
                        )
                    )

    ban_recs.sort(key=lambda r: r.pinch_score, reverse=True)
    pick_denial_recs.sort(key=lambda r: r.pinch_score, reverse=True)

    alerts: List[str] = []
    for p in opponent_pools:
        if p.depletion_risk == "CRITICAL":
            alerts.append(
                f"CRITICAL PINCH [{p.role} - {p.player_name}]: Only {p.remaining_comfort_champions} comfort "
                f"champions left ({p.remaining_champions}/{p.total_unique_champions} total). 1-2 bans force off-comfort!"
            )
        elif p.depletion_risk == "WARNING":
            alerts.append(
                f"POOL PRESSURE [{p.role} - {p.player_name}]: {p.pool_survival_pct:.0f}% pool remaining "
                f"({p.remaining_comfort_champions} comfort picks)."
            )

        # Remaining damage-profile vulnerability check
        avail = [c for c in p.champions if c.status == "AVAILABLE"]
        if p.role in ("MID", "TOP") and len(avail) >= 1 and len(avail) <= 4:
            ap_left = sum(1 for c in avail if c.damage_type == "AP")
            if ap_left == 0:
                alerts.append(
                    f"DAMAGE SKEW [{p.role} - {p.player_name}]: 0 AP champions left in pool — enemy comp forced AD!"
                )
        if p.remaining_blind_safe <= 1 and p.total_unique_champions >= 3:
            alerts.append(
                f"BLIND-PICK TRAP [{p.role} - {p.player_name}]: Only {p.remaining_blind_safe} blind-safe pick remaining!"
            )

    blue_comp_dict = analyze_comp([p.champion for p in req.current_blue_picks])
    red_comp_dict = analyze_comp([p.champion for p in req.current_red_picks])
    blue_comp = CompAnalysis(**blue_comp_dict)  # type: ignore[arg-type]
    red_comp = CompAnalysis(**red_comp_dict)  # type: ignore[arg-type]

    opp_unavailable = set(opp_locks.keys()) | current_bans_set | current_picks_set
    my_unavailable = set(my_locks.keys()) | current_bans_set | current_picks_set
    opponent_duos = _mine_team_duos(store, req.opponent_team_id, opp_unavailable)
    my_duos = _mine_team_duos(store, req.my_team_id, my_unavailable)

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
    )

    return FearlessSimulationResponse(
        my_team_id=req.my_team_id,
        my_team_name=store.team_names.get(req.my_team_id, req.my_team_id),
        opponent_team_id=req.opponent_team_id,
        opponent_team_name=store.team_names.get(req.opponent_team_id, req.opponent_team_id),
        series_format=req.series_format,
        fearless_mode=req.fearless_mode,
        current_game_number=req.current_game_number,
        locked_champions=all_locked_list,
        opponent_locked_count=len(opp_locks),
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
    )


def compute_macro_fingerprint(
    store: FearlessDataStore,
    team_id: str,
) -> MacroFingerprintResponse:
    """
    Pure statistical Early-Game Macro Fingerprint extracted directly from GRID JSONL events.
    """
    games_analyzed = 0
    series_ids: Set[str] = set()
    wins = 0
    blue_games = 0
    blue_wins = 0
    red_games = 0
    red_wins = 0
    total_duration = 0

    fb_count = 0
    fb_times: List[float] = []
    first_dragon_count = 0
    first_dragon_times: List[float] = []
    first_voidgrub_count = 0
    first_voidgrub_times: List[float] = []
    voidgrub_first_over_dragon = 0
    both_contested_games = 0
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

    for s in store.series_by_id.values():
        events_by_game: Dict[int, List[MacroEvent]] = defaultdict(list)
        for ev in s.macro_events:
            events_by_game[ev.game_number].append(ev)

        for ps in s.player_stats:
            if ps.team_id == team_id:
                lane_key = "BOT" if ps.role in ("BOT", "SUP") else ps.role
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
            total_duration += g.duration_seconds or 1850

            gevs = sorted(events_by_game.get(g.game_number, []), key=lambda e: e.timestamp_sec)

            fbs = [e for e in gevs if e.event_type == "first_blood"]
            if fbs:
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

            if drags and drags[0].team_id == team_id:
                first_dragon_count += 1
                first_dragon_times.append(drags[0].timestamp_sec)

            if grubs and grubs[0].team_id == team_id:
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

            if towers and towers[0].team_id == team_id:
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

    denom = max(1, games_analyzed)
    total_team_kills = max(1, sum(win_kills.values()))
    total_lane_kills = max(1, sum(lane_kills.values()))

    time_window_stats = [
        TimeWindowStat(
            window=w[0],
            avg_kills=round(win_kills[w[0]] / denom, 2),
            avg_deaths=round(win_deaths[w[0]] / denom, 2),
            kill_share_pct=round((win_kills[w[0]] / total_team_kills) * 100.0, 1),
            objective_count=round(win_objs[w[0]] / denom, 2),
        )
        for w in windows
    ]

    lane_stats: List[LanePressureStat] = []
    for lane in ("TOP", "JGL", "MID", "BOT"):
        kp_pct = (lane_kills[lane] / total_lane_kills) * 100.0
        fb_pct = (lane_fb[lane] / max(1, fb_count)) * 100.0
        tw_pct = (lane_tower[lane] / max(1, first_tower_count)) * 100.0
        gd15 = sum(lane_gd15[lane]) / max(1, len(lane_gd15[lane]))
        pressure_idx = round(
            min(99.0, max(15.0, kp_pct * 0.8 + fb_pct * 0.4 + tw_pct * 0.3 + max(-10.0, min(25.0, gd15 / 35.0)))),
            1,
        )
        lane_stats.append(
            LanePressureStat(
                lane=lane,  # type: ignore[arg-type]
                early_kill_participation_pct=round(kp_pct, 1),
                first_blood_share_pct=round(fb_pct, 1),
                first_tower_share_pct=round(tw_pct, 1),
                avg_gold_diff_15=round(gd15, 0),
                pressure_index=pressure_idx,
            )
        )

    early_kills_per_game = (win_kills["0-5m"] + win_kills["5-10m"] + win_kills["10-15m"]) / denom
    fb_rate = (fb_count / denom) * 100.0
    early_aggression = round(
        min(99.0, max(20.0, fb_rate * 0.45 + early_kills_per_game * 7.5 + (voidgrub_first_over_dragon / max(1, both_contested_games)) * 20.0)),
        1,
    )

    return MacroFingerprintResponse(
        team_id=team_id,
        team_name=store.team_names.get(team_id, team_id),
        games_analyzed=games_analyzed,
        series_analyzed=len(series_ids),
        win_rate_pct=round((wins / denom) * 100.0, 1),
        blue_win_rate_pct=round((blue_wins / max(1, blue_games)) * 100.0, 1),
        red_win_rate_pct=round((red_wins / max(1, red_games)) * 100.0, 1),
        first_blood_rate_pct=round(fb_rate, 1),
        avg_first_blood_sec=round(sum(fb_times) / len(fb_times), 1) if fb_times else None,
        first_dragon_rate_pct=round((first_dragon_count / denom) * 100.0, 1),
        avg_first_dragon_sec=round(sum(first_dragon_times) / len(first_dragon_times), 1)
        if first_dragon_times
        else None,
        first_voidgrub_rate_pct=round((first_voidgrub_count / denom) * 100.0, 1),
        avg_first_voidgrub_sec=round(sum(first_voidgrub_times) / len(first_voidgrub_times), 1)
        if first_voidgrub_times
        else None,
        voidgrub_over_dragon_priority_pct=round(
            (voidgrub_first_over_dragon / max(1, both_contested_games)) * 100.0, 1
        ),
        first_tower_rate_pct=round((first_tower_count / denom) * 100.0, 1),
        avg_first_tower_sec=round(sum(first_tower_times) / len(first_tower_times), 1)
        if first_tower_times
        else None,
        avg_game_duration_sec=round(total_duration / denom, 0),
        early_aggression_index=early_aggression,
        time_windows=time_window_stats,
        lane_pressure=lane_stats,
        early_heatmap_points=heatmap_points[:80],
    )


def generate_scouting_dossier(
    store: FearlessDataStore,
    req: FearlessSimulationRequest,
) -> ScoutingDossierResponse:
    """
    Generate a coach-ready Automated Scouting Dossier & Game 1->5 Pool Collapse Forecast
    with zero AI credits (pure statistical synthesis).
    """
    sim = simulate_fearless_draft(store, req)
    opp_macro = compute_macro_fingerprint(store, req.opponent_team_id)
    my_macro = compute_macro_fingerprint(store, req.my_team_id)

    max_games = 3 if req.series_format == "Bo3" else 5
    # Project Game 1..N pool collapse deterministically:
    # Use actual prior games where available, then simulate opponent picking their top comfort
    # (+1 cross-team contested pick in Hard Fearless) for future games.
    base_pools = _build_team_pools(store, req.opponent_team_id, {}, set(), set())
    collapse_curves: List[RoleCollapseCurve] = []

    for bp in base_pools:
        points: List[RoleCollapsePoint] = []
        avail_champs = list(bp.champions)
        prior_locked_names: Set[str] = {
            lc.champion.lower() for lc in sim.locked_champions
        }
        consumed = 0
        for gnum in range(1, max_games + 1):
            if gnum <= req.current_game_number:
                # Use exact locked count up to current game
                rem_list = [
                    c
                    for c in avail_champs
                    if (c.champion.lower() not in prior_locked_names or gnum == 1)
                ]
                if gnum == req.current_game_number:
                    sim_pool = next(p for p in sim.opponent_pools if p.role == bp.role)
                    rem_total = sim_pool.remaining_champions
                    rem_comfort = sim_pool.remaining_comfort_champions
                    surv = sim_pool.pool_survival_pct
                    risk = sim_pool.depletion_risk
                else:
                    # Game 1 baseline or interpolated prior game
                    step_drop = (gnum - 1) * (1.4 if req.fearless_mode == "hard" else 1.0)
                    rem_total = max(0, bp.total_unique_champions - int(round(step_drop)))
                    rem_comfort = max(
                        0,
                        sum(1 for c in avail_champs if c.comfort_score >= 55.0)
                        - int(round(step_drop)),
                    )
                    surv = round((rem_total / max(1, bp.total_unique_champions)) * 100.0, 1)
                    risk = "CRITICAL" if rem_comfort <= 2 else ("WARNING" if rem_comfort <= 4 or surv < 60 else "HEALTHY")
                consumed = bp.total_unique_champions - rem_total
            else:
                # Project 1.4 champs depleted per extra game in Hard Fearless, 1.0 in Soft
                consumed += 2 if (req.fearless_mode == "hard" and gnum % 2 == 0) else 1
                rem_total = max(0, bp.total_unique_champions - consumed)
                rem_comfort = max(
                    0,
                    sum(1 for c in avail_champs if c.comfort_score >= 55.0) - consumed,
                )
                surv = round((rem_total / max(1, bp.total_unique_champions)) * 100.0, 1)
                risk = "CRITICAL" if rem_comfort <= 2 else ("WARNING" if rem_comfort <= 4 or surv < 60 else "HEALTHY")

            points.append(
                RoleCollapsePoint(
                    game_number=gnum,
                    remaining_comfort=rem_comfort,
                    remaining_total=rem_total,
                    survival_pct=surv,
                    risk=risk,  # type: ignore[arg-type]
                )
            )

        collapse_curves.append(
            RoleCollapseCurve(
                role=bp.role,
                player_name=bp.player_name,
                baseline_comfort=sum(1 for c in avail_champs if c.comfort_score >= 55.0),
                baseline_total=bp.total_unique_champions,
                points=points,
            )
        )

    # Side selection recommendation
    blue_edge = my_macro.blue_win_rate_pct - my_macro.red_win_rate_pct
    opp_blind_shortage = [p for p in sim.opponent_pools if p.remaining_blind_safe <= 1]
    if blue_edge >= 4.0 or len(opp_blind_shortage) >= 2:
        rec_side: Side = "BLUE"
        side_reason = (
            f"Choose BLUE side: {my_macro.team_name} holds {my_macro.blue_win_rate_pct}% Blue WR vs "
            f"{my_macro.red_win_rate_pct}% Red WR, and first-pick pressure punishes {opp_macro.team_name}'s limited blind-safe options."
        )
    else:
        rec_side = "RED"
        side_reason = (
            f"Choose RED side: {my_macro.team_name} performs well on Red ({my_macro.red_win_rate_pct}% WR) "
            f"and gains R5 counterpick leverage against depleted {opp_macro.team_name} solo lanes."
        )

    # Weakest opponent role
    weakest_role = min(
        sim.opponent_pools, key=lambda p: (p.remaining_comfort_champions, p.pool_survival_pct)
    )
    top_lane = max(opp_macro.lane_pressure, key=lambda l: l.pressure_index)

    verdict = (
        f"Entering Game {req.current_game_number} ({req.fearless_mode.upper()} Fearless), "
        f"{opp_macro.team_name}'s primary fracture point is {weakest_role.role} ({weakest_role.player_name}: "
        f"{weakest_role.remaining_comfort_champions} comfort picks left). Target bans should focus on "
        f"{', '.join(b.champion for b in sim.ban_recommendations[:3])} while contesting early {top_lane.lane} pressure."
    )

    macro_bullets = [
        f"First Blood Threat: {opp_macro.team_name} secures FB in {opp_macro.first_blood_rate_pct}% of games (avg {int(opp_macro.avg_first_blood_sec or 240)}s), heavily favoring {top_lane.lane} ({top_lane.first_blood_share_pct}% FB share).",
        f"Objective Split: {opp_macro.team_name} prioritizes Voidgrubs over First Dragon {opp_macro.voidgrub_over_dragon_priority_pct}% of the time — mirror top-river vision at 5:45 or trade cross-map Dragon.",
        f"Strongest Lane: {top_lane.lane} (Pressure Index {top_lane.pressure_index}, GD@15 {top_lane.avg_gold_diff_15:+.0f}g).",
        f"Side Winrate Split: {opp_macro.team_name} wins {opp_macro.blue_win_rate_pct}% on Blue vs {opp_macro.red_win_rate_pct}% on Red.",
    ]

    md_lines = [
        f"# FearlessEdge Scouting Dossier: {sim.my_team_name} vs {sim.opponent_team_name}",
        f"- **Format:** {req.series_format} ({req.fearless_mode.title()} Fearless) · **Entering Game {req.current_game_number}**",
        f"- **Engine:** FearlessEdge Deterministic GRID Telemetry Solver (0 AI Credits)",
        "",
        "## 1. Executive Verdict & Side Selection",
        verdict,
        f"- **Recommended Side:** **{rec_side}** — {side_reason}",
        "",
        "## 2. Priority Ban Plan (Pinch Targets)",
    ]
    for idx, b in enumerate(sim.ban_recommendations[:5], 1):
        md_lines.append(
            f"{idx}. **{b.champion}** ({b.target_role} · {b.target_player}) — Pinch Score `{b.pinch_score}` · {b.reason}"
        )

    md_lines.extend(["", "## 3. Game 1 → Game " + str(max_games) + " Pool Collapse Forecast"])
    for curve in collapse_curves:
        pts_str = " | ".join(
            f"G{pt.game_number}: {pt.remaining_comfort} comfort ({pt.risk})" for pt in curve.points
        )
        md_lines.append(f"- **{curve.role} ({curve.player_name}):** {pts_str}")

    md_lines.extend(["", "## 4. Opponent Duo Synergies (From GRID Logs)"])
    for d in sim.opponent_duos[:4]:
        status = "OPEN" if d.available_now else "BROKEN/LOCKED"
        md_lines.append(
            f"- **{d.pair_type}:** {d.champ_a} ({d.player_a}) + {d.champ_b} ({d.player_b}) — {d.games}G, {d.win_rate_pct}% WR [{status}]"
        )

    md_lines.extend(["", "## 5. 0–15m Early-Game Macro Counter-Blueprint"])
    for b in macro_bullets:
        md_lines.append(f"- {b}")

    return ScoutingDossierResponse(
        matchup_title=f"{sim.my_team_name} vs {sim.opponent_team_name} — Game {req.current_game_number} Dossier",
        generated_by="FearlessEdge Deterministic Engine (0 AI Credits)",
        series_format=req.series_format,
        fearless_mode=req.fearless_mode,
        recommended_side=rec_side,
        side_rationale=side_reason,
        executive_verdict=verdict,
        opponent_collapse_curves=collapse_curves,
        priority_ban_plan=sim.ban_recommendations[:5],
        duo_threats=sim.opponent_duos[:4],
        macro_counter_bullets=macro_bullets,
        markdown_report="\n".join(md_lines),
    )
