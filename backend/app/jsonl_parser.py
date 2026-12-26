from __future__ import annotations

import io
import json
import zipfile
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
from pathlib import Path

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

try:
    import zstandard as _zstd_lib  # type: ignore[import-untyped]
except ImportError:
    _zstd_lib = None

try:
    from compression import zstd as _stdlib_zstd  # type: ignore[attr-defined]
except ImportError:
    _stdlib_zstd = None

ROLE_ORDER: List[Role] = ["TOP", "JGL", "MID", "BOT", "SUP"]

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB compressed/raw upload cap
MAX_UNCOMPRESSED_BYTES = 80 * 1024 * 1024  # 80 MB decompressed JSONL cap (supports Bo3/Bo5 .jsonl.zst)
ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"

LANE_DEFAULT_COORDS: Dict[str, Tuple[float, float]] = {
    "TOP": (22.0, 20.0),
    "JGL": (36.0, 44.0),
    "MID": (50.0, 50.0),
    "BOT": (78.0, 80.0),
    "RIVER": (58.0, 62.0),
}


class JsonlParseError(ValueError):
    """Raised when uploaded or downloaded JSONL payloads fail size or schema validation."""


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
    if raw and str(raw).strip().upper() in ("RED", "2", "AWAY"):
        return "RED"
    return "BLUE"


def _normalize_format(raw: Optional[str]) -> Optional[SeriesFormat]:
    if not raw:
        return None
    low = str(raw).strip().lower()
    if "5" in low or low in ("bo5", "best-of-5", "best_of_5"):
        return "Bo5"
    if "3" in low or low in ("bo3", "best-of-3", "best_of_3"):
        return "Bo3"
    return None


def _parse_iso_ts(raw: Optional[str]) -> Optional[float]:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return dt.timestamp()
    except ValueError:
        return None


def _extract_name(obj: Any, default: str = "") -> str:
    if obj is None:
        return default
    if isinstance(obj, str):
        return obj.strip()
    if isinstance(obj, dict):
        state = obj.get("state") or {}
        if not isinstance(state, dict):
            state = {}
        val = (
            obj.get("name")
            or state.get("name")
            or obj.get("championName")
            or state.get("championName")
            or obj.get("id")
            or default
        )
        return str(val).strip()
    return str(obj).strip()


def _normalize_coords(raw_x: Any, raw_y: Any) -> Optional[Tuple[float, float]]:
    if raw_x is None or raw_y is None:
        return None
    try:
        x = float(raw_x)
        y = float(raw_y)
    except (TypeError, ValueError):
        return None
    # Sample/synthetic data already uses 0..100 coordinates; LoL GRID uses ~0..15000 world units.
    if 0.0 <= x <= 100.0 and 0.0 <= y <= 100.0:
        return (round(x, 1), round(y, 1))
    nx = max(2.0, min(98.0, (x / 15000.0) * 100.0))
    ny = max(2.0, min(98.0, 100.0 - (y / 15000.0) * 100.0))
    return (round(nx, 1), round(ny, 1))


def _infer_lane(
    lane_hint: Optional[str],
    target_id: Optional[str] = None,
    coords: Optional[Tuple[float, float]] = None,
    default_lane: str = "MID",
) -> str:
    if lane_hint:
        up = str(lane_hint).strip().upper()
        if up in LANE_DEFAULT_COORDS:
            return up
    if target_id:
        tid_low = str(target_id).lower()
        if "top" in tid_low:
            return "TOP"
        if "mid" in tid_low:
            return "MID"
        if "bot" in tid_low:
            return "BOT"
    if coords:
        nx, ny = coords
        if abs(nx - (100.0 - ny)) < 18.0 and 25.0 <= nx <= 75.0:
            return "MID"
        if nx < 48.0 and ny < 48.0:
            return "TOP"
        if nx > 52.0 and ny > 52.0:
            return "BOT"
        return "RIVER"
    return default_lane


JUNGLE_ROLE_ITEMS = ("jungle quest", "gustwalker", "mosstomper", "scorchclaw", "hailblade", "emberknife")
SUPPORT_ROLE_ITEMS = (
    "world atlas",
    "runic compass",
    "bounty of worlds",
    "celestial opposition",
    "bloodsong",
    "dream maker",
    "solstice sleigh",
    "zaz'zak",
    "spellthief",
    "steel shoulderguards",
    "relic shield",
    "spectral sickle",
)


