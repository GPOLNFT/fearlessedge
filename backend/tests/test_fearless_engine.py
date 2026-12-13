from __future__ import annotations

from fastapi.testclient import TestClient

from app.fearless_engine import compute_macro_fingerprint, simulate_fearless_draft
from app.jsonl_parser import parse_grid_jsonl_lines
from app.main import STORE, app, bootstrap_store
from app.models import DraftPick, FearlessSimulationRequest, GameDraft


def test_jsonl_parser_handles_grid_envelope():
    lines = [
        '{"seriesId":"s-test-1","occurredAt":"2026-11-15T18:00:00Z","events":[{"type":"tournament-started-series","tournamentName":"Test Split","format":"Bo5","teams":[{"id":"T1","name":"T1","players":[{"name":"Faker","role":"MID"}]},{"id":"GEN","name":"Gen.G","players":[{"name":"Chovy","role":"MID"}]}]}]}',
        '{"seriesId":"s-test-1","events":[{"type":"series-started-game","gameNumber":1,"blueTeamId":"T1","redTeamId":"GEN"}]}',
        '{"seriesId":"s-test-1","events":[{"type":"team-banned-champion","gameNumber":1,"teamId":"T1","side":"BLUE","champion":"Corki"}]}',
        '{"seriesId":"s-test-1","events":[{"type":"team-picked-champion","gameNumber":1,"teamId":"T1","side":"BLUE","playerName":"Faker","role":"MID","champion":"Azir"},{"type":"team-picked-champion","gameNumber":1,"teamId":"GEN","side":"RED","playerName":"Chovy","role":"MID","champion":"Orianna"}]}',
        '{"seriesId":"s-test-1","events":[{"type":"player-killed-player","gameNumber":1,"timestampSec":210,"teamId":"T1","side":"BLUE","killer":"Faker","victim":"Chovy","lane":"MID","isFirstBlood":true}]}',
        '{"seriesId":"s-test-1","events":[{"type":"team-killed-voidgrub","gameNumber":1,"timestampSec":390,"teamId":"T1","side":"BLUE"},{"type":"team-killed-dragon","gameNumber":1,"timestampSec":450,"teamId":"GEN","side":"RED"}]}',
        '{"seriesId":"s-test-1","events":[{"type":"game-ended","gameNumber":1,"winnerTeamId":"T1","winnerSide":"BLUE","durationSec":1800}]}',
    ]
    parsed = parse_grid_jsonl_lines(lines)
    assert parsed.series_id == "s-test-1"
    assert parsed.format == "Bo5"
    assert len(parsed.games) == 1
    assert parsed.games[0].blue_bans == ["Corki"]
    assert parsed.games[0].blue_picks[0].champion == "Azir"
    assert parsed.games[0].winner_side == "BLUE"
    assert any(e.event_type == "first_blood" and e.team_id == "T1" for e in parsed.macro_events)
    assert any(e.event_type == "voidgrub" for e in parsed.macro_events)


