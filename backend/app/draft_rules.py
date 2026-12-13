from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from .models import (
    DraftPick,
    DraftValidationResult,
    FearlessMode,
    GameDraft,
    Role,
    SeriesFormat,
    Side,
)

# Official 20-step Riot competitive draft order: (phase, action, side, label)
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


def normalize_champ_key(name: str) -> str:
    return " ".join(name.strip().lower().split())


def compute_fearless_locks(
    prior_games: List[GameDraft],
    current_game_number: int,
    fearless_mode: FearlessMode,
    my_team_id: str,
    opponent_team_id: str,
) -> Tuple[Dict[str, GameDraft], Dict[str, int], Dict[str, int]]:
    """
    Compute Fearless Draft lockouts from prior games (< current_game_number).

    Documented Rules:
    - Hard Fearless: Any champion PICKED by EITHER team in Games 1..(N-1) is permanently
      unavailable to be PICKED by either team in Game N. (Prior-game bans do NOT lock.)
    - Soft Fearless: A team cannot PICK any champion that THAT SAME TEAM already picked
      in Games 1..(N-1), while the opponent may still pick it if they have not used it.

    Returns:
    - global_pick_game_map: lower_champ -> earliest game_number locked globally
    - my_locked_games: lower_champ -> game_number locked for my_team_id
    - opp_locked_games: lower_champ -> game_number locked for opponent_team_id
    """
    global_locked: Dict[str, int] = {}
    team_locked: Dict[str, Dict[str, int]] = {my_team_id: {}, opponent_team_id: {}}
    source_game_map: Dict[str, GameDraft] = {}

    for game in sorted(prior_games, key=lambda g: g.game_number):
        if game.game_number >= current_game_number:
            continue
        for team_id, picks in (
            (game.blue_team_id, game.blue_picks),
            (game.red_team_id, game.red_picks),
        ):
            for p in picks:
                ck = normalize_champ_key(p.champion)
                if not ck:
                    continue
                if ck not in global_locked:
                    global_locked[ck] = game.game_number
                    source_game_map[ck] = game
                if team_id not in team_locked:
                    team_locked[team_id] = {}
                if ck not in team_locked[team_id]:
                    team_locked[team_id][ck] = game.game_number

    if fearless_mode == "hard":
        return source_game_map, dict(global_locked), dict(global_locked)
    return (
        source_game_map,
        dict(team_locked.get(my_team_id, {})),
        dict(team_locked.get(opponent_team_id, {})),
    )


def validate_draft_state(
    series_format: SeriesFormat,
    fearless_mode: FearlessMode,
    current_game_number: int,
    my_team_id: str,
    opponent_team_id: str,
    my_side_current_game: Side,
    prior_games: List[GameDraft],
    current_bans: List[str],
    current_blue_picks: List[DraftPick],
    current_red_picks: List[DraftPick],
) -> DraftValidationResult:
    """Validate an entire current-game draft snapshot against LoL & Fearless rules."""
    max_games = 3 if series_format == "Bo3" else 5
    if current_game_number < 1 or current_game_number > max_games:
        return DraftValidationResult(
            valid=False,
            reason=f"Game {current_game_number} is invalid for {series_format} format (allowed: 1..{max_games}).",
        )

    if len(current_bans) > 10:
        return DraftValidationResult(
            valid=False,
            reason=f"Too many bans ({len(current_bans)}). Maximum 10 bans per game (5 Blue, 5 Red).",
        )
    if len(current_blue_picks) > 5:
        return DraftValidationResult(
            valid=False,
            reason=f"Blue side has {len(current_blue_picks)} picks; maximum is 5.",
        )
    if len(current_red_picks) > 5:
        return DraftValidationResult(
            valid=False,
            reason=f"Red side has {len(current_red_picks)} picks; maximum is 5.",
        )

    seen_bans: Set[str] = set()
    for b in current_bans:
        bk = normalize_champ_key(b)
        if not bk:
            return DraftValidationResult(valid=False, reason="Empty ban champion identifier is not allowed.")
        if bk in seen_bans:
            return DraftValidationResult(valid=False, reason=f"Duplicate ban detected: '{b}' is already banned.")
        seen_bans.add(bk)

    _, my_locks, opp_locks = compute_fearless_locks(
        prior_games, current_game_number, fearless_mode, my_team_id, opponent_team_id
    )
    blue_locks = my_locks if my_side_current_game == "BLUE" else opp_locks
    red_locks = opp_locks if my_side_current_game == "BLUE" else my_locks

    seen_picks: Set[str] = set()
    for side_label, picks, side_locks in (
        ("BLUE", current_blue_picks, blue_locks),
        ("RED", current_red_picks, red_locks),
    ):
        filled_roles: Set[Role] = set()
        for p in picks:
            pk = normalize_champ_key(p.champion)
            if not pk:
                return DraftValidationResult(valid=False, reason=f"Empty {side_label} pick champion identifier.")
            if p.side != side_label:
                return DraftValidationResult(
                    valid=False,
                    reason=f"Team ownership mismatch: pick '{p.champion}' has side={p.side} inside {side_label} picks.",
                )
            if pk in seen_bans:
                return DraftValidationResult(
                    valid=False,
                    reason=f"Invalid pick '{p.champion}': champion is already banned in Game {current_game_number}.",
                )
            if pk in seen_picks:
                return DraftValidationResult(
                    valid=False,
                    reason=f"Duplicate pick '{p.champion}': champion is already selected in Game {current_game_number}.",
                )
            if pk in side_locks:
                return DraftValidationResult(
                    valid=False,
                    reason=(
                        f"Fearless rule violation ({fearless_mode.upper()}): '{p.champion}' was locked in "
                        f"Game {side_locks[pk]} and cannot be picked by {side_label} in Game {current_game_number}."
                    ),
                )
            if p.role is not None:
                if p.role in filled_roles:
                    return DraftValidationResult(
                        valid=False,
                        reason=f"Duplicate role on {side_label}: role {p.role} is already filled.",
                    )
                filled_roles.add(p.role)
            seen_picks.add(pk)

    return DraftValidationResult(valid=True, reason="Draft state valid.")