def _infer_team_roles_for_game(
    players: List[Dict[str, Any]],
    early_pos: Dict[str, Tuple[float, float]],
) -> Dict[str, Role]:
    """
    Resolve exact competitive LoL roles {player_name: Role} even when GRID lists players
    in non-positional / scrambled order (e.g. LCS 2026). Uses explicit role fields first,
    then 2026 Role Quest / Jungle / Support items + minion/neutral CS, then 110-260s map lanes.
    """
    if not players:
        return {}
    explicit_all: Dict[str, Role] = {}
    for p in players:
        if not isinstance(p, dict):
            continue
        pname = str(p.get("name") or "").strip()
        raw_r = p.get("role")
        if pname and raw_r:
            explicit_all[pname] = _normalize_role(str(raw_r), 0)
    if len(explicit_all) == len(players) and len(set(explicit_all.values())) == len(players):
        return explicit_all

    records: List[Dict[str, Any]] = []
    for idx, p in enumerate(players):
        if not isinstance(p, dict):
            continue
        pname = str(p.get("name") or p.get("id") or f"Player{idx}").strip()
        inv = p.get("inventory") if isinstance(p.get("inventory"), dict) else {}
        items = [
            str(it.get("name") or "").lower()
            for it in (inv.get("items") or [])
            if isinstance(it, dict)
        ]
        items_blob = " | ".join(items)
        minions = 0
        neutrals = 0
        for uk in p.get("unitKills") or []:
            if not isinstance(uk, dict):
                continue
            un = uk.get("unitName")
            cnt = int(uk.get("count") or 0)
            if un == "minion":
                minions = cnt
            elif un == "neutralMinion":
                neutrals = cnt
        records.append(
            {
                "name": pname,
                "idx": idx,
                "items_blob": items_blob,
                "minion": minions,
                "neutral": neutrals,
            }
        )

    assigned: Dict[str, Role] = {}
    used: Set[Role] = set()

    # 1. Explicit JGL by Jungle Quest / pet item or neutral monster count
    for rec in records:
        if any(tok in rec["items_blob"] for tok in JUNGLE_ROLE_ITEMS):
            assigned[rec["name"]] = "JGL"
            used.add("JGL")
            break
    if "JGL" not in used and any(r["neutral"] >= 25 for r in records):
        jgl_cand = max(records, key=lambda r: (r["neutral"], -r["minion"]))
        assigned[jgl_cand["name"]] = "JGL"
        used.add("JGL")

    # 2. Explicit SUP by Support Quest item or clearly lowest lane CS (<100 vs laners)
    rem = [r for r in records if r["name"] not in assigned]
    for rec in rem:
        if any(tok in rec["items_blob"] for tok in SUPPORT_ROLE_ITEMS):
            assigned[rec["name"]] = "SUP"
            used.add("SUP")
            break
    if "SUP" not in used and rem:
        cs_vals = [r["minion"] for r in rem]
        if max(cs_vals) - min(cs_vals) >= 40:
            sup_cand = min(rem, key=lambda r: (r["minion"], r["neutral"]))
            assigned[sup_cand["name"]] = "SUP"
            used.add("SUP")

    # 3. Season 2026 TOP / MID quest rewards if present
    rem = [r for r in records if r["name"] not in assigned]
    for rec in rem:
        if "top lane quest" in rec["items_blob"] and "TOP" not in used:
            assigned[rec["name"]] = "TOP"
            used.add("TOP")
        elif "mid lane quest" in rec["items_blob"] and "MID" not in used:
            assigned[rec["name"]] = "MID"
            used.add("MID")

    # 4. Remaining laners using early 110-260s Summoner's Rift coordinates
    rem = [r for r in records if r["name"] not in assigned]
    sup_name = next((k for k, v in assigned.items() if v == "SUP"), None)
    sup_xy = early_pos.get(sup_name) if sup_name else None

    if len(rem) >= 2 and all(r["name"] in early_pos for r in rem):
        if "BOT" not in used:
            if sup_xy:
                bot_cand = min(
                    rem,
                    key=lambda r: (early_pos[r["name"]][0] - sup_xy[0]) ** 2
                    + (early_pos[r["name"]][1] - sup_xy[1]) ** 2,
                )
            else:
                bot_cand = min(
                    rem,
                    key=lambda r: early_pos[r["name"]][1] - early_pos[r["name"]][0],
                )
            assigned[bot_cand["name"]] = "BOT"
            used.add("BOT")
            rem = [r for r in rem if r["name"] != bot_cand["name"]]
        if "TOP" not in used and rem:
            top_cand = max(
                rem,
                key=lambda r: early_pos[r["name"]][1] - early_pos[r["name"]][0],
            )
            assigned[top_cand["name"]] = "TOP"
            used.add("TOP")
            rem = [r for r in rem if r["name"] != top_cand["name"]]
        if "MID" not in used and rem:
            assigned[rem[0]["name"]] = "MID"
            used.add("MID")
            rem = rem[1:]

    # 5. Fallback positional order for any unresolved players (guards >5 roster entries)
    for rec in records:
        if rec["name"] not in assigned:
            preferred = ROLE_ORDER[rec["idx"] % 5]
            if preferred not in used:
                role = preferred
            else:
                role = next((r for r in ROLE_ORDER if r not in used), preferred)
            assigned[rec["name"]] = role
            used.add(role)

    return assigned


def _decompress_zst_bytes(raw_bytes: bytes) -> str:
    chunks: List[bytes] = []
    total = 0

    def _accumulate(reader: io.BufferedIOBase | Any) -> None:
        nonlocal total
        while True:
            chunk = reader.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_UNCOMPRESSED_BYTES:
                raise JsonlParseError(
                    f"Decompressed .jsonl.zst exceeds {MAX_UNCOMPRESSED_BYTES // (1024 * 1024)} MB limit."
                )
            chunks.append(chunk)

    try:
        if _zstd_lib is not None:
            dctx = _zstd_lib.ZstdDecompressor()
            with dctx.stream_reader(io.BytesIO(raw_bytes)) as reader:
                _accumulate(reader)
        elif _stdlib_zstd is not None:
            with _stdlib_zstd.ZstdFile(io.BytesIO(raw_bytes), mode="rb") as reader:
                _accumulate(reader)
        else:
            raise JsonlParseError(
                "Zstandard (.zst) support requires Python 3.14+ or the 'zstandard' package."
            )
    except JsonlParseError:
        raise
    except Exception as exc:
        raise JsonlParseError(f"Corrupted Zstandard (.zst) archive: {exc}") from exc

    return b"".join(chunks).decode("utf-8", errors="replace")


