from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, List, Tuple

from .models import Role

ROSTER_POOLS: Dict[str, Dict[str, object]] = {
    "C9": {
        "name": "Cloud9",
        "aggression": 0.68,
        "grub_bias": 0.72,
        "fb_bias": 0.64,
        "strong_lanes": ["TOP", "JGL", "MID"],
        "players": {
            "TOP": ("Thanatos", ["K'Sante", "Rumble", "Jax", "Renekton", "Gnar", "Ambessa"]),
            "JGL": ("Blaber", ["Lee Sin", "Vi", "Sejuani", "Nocturne", "Maokai", "Skarner", "Xin Zhao"]),
            "MID": ("Loki", ["Azir", "Orianna", "Taliyah", "Corki", "Sylas", "Ahri"]),
            "BOT": ("Zven", ["Jhin", "Kai'Sa", "Ashe", "Ezreal", "Varus", "Kalista"]),
            "SUP": ("Vulcan", ["Rell", "Nautilus", "Alistar", "Rakan", "Braum", "Leona"]),
        },
    },
    "TL": {
        "name": "Team Liquid",
        "aggression": 0.56,
        "grub_bias": 0.42,
        "fb_bias": 0.52,
        "strong_lanes": ["MID", "BOT"],
        "players": {
            "TOP": ("Impact", ["K'Sante", "Ornn", "Renekton", "Gnar", "Sion"]),
            "JGL": ("UmTi", ["Sejuani", "Maokai", "Vi", "Viego", "Skarner"]),
            "MID": ("APA", ["Ziggs", "Tristana", "Corki", "Taliyah", "Aurelion Sol", "Neeko"]),
            "BOT": ("Yeon", ["Kai'Sa", "Ezreal", "Kalista", "Ashe", "Xayah", "Varus"]),
            "SUP": ("CoreJJ", ["Rell", "Braum", "Nautilus", "Rakan", "Tahm Kench"]),
        },
    },
    "FLY": {
        "name": "FlyQuest",
        "aggression": 0.61,
        "grub_bias": 0.66,
        "fb_bias": 0.58,
        "strong_lanes": ["TOP", "JGL"],
        "players": {
            "TOP": ("Bwipo", ["Renekton", "Urgot", "K'Sante", "Mordekaiser", "Rumble", "Gragas"]),
            "JGL": ("Inspired", ["Nunu", "Viego", "Sejuani", "Ivern", "Vi", "Skarner", "Zyra"]),
            "MID": ("Quad", ["Orianna", "Hwei", "Cassiopeia", "Azir", "Syndra", "Taliyah"]),
            "BOT": ("Massu", ["Kai'Sa", "Ezreal", "Jhin", "Ashe", "Sivir", "Kalista"]),
            "SUP": ("Busio", ["Rell", "Alistar", "Bard", "Nautilus", "Renata Glasc"]),
        },
    },
    "T1": {
        "name": "T1",
        "aggression": 0.74,
        "grub_bias": 0.78,
        "fb_bias": 0.68,
        "strong_lanes": ["MID", "BOT", "SUP"],
        "players": {
            "TOP": ("Doran", ["Gnar", "Jax", "K'Sante", "Rumble", "Camille", "Ambessa"]),
            "JGL": ("Oner", ["Lee Sin", "Vi", "Xin Zhao", "Viego", "Nocturne", "Sejuani"]),
            "MID": ("Faker", ["Azir", "Orianna", "Ahri", "Sylas", "Galio", "Taliyah", "Akali"]),
            "BOT": ("Gumayusi", ["Varus", "Kalista", "Jhin", "Caitlyn", "Xayah", "Ashe"]),
            "SUP": ("Keria", ["Bard", "Renata Glasc", "Pyke", "Nautilus", "Rakan", "Poppy"]),
        },
    },
    "GEN": {
        "name": "Gen.G",
        "aggression": 0.60,
        "grub_bias": 0.54,
        "fb_bias": 0.57,
        "strong_lanes": ["TOP", "MID", "BOT"],
        "players": {
            "TOP": ("Kiin", ["K'Sante", "Jax", "Gnar", "Rumble", "Renekton", "Aurora"]),
            "JGL": ("Canyon", ["Nidalee", "Karthus", "Sejuani", "Vi", "Skarner", "Zyra"]),
            "MID": ("Chovy", ["Corki", "Smolder", "Azir", "Orianna", "Tristana", "Yone"]),
            "BOT": ("Ruler", ["Kai'Sa", "Ezreal", "Jhin", "Ashe", "Zeri", "Varus"]),
            "SUP": ("Duro", ["Rell", "Leona", "Alistar", "Nautilus", "Braum"]),
        },
    },
    "G2": {
        "name": "G2 Esports",
        "aggression": 0.70,
        "grub_bias": 0.68,
        "fb_bias": 0.62,
        "strong_lanes": ["TOP", "MID", "BOT"],
        "players": {
            "TOP": ("BrokenBlade", ["Yone", "K'Sante", "Jax", "Zac", "Poppy", "Gnar"]),
            "JGL": ("SkewMond", ["Viego", "Vi", "Skarner", "Maokai", "Lee Sin", "Xin Zhao"]),
            "MID": ("Caps", ["LeBlanc", "Orianna", "Sylas", "Tristana", "Azir", "Ahri"]),
            "BOT": ("Hans Sama", ["Draven", "Kalista", "Varus", "Jhin", "Kai'Sa", "Ashe"]),
            "SUP": ("Labrov", ["Rell", "Nautilus", "Rakan", "Alistar", "Braum"]),
        },
    },
}

