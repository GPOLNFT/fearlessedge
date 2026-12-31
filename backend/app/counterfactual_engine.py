"""
Sprint 2: Counterfactual Draft Intelligence Engine.

Deterministic strategic simulation for Fearless Draft:
- Module 1: Counterfactual Ban Simulator (state delta vs no-action & alternatives)
- Module 2: Pick Order Optimizer (early blind safety vs late counter/lockout denial)
- Module 3: Role Flex Intelligence (verified player flex vs champion meta flex vs insufficient)
- Module 4: Series Survival Optimizer (Hard vs Soft G3-G5 downstream opportunity cost)
- Module 5: Composition Intelligence (AP/AD, Engage, Disengage, Frontline, Scaling, Uncertainty)
- Module 6: Explainable Decisions (why #1 beat #2/#3, without claiming win probability)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Literal, Optional, Sequence, Set, Tuple

from .champion_meta import CHAMPION_META, analyze_comp, get_champ_flex_roles, get_champ_meta
from .draft_rules import normalize_champ_key
from .models import (
    BanRecommendation,
    CompAnalysis,
    ConfidenceLevel,
    CounterfactualAlternative,
    CounterfactualDecision,
    DraftPick,
    DraftStepAdvice,
    FearlessMode,
    PlayerPoolSummary,
    Role,
    SeriesFormat,
    Side,
)

FlexEvidenceTier = Literal[
    "VERIFIED_PLAYER_FLEX",
    "TEAM_OBSERVED_FLEX",
    "META_CHAMPION_FLEX",
    "SINGLE_ROLE_OR_INSUFFICIENT",
]


@dataclass(frozen=True)
class FlexAssessment:
    champion: str
    tier: FlexEvidenceTier
    verified_player_roles: List[Role]
    meta_roles: List[str]
    open_roles: List[str]
    uncertainty_note: str


def assess_champion_flex(
    champion: str,
    pools: Sequence[PlayerPoolSummary],
    filled_roles: Set[Role],
) -> FlexAssessment:
    """
    Distinguish verified player/team role experience from theoretical champion flex.
    Never treats theoretical flex possibilities as verified professional comfort.
    """
    ck = normalize_champ_key(champion)
    meta_roles = get_champ_flex_roles(champion)
    verified_roles: List[Role] = []
    for p in pools:
        for entry in p.champions:
            if normalize_champ_key(entry.champion) == ck and entry.games >= 2:
                if p.role not in verified_roles:
                    verified_roles.append(p.role)

    open_meta = [r for r in meta_roles if r not in filled_roles]
    if len(verified_roles) >= 2:
        tier: FlexEvidenceTier = "VERIFIED_PLAYER_FLEX"
        note = f"Verified across {len(verified_roles)} observed roles ({'/'.join(verified_roles)})."
    elif len(verified_roles) == 1 and len(open_meta) >= 2:
        tier = "TEAM_OBSERVED_FLEX"
        note = (
            f"Observed on {verified_roles[0]}; meta flex ({'/'.join(open_meta)}) "
            "lacks multi-role team evidence."
        )
    elif len(open_meta) >= 2:
        tier = "META_CHAMPION_FLEX"
        note = f"Theoretical champion flex ({'/'.join(open_meta)}) with insufficient player-role games."
    else:
        tier = "SINGLE_ROLE_OR_INSUFFICIENT"
        note = "Single-role profile or insufficient flex sample."

    return FlexAssessment(
        champion=champion,
        tier=tier,
        verified_player_roles=verified_roles,
        meta_roles=meta_roles,
        open_roles=open_meta,
        uncertainty_note=note,
    )


def evaluate_composition_intelligence(
    picks: Sequence[DraftPick],
) -> Dict[str, object]:
    """
    Evaluate AP/AD balance, engage, disengage/peel, frontline, waveclear, early,
    scaling, and blind-pick safety with explicit uncertainty warnings when sparse.
    """
    champs = [p.champion for p in picks if p.champion]
    base = analyze_comp(champs)
    peel_count = 0
    blind_safe_count = 0
    uncatalogued: List[str] = []
    norm_meta = {normalize_champ_key(k) for k in CHAMPION_META}

    for ch in champs:
        if normalize_champ_key(ch) not in norm_meta:
            uncatalogued.append(ch)
        meta = get_champ_meta(ch)
        if "Peel" in meta["traits"] or "Zone" in meta["traits"]:
            peel_count += 1
        if meta["blind_safe"]:
            blind_safe_count += 1

    n = len(champs)
    disengage_score = round((peel_count / n) * 100) if n > 0 else 0
    blind_safety_pct = round((blind_safe_count / n) * 100) if n > 0 else 0

    warnings = list(base.get("warnings", []))
    if n < 2:
        warnings.append("Low pick count (<2): composition structure has high uncertainty.")
    if uncatalogued:
        warnings.append(f"Missing champion metadata for {', '.join(uncatalogued)}; scores partial.")

    return {
        **base,
        "disengage_score": disengage_score,
        "blind_safety_pct": blind_safety_pct,
        "warnings": warnings,
        "has_uncertainty": n < 2 or bool(uncatalogued),
    }


def _total_comfort_depth(pools: Sequence[PlayerPoolSummary], filled_roles: Set[Role]) -> int:
    return sum(
        p.remaining_comfort_champions
        for p in pools
        if p.role not in filled_roles
    )


def _tightest_open_role(pools: Sequence[PlayerPoolSummary], filled_roles: Set[Role]) -> Optional[PlayerPoolSummary]:
    open_pools = [p for p in pools if p.role not in filled_roles]
    if not open_pools:
        return None
    return min(open_pools, key=lambda p: (p.remaining_comfort_champions, p.remaining_champions))


def _confidence_rank(conf: ConfidenceLevel) -> int:
    return {"HIGH": 3, "MEDIUM": 2, "LOW": 1, "INSUFFICIENT": 0}.get(conf, 0)


def build_counterfactual_decision(
    *,
    step_index: int,
    my_side: Side,
    series_format: SeriesFormat,
    fearless_mode: FearlessMode,
    current_game_number: int,
    ban_recs: Sequence[BanRecommendation],
    step_advice: Optional[DraftStepAdvice],
    my_pools: Sequence[PlayerPoolSummary],
    opp_pools: Sequence[PlayerPoolSummary],
    my_filled_roles: Set[Role],
    opp_filled_roles: Set[Role],
    my_picks: Sequence[DraftPick],
    opp_picks: Sequence[DraftPick],
) -> Optional[CounterfactualDecision]:
    """
    Simulate top legal draft alternatives for the active turn and quantify
    opponent impact, own-team cost, flex impact, and G3-G5 series survival.
    """
    if step_advice is None or step_advice.action == "COMPLETE":
        return None

    action = step_advice.action
    is_my_turn = step_advice.side == my_side
    if not is_my_turn:
        return None

    candidates = list(ban_recs[:4]) if action == "BAN" else list(step_advice.recommendations[:4])
    if not candidates:
        return None

    max_games = 3 if series_format == "Bo3" else 5
    future_games = max(0, max_games - current_game_number)
    opp_total_comfort = _total_comfort_depth(opp_pools, opp_filled_roles)
    my_total_comfort = _total_comfort_depth(my_pools, my_filled_roles)
    tightest_opp = _tightest_open_role(opp_pools, opp_filled_roles)
    my_comp_intel = evaluate_composition_intelligence(my_picks)
    opp_comp_intel = evaluate_composition_intelligence(opp_picks)

    # Index own-team comfort per champion for opportunity cost
    my_comfort_map: Dict[str, Tuple[Role, float]] = {}
    for mp in my_pools:
        if mp.role in my_filled_roles:
            continue
        for c in mp.champions:
            if c.status == "AVAILABLE":
                ck = normalize_champ_key(c.champion)
                prev = my_comfort_map.get(ck)
                if prev is None or c.comfort_score > prev[1]:
                    my_comfort_map[ck] = (mp.role, c.comfort_score)

    opp_comfort_map: Dict[str, Tuple[Role, float]] = {}
    for op in opp_pools:
        if op.role in opp_filled_roles:
            continue
        for c in op.champions:
            if c.status == "AVAILABLE":
                ck = normalize_champ_key(c.champion)
                prev = opp_comfort_map.get(ck)
                if prev is None or c.comfort_score > prev[1]:
                    opp_comfort_map[ck] = (op.role, c.comfort_score)

    is_early_pick = action == "PICK" and (
        (len(my_picks) if is_my_turn else len(opp_picks)) < 2
    )

    simulated: List[Tuple[float, CounterfactualAlternative]] = []

    for rec in candidates[:3]:
        ck = normalize_champ_key(rec.champion)
        opp_flex = assess_champion_flex(rec.champion, opp_pools, opp_filled_roles)
        my_flex = assess_champion_flex(rec.champion, my_pools, my_filled_roles)
        own_pair = my_comfort_map.get(ck)
        opp_pair = opp_comfort_map.get(ck)

        if action == "BAN":
            # Counterfactual: banning `rec.champion` removes it from both teams for THIS game only
            opp_drop = 1 if (opp_pair is not None and opp_pair[1] >= 55.0) else 0
            own_drop = 1 if (own_pair is not None and own_pair[1] >= 55.0) else 0
            opp_after = max(0, opp_total_comfort - opp_drop)
            my_after = max(0, my_total_comfort - own_drop)

            base_util = rec.priority_score if rec.priority_score is not None else rec.pinch_score
            # Survival & flex adjustment (interpretable, not win probability)
            flex_delta = 6.0 if opp_flex.tier in ("VERIFIED_PLAYER_FLEX", "TEAM_OBSERVED_FLEX") else 0.0
            survival_delta = 5.0 if (tightest_opp and tightest_opp.role == rec.target_role and tightest_opp.remaining_comfort_champions <= 3) else 0.0
            utility = round(base_util + flex_delta + survival_delta, 1)
            breakdown = {
                "base_priority": round(base_util, 1),
                "flex_modifier": round(flex_delta, 1),
                "survival_modifier": round(survival_delta, 1),
            }

            opp_impact = (
                f"Opponent open comfort {opp_total_comfort}->{opp_after} "
                f"({rec.target_role} share -{rec.comfort_share_removed_pct:.1f}%)."
                if opp_drop
                else f"Denies contested meta/series priority ({rec.champion}); opponent comfort depth stays {opp_total_comfort}."
            )
            own_cost = (
                f"Strips your {own_pair[0]} comfort ({own_pair[1]:.0f}); own comfort {my_total_comfort}->{my_after}."
                if own_drop and own_pair
                else f"Zero comfort loss to your open roles (own comfort stays {my_total_comfort})."
            )
            flex_impact = f"Flex ({opp_flex.tier.replace('_', ' ').lower()}): {opp_flex.uncertainty_note}"
            future_impact = (
                f"1-game ban only (not Series-Locked); preserves {rec.champion} for G{current_game_number + 1}+ "
                f"({future_games} future game(s) left)."
                if future_games > 0
                else "Final game of series: no future-game Fearless carryover."
            )
        else:
            # Counterfactual PICK: locks champion for remaining games under Hard Fearless
            cmeta = get_champ_meta(rec.champion)
            opp_locked_out = 1 if (fearless_mode == "hard" and opp_pair is not None and opp_pair[1] >= 55.0) else 0
            future_lock_weight = future_games * 4.0 if fearless_mode == "hard" else future_games * 1.5
            blind_bonus = 6.0 if (is_early_pick and cmeta["blind_safe"]) else (-4.0 if (is_early_pick and not cmeta["blind_safe"]) else 0.0)
            deny_bonus = 8.0 if opp_locked_out else 0.0
            base_pick_util = rec.priority_score if rec.priority_score is not None else rec.pinch_score
            utility = round(base_pick_util + blind_bonus + deny_bonus + future_lock_weight, 1)
            breakdown = {
                "base_pick_priority": round(base_pick_util, 1),
                "blind_order_modifier": round(blind_bonus, 1),
                "hard_deny_modifier": round(deny_bonus, 1),
                "series_lock_modifier": round(future_lock_weight, 1),
            }

            opp_impact = (
                f"Hard Fearless denies {rec.champion} from opponent {opp_pair[0]} for this game + {future_games} future game(s)."
                if opp_locked_out and opp_pair
                else f"Neutralizes {rec.champion} availability; opponent comfort depth stays {opp_total_comfort}."
            )
            own_cost = (
                f"Consumes {rec.champion} from your {rec.target_role} pool for "
                f"{future_games + 1} remaining game(s) ({'Hard' if fearless_mode == 'hard' else 'Soft'} Fearless)."
            )
            flex_impact = f"Your flex ({my_flex.tier.replace('_', ' ').lower()}): {my_flex.uncertainty_note}"
            order_note = "Early blind-safe priority" if (is_early_pick and cmeta["blind_safe"]) else (
                "Risky early blind (counterable)" if is_early_pick else "Late-phase targeted pick"
            )
            future_impact = (
                f"{order_note}; series survival removes 1 comfort slot from future G{current_game_number + 1}+."
                if future_games > 0
                else f"{order_note}; final game of series."
            )

        uncertainties: List[str] = []
        if rec.confidence in ("LOW", "INSUFFICIENT"):
            uncertainties.append(f"Low sample ({rec.sample_size}G)")
        if my_comp_intel["has_uncertainty"] or opp_comp_intel["has_uncertainty"]:
            uncertainties.append("Partial comp (<2 picks)")
        if opp_flex.tier == "META_CHAMPION_FLEX":
            uncertainties.append("Unverified flex")

        alt = CounterfactualAlternative(
            action=action,
            champion=rec.champion,
            target_role=rec.target_role,
            strategic_utility=utility,
            opponent_impact=opp_impact,
            own_team_cost=own_cost,
            flex_impact=flex_impact,
            future_series_impact=future_impact,
            evidence_summary=rec.evidence_summary or rec.reason,
            uncertainty_note="; ".join(uncertainties) if uncertainties else "Adequate historical sample.",
            confidence=rec.confidence,
            why_chosen_or_rejected="",
            utility_breakdown=breakdown,
        )
        simulated.append((utility, alt))

    simulated.sort(key=lambda x: (-x[0], normalize_champ_key(x[1].champion)))
    best_util, best_alt = simulated[0]
    alternatives: List[CounterfactualAlternative] = []
    for idx, (util, alt) in enumerate(simulated):
        if idx == 0:
            why = (
                f"Highest strategic utility ({util:.1f}) balancing opponent pressure, "
                f"own-pool cost, and {series_format} survival."
            )
        else:
            gap = round(best_util - util, 1)
            why = f"Rejected (-{gap:.1f} utility vs {best_alt.champion}): lower combined pressure/survival margin."
        alternatives.append(alt.model_copy(update={"why_chosen_or_rejected": why}))

    recommended = alternatives[0]
    runner_ups = alternatives[1:3]

    summary = (
        f"Recommend {recommended.action} {recommended.champion} ({recommended.target_role}, utility {recommended.strategic_utility:.1f}) "
        f"over {', '.join(r.champion for r in runner_ups) if runner_ups else 'no-action baseline'}: "
        f"{recommended.opponent_impact}"
    )

    return CounterfactualDecision(
        step_index=step_index,
        turn_label=step_advice.label,
        recommended=recommended,
        alternatives=runner_ups,
        decision_summary=summary,
        my_comp_uncertainty=bool(my_comp_intel["has_uncertainty"]),
        basis="heuristic",
    )
