from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .models import (
    DraftPick,
    GameDraft,
    MacroEvent,
    ParsedSeries,
    PlayerGameStat,
    Role,
    SeriesFormat,
    Side,
)

ROLE_ORDER: List[Role] = ["TOP", "JGL", "MID", "BOT", "SUP"]

LANE_DEFAULT_COORDS: Dict[str, Tuple[float, float]] = {
    "TOP": (22.0, 20.0),
    "JGL": (36.0, 44.0),
    "MID": (50.0, 50.0),
    "BOT": (78.0, 80.0),
    "RIVER": (58.0, 62.0),
}


def _normalize_role(raw: Optional[str], fallback_idx: int = 0) -> Role:
    if raw:
        up = raw.strip().upper()
        mapping = {
            "TOP": "TOP",
            "JGL": "JGL",
            "JUNGLE": "JGL",
            "JG": "JGL",
            "MID": "MID",
            "MIDDLE": "MID",
            "BOT": "BOT",
            "BOTTOM": "BOT",
            "ADC": "BOT",
            "SUP": "SUP",
            "SUPPORT": "SUP",
            "UTILITY": "SUP",
        }
        if up in mapping:
            return mapping[up]  # type: ignore[return-value]
    return ROLE_ORDER[fallback_idx % 5]


def _normalize_side(raw: Optional[str]) -> Side:
    if raw and raw.strip().upper() in ("RED", "2", "AWAY"):
        return "RED"
    return "BLUE"


def _parse_iso_ts(raw: Optional[str]) -> Optional[float]:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.timestamp()
    except ValueError:
        return None


def _extract_name(obj: Any, default: str = "") -> str:
    if obj is None:
        return default
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        state = obj.get("state") or {}
        return str(
            obj.get("name")
            or state.get("name")
            or obj.get("championName")
            or state.get("championName")
            or obj.get("id")
            or default
        )
    return str(obj)


