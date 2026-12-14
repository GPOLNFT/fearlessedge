from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.champion_meta import CHAMPION_META
from app.draft_rules import validate_draft_state, validate_next_draft_action
from app.fearless_engine import (
    DraftRuleError,
    FearlessDataStore,
    compute_macro_fingerprint,
    generate_scouting_dossier,
    simulate_fearless_draft,
)
from app.grid_client import GridApiError, GridClient
from app.jsonl_parser import JsonlParseError, decode_jsonl_payload, parse_grid_jsonl_lines
from app.main import DEMO_STORE, LIVE_STORE, app, bootstrap_store
from app.models import DraftPick, FearlessSimulationRequest, GameDraft


def test_jsonl_parser_and_malformed_guards():
    lines = [
        '{"seriesId":"s-test-1","occurredAt":"2026-11-15T18:00:00Z","events":[{"type":"tournament-started-series","tournamentName":"Test Split","format":"Bo5","teams":[{"id":"T1","name":"T1","players":[{"name":"Faker","role":"MID"}]},{"id":"GEN","name":"Gen.G","players":[{"name":"Chovy","role":"MID"}]}]}]}',
        '{"seriesId":"s-test-1","events":[{"type":"series-started-game","gameNumber":1,"blueTeamId":"T1","redTeamId":"GEN"}]}',
        '{"seriesId":"s-test-1","events":[{"type":"team-banned-champion","gameNumber":1,"teamId":"T1","side":"BLUE","champion":"Corki"}]}',
        '{"seriesId":"s-test-1","events":[{"type":"team-picked-champion","gameNumber":1,"teamId":"T1","side":"BLUE","playerName":"Faker","role":"MID","champion":"Azir"},{"type":"team-picked-champion","gameNumber":1,"teamId":"GEN","side":"RED","playerName":"Chovy","role":"MID","champion":"Orianna"}]}',
        '{"seriesId":"s-test-1","events":[{"type":"player-killed-player","gameNumber":1,"timestampSec":210,"teamId":"T1","side":"BLUE","killer":"Faker","victim":"Chovy","lane":"MID","isFirstBlood":true}]}',
        '{"seriesId":"s-test-1","events":[{"type":"team-killed-voidgrub","gameNumber":1,"timestampSec":390,"teamId":"T1","side":"BLUE"},{"type":"team-killed-dragon","gameNumber":1,"timestampSec":450,"teamId":"GEN","side":"RED"}]}',
        '{"seriesId":"s-test-1","events":[{"type":"game-ended","gameNumber":1,"winnerTeamId":"T1","winnerSide":"BLUE","durationSec":1800}]}',
    ]
    parsed = parse_grid_jsonl_lines(lines, is_synthetic=False, data_source="Test Feed")
    assert parsed.series_id == "s-test-1"
    assert parsed.format == "Bo5"
    assert parsed.is_synthetic is False
    assert len(parsed.games) == 1
    assert parsed.games[0].blue_bans == ["Corki"]
    assert parsed.games[0].blue_picks[0].champion == "Azir"
    assert parsed.games[0].winner_side == "BLUE"

    with pytest.raises(JsonlParseError):
        parse_grid_jsonl_lines(["{not-valid-json"])

    with pytest.raises(JsonlParseError):
        decode_jsonl_payload(b"x" * (10 * 1024 * 1024 + 5))


def test_hard_vs_soft_fearless_rules_and_edge_cases():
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
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=3,
            prior_games=prior,
        ),
    )
    assert hard_res.provenance.data_mode == "demo"
    assert hard_res.provenance.is_synthetic is True
    assert hard_res.opponent_locked_count == 8

    # Soft Fearless: TL can still pick Azir (picked by C9 in G1), but cannot pick Ziggs/Tristana
    soft_res = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="soft",
            current_game_number=3,
            prior_games=prior,
        ),
    )
    assert soft_res.opponent_locked_count == 4

    # Under Hard Fearless, TL picking Azir in G3 must be rejected
    with pytest.raises(DraftRuleError):
        simulate_fearless_draft(
            DEMO_STORE,
            FearlessSimulationRequest(
                data_mode="demo",
                my_team_id="C9",
                opponent_team_id="TL",
                series_format="Bo5",
                fearless_mode="hard",
                current_game_number=3,
                my_side_current_game="BLUE",
                prior_games=prior,
                current_red_picks=[DraftPick(champion="Azir", role="MID", side="RED")],
            ),
        )

    # Under Soft Fearless, TL picking Azir in G3 is allowed (only C9 picked Azir in G1)
    soft_allowed = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="soft",
            current_game_number=3,
            my_side_current_game="BLUE",
            prior_games=prior,
            current_red_picks=[DraftPick(champion="Azir", role="MID", side="RED")],
        ),
    )
    assert soft_allowed.red_comp.picks_count == 1