SERIES_SCHEDULE: List[Tuple[str, str, str, str, str, str, int]] = [
    ("grid-c9-tl-bo5-01", "LTA North Split Finals", "2026-11-18", "Bo5", "C9", "TL", 4),
    ("grid-c9-fly-bo5-02", "LTA North Semifinals", "2026-11-10", "Bo5", "C9", "FLY", 5),
    ("grid-tl-fly-bo3-03", "LTA North Regular W6", "2026-10-28", "Bo3", "TL", "FLY", 3),
    ("grid-c9-tl-bo3-04", "LTA North Regular W4", "2026-10-16", "Bo3", "TL", "C9", 3),
    ("grid-t1-gen-bo5-05", "LCK Cup Finals", "2026-11-22", "Bo5", "T1", "GEN", 5),
    ("grid-t1-g2-bo5-06", "International Clash", "2026-11-02", "Bo5", "T1", "G2", 4),
    ("grid-gen-c9-bo3-07", "International Clash", "2026-10-24", "Bo3", "GEN", "C9", 3),
    ("grid-g2-fly-bo3-08", "International Clash", "2026-10-20", "Bo3", "G2", "FLY", 3),
]

ROLES: List[Role] = ["TOP", "JGL", "MID", "BOT", "SUP"]

LANE_COORDS: Dict[str, Tuple[float, float]] = {
    "TOP": (20.0, 18.0),
    "JGL": (37.0, 42.0),
    "MID": (50.0, 50.0),
    "BOT": (80.0, 81.0),
}