def test_hard_vs_soft_fearless_lockouts():
    bootstrap_store()
    prior = [
        GameDraft(
            game_number=1,
            blue_team_id="C9",
            red_team_id="TL",
            blue_picks=[
                DraftPick(champion="Azir", role="MID", player_name="Loki", side="BLUE"),
                DraftPick(champion="Lee Sin", role="JGL", player_name="Blaber", side="BLUE"),
            ],
            red_picks=[
                DraftPick(champion="Ziggs", role="MID", player_name="APA", side="RED"),
                DraftPick(champion="Sejuani", role="JGL", player_name="UmTi", side="RED"),
            ],
        ),
        GameDraft(
            game_number=2,
            blue_team_id="TL",
            red_team_id="C9",
            blue_picks=[
                DraftPick(champion="Tristana", role="MID", player_name="APA", side="BLUE"),
                DraftPick(champion="Vi", role="JGL", player_name="UmTi", side="BLUE"),
            ],
            red_picks=[
                DraftPick(champion="Orianna", role="MID", player_name="Loki", side="RED"),
                DraftPick(champion="Maokai", role="JGL", player_name="Blaber", side="RED"),
            ],
        ),
    ]

    hard_res = simulate_fearless_draft(
        STORE,
        FearlessSimulationRequest(
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=3,
            prior_games=prior,
        ),
    )
    tl_mid = next(p for p in hard_res.opponent_pools if p.role == "MID")
    ziggs = next(c for c in tl_mid.champions if c.champion == "Ziggs")
    trist = next(c for c in tl_mid.champions if c.champion == "Tristana")
    assert ziggs.status == "LOCKED_FEARLESS"
    assert trist.status == "LOCKED_FEARLESS"

    # In Hard Fearless, C9's Azir pick in G1 also locks Azir for TL
    assert hard_res.opponent_locked_count == 8
    assert len(hard_res.ban_recommendations) > 0

    soft_res = simulate_fearless_draft(
        STORE,
        FearlessSimulationRequest(
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="soft",
            current_game_number=3,
            prior_games=prior,
        ),
    )
    assert soft_res.opponent_locked_count == 4


def test_macro_fingerprint_and_api_endpoints():
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "ok"
        assert health["series_loaded"] >= 8

        teams = client.get("/api/teams").json()
        assert any(t["team_id"] == "C9" for t in teams)

        macro = compute_macro_fingerprint(STORE, "C9")
        assert macro.games_analyzed > 0
        assert 0.0 <= macro.first_blood_rate_pct <= 100.0
        assert len(macro.time_windows) == 4
        assert len(macro.lane_pressure) == 4

        sim_resp = client.post(
            "/api/simulate/fearless",
            json={
                "my_team_id": "C9",
                "opponent_team_id": "TL",
                "series_format": "Bo5",
                "fearless_mode": "hard",
                "current_game_number": 3,
                "my_side_current_game": "BLUE",
                "prior_games": [],
                "current_bans": ["Ziggs"],
                "current_blue_picks": [],
                "current_red_picks": [],
            },
        )
        assert sim_resp.status_code == 200
        body = sim_resp.json()
        assert body["opponent_team_id"] == "TL"
        assert len(body["ban_recommendations"]) > 0
        assert body["draft_step_advice"]["action"] == "BAN"
        assert len(body["opponent_duos"]) > 0
        assert "blue_comp" in body and "red_comp" in body

        dossier_resp = client.post(
            "/api/report/dossier",
            json={
                "my_team_id": "C9",
                "opponent_team_id": "TL",
                "series_format": "Bo5",
                "fearless_mode": "hard",
                "current_game_number": 3,
                "my_side_current_game": "BLUE",
                "prior_games": [],
                "current_bans": [],
                "current_blue_picks": [],
                "current_red_picks": [],
            },
        )
        assert dossier_resp.status_code == 200
        dossier = dossier_resp.json()
        assert dossier["recommended_side"] in ("BLUE", "RED")
        assert len(dossier["opponent_collapse_curves"]) == 5
        assert len(dossier["opponent_collapse_curves"][0]["points"]) == 5
        assert "# FearlessEdge Scouting Dossier" in dossier["markdown_report"]

        raw_resp = client.get("/api/series/grid-c9-tl-bo5-01/raw")
        assert raw_resp.status_code == 200
        assert len(raw_resp.json()["lines"]) > 0

        export_resp = client.post(
            "/api/report/export",
            json={
                "my_team_id": "C9",
                "opponent_team_id": "TL",
                "series_format": "Bo5",
                "fearless_mode": "hard",
                "current_game_number": 3,
                "my_side_current_game": "BLUE",
                "prior_games": [],
                "current_bans": [],
                "current_blue_picks": [],
                "current_red_picks": [],
            },
        )
        assert export_resp.status_code == 200
        assert "opponent_macro_summary" in export_resp.json()

        spa_resp = client.get("/")
        assert spa_resp.status_code == 200
        assert "FearlessEdge" in spa_resp.text