def test_draft_validation_blocks_all_invalid_states():
    # Duplicate ban
    r1 = validate_draft_state("Bo5", "hard", 1, "C9", "TL", "BLUE", [], ["Azir", "azir"], [], [])
    assert not r1.valid and "Duplicate ban" in r1.reason

    # Picking an already banned champion
    r2 = validate_draft_state(
        "Bo5", "hard", 1, "C9", "TL", "BLUE", [], ["Azir"],
        [DraftPick(champion="Azir", role="MID", side="BLUE")], []
    )
    assert not r2.valid and "already banned" in r2.reason

    # Duplicate pick across teams
    r3 = validate_draft_state(
        "Bo5", "hard", 1, "C9", "TL", "BLUE", [], [],
        [DraftPick(champion="Azir", role="MID", side="BLUE")],
        [DraftPick(champion="Azir", role="MID", side="RED")],
    )
    assert not r3.valid and "Duplicate pick" in r3.reason

    # Team ownership mismatch
    r4 = validate_draft_state(
        "Bo5", "hard", 1, "C9", "TL", "BLUE", [], [],
        [DraftPick(champion="Azir", role="MID", side="RED")], [],
    )
    assert not r4.valid and "ownership mismatch" in r4.reason

    # Duplicate role on same side
    r5 = validate_draft_state(
        "Bo5", "hard", 1, "C9", "TL", "BLUE", [], [],
        [
            DraftPick(champion="Azir", role="MID", side="BLUE"),
            DraftPick(champion="Orianna", role="MID", side="BLUE"),
        ],
        [],
    )
    assert not r5.valid and "Duplicate role" in r5.reason

    # Invalid game number for Bo3
    r6 = validate_draft_state("Bo3", "hard", 4, "C9", "TL", "BLUE", [], [], [], [])
    assert not r6.valid and "Bo3" in r6.reason

    # Wrong step turn order (step 0 is BLUE BAN)
    r7 = validate_next_draft_action(
        champion="Azir",
        action_type="PICK",
        acting_side="BLUE",
        role="MID",
        series_format="Bo5",
        fearless_mode="hard",
        current_game_number=1,
        my_team_id="C9",
        opponent_team_id="TL",
        my_side_current_game="BLUE",
        prior_games=[],
        current_bans=[],
        current_blue_picks=[],
        current_red_picks=[],
        active_draft_step=0,
    )
    assert not r7.valid and "Blue Ban 1" in r7.reason


def test_explainable_recommendations_and_forecast_boundaries():
    bootstrap_store()
    req = FearlessSimulationRequest(
        data_mode="demo",
        my_team_id="C9",
        opponent_team_id="TL",
        series_format="Bo5",
        fearless_mode="hard",
        current_game_number=3,
        my_side_current_game="BLUE",
        prior_games=[],
        current_bans=[],
        current_blue_picks=[],
        current_red_picks=[],
        active_draft_step=0,
    )
    sim = simulate_fearless_draft(DEMO_STORE, req)
    assert len(sim.ban_recommendations) > 0
    top_rec = sim.ban_recommendations[0]
    assert top_rec.evidence_summary
    assert top_rec.pool_impact
    assert top_rec.sample_size > 0
    assert top_rec.basis in ("statistical", "heuristic")
    assert top_rec.confidence in ("HIGH", "MEDIUM", "LOW", "INSUFFICIENT")

    dossier = generate_scouting_dossier(DEMO_STORE, req)
    assert len(dossier.assumptions_summary) >= 3
    assert len(dossier.opponent_collapse_curves) == 5
    curve = dossier.opponent_collapse_curves[0]
    assert len(curve.points) == 5
    # Games 1..3 observed/current, Games 4..5 projected with assumed_picks
    assert [p.is_projection for p in curve.points] == [False, False, False, True, True]
    assert len(curve.points[3].assumed_picks) >= 1


def test_macro_insufficient_sample_and_zero_division():
    tiny_store = FearlessDataStore("live")
    tiny_series = parse_grid_jsonl_lines(
        [
            '{"seriesId":"s-tiny","events":[{"type":"tournament-started-series","teams":[{"id":"A","name":"Alpha","players":[{"name":"P1","role":"MID"}]},{"id":"B","name":"Beta","players":[{"name":"P2","role":"MID"}]}]}]}',
            '{"seriesId":"s-tiny","events":[{"type":"series-started-game","gameNumber":1,"blueTeamId":"A","redTeamId":"B"}]}',
            '{"seriesId":"s-tiny","events":[{"type":"team-picked-champion","gameNumber":1,"teamId":"A","side":"BLUE","playerName":"P1","role":"MID","champion":"Azir"},{"type":"team-picked-champion","gameNumber":1,"teamId":"B","side":"RED","playerName":"P2","role":"MID","champion":"Orianna"}]}',
            '{"seriesId":"s-tiny","events":[{"type":"game-ended","gameNumber":1,"winnerTeamId":"A","winnerSide":"BLUE","durationSec":1800}]}',
        ],
        is_synthetic=False,
        data_source="Test Tiny",
    )
    tiny_store.add_series(tiny_series)
    macro = compute_macro_fingerprint(tiny_store, "A")
    assert macro.games_analyzed == 1
    assert macro.sample_sufficient is False
    assert macro.early_aggression_index is None
    assert macro.first_blood_rate_pct is None
    assert all(lp.pressure_index is None for lp in macro.lane_pressure)