def generate_series_jsonl(
    series_id: str,
    tournament: str,
    date_str: str,
    fmt: str,
    blue_id: str,
    red_id: str,
    num_games: int,
    rng: random.Random,
) -> List[str]:
    blue_info = ROSTER_POOLS[blue_id]
    red_info = ROSTER_POOLS[red_id]
    blue_players = blue_info["players"]  # type: ignore[assignment]
    red_players = red_info["players"]  # type: ignore[assignment]

    lines: List[str] = []

    def emit(obj: dict) -> None:
        lines.append(json.dumps(obj, separators=(",", ":")))

    # Series header
    emit(
        {
            "seriesId": series_id,
            "occurredAt": f"{date_str}T18:00:00Z",
            "events": [
                {
                    "type": "tournament-started-series",
                    "seriesId": series_id,
                    "tournamentName": tournament,
                    "date": date_str,
                    "format": fmt,
                    "patch": "16.2",
                    "teams": [
                        {
                            "id": blue_id,
                            "name": blue_info["name"],
                            "players": [
                                {"id": f"{blue_id}-{r}", "name": blue_players[r][0], "role": r}
                                for r in ROLES
                            ],
                        },
                        {
                            "id": red_id,
                            "name": red_info["name"],
                            "players": [
                                {"id": f"{red_id}-{r}", "name": red_players[r][0], "role": r}
                                for r in ROLES
                            ],
                        },
                    ],
                }
            ],
        }
    )

    # Hard Fearless tracking across games in this sample series
    used_champs: set[str] = set()

    for gnum in range(1, num_games + 1):
        # Alternate sides in Bo5 realistic fashion on odd/even games
        g_blue, g_red = (blue_id, red_id) if gnum % 2 == 1 else (red_id, blue_id)
        gb_info = ROSTER_POOLS[g_blue]
        gr_info = ROSTER_POOLS[g_red]
        gb_players = gb_info["players"]  # type: ignore[assignment]
        gr_players = gr_info["players"]  # type: ignore[assignment]

        emit(
            {
                "seriesId": series_id,
                "occurredAt": f"{date_str}T{18 + gnum - 1}:00:00Z",
                "events": [
                    {
                        "type": "series-started-game",
                        "gameNumber": gnum,
                        "blueTeamId": g_blue,
                        "redTeamId": g_red,
                    }
                ],
            }
        )

        # Pick realistic fearless-legal champions per role
        game_bans_b: List[str] = []
        game_bans_r: List[str] = []
        game_picks_b: Dict[Role, str] = {}
        game_picks_r: Dict[Role, str] = {}

        # Generate 3 bans each first (top remaining comfort picks not yet used)
        all_ban_candidates_b = [
            c for r in ROLES for c in gr_players[r][1] if c not in used_champs
        ]
        all_ban_candidates_r = [
            c for r in ROLES for c in gb_players[r][1] if c not in used_champs
        ]
        rng.shuffle(all_ban_candidates_b)
        rng.shuffle(all_ban_candidates_r)
        bans_this_game: set[str] = set()
        for c in all_ban_candidates_b:
            if len(game_bans_b) < 5 and c not in bans_this_game:
                game_bans_b.append(c)
                bans_this_game.add(c)
        for c in all_ban_candidates_r:
            if len(game_bans_r) < 5 and c not in bans_this_game:
                game_bans_r.append(c)
                bans_this_game.add(c)

        for b_champ in game_bans_b:
            emit(
                {
                    "seriesId": series_id,
                    "events": [
                        {
                            "type": "team-banned-champion",
                            "gameNumber": gnum,
                            "teamId": g_blue,
                            "side": "BLUE",
                            "champion": b_champ,
                        }
                    ],
                }
            )
        for r_champ in game_bans_r:
            emit(
                {
                    "seriesId": series_id,
                    "events": [
                        {
                            "type": "team-banned-champion",
                            "gameNumber": gnum,
                            "teamId": g_red,
                            "side": "RED",
                            "champion": r_champ,
                        }
                    ],
                }
            )

        # Picks ensuring unique champions across both teams and no fearless/ban reuse
        for role in ROLES:
            b_pool = [c for c in gb_players[role][1] if c not in used_champs and c not in bans_this_game]
            if not b_pool:
                b_pool = [c for c in gb_players[role][1] if c not in used_champs] or gb_players[role][1]
            b_pick = b_pool[0] if rng.random() < 0.45 else rng.choice(b_pool)
            game_picks_b[role] = b_pick
            used_champs.add(b_pick)

            r_pool = [c for c in gr_players[role][1] if c not in used_champs and c not in bans_this_game]
            if not r_pool:
                r_pool = [c for c in gr_players[role][1] if c not in used_champs] or gr_players[role][1]
            r_pick = r_pool[0] if rng.random() < 0.45 else rng.choice(r_pool)
            game_picks_r[role] = r_pick
            used_champs.add(r_pick)

        order = 1
        for role in ROLES:
            emit(
                {
                    "seriesId": series_id,
                    "events": [
                        {
                            "type": "team-picked-champion",
                            "gameNumber": gnum,
                            "teamId": g_blue,
                            "side": "BLUE",
                            "playerName": gb_players[role][0],
                            "role": role,
                            "champion": game_picks_b[role],
                            "order": order,
                        }
                    ],
                }
            )
            order += 1
            emit(
                {
                    "seriesId": series_id,
                    "events": [
                        {
                            "type": "team-picked-champion",
                            "gameNumber": gnum,
                            "teamId": g_red,
                            "side": "RED",
                            "playerName": gr_players[role][0],
                            "role": role,
                            "champion": game_picks_r[role],
                            "order": order,
                        }
                    ],
                }
            )
            order += 1

        # Determine winner slightly weighted by blue side + team aggression
        b_score = float(gb_info["aggression"]) + 0.03 + rng.uniform(-0.18, 0.18)
        r_score = float(gr_info["aggression"]) + rng.uniform(-0.18, 0.18)
        winner_side = "BLUE" if b_score >= r_score else "RED"
        winner_id = g_blue if winner_side == "BLUE" else g_red

        # Early macro events (0-15m & midgame)
        # First blood
        fb_team = g_blue if rng.random() < (float(gb_info["fb_bias"]) / (float(gb_info["fb_bias"]) + float(gr_info["fb_bias"]))) else g_red
        fb_side = "BLUE" if fb_team == g_blue else "RED"
        fb_info = gb_info if fb_team == g_blue else gr_info
        fb_lane = rng.choice(fb_info["strong_lanes"])  # type: ignore[arg-type]
        fb_time = round(rng.uniform(165, 340), 1)
        fx, fy = LANE_COORDS[fb_lane]
        fb_killer = (gb_players if fb_team == g_blue else gr_players)[fb_lane if fb_lane in ROLES else "MID"][0]
        fb_victim = (gr_players if fb_team == g_blue else gb_players)[fb_lane if fb_lane in ROLES else "MID"][0]

        emit(
            {
                "seriesId": series_id,
                "events": [
                    {
                        "type": "player-killed-player",
                        "gameNumber": gnum,
                        "timestampSec": fb_time,
                        "teamId": fb_team,
                        "side": fb_side,
                        "killer": fb_killer,
                        "victim": fb_victim,
                        "assists": [(gb_players if fb_team == g_blue else gr_players)["JGL"][0]],
                        "lane": fb_lane,
                        "isFirstBlood": True,
                        "x": round(fx + rng.uniform(-4, 4), 1),
                        "y": round(fy + rng.uniform(-4, 4), 1),
                    }
                ],
            }
        )

        # Voidgrub vs Dragon priority events
        grub_team = g_blue if rng.random() < (float(gb_info["grub_bias"]) / (float(gb_info["grub_bias"]) + float(gr_info["grub_bias"]))) else g_red
        drag_team = g_blue if rng.random() < 0.52 else g_red
        grub_first = rng.random() < float(ROSTER_POOLS[grub_team]["grub_bias"])
        grub_time = round(rng.uniform(375, 445), 1) if grub_first else round(rng.uniform(460, 560), 1)
        drag_time = round(rng.uniform(330, 410), 1) if not grub_first else round(rng.uniform(450, 560), 1)

        emit(
            {
                "seriesId": series_id,
                "events": [
                    {
                        "type": "team-killed-voidgrub",
                        "gameNumber": gnum,
                        "timestampSec": grub_time,
                        "teamId": grub_team,
                        "side": "BLUE" if grub_team == g_blue else "RED",
                        "x": 34.0,
                        "y": 32.0,
                    },
                    {
                        "type": "team-killed-dragon",
                        "gameNumber": gnum,
                        "timestampSec": drag_time,
                        "teamId": drag_team,
                        "side": "BLUE" if drag_team == g_blue else "RED",
                        "x": 66.0,
                        "y": 68.0,
                    },
                ],
            }
        )

        # Additional skirmish kills across 5-10m, 10-15m, 15m+
        for k_idx in range(8):
            kt = round(rng.uniform(280, 1450), 1)
            k_team = g_blue if (rng.random() < (0.58 if winner_side == "BLUE" else 0.42)) else g_red
            k_side = "BLUE" if k_team == g_blue else "RED"
            k_lane = rng.choice(ROSTER_POOLS[k_team]["strong_lanes"] + ["BOT", "MID"])  # type: ignore[operator]
            lx, ly = LANE_COORDS.get(k_lane, (50.0, 50.0))
            k_role: Role = k_lane if k_lane in ROLES else "MID"  # type: ignore[assignment]
            k_player = (gb_players if k_team == g_blue else gr_players)[k_role][0]
            v_player = (gr_players if k_team == g_blue else gb_players)[k_role][0]
            emit(
                {
                    "seriesId": series_id,
                    "events": [
                        {
                            "type": "player-killed-player",
                            "gameNumber": gnum,
                            "timestampSec": kt,
                            "teamId": k_team,
                            "side": k_side,
                            "killer": k_player,
                            "victim": v_player,
                            "assists": [(gb_players if k_team == g_blue else gr_players)["SUP"][0]],
                            "lane": k_lane,
                            "x": round(lx + rng.uniform(-7, 7), 1),
                            "y": round(ly + rng.uniform(-7, 7), 1),
                        }
                    ],
                }
            )

        # Second dragon + Herald + First tower
        ft_team = winner_id if rng.random() < 0.72 else (g_red if winner_id == g_blue else g_blue)
        ft_lane = rng.choice(ROSTER_POOLS[ft_team]["strong_lanes"])  # type: ignore[arg-type]
        emit(
            {
                "seriesId": series_id,
                "events": [
                    {
                        "type": "team-killed-herald",
                        "gameNumber": gnum,
                        "timestampSec": round(rng.uniform(850, 960), 1),
                        "teamId": grub_team,
                        "side": "BLUE" if grub_team == g_blue else "RED",
                    },
                    {
                        "type": "player-destroyed-tower",
                        "gameNumber": gnum,
                        "timestampSec": round(rng.uniform(760, 930), 1),
                        "teamId": ft_team,
                        "side": "BLUE" if ft_team == g_blue else "RED",
                        "lane": ft_lane,
                    },
                ],
            }
        )

        # Player game stats for clean CS/GD15 enrichment
        for side_tid, won_flag, pdict, picks in (
            (g_blue, winner_side == "BLUE", gb_players, game_picks_b),
            (g_red, winner_side == "RED", gr_players, game_picks_r),
        ):
            for role in ROLES:
                gd15 = int(rng.gauss(420 if won_flag else -380, 480))
                if role in ROSTER_POOLS[side_tid]["strong_lanes"]:  # type: ignore[operator]
                    gd15 += 240
                emit(
                    {
                        "seriesId": series_id,
                        "events": [
                            {
                                "type": "player-game-stats",
                                "gameNumber": gnum,
                                "teamId": side_tid,
                                "playerName": pdict[role][0],
                                "role": role,
                                "champion": picks[role],
                                "won": won_flag,
                                "kills": rng.randint(2, 6) if won_flag else rng.randint(0, 3),
                                "deaths": rng.randint(1, 3) if won_flag else rng.randint(2, 6),
                                "assists": rng.randint(4, 11) if won_flag else rng.randint(1, 6),
                                "csAt15": rng.randint(120, 150) if role in ("TOP", "MID", "BOT") else rng.randint(25, 105),
                                "goldDiffAt15": gd15,
                            }
                        ],
                    }
                )

        duration = rng.randint(1680, 2240)
        emit(
            {
                "seriesId": series_id,
                "events": [
                    {
                        "type": "game-ended",
                        "gameNumber": gnum,
                        "winnerTeamId": winner_id,
                        "winnerSide": winner_side,
                        "durationSec": duration,
                    }
                ],
            }
        )

    return lines


def seed_all_sample_jsonl(data_dir: Path) -> List[Path]:
    data_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261207)
    written: List[Path] = []
    for series_id, tournament, dstr, fmt, b_id, r_id, ng in SERIES_SCHEDULE:
        out_path = data_dir / f"{series_id}.jsonl"
        if not out_path.exists():
            lines = generate_series_jsonl(series_id, tournament, dstr, fmt, b_id, r_id, ng, rng)
            out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        written.append(out_path)
    return written


if __name__ == "__main__":
    target_dir = Path(__file__).resolve().parent.parent / "data"
    created = seed_all_sample_jsonl(target_dir)
    print(f"Seeded {len(created)} GRID JSONL series files in {target_dir}")
