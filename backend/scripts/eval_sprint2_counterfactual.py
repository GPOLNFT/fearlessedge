"""
Sprint 2 Counterfactual Scenario Evaluation.

Tests controlled synthetic & seeded scenarios across:
1. Legal ban alternatives comparison
2. Pick-order alternatives (early blind vs late counter-pick)
3. Hard vs Soft Fearless downstream G3/G4/G5 impact
4. Multi-role flex evidence tiers (verified vs theoretical vs insufficient)
5. Low-sample & missing-metadata composition uncertainty warnings
6. Strict DEMO/LIVE isolation
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.counterfactual_engine import assess_champion_flex, evaluate_composition_intelligence
from app.fearless_engine import FearlessDataStore, simulate_fearless_draft
from app.main import DEMO_STORE, bootstrap_store
from app.models import DraftPick, FearlessSimulationRequest, GameDraft


def run_scenarios() -> Dict[str, Any]:
    bootstrap_store()
    g1 = GameDraft(
        game_number=1,
        blue_team_id="C9",
        red_team_id="TL",
        blue_bans=["Skarner", "Vi", "Ashe"],
        red_bans=["Aurora", "Azir", "Rell"],
        blue_picks=[DraftPick(champion="Gnar", role="TOP", side="BLUE")],
        red_picks=[DraftPick(champion="Sejuani", role="JGL", side="RED")],
    )
    g2 = GameDraft(
        game_number=2,
        blue_team_id="C9",
        red_team_id="TL",
        blue_bans=["Yone", "K'Sante", "Orianna"],
        red_bans=["Rumble", "Maokai", "Caitlyn"],
        blue_picks=[DraftPick(champion="Varus", role="BOT", side="BLUE")],
        red_picks=[DraftPick(champion="Leona", role="SUP", side="RED")],
    )

    # 1. Legal Ban Alternatives (Game 3, Step 0)
    ban_sim = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=3,
            my_side_current_game="BLUE",
            prior_games=[g1, g2],
            active_draft_step=0,
        ),
    )

    # 2. Early Pick Order (Step 6 = B1) vs Late Pick Order (Step 17 = B4)
    early_pick = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=3,
            my_side_current_game="BLUE",
            prior_games=[g1, g2],
            current_bans=["Skarner", "Vi", "Ashe", "Aurora", "Azir", "Rell"],
            active_draft_step=6,
        ),
    )
    late_pick = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=3,
            my_side_current_game="BLUE",
            prior_games=[g1, g2],
            current_bans=["Skarner", "Vi", "Ashe", "Aurora", "Azir", "Rell", "Maokai", "Caitlyn", "Braum", "Nautilus"],
            current_blue_picks=[
                DraftPick(champion="Corki", role="MID", side="BLUE"),
                DraftPick(champion="Viego", role="JGL", side="BLUE"),
                DraftPick(champion="Kalista", role="BOT", side="BLUE"),
            ],
            current_red_picks=[
                DraftPick(champion="Rumble", role="TOP", side="RED"),
                DraftPick(champion="Jhin", role="BOT", side="RED"),
                DraftPick(champion="Alistar", role="SUP", side="RED"),
            ],
            active_draft_step=17,
        ),
    )

    # 3. Hard vs Soft Fearless downstream G3->G5 impact
    soft_pick = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="soft",
            current_game_number=3,
            my_side_current_game="BLUE",
            prior_games=[g1, g2],
            current_bans=["Skarner", "Vi", "Ashe", "Aurora", "Azir", "Rell"],
            active_draft_step=6,
        ),
    )

    # 4. Multi-role flex evidence check
    flex_aurora = assess_champion_flex("Aurora", ban_sim.opponent_pools, set())
    flex_unknown = assess_champion_flex("UnknownTestChamp", ban_sim.opponent_pools, set())

    # 5. Low-sample / missing metadata composition uncertainty
    sparse_comp = evaluate_composition_intelligence([DraftPick(champion="UnknownTestChamp", role="MID", side="BLUE")])

    # 6. Strict DEMO/LIVE isolation
    empty_live = FearlessDataStore("live")
    live_isolated = "C9" not in empty_live.team_names

    # 7. Behavioral invariants: breakdown sum consistency, Hard > Soft series lock weight,
    #    and own-pool opportunity cost penalty verification
    cf_ban = ban_sim.counterfactual_decision
    breakdown_exact = False
    if cf_ban is not None:
        rec_b = cf_ban.recommended
        breakdown_exact = abs(sum(rec_b.utility_breakdown.values()) - rec_b.strategic_utility) < 0.2

    hard_lock_mod = (
        early_pick.counterfactual_decision.recommended.utility_breakdown.get("series_lock_modifier", 0.0)
        if early_pick.counterfactual_decision
        else 0.0
    )
    soft_lock_mod = (
        soft_pick.counterfactual_decision.recommended.utility_breakdown.get("series_lock_modifier", 0.0)
        if soft_pick.counterfactual_decision
        else 0.0
    )
    hard_exceeds_soft_lock = hard_lock_mod > soft_lock_mod

    return {
        "ban_scenario": {
            "recommended": ban_sim.counterfactual_decision.recommended.model_dump() if ban_sim.counterfactual_decision else None,
            "alternatives_count": len(ban_sim.counterfactual_decision.alternatives) if ban_sim.counterfactual_decision else 0,
        },
        "early_vs_late_pick": {
            "early_future_note": early_pick.counterfactual_decision.recommended.future_series_impact if early_pick.counterfactual_decision else "",
            "late_future_note": late_pick.counterfactual_decision.recommended.future_series_impact if late_pick.counterfactual_decision else "",
        },
        "hard_vs_soft_pick": {
            "hard_own_cost": early_pick.counterfactual_decision.recommended.own_team_cost if early_pick.counterfactual_decision else "",
            "soft_own_cost": soft_pick.counterfactual_decision.recommended.own_team_cost if soft_pick.counterfactual_decision else "",
            "hard_lock_modifier": hard_lock_mod,
            "soft_lock_modifier": soft_lock_mod,
            "hard_exceeds_soft_lock": hard_exceeds_soft_lock,
        },
        "flex_tiers": {
            "aurora_tier": flex_aurora.tier,
            "aurora_note": flex_aurora.uncertainty_note,
            "unknown_tier": flex_unknown.tier,
        },
        "composition_uncertainty": {
            "has_uncertainty": sparse_comp["has_uncertainty"],
            "warnings": sparse_comp["warnings"],
        },
        "invariants": {
            "breakdown_sum_matches_utility": breakdown_exact,
            "hard_exceeds_soft_lock": hard_exceeds_soft_lock,
            "demo_live_isolated": live_isolated,
        },
        "demo_live_isolated": live_isolated,
    }


if __name__ == "__main__":
    print(json.dumps(run_scenarios(), indent=2))