def decode_jsonl_payload(raw_bytes: bytes, *, max_input_bytes: int = MAX_UPLOAD_BYTES) -> str:
    """Safely decode raw .jsonl, .zip, or .jsonl.zst payloads into UTF-8 text with size guards."""
    if len(raw_bytes) > max_input_bytes:
        raise JsonlParseError(
            f"Payload exceeds maximum allowed upload size ({max_input_bytes // (1024 * 1024)} MB)."
        )
    if raw_bytes[:4] == ZSTD_MAGIC:
        return _decompress_zst_bytes(raw_bytes)
    if raw_bytes[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                infos = [info for info in zf.infolist() if not info.is_dir()]
                if not infos:
                    raise JsonlParseError("ZIP archive is empty.")
                jsonl_infos = [i for i in infos if i.filename.lower().endswith(".jsonl")]
                target = jsonl_infos[0] if jsonl_infos else infos[0]
                if target.file_size > MAX_UNCOMPRESSED_BYTES:
                    raise JsonlParseError(
                        f"Uncompressed archive entry exceeds {MAX_UNCOMPRESSED_BYTES // (1024 * 1024)} MB limit."
                    )
                if target.flag_bits & 0x1:
                    raise JsonlParseError("Encrypted ZIP archives are not supported.")
                # Never trust the declared size alone: stream the entry with a hard byte cap so a
                # forged ZIP header cannot force a multi-GB in-memory decompression (zip bomb).
                extracted = bytearray()
                with zf.open(target, "r") as reader:
                    while True:
                        chunk = reader.read(65536)
                        if not chunk:
                            break
                        if len(extracted) + len(chunk) > MAX_UNCOMPRESSED_BYTES:
                            raise JsonlParseError(
                                f"Uncompressed archive entry exceeds {MAX_UNCOMPRESSED_BYTES // (1024 * 1024)} MB limit."
                            )
                        extracted.extend(chunk)
                return bytes(extracted).decode("utf-8", errors="replace")
        except JsonlParseError:
            raise
        except zipfile.BadZipFile as exc:
            raise JsonlParseError("Corrupted ZIP archive.") from exc
        except Exception as exc:
            raise JsonlParseError("Unreadable or unsupported ZIP archive.") from exc
    return raw_bytes.decode("utf-8", errors="replace")


def parse_grid_jsonl_lines(
    lines: Iterable[str],
    source_file: Optional[str] = None,
    *,
    is_synthetic: bool = False,
    data_source: str = "Uploaded GRID JSONL",
) -> ParsedSeries:
    """Parse GRID Series Events JSONL into a ParsedSeries, mapping malformed field types to JsonlParseError."""
    try:
        return _parse_grid_jsonl_lines_impl(
            lines,
            source_file=source_file,
            is_synthetic=is_synthetic,
            data_source=data_source,
        )
    except JsonlParseError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, OverflowError, RecursionError) as exc:
        raise JsonlParseError("Malformed GRID JSONL field types or structure.") from exc