def test_api_data_mode_isolation_grid_errors_and_security(monkeypatch):
    monkeypatch.delenv("GRID_API_KEY", raising=False)
    LIVE_STORE.series_by_id.clear()
    LIVE_STORE.team_names.clear()

    with TestClient(app) as client:
        # Health reports separated demo vs live stores and unverified GRID
        h = client.get("/api/health").json()
        assert h["demo_series_loaded"] >= 8
        assert h["live_series_loaded"] == 0
        assert h["grid_verified_connected"] is False

        # Live mode must NEVER silently fall back to synthetic demo data
        live_teams = client.get("/api/teams?data_mode=live").json()
        assert live_teams == []

        live_sim = client.post(
            "/api/simulate/fearless",
            json={
                "data_mode": "live",
                "my_team_id": "C9",
                "opponent_team_id": "TL",
            },
        )
        assert live_sim.status_code == 404

        # GRID failure without key returns explicit 502 (never synthetic fallback)
        grid_resp = client.get("/api/grid/series")
        assert grid_resp.status_code == 502
        assert "GRID_API_KEY" in grid_resp.json()["detail"]

        # Upload validation rejects unsupported extensions
        bad_ext = client.post(
            "/api/upload-jsonl",
            files={"file": ("bad.exe", b"hello", "application/octet-stream")},
        )
        assert bad_ext.status_code == 400

        # Valid JSONL upload populates LIVE_STORE only, tagged is_synthetic=False
        sample_jsonl = (
            '{"seriesId":"live-01","events":[{"type":"tournament-started-series","teams":[{"id":"L1","name":"LiveOne","players":[{"name":"Top1","role":"TOP"}]},{"id":"L2","name":"LiveTwo","players":[{"name":"Top2","role":"TOP"}]}]}]}\n'
            '{"seriesId":"live-01","events":[{"type":"series-started-game","gameNumber":1,"blueTeamId":"L1","redTeamId":"L2"}]}\n'
            '{"seriesId":"live-01","events":[{"type":"team-picked-champion","gameNumber":1,"teamId":"L1","side":"BLUE","playerName":"Top1","role":"TOP","champion":"K\'Sante"},{"type":"team-picked-champion","gameNumber":1,"teamId":"L2","side":"RED","playerName":"Top2","role":"TOP","champion":"Rumble"}]}\n'
            '{"seriesId":"live-01","events":[{"type":"game-ended","gameNumber":1,"winnerTeamId":"L1","winnerSide":"BLUE","durationSec":1750}]}\n'
        ).encode("utf-8")
        up = client.post(
            "/api/upload-jsonl",
            files={"file": ("live_match.jsonl", sample_jsonl, "application/json")},
        )
        assert up.status_code == 200
        assert up.json()["is_synthetic"] is False

        live_sim_ok = client.post(
            "/api/simulate/fearless",
            json={
                "data_mode": "live",
                "my_team_id": "L1",
                "opponent_team_id": "L2",
                "series_format": "Bo3",
                "current_game_number": 2,
            },
        )
        assert live_sim_ok.status_code == 200
        assert live_sim_ok.json()["provenance"]["data_mode"] == "live"
        assert live_sim_ok.json()["provenance"]["is_synthetic"] is False

        # SPA root works
        spa_resp = client.get("/")
        assert spa_resp.status_code == 200
        assert "FearlessEdge" in spa_resp.text


def test_grid_client_no_key_error():
    client = GridClient()
    client.api_key = ""
    assert client.is_key_configured() is False
    with pytest.raises(GridApiError):
        import asyncio
        asyncio.run(client.verify_connection())


def test_champion_coverage_and_sample_download():
    assert len(CHAMPION_META) >= 120
    with TestClient(app) as client:
        dl = client.get("/api/series/grid-c9-tl-bo5-01/download?data_mode=demo")
        assert dl.status_code == 200
        assert "attachment" in dl.headers.get("content-disposition", "")
        assert "tournament-started-series" in dl.text
