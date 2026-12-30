"""
Adaptive Draft Priority Engine (Sprint 1).

Modular, deterministic, causal scoring for Fearless Draft ban and pick decisions:
- A. Meta Priority: strictly prior-series ban/pick prevalence in store.
- B. Series Threat: opponent comfort + prior-game bans in the active series.
- C. Role Pinch: opponent role comfort share stripped + tight-pool multiplier.
- D. Own-Pool Cost: opportunity cost of banning a champion your team values.
- E. Counterfactual Impact: downstream Game N -> MaxGames lockout & role-squeeze delta.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set, Tuple

from .champion_meta import get_champ_flex_roles, get_champ_meta
from .draft_rules import normalize_champ_key
from .models import (
    CompAnalysis,
    FearlessMode,
    GameDraft,
    PlayerPoolSummary,
    Role,
    SeriesFormat,
)

# Interpretable default weights (validated on 2025 causal backtest)
DEFAULT_BAN_WEIGHTS: Dict[str, float] = {
    "w_pinch": 1.0,
    "w_meta": 160.0,
    "w_repeat": 35.0,
    "w_own": 55.0,
    "w_flex": 8.0,
}

DEFAULT_PICK_WEIGHTS: Dict[str, float] = {
    "w_comfort": 1.0,
    "w_meta": 45.0,
    "w_deny": 25.0,
    "w_synergy": 1.0,
    "w_downstream": 6.0,
}


@dataclass(frozen=True)
class CausalMetaStats:
    ban_counts: Dict[str, int]
    pick_counts: Dict[str, int]
    max_ban_count: int
    max_pick_count: int
    total_games: int


@dataclass(frozen=True)
class AdaptiveBanCandidate:
    champion: str
    ddragon: str
    target_role: Role
    target_player: str
    comfort_score: float
    smoothed_win_rate: float
    games_played: int
    comfort_share_removed_pct: float
    pinch_score: float
    priority_score: float
    meta_norm: float
    repeat_norm: float
    own_cost_norm: float
    flex_bonus: float
    counterfactual_impact: str
    opportunity_cost: str
    reason: str
    evidence_summary: str
    pool_impact: str
    alternatives: List[str]
    confidence_games: int
    is_meta_expansion: bool


def compute_causal_meta_stats(series_iter: Sequence[object]) -> CausalMetaStats:
    """Aggregate ban and pick counts strictly from historical series in the store."""
    ban_counts: Counter[str] = Counter()
    pick_counts: Counter[str] = Counter()
    total_games = 0
    for s in series_iter:
        games = getattr(s, "games", ())
        for g in games:
            total_games += 1
            for b in getattr(g, "blue_bans", ()) + getattr(g, "red_bans", ()):
                ck = normalize_champ_key(b)
                if ck:
                    ban_counts[ck] += 1
            for p in getattr(g, "blue_picks", ()) + getattr(g, "red_picks", ()):
                ck = normalize_champ_key(getattr(p, "champion", ""))
                if ck:
                    pick_counts[ck] += 1
    return CausalMetaStats(
        ban_counts=dict(ban_counts),
        pick_counts=dict(pick_counts),
        max_ban_count=max(ban_counts.values(), default=0),
        max_pick_count=max(pick_counts.values(), default=0),
        total_games=total_games,
    )


def compute_series_repeat_bans(
    prior_games: Sequence[GameDraft],
    current_game_number: int,
) -> Tuple[Dict[str, int], int]:
    """Count prior-game bans in the active series (games < current_game_number)."""
    counts: Counter[str] = Counter()
    n_prior = 0
    for g in prior_games:
        if g.game_number >= current_game_number:
            continue
        n_prior += 1
        seen_in_game: Set[str] = set()
        for b in list(g.blue_bans) + list(g.red_bans):
            ck = normalize_champ_key(b)
            if ck and ck not in seen_in_game:
                seen_in_game.add(ck)
                counts[ck] += 1
    return dict(counts), n_prior


def _build_counterfactual_ban_delta(
    champion: str,
    target_role: Role,
    opp_pool: Optional[PlayerPoolSummary],
    share_removed: float,
    own_comfort: float,
    own_role: Optional[Role],
    remaining_future_games: int,
    fearless_mode: FearlessMode,
) -> Tuple[str, str]:
    """Describe counterfactual ban vs leave-open impact and own-pool opportunity cost."""
    flex_roles = get_champ_flex_roles(champion)
    flex_tag = f" ({'/'.join(flex_roles)} flex)" if len(flex_roles) >= 2 else ""

    if opp_pool is not None and opp_pool.total_unique_champions > 0:
        before_rem = opp_pool.remaining_comfort_champions
        strips_comfort = any(
            normalize_champ_key(c.champion) == normalize_champ_key(champion) and c.comfort_score >= 55.0
            for c in opp_pool.champions
            if c.status == "AVAILABLE"
        )
        after_rem = max(0, before_rem - (1 if strips_comfort else 0))
        cf_text = (
            f"Ban removes {champion}{flex_tag} for Game now: {target_role} comfort {before_rem}->{after_rem} "
            f"({share_removed:.1f}% pool share); leaving open risks opponent lock for "
            f"{remaining_future_games + 1 if fearless_mode == 'hard' else 1}G."
        )
    else:
        cf_text = (
            f"Ban denies high-priority meta/series pick {champion}{flex_tag} for this game without locking your own pool."
        )

    if own_comfort >= 55.0 and own_role is not None:
        opp_cost = f"High own-pool cost ({own_role} comfort {own_comfort:.0f}): banning removes one of your own options."
    elif own_comfort >= 40.0 and own_role is not None:
        opp_cost = f"Moderate own-pool cost ({own_role} comfort {own_comfort:.0f})."
    else:
        opp_cost = "Low own-pool cost (not a primary comfort pick for your roster)."

    return cf_text, opp_cost


def rank_adaptive_bans(
    *,
    opponent_pools: Sequence[PlayerPoolSummary],
    opp_filled_roles: Set[Role],
    my_available_by_champ: Dict[str, List[Tuple[Role, float, int]]],
    meta_stats: CausalMetaStats,
    repeat_ban_counts: Dict[str, int],
    n_prior_series_games: int,
    unavailable_keys: Set[str],
    champ_display_names: Dict[str, str],
    series_format: SeriesFormat,
    fearless_mode: FearlessMode,
    current_game_number: int,
    weights: Optional[Dict[str, float]] = None,
    k_meta: int = 8,
) -> List[AdaptiveBanCandidate]:
    """
    Build and rank ban candidates from:
    1) Opponent open-role top-4 comfort picks (preserving pinch_score semantics)
    2) Causal top-K meta bans in prior series
    3) Prior-game bans in the current series
    """
    w = weights or DEFAULT_BAN_WEIGHTS
    max_games = 3 if series_format == "Bo3" else 5
    remaining_future = max(0, max_games - current_game_number)

    # 1. Collect opponent role-pool top-4 entries (deduped by champion key keeping max pinch)
    best_by_key: Dict[str, AdaptiveBanCandidate] = {}

    for opp_pool in opponent_pools:
        if opp_pool.role in opp_filled_roles:
            continue
        avail = [c for c in opp_pool.champions if c.status == "AVAILABLE"]
        if not avail:
            continue
        total_avail_comfort = sum(c.comfort_score for c in avail)
        pinch_mult = (
            1.45
            if opp_pool.remaining_comfort_champions <= 3
            else (1.2 if opp_pool.remaining_comfort_champions <= 5 else 1.0)
        )
        alts_pool = [a.champion for a in avail]

        for entry in avail[:4]:
            ck = normalize_champ_key(entry.champion)
            if not ck or ck in unavailable_keys:
                continue
            share_removed = (
                (entry.comfort_score / total_avail_comfort) * 100.0
                if total_avail_comfort > 0
                else 0.0
            )
            pinch_score = round(
                (entry.comfort_score * 0.6 + share_removed * 0.8) * pinch_mult, 1
            )
            meta_c = meta_stats.ban_counts.get(ck, 0)
            meta_norm = (meta_c / meta_stats.max_ban_count) if meta_stats.max_ban_count > 0 else 0.0
            rep_c = repeat_ban_counts.get(ck, 0)
            rep_norm = (rep_c / n_prior_series_games) if n_prior_series_games > 0 else 0.0

            my_matches = my_available_by_champ.get(ck, [])
            if my_matches:
                best_my_role, my_comfort, _ = max(my_matches, key=lambda x: x[1])
            else:
                best_my_role, my_comfort = None, 0.0
            own_cost_norm = max(0.0, my_comfort - 55.0) / 44.5

            flex_roles = get_champ_flex_roles(entry.champion)
            open_flex = sum(1 for r in flex_roles if r not in opp_filled_roles)
            flex_bonus = 1.0 if open_flex >= 2 else 0.0

            priority_score = round(
                w["w_pinch"] * pinch_score
                + w["w_meta"] * meta_norm
                + w["w_repeat"] * rep_norm
                + w["w_flex"] * flex_bonus
                - w["w_own"] * own_cost_norm,
                1,
            )

            cf_text, opp_cost_text = _build_counterfactual_ban_delta(
                champion=entry.champion,
                target_role=opp_pool.role,
                opp_pool=opp_pool,
                share_removed=share_removed,
                own_comfort=my_comfort,
                own_role=best_my_role,
                remaining_future_games=remaining_future,
                fearless_mode=fearless_mode,
            )
            n_rem = opp_pool.remaining_comfort_champions
            reason = (
                f"Targets {opp_pool.player_name}'s {opp_pool.role} pool ({entry.games}G, {entry.raw_win_rate}% WR)"
                + (
                    f" — forces off-comfort (only {n_rem} comfort {'pick' if n_rem == 1 else 'picks'} left)."
                    if n_rem <= 3
                    else "."
                )
            )
            if rep_c > 0:
                reason += f" Banned in {rep_c} prior game(s) this series."
            elif meta_norm >= 0.45:
                reason += f" High causal meta ban priority ({meta_c} prior bans)."

            evidence_str = (
                f"{entry.games}G · {entry.wins}W-{entry.games - entry.wins}L "
                f"({entry.raw_win_rate}% raw WR, {entry.smoothed_win_rate}% Bayesian WR) · {entry.avg_kda} KDA"
            )
            new_comfort_left = max(0, n_rem - (1 if entry.comfort_score >= 55.0 else 0))
            pool_impact_str = (
                f"Removes {share_removed:.1f}% of remaining {opp_pool.role} comfort; "
                f"comfort picks drop {n_rem} -> {new_comfort_left}."
            )
            alts = [a for a in alts_pool if a != entry.champion][:3]

            cand = AdaptiveBanCandidate(
                champion=entry.champion,
                ddragon=entry.ddragon,
                target_role=opp_pool.role,
                target_player=opp_pool.player_name,
                comfort_score=entry.comfort_score,
                smoothed_win_rate=entry.smoothed_win_rate,
                games_played=entry.games,
                comfort_share_removed_pct=round(share_removed, 1),
                pinch_score=pinch_score,
                priority_score=priority_score,
                meta_norm=round(meta_norm, 3),
                repeat_norm=round(rep_norm, 3),
                own_cost_norm=round(own_cost_norm, 3),
                flex_bonus=flex_bonus,
                counterfactual_impact=cf_text,
                opportunity_cost=opp_cost_text,
                reason=reason,
                evidence_summary=evidence_str,
                pool_impact=pool_impact_str,
                alternatives=alts,
                confidence_games=entry.games,
                is_meta_expansion=False,
            )
            existing = best_by_key.get(ck)
            if existing is None or cand.priority_score > existing.priority_score:
                best_by_key[ck] = cand

    # 2. Expand candidate set with causal top-K meta bans + series repeat bans
    meta_ranked = sorted(
        (
            (ck, cnt)
            for ck, cnt in meta_stats.ban_counts.items()
            if ck not in unavailable_keys and cnt > 0
        ),
        key=lambda x: (-x[1], x[0]),
    )[:k_meta]
    expansion_keys: List[str] = [ck for ck, _ in meta_ranked]
    for ck, cnt in sorted(repeat_ban_counts.items(), key=lambda x: (-x[1], x[0])):
        if cnt > 0 and ck not in unavailable_keys and ck not in expansion_keys:
            expansion_keys.append(ck)

    open_roles_ordered = [p for p in opponent_pools if p.role not in opp_filled_roles]
    fallback_role: Role = open_roles_ordered[0].role if open_roles_ordered else "MID"
    fallback_player = open_roles_ordered[0].player_name if open_roles_ordered else "Opponent"

    for ck in expansion_keys:
        if ck in best_by_key:
            continue
        disp = champ_display_names.get(ck, ck.title())
        cmeta = get_champ_meta(disp)
        meta_c = meta_stats.ban_counts.get(ck, 0)
        meta_norm = (meta_c / meta_stats.max_ban_count) if meta_stats.max_ban_count > 0 else 0.0
        rep_c = repeat_ban_counts.get(ck, 0)
        rep_norm = (rep_c / n_prior_series_games) if n_prior_series_games > 0 else 0.0

        my_matches = my_available_by_champ.get(ck, [])
        if my_matches:
            best_my_role, my_comfort, _ = max(my_matches, key=lambda x: x[1])
        else:
            best_my_role, my_comfort = None, 0.0
        own_cost_norm = max(0.0, my_comfort - 55.0) / 44.5

        flex_roles = get_champ_flex_roles(disp)
        open_flex = sum(1 for r in flex_roles if r not in opp_filled_roles)
        flex_bonus = 1.0 if open_flex >= 2 else 0.0

        # Check if opponent has any lower-ranked history with this champion
        matched_opp_role: Role = fallback_role
        matched_opp_player = fallback_player
        matched_comfort = 0.0
        matched_wr = 50.0
        matched_games = 0
        for op in open_roles_ordered:
            for e in op.champions:
                if normalize_champ_key(e.champion) == ck and e.status == "AVAILABLE":
                    matched_opp_role = op.role
                    matched_opp_player = op.player_name
                    matched_comfort = e.comfort_score
                    matched_wr = e.smoothed_win_rate
                    matched_games = e.games
                    break
            if matched_games:
                break

        priority_score = round(
            w["w_meta"] * meta_norm
            + w["w_repeat"] * rep_norm
            + w["w_flex"] * flex_bonus
            - w["w_own"] * own_cost_norm,
            1,
        )
        cf_text, opp_cost_text = _build_counterfactual_ban_delta(
            champion=disp,
            target_role=matched_opp_role,
            opp_pool=None,
            share_removed=0.0,
            own_comfort=my_comfort,
            own_role=best_my_role,
            remaining_future_games=remaining_future,
            fearless_mode=fearless_mode,
        )
        reason_parts: List[str] = []
        if rep_c > 0:
            reason_parts.append(f"Series threat: banned in {rep_c} prior game(s) this series.")
        if meta_c > 0:
            reason_parts.append(f"High causal meta ban priority ({meta_c} prior bans).")
        if not reason_parts:
            reason_parts.append("Contested meta/series priority target.")

        best_by_key[ck] = AdaptiveBanCandidate(
            champion=disp,
            ddragon=cmeta["ddragon"],
            target_role=matched_opp_role,
            target_player=matched_opp_player,
            comfort_score=matched_comfort,
            smoothed_win_rate=matched_wr,
            games_played=matched_games,
            comfort_share_removed_pct=0.0,
            pinch_score=0.0,
            priority_score=priority_score,
            meta_norm=round(meta_norm, 3),
            repeat_norm=round(rep_norm, 3),
            own_cost_norm=round(own_cost_norm, 3),
            flex_bonus=flex_bonus,
            counterfactual_impact=cf_text,
            opportunity_cost=opp_cost_text,
            reason=" ".join(reason_parts),
            evidence_summary=f"Causal meta: {meta_c} bans · Series repeats: {rep_c} · Opp games: {matched_games}G",
            pool_impact="Denies contested meta/series priority pick without locking your own pool.",
            alternatives=[],
            confidence_games=max(matched_games, meta_c),
            is_meta_expansion=True,
        )

    ranked = sorted(
        best_by_key.values(),
        key=lambda c: (-c.priority_score, -c.pinch_score, normalize_champ_key(c.champion)),
    )
    return ranked


def rank_adaptive_picks(
    *,
    target_pools: Sequence[PlayerPoolSummary],
    other_pools: Sequence[PlayerPoolSummary],
    filled_roles: Set[Role],
    other_filled_roles: Set[Role],
    comp: CompAnalysis,
    meta_stats: CausalMetaStats,
    fearless_mode: FearlessMode,
    series_format: SeriesFormat,
    current_game_number: int,
    weights: Optional[Dict[str, float]] = None,
) -> List[Dict[str, object]]:
    """
    Rank pick candidates combining player comfort, comp needs, causal meta pick
    prevalence, and Hard Fearless dual-value denial / downstream series lockouts.
    """
    w = weights or DEFAULT_PICK_WEIGHTS
    max_games = 3 if series_format == "Bo3" else 5
    remaining_future = max(0, max_games - current_game_number)

    other_comfort_by_champ: Dict[str, Tuple[Role, float]] = {}
    for op in other_pools:
        if op.role in other_filled_roles:
            continue
        for c in op.champions:
            if c.status != "AVAILABLE":
                continue
            ck = normalize_champ_key(c.champion)
            prev = other_comfort_by_champ.get(ck)
            if prev is None or c.comfort_score > prev[1]:
                other_comfort_by_champ[ck] = (op.role, c.comfort_score)

    need_ap = comp.picks_count >= 2 and comp.ap_count == 0
    need_engage = comp.picks_count >= 2 and comp.engage_score == 0

    candidates: List[Dict[str, object]] = []
    for pool in target_pools:
        if pool.role in filled_roles:
            continue
        avail = [c for c in pool.champions if c.status == "AVAILABLE"]
        if not avail:
            continue
        alts = [c.champion for c in avail]
        for c in avail[:4]:
            ck = normalize_champ_key(c.champion)
            synergy_bonus = 0.0
            notes: List[str] = []
            if need_ap and c.damage_type == "AP":
                synergy_bonus += 14.0
                notes.append("addresses AP damage gap")
            if need_engage and "Engage" in c.traits:
                synergy_bonus += 12.0
                notes.append("adds hard Engage")
            if c.blind_safe and comp.picks_count < 3:
                synergy_bonus += 6.0
                notes.append("blind-safe")

            meta_p = meta_stats.pick_counts.get(ck, 0)
            meta_norm = (meta_p / meta_stats.max_pick_count) if meta_stats.max_pick_count > 0 else 0.0

            deny_pair = other_comfort_by_champ.get(ck)
            deny_norm = 0.0
            if deny_pair is not None and fearless_mode == "hard" and deny_pair[1] >= 55.0:
                deny_norm = max(0.0, deny_pair[1] - 55.0) / 44.5
                notes.append(f"denies opponent {deny_pair[0]} for rest of series")

            downstream_bonus = (remaining_future / 4.0) if (fearless_mode == "hard" and deny_norm > 0) else 0.0

            score = round(
                w["w_comfort"] * c.comfort_score
                + w["w_synergy"] * synergy_bonus
                + w["w_meta"] * meta_norm
                + w["w_deny"] * deny_norm
                + w["w_downstream"] * downstream_bonus,
                1,
            )
            candidates.append(
                {
                    "champion": c.champion,
                    "ddragon": c.ddragon,
                    "role": pool.role,
                    "player": pool.player_name,
                    "comfort_score": c.comfort_score,
                    "smoothed_win_rate": c.smoothed_win_rate,
                    "raw_win_rate": c.raw_win_rate,
                    "games": c.games,
                    "wins": c.wins,
                    "avg_kda": c.avg_kda,
                    "last_played_date": c.last_played_date,
                    "remaining_champions": pool.remaining_champions,
                    "score": score,
                    "notes": notes,
                    "alternatives": [a for a in alts if a != c.champion][:3],
                    "basis": "heuristic" if notes else "statistical",
                }
            )
    candidates.sort(key=lambda x: (-float(x["score"]), normalize_champ_key(str(x["champion"]))))
    return candidates