def _parse_grid_jsonl_lines_impl(
    lines: Iterable[str],
    source_file: Optional[str] = None,
    *,
    is_synthetic: bool = False,
    data_source: str = "Uploaded GRID JSONL",
) -> ParsedSeries:
    """
    Parse official GRID Series Events JSONL records (including stl-hackathon-2026-grid-starter
    .jsonl.zst streams) into a structured ParsedSeries.

    Supports both GRID's nested transaction envelope (`{"occurredAt": ..., "events": [...]}`)
    and simplified/flat event records (`{"type": "...", "timestampSec": ...}`).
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
    side_by_team_in_game: Dict[Tuple[int, str], Side] = {}
    reconciled_draft_games: Set[int] = set()
    gold_15_snapshots: Dict[int, Dict[Tuple[str, str], int]] = {}
    early_pos_samples: Dict[Tuple[int, str, str], List[Tuple[float, float]]] = {}
    player_role_by_game: Dict[Tuple[int, str], Role] = {}
    explicit_quest_players: Set[Tuple[int, str]] = set()
    raw_preview_lines: List[str] = []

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
        else:
            if b_id:
                games_map[gnum].blue_team_id = b_id
            if r_id:
                games_map[gnum].red_team_id = r_id
        return games_map[gnum]

    def resolve_side(team_id: Optional[str], side_hint: Optional[str], game: GameDraft) -> Side:
        if side_hint:
            return _normalize_side(side_hint)
        if team_id and (game.game_number, team_id) in side_by_team_in_game:
            return side_by_team_in_game[(game.game_number, team_id)]
        if team_id and team_id == game.red_team_id:
            return "RED"
        if team_id and team_id == game.blue_team_id:
            return "BLUE"
        if team_id and team_id == red_team_id:
            return "RED"
        return "BLUE"

    def resolve_timestamp_sec(
        ev: Dict[str, Any],
        envelope_ts: Optional[float],
        gnum: int,
        ss_clock_sec: Optional[float] = None,
    ) -> float:
        for key in ("timestampSec", "gameTimeSec"):
            if key in ev and ev[key] is not None:
                try:
                    return max(0.0, float(ev[key]))
                except (TypeError, ValueError):
                    pass
        if ss_clock_sec is not None and ss_clock_sec > 0:
            return round(ss_clock_sec, 1)
        ev_ts = _parse_iso_ts(ev.get("occurredAt")) or envelope_ts
        start = game_start_ts.get(gnum)
        if ev_ts is not None and start is not None:
            return max(0.0, round(ev_ts - start, 1))
        return 0.0

    def apply_series_state(ev: Dict[str, Any]) -> Tuple[int, Optional[float]]:
        nonlocal series_format, series_date, blue_team_id, blue_team_name, red_team_id, red_team_name
        ss = ev.get("seriesState")
        if not isinstance(ss, dict):
            return current_game_num, None

        fmt = _normalize_format(ss.get("format"))
        if fmt:
            series_format = fmt
        if ss.get("startedAt"):
            series_date = str(ss["startedAt"])[:10]

        ss_teams = ss.get("teams")
        if isinstance(ss_teams, list) and len(ss_teams) >= 2:
            t0, t1 = ss_teams[0], ss_teams[1]
            if isinstance(t0, dict) and blue_team_id == "TEAM_BLUE":
                blue_team_id = str(t0.get("id") or blue_team_id)
                blue_team_name = str(t0.get("name") or blue_team_id).strip()
            if isinstance(t1, dict) and red_team_id == "TEAM_RED":
                red_team_id = str(t1.get("id") or red_team_id)
                red_team_name = str(t1.get("name") or red_team_id).strip()

        games_list = ss.get("games")
        if not isinstance(games_list, list) or not games_list:
            return current_game_num, None

        active_gnum = current_game_num
        active_clock: Optional[float] = None

        for g_obj in games_list:
            if not isinstance(g_obj, dict):
                continue
            try:
                gnum = max(1, min(5, int(g_obj.get("sequenceNumber") or active_gnum)))
            except (TypeError, ValueError):
                gnum = active_gnum
            active_gnum = gnum

            clk = g_obj.get("clock")
            if isinstance(clk, dict) and clk.get("currentSeconds") is not None:
                try:
                    active_clock = float(clk["currentSeconds"])
                except (TypeError, ValueError):
                    pass

            b_id: Optional[str] = None
            r_id: Optional[str] = None
            g_teams = g_obj.get("teams") or []
            if isinstance(g_teams, list):
                for tm in g_teams:
                    if not isinstance(tm, dict):
                        continue
                    tid = str(tm.get("id") or "")
                    tname = str(tm.get("name") or "").strip()
                    if tid and tname:
                        if tid == blue_team_id:
                            blue_team_name = tname
                        elif tid == red_team_id:
                            red_team_name = tname
                    raw_side = tm.get("side")
                    if raw_side and tid:
                        ns = _normalize_side(raw_side)
                        side_by_team_in_game[(gnum, tid)] = ns
                        if ns == "BLUE":
                            b_id = tid
                        else:
                            r_id = tid

                    for idx, p in enumerate(tm.get("players") or []):
                        if not isinstance(p, dict):
                            continue
                        pname = str(p.get("name") or "").strip()
                        if pname and tid:
                            player_team_lookup[pname] = tid
                            if pname not in player_role_lookup:
                                player_role_lookup[pname] = ROLE_ORDER[idx % 5]
                        if (
                            pname
                            and tid
                            and active_clock is not None
                            and 110.0 <= active_clock <= 260.0
                            and isinstance(p.get("position"), dict)
                        ):
                            pos_d = p["position"]
                            if pos_d.get("x") is not None and pos_d.get("y") is not None:
                                try:
                                    early_pos_samples.setdefault(
                                        (gnum, tid, pname), []
                                    ).append((float(pos_d["x"]), float(pos_d["y"])))
                                except (TypeError, ValueError):
                                    pass

            game = ensure_game(gnum, b_id, r_id)

            # Capture @15m (900s) netWorth snapshot keyed by (team_id, player_name)
            if active_clock is not None and active_clock >= 900.0 and gnum not in gold_15_snapshots and isinstance(g_teams, list) and len(g_teams) == 2:
                snap: Dict[Tuple[str, str], int] = {}
                for tm in g_teams:
                    if not isinstance(tm, dict):
                        continue
                    tid = str(tm.get("id") or "")
                    for p in tm.get("players") or []:
                        if not isinstance(p, dict):
                            continue
                        pname = str(p.get("name") or "").strip()
                        if pname and p.get("netWorth") is not None:
                            try:
                                snap[(tid, pname)] = int(p["netWorth"])
                            except (TypeError, ValueError):
                                pass
                if snap:
                    gold_15_snapshots[gnum] = snap

            # Infer true roles for each team when player stats / inventory / CS exist
            inferred_roles_for_game: Dict[Tuple[str, str], Role] = {}
            if isinstance(g_teams, list):
                for tm in g_teams:
                    if not isinstance(tm, dict):
                        continue
                    tid = str(tm.get("id") or "")
                    p_list = [p for p in (tm.get("players") or []) if isinstance(p, dict)]
                    if not p_list or not tid:
                        continue
                    early_avg: Dict[str, Tuple[float, float]] = {}
                    for p in p_list:
                        pname = str(p.get("name") or "").strip()
                        pts = early_pos_samples.get((gnum, tid, pname))
                        if pname and pts:
                            early_avg[pname] = (
                                sum(x for x, _ in pts) / len(pts),
                                sum(y for _, y in pts) / len(pts),
                            )
                    has_unit_or_inv = any(p.get("unitKills") or p.get("inventory") for p in p_list)
                    if has_unit_or_inv or early_avg:
                        role_map = _infer_team_roles_for_game(p_list, early_avg)
                        for p in p_list:
                            pname = str(p.get("name") or "").strip()
                            if pname in role_map:
                                inferred_roles_for_game[(tid, pname)] = role_map[pname]
                                player_role_by_game[(gnum, pname)] = role_map[pname]
                                inv_items = " ".join(
                                    str(it.get("name") or "").lower()
                                    for it in ((p.get("inventory") or {}).get("items") or [])
                                    if isinstance(it, dict)
                                )
                                if "quest" in inv_items or any(
                                    tok in inv_items for tok in JUNGLE_ROLE_ITEMS + SUPPORT_ROLE_ITEMS
                                ):
                                    explicit_quest_players.add((gnum, pname))

            # Reconcile canonical draftActions & player stats when full draft or game-end state is present
            draft_actions = g_obj.get("draftActions") or []
            has_roster_chars = isinstance(g_teams, list) and any(
                isinstance(p, dict) and isinstance(p.get("character"), dict) and p["character"].get("name")
                for tm in g_teams if isinstance(tm, dict)
                for p in (tm.get("players") or [])
            )
            if has_roster_chars and isinstance(draft_actions, list) and len(draft_actions) >= 10:
                champ_to_player: Dict[Tuple[str, str], Tuple[str, Role, str]] = {}
                for tm in g_teams:
                    if not isinstance(tm, dict):
                        continue
                    tid = str(tm.get("id") or "")
                    for idx, p in enumerate(tm.get("players") or []):
                        if not isinstance(p, dict):
                            continue
                        pname = str(p.get("name") or p.get("id") or "Unknown").strip()
                        role = (
                            inferred_roles_for_game.get((tid, pname))
                            or player_role_by_game.get((gnum, pname))
                            or _normalize_role(p.get("role"), idx)
                        )
                        cname = _extract_name(p.get("character"))
                        if tid and cname:
                            champ_to_player[(tid, cname.lower())] = (pname, role, str(p.get("id") or pname.lower()))

                new_blue_bans: List[str] = []
                new_red_bans: List[str] = []
                new_blue_picks: List[DraftPick] = []
                new_red_picks: List[DraftPick] = []
                sorted_actions = sorted(
                    [da for da in draft_actions if isinstance(da, dict)],
                    key=lambda x: int(x.get("sequenceNumber") or 0),
                )
                for da in sorted_actions:
                    dtype = str(da.get("type") or "").lower()
                    drafter = da.get("drafter") if isinstance(da.get("drafter"), dict) else {}
                    draftable = da.get("draftable") if isinstance(da.get("draftable"), dict) else {}
                    dtid = str(drafter.get("id") or "")
                    cname = _extract_name(draftable)
                    if not cname:
                        continue
                    side = resolve_side(dtid, None, game)
                    if dtype == "ban":
                        if side == "BLUE":
                            new_blue_bans.append(cname)
                        else:
                            new_red_bans.append(cname)
                    elif dtype == "pick":
                        pinfo = champ_to_player.get((dtid, cname.lower()))
                        pick_list = new_blue_picks if side == "BLUE" else new_red_picks
                        if pinfo:
                            pname, prole, _ = pinfo
                        else:
                            pname = "Unknown"
                            prole = ROLE_ORDER[len(pick_list) % 5]
                        pick = DraftPick(
                            champion=cname,
                            role=prole,
                            player_name=pname,
                            side=side,
                            order=len(new_blue_picks) + len(new_red_picks) + 1,
                        )
                        pick_list.append(pick)

                if new_blue_picks or new_red_picks:
                    game.blue_bans = new_blue_bans
                    game.red_bans = new_red_bans
                    game.blue_picks = new_blue_picks
                    game.red_picks = new_red_picks
                    reconciled_draft_games.add(gnum)

            # Populate authoritative player boxscore if finished or ended
            if g_obj.get("finished") and isinstance(g_teams, list) and has_roster_chars:
                snap_15 = gold_15_snapshots.get(gnum, {})
                team_ids_in_g = [str(tm.get("id") or "") for tm in g_teams if isinstance(tm, dict)]
                role_nw_15: Dict[Tuple[str, Role], int] = {}
                for tm in g_teams:
                    if not isinstance(tm, dict):
                        continue
                    tid = str(tm.get("id") or "")
                    for idx, p in enumerate(tm.get("players") or []):
                        if not isinstance(p, dict):
                            continue
                        pname = str(p.get("name") or "").strip()
                        r_val = (
                            inferred_roles_for_game.get((tid, pname))
                            or player_role_by_game.get((gnum, pname))
                            or _normalize_role(p.get("role"), idx)
                        )
                        if (tid, pname) in snap_15:
                            role_nw_15[(tid, r_val)] = snap_15[(tid, pname)]

                for tm in g_teams:
                    if not isinstance(tm, dict):
                        continue
                    tid = str(tm.get("id") or "")
                    won_tm = bool(tm.get("won"))
                    if won_tm and tm.get("side"):
                        game.winner_side = _normalize_side(tm.get("side"))
                    opp_tid = next((x for x in team_ids_in_g if x and x != tid), "")
                    for idx, p in enumerate(tm.get("players") or []):
                        if not isinstance(p, dict):
                            continue
                        pname = str(p.get("name") or "").strip()
                        cname = _extract_name(p.get("character"))
                        if not pname or not cname:
                            continue
                        role = (
                            inferred_roles_for_game.get((tid, pname))
                            or player_role_by_game.get((gnum, pname))
                            or _normalize_role(p.get("role"), idx)
                        )
                        gd15 = 0
                        if (tid, role) in role_nw_15 and (opp_tid, role) in role_nw_15:
                            gd15 = role_nw_15[(tid, role)] - role_nw_15[(opp_tid, role)]
                        key = (gnum, pname)
                        player_stats_map[key] = PlayerGameStat(
                            game_number=gnum,
                            team_id=tid,
                            player_id=str(p.get("id") or pname.lower()),
                            player_name=pname,
                            role=role,
                            champion=cname,
                            won=won_tm,
                            kills=int(p.get("kills") or 0),
                            deaths=int(p.get("deaths") or 0),
                            assists=int(p.get("killAssistsGiven") or 0),
                            cs_at_15=0,
                            gold_diff_at_15=gd15,
                        )

        return active_gnum, active_clock

    for line_no, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise JsonlParseError(f"Malformed JSON on line {line_no}: {exc.msg}") from exc
        if not isinstance(record, dict):
            raise JsonlParseError(f"Line {line_no} must be a JSON object.")

        envelope_ts = _parse_iso_ts(record.get("occurredAt"))
        if record.get("seriesId"):
            series_id = str(record["seriesId"])

        sub_events = record.get("events")
        if isinstance(sub_events, list):
            events_to_process = [e for e in sub_events if isinstance(e, dict)]
        else:
            events_to_process = [record]

        for ev in events_to_process:
            ev_type = str(ev.get("type") or ev.get("action") or "").lower()
            if "!" in ev_type:
                # Official GRID rollback transaction (e.g., player-!purchased-item, series-!started-game)
                continue

            if len(raw_preview_lines) < 12 and ev_type in (
                "tournament-started-series",
                "series-started-game",
                "team-banned-character",
                "team-banned-champion",
                "team-picked-character",
                "team-picked-champion",
                "player-killed-player",
                "player-completed-slayvoidgrub",
                "player-completed-slayhextechdrake",
                "player-completed-slayinfernaldrake",
                "player-completed-slayclouddrake",
                "player-completed-slaymountaindrake",
                "player-completed-slayoceandrake",
                "player-completed-slaybaron",
                "series-ended-game",
            ):
                actor_preview = ((ev.get("actor") or {}).get("state") or {}).get("name") or ev.get("teamId")
                target_preview = ((ev.get("target") or {}).get("state") or {}).get("name") or ev.get("champion")
                compact_rec = {
                    "occurredAt": record.get("occurredAt"),
                    "seriesId": record.get("seriesId") or series_id,
                    "type": ev.get("type") or ev.get("action"),
                    "actor": str(actor_preview).strip() if actor_preview else None,
                    "target": str(target_preview).strip() if target_preview else None,
                }
                raw_preview_lines.append(json.dumps({k: v for k, v in compact_rec.items() if v is not None}))

            actor = ev.get("actor") if isinstance(ev.get("actor"), dict) else {}
            target = ev.get("target") if isinstance(ev.get("target"), dict) else {}
            actor_state = actor.get("state") if isinstance(actor.get("state"), dict) else {}
            target_state = target.get("state") if isinstance(target.get("state"), dict) else {}

            ss_gnum, ss_clock_sec = apply_series_state(ev)
            if ev.get("gameNumber") is not None:
                try:
                    current_game_num = max(1, min(5, int(ev["gameNumber"])))
                except (TypeError, ValueError):
                    current_game_num = ss_gnum
            else:
                current_game_num = ss_gnum

            if ev_type in ("series-started", "tournament-started-series", "series-metadata"):
                series_id = str(ev.get("seriesId") or (target.get("id") if target.get("type") == "series" else "") or series_id)
                actor_type = str(actor.get("type") or "").lower()
                tournament_name = str(
                    ev.get("tournamentName")
                    or target_state.get("tournamentName")
                    or (actor_state.get("name") if actor_type == "tournament" else None)
                    or tournament_name
                ).strip()
                series_date = str(
                    ev.get("date")
                    or (str(record.get("occurredAt") or "")[:10])
                    or series_date
                )
                fmt = _normalize_format(
                    ev.get("format")
                    or target_state.get("format")
                    or (ev.get("seriesState") or {}).get("format")
                )
                if fmt:
                    series_format = fmt
                patch = str(ev.get("patch") or patch)

                teams = ev.get("teams") or target_state.get("teams") or []
                if isinstance(teams, list) and len(teams) >= 2:
                    if isinstance(teams[0], dict):
                        blue_team_id = str(teams[0].get("id") or blue_team_id)
                        blue_team_name = str(teams[0].get("name") or blue_team_id).strip()
                    if isinstance(teams[1], dict):
                        red_team_id = str(teams[1].get("id") or red_team_id)
                        red_team_name = str(teams[1].get("name") or red_team_id).strip()
                if isinstance(teams, list):
                    for team in teams:
                        if not isinstance(team, dict):
                            continue
                        t_id = str(team.get("id") or "")
                        for idx, p in enumerate(team.get("players") or []):
                            if not isinstance(p, dict):
                                continue
                            pname = str(p.get("name") or p.get("id") or "").strip()
                            if pname and t_id:
                                player_team_lookup[pname] = t_id
                                player_role_lookup[pname] = _normalize_role(p.get("role"), idx)

            elif ev_type in ("game-started", "series-started-game"):
                raw_g = ev.get("gameNumber") or target_state.get("sequenceNumber") or current_game_num
                try:
                    gnum = max(1, min(5, int(raw_g)))
                except (TypeError, ValueError):
                    gnum = current_game_num
                current_game_num = gnum
                b_id = str(ev.get("blueTeamId")) if ev.get("blueTeamId") else None
                r_id = str(ev.get("redTeamId")) if ev.get("redTeamId") else None
                ensure_game(gnum, b_id, r_id)
                ts = _parse_iso_ts(ev.get("occurredAt")) or envelope_ts
                if ts is not None:
                    game_start_ts[gnum] = ts

            elif ev_type in ("team-banned-champion", "team-banned-character", "champion-banned"):
                if current_game_num in reconciled_draft_games:
                    continue
                game = ensure_game(current_game_num)
                team_id = str(ev.get("teamId") or actor.get("id") or actor_state.get("teamId") or "")
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)
                champ = str(
                    ev.get("champion")
                    or target_state.get("name")
                    or _extract_name(target)
                ).strip()
                if champ:
                    target_bans = game.blue_bans if side == "BLUE" else game.red_bans
                    if champ not in target_bans:
                        target_bans.append(champ)

            elif ev_type in (
                "team-picked-champion",
                "team-picked-character",
                "player-picked-champion",
                "player-picked-character",
                "champion-picked",
            ):
                if current_game_num in reconciled_draft_games:
                    continue
                game = ensure_game(current_game_num)
                actor_type = str(actor.get("type") or "").lower()
                raw_pname = ev.get("playerName") or ("" if actor_type == "team" else actor_state.get("name") or _extract_name(actor))
                player_name = str(raw_pname or "Unknown").strip() or "Unknown"
                team_id = str(
                    ev.get("teamId")
                    or (actor.get("id") if actor_type == "team" else "")
                    or actor_state.get("teamId")
                    or player_team_lookup.get(player_name)
                    or ""
                )
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)
                champ = str(
                    ev.get("champion")
                    or target_state.get("name")
                    or _extract_name(target)
                ).strip()
                if not champ:
                    continue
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
                existing_champions = {p.champion.lower() for p in (game.blue_picks if side == "BLUE" else game.red_picks)}
                if champ.lower() not in existing_champions:
                    if side == "BLUE":
                        game.blue_picks.append(pick)
                    else:
                        game.red_picks.append(pick)

                if player_name != "Unknown":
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
                t_sec = resolve_timestamp_sec(ev, envelope_ts, current_game_num, ss_clock_sec)
                killer = str(ev.get("killer") or actor_state.get("name") or _extract_name(actor) or "").strip()
                victim = str(ev.get("victim") or target_state.get("name") or _extract_name(target) or "").strip()
                team_id = str(ev.get("teamId") or actor_state.get("teamId") or player_team_lookup.get(killer) or game.blue_team_id)
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)

                pos = ((actor_state.get("game") or {}) if isinstance(actor_state.get("game"), dict) else {}).get("position") or {}
                norm_coords = _normalize_coords(
                    ev.get("x") if ev.get("x") is not None else pos.get("x"),
                    ev.get("y") if ev.get("y") is not None else pos.get("y"),
                )
                lane = _infer_lane(ev.get("lane"), None, norm_coords, default_lane="MID")
                cx, cy = norm_coords if norm_coords else LANE_DEFAULT_COORDS.get(lane, LANE_DEFAULT_COORDS["MID"])

                actor_delta_game = ((actor.get("stateDelta") or {}).get("game") or {}) if isinstance(actor.get("stateDelta"), dict) else {}
                is_fb = (
                    bool(ev.get("isFirstBlood"))
                    or bool(actor_delta_game.get("firstKill"))
                    or not first_blood_seen.get(current_game_num, False)
                )
                if is_fb and not first_blood_seen.get(current_game_num, False):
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
                            x=cx,
                            y=cy,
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
                        x=cx,
                        y=cy,
                    )
                )
                if (current_game_num, killer) in player_stats_map:
                    player_stats_map[(current_game_num, killer)].kills += 1
                if (current_game_num, victim) in player_stats_map:
                    player_stats_map[(current_game_num, victim)].deaths += 1
                for assist_name in ev.get("assists") or []:
                    aname = str(assist_name).strip()
                    if (current_game_num, aname) in player_stats_map:
                        player_stats_map[(current_game_num, aname)].assists += 1

            elif (
                ev_type.startswith("player-completed-slay")
                and any(k in ev_type for k in ("voidgrub", "herald", "baron", "dragon", "drake"))
            ) or ev_type in (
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
                t_sec = resolve_timestamp_sec(ev, envelope_ts, current_game_num, ss_clock_sec)
                if "dragon" in ev_type or "drake" in ev_type:
                    mtype = "dragon"
                    dx, dy = (66.0, 68.0)
                elif "voidgrub" in ev_type:
                    mtype = "voidgrub"
                    dx, dy = (34.0, 32.0)
                elif "herald" in ev_type:
                    mtype = "herald"
                    dx, dy = (34.0, 32.0)
                else:
                    mtype = "baron"
                    dx, dy = (33.0, 31.0)

                actor_name = _extract_name(actor)
                team_id = str(
                    ev.get("teamId")
                    or actor_state.get("teamId")
                    or player_team_lookup.get(actor_name)
                    or actor.get("id")
                    or game.blue_team_id
                )
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)
                pos = ((actor_state.get("game") or {}) if isinstance(actor_state.get("game"), dict) else {}).get("position") or {}
                norm_coords = _normalize_coords(
                    ev.get("x") if ev.get("x") is not None else pos.get("x"),
                    ev.get("y") if ev.get("y") is not None else pos.get("y"),
                )
                cx, cy = norm_coords if norm_coords else (dx, dy)
                macro_events.append(
                    MacroEvent(
                        game_number=current_game_num,
                        timestamp_sec=t_sec,
                        event_type=mtype,  # type: ignore[arg-type]
                        team_id=team_id,
                        side=side,
                        lane="RIVER",
                        actor_name=actor_name or None,
                        x=cx,
                        y=cy,
                    )
                )

            elif ev_type in ("player-destroyed-tower", "team-destroyed-tower"):
                game = ensure_game(current_game_num)
                t_sec = resolve_timestamp_sec(ev, envelope_ts, current_game_num, ss_clock_sec)
                actor_name = _extract_name(actor)
                team_id = str(
                    ev.get("teamId")
                    or actor_state.get("teamId")
                    or player_team_lookup.get(actor_name)
                    or actor.get("id")
                    or game.blue_team_id
                )
                side = resolve_side(team_id, ev.get("side") or actor_state.get("side"), game)
                pos = ((actor_state.get("game") or {}) if isinstance(actor_state.get("game"), dict) else {}).get("position") or {}
                norm_coords = _normalize_coords(
                    ev.get("x") if ev.get("x") is not None else pos.get("x"),
                    ev.get("y") if ev.get("y") is not None else pos.get("y"),
                )
                lane = _infer_lane(ev.get("lane"), target.get("id"), norm_coords, default_lane="BOT")
                cx, cy = norm_coords if norm_coords else LANE_DEFAULT_COORDS.get(lane, LANE_DEFAULT_COORDS["BOT"])
                macro_events.append(
                    MacroEvent(
                        game_number=current_game_num,
                        timestamp_sec=t_sec,
                        event_type="tower",
                        team_id=team_id,
                        side=side,
                        lane=lane,  # type: ignore[arg-type]
                        actor_name=actor_name or None,
                        x=cx,
                        y=cy,
                    )
                )

            elif ev_type == "player-game-stats":
                gnum = int(ev.get("gameNumber") or current_game_num)
                pname = str(ev.get("playerName") or "").strip()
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
                        cs_at_15=int(ev.get("csAt15", 0)),
                        gold_diff_at_15=int(ev.get("goldDiffAt15", 0)),
                    )

            elif ev_type in ("game-ended", "team-won-game", "series-ended-game"):
                gnum = int(ev.get("gameNumber") or ss_gnum or current_game_num)
                game = ensure_game(gnum)
                win_tid = str(
                    ev.get("winnerTeamId")
                    or (actor.get("id") if ev_type == "team-won-game" else "")
                    or target.get("id")
                    or ""
                )
                win_side = ev.get("winnerSide") or (actor_state.get("side") if ev_type == "team-won-game" else None)
                if win_side:
                    game.winner_side = _normalize_side(win_side)
                elif win_tid == game.red_team_id:
                    game.winner_side = "RED"
                elif win_tid == game.blue_team_id:
                    game.winner_side = "BLUE"

                dur = ev.get("durationSec")
                if dur is not None:
                    game.duration_seconds = max(0, int(dur))
                elif ss_clock_sec is not None and ss_clock_sec > 0:
                    game.duration_seconds = int(ss_clock_sec)
                else:
                    t_sec = resolve_timestamp_sec(ev, envelope_ts, gnum, ss_clock_sec)
                    if t_sec > 0:
                        game.duration_seconds = int(t_sec)

                winning_team_id = game.blue_team_id if game.winner_side == "BLUE" else game.red_team_id
                for (pg, _), stat in player_stats_map.items():
                    if pg == gnum:
                        stat.won = stat.team_id == winning_team_id

    ordered_games = [games_map[k] for k in sorted(games_map.keys())]

    # Series-consensus role smoothing: stabilizes Game-1 lane-swap coordinate outliers (e.g. 2025)
    role_votes: Dict[str, Counter[Role]] = {}
    for stat in player_stats_map.values():
        role_votes.setdefault(stat.player_name, Counter())[stat.role] += 1
    consensus_role: Dict[str, Role] = {
        pname: counts.most_common(1)[0][0]
        for pname, counts in role_votes.items()
        if counts
    }
    if len(ordered_games) >= 2:
        for stat in player_stats_map.values():
            if (stat.game_number, stat.player_name) in explicit_quest_players:
                continue
            cons = consensus_role.get(stat.player_name)
            if cons and cons != stat.role:
                stat.role = cons
        for g in ordered_games:
            for pk in g.blue_picks + g.red_picks:
                if pk.player_name and (g.game_number, pk.player_name) not in explicit_quest_players:
                    cons = consensus_role.get(pk.player_name)
                    if cons:
                        pk.role = cons
                        # Recompute opponent GD@15 when consensus role updated
            stats_in_g = [s for s in player_stats_map.values() if s.game_number == g.game_number]
            snap_15 = gold_15_snapshots.get(g.game_number, {})
            if snap_15 and stats_in_g:
                nw_by_tid_role = {
                    (s.team_id, s.role): snap_15[(s.team_id, s.player_name)]
                    for s in stats_in_g
                    if (s.team_id, s.player_name) in snap_15
                }
                for s in stats_in_g:
                    opp_tid = g.red_team_id if s.team_id == g.blue_team_id else g.blue_team_id
                    if (s.team_id, s.role) in nw_by_tid_role and (opp_tid, s.role) in nw_by_tid_role:
                        s.gold_diff_at_15 = nw_by_tid_role[(s.team_id, s.role)] - nw_by_tid_role[(opp_tid, s.role)]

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
        is_synthetic=is_synthetic,
        data_source=data_source,
        imported_at=datetime.now(timezone.utc).isoformat(),
        raw_preview_lines=raw_preview_lines,
    )


def load_jsonl_file(
    path: Path,
    *,
    is_synthetic: bool = False,
    data_source: str = "Local GRID JSONL",
) -> ParsedSeries:
    raw = path.read_bytes()
    text = decode_jsonl_payload(raw)
    return parse_grid_jsonl_lines(
        text.splitlines(),
        source_file=path.name,
        is_synthetic=is_synthetic,
        data_source=data_source,
    )