def decode_jsonl_payload(raw_bytes: bytes) -> str:
    """Decode raw .jsonl or .zip containing .jsonl into UTF-8 text."""
    if raw_bytes[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            jsonl_names = [n for n in zf.namelist() if n.lower().endswith(".jsonl")]
            target = jsonl_names[0] if jsonl_names else zf.namelist()[0]
            return zf.read(target).decode("utf-8", errors="replace")
    return raw_bytes.decode("utf-8", errors="replace")


def parse_grid_jsonl_lines(
    lines: Iterable[str],
    source_file: Optional[str] = None,
) -> ParsedSeries:
    """
    Parse official GRID Series Events JSONL records into a structured ParsedSeries.

    Supports both GRID's nested transaction envelope (`{"occurredAt": ..., "events": [...]}`)
    and flat event records (`{"type": "...", "timestampSec": ...}`).
    """
    series_id = "unknown-series"
    tournament_name = "Pro Tournament"
    series_date = "2026-10-01"
    series_format: SeriesFormat = "Bo3"
    patch = "16.2"
    blue_team_id = "TEAM_BLUE"
    blue_team_name = "Blue Team"
    red_team_id = "TEAM_RED"
    red_team_name = "Red Team"

    games_map: Dict[int, GameDraft] = {}
    game_start_ts: Dict[int, float] = {}
    first_blood_seen: Dict[int, bool] = {}
    macro_events: List[MacroEvent] = []
    player_stats_map: Dict[Tuple[int, str], PlayerGameStat] = {}
    player_team_lookup: Dict[str, str] = {}
    player_role_lookup: Dict[str, Role] = {}
    player_champ_lookup: Dict[Tuple[int, str], str] = {}

    current_game_num = 1

    def ensure_game(gnum: int, b_id: Optional[str] = None, r_id: Optional[str] = None) -> GameDraft:
        if gnum not in games_map:
            games_map[gnum] = GameDraft(
                game_number=gnum,
                blue_team_id=b_id or blue_team_id,
                red_team_id=r_id or red_team_id,
            )
        return games_map[gnum]

    def resolve_side(team_id: Optional[str], side_hint: Optional[str], game: GameDraft) -> Side:
        if side_hint:
            return _normalize_side(side_hint)
        if team_id and team_id == game.red_team_id:
            return "RED"
        if team_id and team_id == game.blue_team_id:
            return "BLUE"
        if team_id and team_id == red_team_id:
            return "RED"
        return "BLUE"

    def resolve_timestamp_sec(ev: Dict[str, Any], envelope_ts: Optional[float], gnum: int) -> float:
        if "timestampSec" in ev and ev["timestampSec"] is not None:
            return float(ev["timestampSec"])
        if "gameTimeSec" in ev and ev["gameTimeSec"] is not None:
            return float(ev["gameTimeSec"])
        ev_ts = _parse_iso_ts(ev.get("occurredAt")) or envelope_ts
        start = game_start_ts.get(gnum)
        if ev_ts is not None and start is not None:
            return max(0.0, round(ev_ts - start, 1))
        return 0.0

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        record = json.loads(line)
        envelope_ts = _parse_iso_ts(record.get("occurredAt"))
        if record.get("seriesId"):
            series_id = str(record["seriesId"])

        sub_events = record.get("events")
        if isinstance(sub_events, list):
            events_to_process = sub_events
        else:
            events_to_process = [record]

        for ev in events_to_process:
            ev_type = str(ev.get("type") or ev.get("action") or "").lower()
            actor = ev.get("actor") or {}
            target = ev.get("target") or {}
            actor_state = actor.get("state") or {}
            target_state = target.get("state") or {}

            if ev.get("gameNumber") is not None:
                current_game_num = int(ev["gameNumber"])

            if ev_type in ("series-started", "tournament-started-series", "series-metadata"):
                series_id = str(ev.get("seriesId") or target.get("id") or series_id)
                tournament_name = str(
                    ev.get("tournamentName")
                    or target_state.get("tournamentName")
                    or tournament_name
                )
                series_date = str(
                    ev.get("date")
                    or (record.get("occurredAt") or "")[:10]
                    or series_date
                )
                fmt = str(ev.get("format") or target_state.get("format") or series_format)
                if fmt in ("Bo3", "Bo5"):
                    series_format = fmt  # type: ignore[assignment]
                patch = str(ev.get("patch") or patch)

                teams = ev.get("teams") or target_state.get("teams") or []
                if len(teams) >= 2:
                    blue_team_id = str(teams[0].get("id") or blue_team_id)
                    blue_team_name = str(teams[0].get("name") or blue_team_id)
                    red_team_id = str(teams[1].get("id") or red_team_id)
                    red_team_name = str(teams[1].get("name") or red_team_id)
                for team in teams:
                    t_id = str(team.get("id") or "")
                    for idx, p in enumerate(team.get("players") or []):
                        pname = str(p.get("name") or p.get("id") or "")
                        if pname and t_id:
                            player_team_lookup[pname] = t_id
                            player_role_lookup[pname] = _normalize_role(p.get("role"), idx)

            elif ev_type in ("game-started", "series-started-game"):
                gnum = int(
                    ev.get("gameNumber")
                    or target_state.get("sequenceNumber")
                    or current_game_num
                )
                current_game_num = gnum
                b_id = str(ev.get("blueTeamId") or blue_team_id)
                r_id = str(ev.get("redTeamId") or red_team_id)
                ensure_game(gnum, b_id, r_id)
                ts = _parse_iso_ts(ev.get("occurredAt")) or envelope_ts
                if ts is not None:
                    game_start_ts[gnum] = ts

            elif ev_type in ("team-banned-champion", "champion-banned"):
                game = ensure_game(current_game_num)
                team_id = str(ev.get("teamId") or actor.get("id") or actor_state.get("teamId") or "")
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)
                champ = str(
                    ev.get("champion")
                    or target_state.get("name")
                    or _extract_name(target)
                )
                if champ:
                    if side == "BLUE":
                        game.blue_bans.append(champ)
                    else:
                        game.red_bans.append(champ)

            elif ev_type in ("team-picked-champion", "player-picked-champion", "champion-picked"):
                game = ensure_game(current_game_num)
                player_name = str(
                    ev.get("playerName")
                    or actor_state.get("name")
                    or _extract_name(actor)
                    or "Unknown"
                )
                team_id = str(
                    ev.get("teamId")
                    or actor_state.get("teamId")
                    or player_team_lookup.get(player_name)
                    or ""
                )
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)
                champ = str(
                    ev.get("champion")
                    or target_state.get("name")
                    or _extract_name(target)
                )
                idx = len(game.blue_picks) if side == "BLUE" else len(game.red_picks)
                role = _normalize_role(
                    ev.get("role") or actor_state.get("role") or player_role_lookup.get(player_name),
                    idx,
                )
                pick = DraftPick(
                    champion=champ,
                    role=role,
                    player_name=player_name,
                    side=side,
                    order=int(ev.get("order") or (len(game.blue_picks) + len(game.red_picks) + 1)),
                )
                if side == "BLUE":
                    game.blue_picks.append(pick)
                else:
                    game.red_picks.append(pick)

                if player_name != "Unknown" and champ:
                    resolved_tid = team_id or (game.blue_team_id if side == "BLUE" else game.red_team_id)
                    player_team_lookup[player_name] = resolved_tid
                    player_role_lookup[player_name] = role
                    player_champ_lookup[(current_game_num, player_name)] = champ
                    key = (current_game_num, player_name)
                    if key not in player_stats_map:
                        player_stats_map[key] = PlayerGameStat(
                            game_number=current_game_num,
                            team_id=resolved_tid,
                            player_id=str(ev.get("playerId") or actor.get("id") or player_name.lower()),
                            player_name=player_name,
                            role=role,
                            champion=champ,
                            won=False,
                        )

            elif ev_type in ("player-killed-player", "champion-kill"):
                game = ensure_game(current_game_num)
                t_sec = resolve_timestamp_sec(ev, envelope_ts, current_game_num)
                killer = str(ev.get("killer") or actor_state.get("name") or _extract_name(actor) or "")
                victim = str(ev.get("victim") or target_state.get("name") or _extract_name(target) or "")
                team_id = str(ev.get("teamId") or actor_state.get("teamId") or player_team_lookup.get(killer) or game.blue_team_id)
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)
                lane = str(ev.get("lane") or "MID").upper()
                if lane not in LANE_DEFAULT_COORDS:
                    lane = "MID"
                x = ev.get("x")
                y = ev.get("y")
                if x is None or y is None:
                    x, y = LANE_DEFAULT_COORDS[lane]

                is_fb = bool(ev.get("isFirstBlood")) or not first_blood_seen.get(current_game_num, False)
                if is_fb:
                    first_blood_seen[current_game_num] = True
                    macro_events.append(
                        MacroEvent(
                            game_number=current_game_num,
                            timestamp_sec=t_sec,
                            event_type="first_blood",
                            team_id=team_id,
                            side=side,
                            lane=lane,  # type: ignore[arg-type]
                            actor_name=killer or None,
                            target_name=victim or None,
                            x=float(x),
                            y=float(y),
                        )
                    )
                macro_events.append(
                    MacroEvent(
                        game_number=current_game_num,
                        timestamp_sec=t_sec,
                        event_type="kill",
                        team_id=team_id,
                        side=side,
                        lane=lane,  # type: ignore[arg-type]
                        actor_name=killer or None,
                        target_name=victim or None,
                        x=float(x),
                        y=float(y),
                    )
                )
                if (current_game_num, killer) in player_stats_map:
                    player_stats_map[(current_game_num, killer)].kills += 1
                if (current_game_num, victim) in player_stats_map:
                    player_stats_map[(current_game_num, victim)].deaths += 1
                for assist_name in ev.get("assists") or []:
                    if (current_game_num, assist_name) in player_stats_map:
                        player_stats_map[(current_game_num, assist_name)].assists += 1

            elif ev_type in (
                "team-killed-dragon",
                "player-killed-dragon",
                "team-killed-voidgrub",
                "player-killed-voidgrub",
                "team-killed-herald",
                "player-killed-herald",
                "team-killed-riftherald",
                "team-killed-baron",
                "player-killed-baron",
            ):
                game = ensure_game(current_game_num)
                t_sec = resolve_timestamp_sec(ev, envelope_ts, current_game_num)
                if "dragon" in ev_type:
                    mtype = "dragon"
                    default_lane = "RIVER"
                    dx, dy = (66.0, 68.0)
                elif "voidgrub" in ev_type:
                    mtype = "voidgrub"
                    default_lane = "RIVER"
                    dx, dy = (34.0, 32.0)
                elif "herald" in ev_type:
                    mtype = "herald"
                    default_lane = "RIVER"
                    dx, dy = (34.0, 32.0)
                else:
                    mtype = "baron"
                    default_lane = "RIVER"
                    dx, dy = (33.0, 31.0)

                team_id = str(ev.get("teamId") or actor_state.get("teamId") or actor.get("id") or game.blue_team_id)
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)
                macro_events.append(
                    MacroEvent(
                        game_number=current_game_num,
                        timestamp_sec=t_sec,
                        event_type=mtype,  # type: ignore[arg-type]
                        team_id=team_id,
                        side=side,
                        lane=default_lane,  # type: ignore[arg-type]
                        actor_name=_extract_name(actor) or None,
                        x=float(ev.get("x") if ev.get("x") is not None else dx),
                        y=float(ev.get("y") if ev.get("y") is not None else dy),
                    )
                )

            elif ev_type in ("player-destroyed-tower", "team-destroyed-tower"):
                game = ensure_game(current_game_num)
                t_sec = resolve_timestamp_sec(ev, envelope_ts, current_game_num)
                team_id = str(ev.get("teamId") or actor_state.get("teamId") or actor.get("id") or game.blue_team_id)
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)
                lane = str(ev.get("lane") or "BOT").upper()
                if lane not in LANE_DEFAULT_COORDS:
                    lane = "BOT"
                dx, dy = LANE_DEFAULT_COORDS[lane]
                macro_events.append(
                    MacroEvent(
                        game_number=current_game_num,
                        timestamp_sec=t_sec,
                        event_type="tower",
                        team_id=team_id,
                        side=side,
                        lane=lane,  # type: ignore[arg-type]
                        x=float(ev.get("x") if ev.get("x") is not None else dx),
                        y=float(ev.get("y") if ev.get("y") is not None else dy),
                    )
                )

            elif ev_type == "player-game-stats":
                gnum = int(ev.get("gameNumber") or current_game_num)
                pname = str(ev.get("playerName") or "")
                if pname:
                    key = (gnum, pname)
                    existing = player_stats_map.get(key)
                    tid = str(ev.get("teamId") or player_team_lookup.get(pname) or blue_team_id)
                    role = _normalize_role(ev.get("role") or player_role_lookup.get(pname), 0)
                    champ = str(ev.get("champion") or player_champ_lookup.get(key) or (existing.champion if existing else "Unknown"))
                    player_stats_map[key] = PlayerGameStat(
                        game_number=gnum,
                        team_id=tid,
                        player_id=str(ev.get("playerId") or pname.lower()),
                        player_name=pname,
                        role=role,
                        champion=champ,
                        won=bool(ev.get("won", existing.won if existing else False)),
                        kills=int(ev.get("kills", existing.kills if existing else 0)),
                        deaths=int(ev.get("deaths", existing.deaths if existing else 0)),
                        assists=int(ev.get("assists", existing.assists if existing else 0)),
                        cs_at_15=int(ev.get("csAt15", 130)),
                        gold_diff_at_15=int(ev.get("goldDiffAt15", 0)),
                    )

            elif ev_type in ("game-ended", "team-won-game"):
                gnum = int(ev.get("gameNumber") or current_game_num)
                game = ensure_game(gnum)
                win_tid = str(ev.get("winnerTeamId") or target.get("id") or actor.get("id") or "")
                win_side = ev.get("winnerSide")
                if win_side:
                    game.winner_side = _normalize_side(win_side)
                elif win_tid == game.red_team_id:
                    game.winner_side = "RED"
                else:
                    game.winner_side = "BLUE"

                dur = ev.get("durationSec")
                if dur is not None:
                    game.duration_seconds = int(dur)
                else:
                    t_sec = resolve_timestamp_sec(ev, envelope_ts, gnum)
                    game.duration_seconds = int(t_sec) if t_sec > 0 else 1850

                winning_team_id = game.blue_team_id if game.winner_side == "BLUE" else game.red_team_id
                for (pg, _), stat in player_stats_map.items():
                    if pg == gnum:
                        stat.won = stat.team_id == winning_team_id

    ordered_games = [games_map[k] for k in sorted(games_map.keys())]
    return ParsedSeries(
        series_id=series_id,
        tournament_name=tournament_name,
        date=series_date,
        format=series_format,
        patch=patch,
        blue_team_id=blue_team_id,
        blue_team_name=blue_team_name,
        red_team_id=red_team_id,
        red_team_name=red_team_name,
        games=ordered_games,
        macro_events=macro_events,
        player_stats=list(player_stats_map.values()),
        source_file=source_file,
    )


def load_jsonl_file(path: Path) -> ParsedSeries:
    raw = path.read_bytes()
    text = decode_jsonl_payload(raw)
    return parse_grid_jsonl_lines(text.splitlines(), source_file=path.name)