def validate_next_draft_action(
    champion: str,
    action_type: str,
    acting_side: Side,
    role: Optional[Role],
    series_format: SeriesFormat,
    fearless_mode: FearlessMode,
    current_game_number: int,
    my_team_id: str,
    opponent_team_id: str,
    my_side_current_game: Side,
    prior_games: List[GameDraft],
    current_bans: List[str],
    current_blue_picks: List[DraftPick],
    current_red_picks: List[DraftPick],
    active_draft_step: Optional[int] = None,
) -> DraftValidationResult:
    """Validate a single candidate Ban or Pick action before mutating draft state."""
    ck = normalize_champ_key(champion)
    if not ck:
        return DraftValidationResult(valid=False, reason="Champion identifier cannot be empty.")

    if active_draft_step is not None:
        if active_draft_step < 0 or active_draft_step >= len(COMPETITIVE_DRAFT_ORDER):
            return DraftValidationResult(
                valid=False,
                reason="Draft is already complete (20/20 steps executed).",
            )
        _, expected_action, expected_side, step_label = COMPETITIVE_DRAFT_ORDER[active_draft_step]
        if action_type.upper() != expected_action or acting_side != expected_side:
            return DraftValidationResult(
                valid=False,
                reason=f"Invalid draft stage turn: current step is {step_label} ({expected_side} {expected_action}), not {acting_side} {action_type}.",
            )

    next_bans = list(current_bans)
    next_blue = list(current_blue_picks)
    next_red = list(current_red_picks)

    if action_type.upper() == "BAN":
        # Check if already picked or banned
        if ck in {normalize_champ_key(b) for b in current_bans}:
            return DraftValidationResult(valid=False, reason=f"'{champion}' is already banned in this game.")
        if ck in {normalize_champ_key(p.champion) for p in current_blue_picks + current_red_picks}:
            return DraftValidationResult(valid=False, reason=f"'{champion}' has already been picked in this game.")
        next_bans.append(champion)
    elif action_type.upper() == "PICK":
        new_pick = DraftPick(champion=champion, role=role, side=acting_side)
        if acting_side == "BLUE":
            next_blue.append(new_pick)
        else:
            next_red.append(new_pick)
    else:
        return DraftValidationResult(valid=False, reason=f"Unknown draft action '{action_type}'.")

    return validate_draft_state(
        series_format=series_format,
        fearless_mode=fearless_mode,
        current_game_number=current_game_number,
        my_team_id=my_team_id,
        opponent_team_id=opponent_team_id,
        my_side_current_game=my_side_current_game,
        prior_games=prior_games,
        current_bans=next_bans,
        current_blue_picks=next_blue,
        current_red_picks=next_red,
    )
