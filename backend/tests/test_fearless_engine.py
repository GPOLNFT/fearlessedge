from __future__ import annotations

import io
import json
import struct
import zipfile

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
from app.main import DEMO_STORE, LIVE_STORE, _STARTER_CSV_CACHE, app, bootstrap_store
from app.models import DraftPick, FearlessSimulationRequest, GameDraft


@pytest.fixture(autouse=True)
def _isolate_global_stores():
    LIVE_STORE.series_by_id.clear()
    LIVE_STORE.team_names.clear()
    _STARTER_CSV_CACHE["rows"] = []
    _STARTER_CSV_CACHE["fetched_at"] = 0.0
    yield
    LIVE_STORE.series_by_id.clear()
    LIVE_STORE.team_names.clear()
    _STARTER_CSV_CACHE["rows"] = []
    _STARTER_CSV_CACHE["fetched_at"] = 0.0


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


def test_spa_traversal_and_api_root_blocked():
    with TestClient(app) as client:
        for path in (
            "/..%2F..%2FREADME.md",
            "/%2E%2E%2F%2E%2E%2FREADME.md",
            "/..%2F..%2Fbackend%2Frequirements.txt",
            "/assets/..%2F..%2FREADME.md",
        ):
            resp = client.get(path)
            assert resp.status_code == 404, path
            assert "FearlessEdge CI" not in resp.text
        assert client.get("/api").status_code == 404
        spa = client.get("/matchup/C9/TL")
        assert spa.status_code == 200
        assert "FearlessEdge" in spa.text


def test_zip_streaming_limit_and_archive_error_handling(monkeypatch):
    from app import jsonl_parser

    payload = "\n".join(
        json.dumps({"seriesId": "zip-bomb-test", "events": [{"type": "tournament-started-series"}]})
        for _ in range(20)
    ).encode("utf-8")

    def build_zip(data: bytes, declared_size: int | None = None) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("events.jsonl", data)
        raw = bytearray(buf.getvalue())
        if declared_size is not None:
            # Forge the uncompressed-size field in both local and central headers.
            lh = raw.find(b"PK\x03\x04")
            cd = raw.find(b"PK\x01\x02")
            raw[lh + 22 : lh + 26] = struct.pack("<I", declared_size)
            raw[cd + 24 : cd + 28] = struct.pack("<I", declared_size)
        return bytes(raw)

    valid_zip = build_zip(payload)
    assert "zip-bomb-test" in decode_jsonl_payload(valid_zip)

    monkeypatch.setattr(jsonl_parser, "MAX_UNCOMPRESSED_BYTES", 64)
    with pytest.raises(JsonlParseError, match="exceeds"):
        decode_jsonl_payload(valid_zip)

    # A ZIP entry that lies about its small header size must still be rejected within the cap.
    forged = build_zip(payload, declared_size=1)
    with pytest.raises(JsonlParseError):
        decode_jsonl_payload(forged)

    with pytest.raises(JsonlParseError):
        decode_jsonl_payload(b"PK\x03\x04garbage")

    directory_only = io.BytesIO()
    with zipfile.ZipFile(directory_only, "w") as zf:
        zf.writestr("folder/", "")
    with pytest.raises(JsonlParseError, match="empty"):
        decode_jsonl_payload(directory_only.getvalue())


@pytest.mark.parametrize(
    "record",
    [
        {"seriesId": "s", "events": [{"type": "player-game-stats", "gameNumber": "abc", "playerName": "X"}]},
        {"seriesId": "s", "events": [{"type": "player-killed-player", "gameNumber": 1, "killer": "A", "victim": "B", "assists": 5}]},
        {"seriesId": "s", "events": [{"type": "game-ended", "gameNumber": 1, "durationSec": "abc"}]},
    ],
)
def test_malformed_field_types_raise_jsonl_parse_error(record):
    with pytest.raises(JsonlParseError) as exc_info:
        parse_grid_jsonl_lines([json.dumps(record)])
    assert "invalid literal" not in str(exc_info.value)
    assert "not iterable" not in str(exc_info.value)


def test_upload_jsonl_hides_internal_parser_details():
    bad_record = {
        "seriesId": "s",
        "events": [{"type": "player-killed-player", "gameNumber": 1, "killer": "A", "victim": "B", "assists": 5}],
    }
    with TestClient(app) as client:
        resp = client.post(
            "/api/upload-jsonl",
            files={"file": ("bad.jsonl", json.dumps(bad_record).encode("utf-8"), "application/json")},
        )
    assert resp.status_code == 400
    detail = resp.json()["detail"]
    assert "not iterable" not in detail
    assert "Traceback" not in detail
    assert "Malformed GRID JSONL" in detail


def test_grid_import_maps_malformed_archive_to_502(monkeypatch):
    monkeypatch.setenv("GRID_API_KEY", "test-key")

    class _BadArchiveResponse:
        status_code = 200
        content = b'{"seriesId":"bad-grid","events":[{"type":"player-killed-player","gameNumber":1,"assists":5}]}'

    async def _fake_request(self, *args, **kwargs):
        return _BadArchiveResponse()

    monkeypatch.setattr(GridClient, "_request_with_retry", _fake_request)
    with TestClient(app) as client:
        resp = client.post("/api/grid/import", json={"series_id": "bad-grid"})
    assert resp.status_code == 502
    assert "could not be parsed" in resp.json()["detail"]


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

        # Valid JSONL upload returns ParsedSeries tagged is_synthetic=False without mutating global LIVE_STORE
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
        uploaded_series = up.json()
        assert uploaded_series["is_synthetic"] is False
        assert client.get("/api/health").json()["live_series_loaded"] == 0
        assert client.get("/api/series?data_mode=live").json() == []

        live_sim_ok = client.post(
            "/api/simulate/fearless",
            json={
                "data_mode": "live",
                "my_team_id": "L1",
                "opponent_team_id": "L2",
                "series_format": "Bo3",
                "current_game_number": 2,
                "live_series": [uploaded_series],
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
    assert len(CHAMPION_META) >= 155
    for pro_champ in ("Garen", "Naafiri", "Nasus", "Qiyana", "Zaahen", "Aurora", "Ambessa"):
        assert pro_champ in CHAMPION_META
    with TestClient(app) as client:
        dl = client.get("/api/series/grid-c9-tl-bo5-01/download?data_mode=demo")
        assert dl.status_code == 200
        assert "attachment" in dl.headers.get("content-disposition", "")
        assert "tournament-started-series" in dl.text


def test_official_starter_zst_upload_and_draft_edge():
    import json
    import zstandard as zstd

    LIVE_STORE.series_by_id.clear()
    LIVE_STORE.team_names.clear()

    # Simulated Cloud9 stl-hackathon-2026-grid-starter .jsonl.zst stream
    events_lines = [
        {
            "seriesId": "2759999",
            "occurredAt": "2025-02-03T00:08:00.000Z",
            "events": [
                {
                    "type": "tournament-started-series",
                    "actor": {"type": "tournament", "id": "775633", "state": {"name": "LTA North - Split 1 2025"}},
                    "target": {"type": "series", "id": "2759999", "state": {"id": "2759999", "format": "best-of-3"}},
                    "seriesState": {
                        "id": "2759999",
                        "format": "best-of-3",
                        "startedAt": "2025-02-03T00:08:00.000Z",
                        "teams": [{"id": "47351", "name": "Cloud9 Kia"}, {"id": "340", "name": "FlyQuest"}],
                    },
                }
            ],
        },
        {
            "seriesId": "2759999",
            "occurredAt": "2025-02-03T00:15:00.000Z",
            "events": [
                {
                    "type": "team-banned-character",
                    "actor": {"type": "team", "id": "340", "state": {"side": "blue"}},
                    "target": {"type": "character", "state": {"name": "Aurora"}},
                },
                {
                    "type": "team-picked-character",
                    "actor": {"type": "team", "id": "47351", "state": {"side": "red"}},
                    "target": {"type": "character", "state": {"name": "Jayce"}},
                },
                {
                    "type": "player-!purchased-item",
                    "actor": {"type": "player", "state": {"name": "Thanatos"}},
                },
            ],
        },
        {
            "seriesId": "2759999",
            "occurredAt": "2025-02-03T00:30:00.000Z",
            "events": [
                {
                    "type": "player-completed-slayVoidGrub",
                    "actor": {"type": "player", "id": "20697", "state": {"name": "Blaber", "teamId": "47351", "side": "red", "game": {"position": {"x": 4500.0, "y": 10500.0}}}},
                    "seriesState": {"games": [{"sequenceNumber": 1, "clock": {"currentSeconds": 390}, "teams": [{"id": "340", "side": "blue"}, {"id": "47351", "side": "red"}]}]},
                },
                {
                    "type": "player-completed-slayHextechDrake",
                    "actor": {"type": "player", "id": "20697", "state": {"name": "Blaber", "teamId": "47351", "side": "red", "game": {"position": {"x": 9800.0, "y": 4200.0}}}},
                    "seriesState": {"games": [{"sequenceNumber": 1, "clock": {"currentSeconds": 420}, "teams": [{"id": "340", "side": "blue"}, {"id": "47351", "side": "red"}]}]},
                },
                {
                    "type": "player-killed-player",
                    "actor": {"type": "player", "id": "20697", "state": {"name": "Loki ", "teamId": "47351", "side": "red", "game": {"position": {"x": 7500.0, "y": 7500.0}}}, "stateDelta": {"game": {"firstKill": True}}},
                    "target": {"type": "player", "state": {"name": "Quad"}},
                    "seriesState": {
                        "games": [
                            {
                                "sequenceNumber": 1,
                                "clock": {"currentSeconds": 905},
                                "teams": [
                                    {"id": "340", "side": "blue", "players": [{"name": "Bwipo", "netWorth": 4900}, {"name": "Inspired", "netWorth": 4800}, {"name": "Quad", "netWorth": 5000}, {"name": "Massu", "netWorth": 5100}, {"name": "Busio", "netWorth": 3200}]},
                                    {"id": "47351", "side": "red", "players": [{"name": "Thanatos", "netWorth": 5400}, {"name": "Blaber", "netWorth": 5000}, {"name": "Loki ", "netWorth": 5600}, {"name": "Zven", "netWorth": 5300}, {"name": "Vulcan", "netWorth": 3400}]},
                                ],
                            }
                        ]
                    },
                },
            ],
        },
        {
            "seriesId": "2759999",
            "occurredAt": "2025-02-03T00:55:00.000Z",
            "events": [
                {
                    "type": "series-ended-game",
                    "seriesState": {
                        "format": "best-of-3",
                        "games": [
                            {
                                "sequenceNumber": 1,
                                "finished": True,
                                "clock": {"currentSeconds": 1820},
                                "draftActions": [
                                    {"sequenceNumber": 1, "type": "ban", "drafter": {"id": "340"}, "draftable": {"name": "Aurora"}},
                                    {"sequenceNumber": 2, "type": "ban", "drafter": {"id": "47351"}, "draftable": {"name": "Ashe"}},
                                    {"sequenceNumber": 7, "type": "pick", "drafter": {"id": "340"}, "draftable": {"name": "K'Sante"}},
                                    {"sequenceNumber": 8, "type": "pick", "drafter": {"id": "47351"}, "draftable": {"name": "Jayce"}},
                                    {"sequenceNumber": 9, "type": "pick", "drafter": {"id": "47351"}, "draftable": {"name": "Vi"}},
                                    {"sequenceNumber": 10, "type": "pick", "drafter": {"id": "340"}, "draftable": {"name": "Zyra"}},
                                    {"sequenceNumber": 11, "type": "pick", "drafter": {"id": "340"}, "draftable": {"name": "Cassiopeia"}},
                                    {"sequenceNumber": 12, "type": "pick", "drafter": {"id": "47351"}, "draftable": {"name": "Azir"}},
                                    {"sequenceNumber": 17, "type": "pick", "drafter": {"id": "47351"}, "draftable": {"name": "Ezreal"}},
                                    {"sequenceNumber": 18, "type": "pick", "drafter": {"id": "340"}, "draftable": {"name": "Corki"}},
                                    {"sequenceNumber": 19, "type": "pick", "drafter": {"id": "340"}, "draftable": {"name": "Rell"}},
                                    {"sequenceNumber": 20, "type": "pick", "drafter": {"id": "47351"}, "draftable": {"name": "Leona"}},
                                ],
                                "teams": [
                                    {
                                        "id": "340",
                                        "name": "FlyQuest",
                                        "side": "blue",
                                        "won": False,
                                        "players": [
                                            {"name": "Bwipo", "character": {"name": "K'Sante"}, "kills": 1, "deaths": 3, "killAssistsGiven": 2},
                                            {"name": "Inspired", "character": {"name": "Zyra"}, "kills": 1, "deaths": 4, "killAssistsGiven": 3},
                                            {"name": "Quad", "character": {"name": "Cassiopeia"}, "kills": 2, "deaths": 3, "killAssistsGiven": 1},
                                            {"name": "Massu", "character": {"name": "Corki"}, "kills": 2, "deaths": 2, "killAssistsGiven": 2},
                                            {"name": "Busio", "character": {"name": "Rell"}, "kills": 0, "deaths": 4, "killAssistsGiven": 4},
                                        ],
                                    },
                                    {
                                        "id": "47351",
                                        "name": "Cloud9 Kia",
                                        "side": "red",
                                        "won": True,
                                        "players": [
                                            {"name": "Thanatos", "character": {"name": "Jayce"}, "kills": 4, "deaths": 1, "killAssistsGiven": 6},
                                            {"name": "Blaber", "character": {"name": "Vi"}, "kills": 3, "deaths": 2, "killAssistsGiven": 8},
                                            {"name": "Loki ", "character": {"name": "Azir"}, "kills": 5, "deaths": 1, "killAssistsGiven": 5},
                                            {"name": "Zven", "character": {"name": "Ezreal"}, "kills": 4, "deaths": 1, "killAssistsGiven": 7},
                                            {"name": "Vulcan", "character": {"name": "Leona"}, "kills": 0, "deaths": 1, "killAssistsGiven": 14},
                                        ],
                                    },
                                ],
                            }
                        ],
                    },
                }
            ],
        },
    ]

    jsonl_bytes = "\n".join(json.dumps(item) for item in events_lines).encode("utf-8")
    zst_bytes = zstd.ZstdCompressor().compress(jsonl_bytes)

    with TestClient(app) as client:
        up = client.post(
            "/api/upload-jsonl",
            files={"file": ("events_2759999_grid.jsonl.zst", zst_bytes, "application/zstd")},
        )
        assert up.status_code == 200
        body = up.json()
        assert body["series_id"] == "2759999"
        assert body["format"] == "Bo3"
        assert body["is_synthetic"] is False
        assert body["blue_team_name"] == "Cloud9 Kia"
        assert body["red_team_name"] == "FlyQuest"
        assert len(body["games"]) == 1
        assert body["games"][0]["winner_side"] == "RED"
        # First Blood + Hextech Drake + VoidGrub parsed & player whitespace stripped
        mtypes = {m["event_type"] for m in body["macro_events"]}
        assert {"first_blood", "dragon", "voidgrub"}.issubset(mtypes)
        loki_stat = next(ps for ps in body["player_stats"] if ps["player_name"] == "Loki")
        assert loki_stat["gold_diff_at_15"] == 600
        assert loki_stat["won"] is True

        assert client.get("/api/health").json()["live_series_loaded"] == 0
        sim = client.post(
            "/api/simulate/fearless",
            json={
                "data_mode": "live",
                "my_team_id": "47351",
                "opponent_team_id": "340",
                "series_format": "Bo3",
                "fearless_mode": "hard",
                "current_game_number": 2,
                "prior_games": body["games"],
                "live_series": [body],
            },
        )
        assert sim.status_code == 200
        sim_data = sim.json()
        assert sim_data["draft_edge"]["is_heuristic"] is True
        assert 35.0 <= sim_data["draft_edge"]["blue_edge_pct"] <= 65.0
        assert len(sim_data["how_to_win_insights"]) >= 1

        # Simulate cold Vercel serverless worker where LIVE_STORE starts empty
        LIVE_STORE.series_by_id.clear()
        LIVE_STORE.team_names.clear()
        hydrated = client.post(
            "/api/live/hydrate",
            json={"data_mode": "live", "live_series": [body]},
        )
        assert hydrated.status_code == 200
        assert len(hydrated.json()["teams"]) == 2

        LIVE_STORE.series_by_id.clear()
        LIVE_STORE.team_names.clear()
        stateless_sim = client.post(
            "/api/simulate/fearless",
            json={
                "data_mode": "live",
                "my_team_id": "47351",
                "opponent_team_id": "340",
                "series_format": "Bo3",
                "fearless_mode": "hard",
                "current_game_number": 2,
                "prior_games": body["games"],
                "live_series": [body],
            },
        )
        assert stateless_sim.status_code == 200

        stateless_macro = client.post(
            "/api/macro/47351",
            json={"data_mode": "live", "live_series": [body]},
        )
        assert stateless_macro.status_code == 200
        assert stateless_macro.json()["team_name"] == "Cloud9 Kia"

        # Reject synthetic series injection into LIVE mode
        synthetic_body = dict(body, is_synthetic=True)
        rejected = client.post(
            "/api/live/hydrate",
            json={"data_mode": "live", "live_series": [synthetic_body]},
        )
        assert rejected.status_code == 400


def test_scrambled_grid_roster_role_inference_by_quest_and_position():
    import json

    # LCS 2026 starter files list players[] in non-positional order; quest items + CS/neutralMinion must resolve roles.
    lines = [
        json.dumps(
            {
                "seriesId": "3009999",
                "occurredAt": "2026-09-27T20:00:00Z",
                "events": [
                    {
                        "type": "series-ended-game",
                        "seriesState": {
                            "format": "best-of-5",
                            "games": [
                                {
                                    "sequenceNumber": 1,
                                    "finished": True,
                                    "clock": {"currentSeconds": 1900},
                                    "draftActions": [
                                        {"sequenceNumber": 1, "type": "pick", "drafter": {"id": "C9"}, "draftable": {"name": "K'Sante"}},
                                        {"sequenceNumber": 2, "type": "pick", "drafter": {"id": "C9"}, "draftable": {"name": "Wukong"}},
                                        {"sequenceNumber": 3, "type": "pick", "drafter": {"id": "C9"}, "draftable": {"name": "Syndra"}},
                                        {"sequenceNumber": 4, "type": "pick", "drafter": {"id": "C9"}, "draftable": {"name": "Lucian"}},
                                        {"sequenceNumber": 5, "type": "pick", "drafter": {"id": "C9"}, "draftable": {"name": "Rakan"}},
                                        {"sequenceNumber": 6, "type": "pick", "drafter": {"id": "TL"}, "draftable": {"name": "Rumble"}},
                                        {"sequenceNumber": 7, "type": "pick", "drafter": {"id": "TL"}, "draftable": {"name": "Qiyana"}},
                                        {"sequenceNumber": 8, "type": "pick", "drafter": {"id": "TL"}, "draftable": {"name": "Viktor"}},
                                        {"sequenceNumber": 9, "type": "pick", "drafter": {"id": "TL"}, "draftable": {"name": "Jhin"}},
                                        {"sequenceNumber": 10, "type": "pick", "drafter": {"id": "TL"}, "draftable": {"name": "Alistar"}},
                                    ],
                                    "teams": [
                                        {
                                            "id": "C9",
                                            "name": "Cloud9 Kia",
                                            "side": "red",
                                            "won": True,
                                            # Deliberately scrambled: SUP, BOT, JGL, TOP, MID
                                            "players": [
                                                {"name": "Vulcan", "character": {"name": "Rakan"}, "unitKills": [{"unitName": "minion", "count": 32}], "inventory": {"items": [{"name": "Celestial Opposition"}]}},
                                                {"name": "Tactical", "character": {"name": "Lucian"}, "unitKills": [{"unitName": "minion", "count": 310}], "inventory": {"items": [{"name": "Doran's Bow"}]}},
                                                {"name": "Blaber", "character": {"name": "Wukong"}, "unitKills": [{"unitName": "minion", "count": 18}, {"unitName": "neutralMinion", "count": 240}], "inventory": {"items": [{"name": "Jungle Quest Reward"}]}},
                                                {"name": "Thanatos", "character": {"name": "K'Sante"}, "unitKills": [{"unitName": "minion", "count": 270}], "inventory": {"items": [{"name": "Top Lane Quest Reward"}]}},
                                                {"name": "Loki", "character": {"name": "Syndra"}, "unitKills": [{"unitName": "minion", "count": 300}], "inventory": {"items": [{"name": "Mid Lane Quest Reward"}]}},
                                            ],
                                        },
                                        {
                                            "id": "TL",
                                            "name": "Team Liquid Alienware",
                                            "side": "blue",
                                            "won": False,
                                            "players": [
                                                {"name": "CoreJJ", "character": {"name": "Alistar"}, "unitKills": [{"unitName": "minion", "count": 30}], "inventory": {"items": [{"name": "Celestial Opposition"}]}},
                                                {"name": "Quid", "character": {"name": "Viktor"}, "unitKills": [{"unitName": "minion", "count": 320}], "inventory": {"items": [{"name": "Mid Lane Quest Reward"}]}},
                                                {"name": "Morgan", "character": {"name": "Rumble"}, "unitKills": [{"unitName": "minion", "count": 285}], "inventory": {"items": [{"name": "Top Lane Quest Reward"}]}},
                                                {"name": "Josedeodo", "character": {"name": "Qiyana"}, "unitKills": [{"unitName": "minion", "count": 24}, {"unitName": "neutralMinion", "count": 235}], "inventory": {"items": [{"name": "Jungle Quest Reward"}]}},
                                                {"name": "Yeon", "character": {"name": "Jhin"}, "unitKills": [{"unitName": "minion", "count": 271}], "inventory": {"items": [{"name": "Doran's Bow"}]}},
                                            ],
                                        },
                                    ],
                                }
                            ],
                        },
                    }
                ],
            }
        )
    ]
    parsed = parse_grid_jsonl_lines(lines, is_synthetic=False, data_source="Test LCS 2026")
    roles_c9 = {ps.player_name: ps.role for ps in parsed.player_stats if ps.team_id == "C9"}
    assert roles_c9 == {"Thanatos": "TOP", "Blaber": "JGL", "Loki": "MID", "Tactical": "BOT", "Vulcan": "SUP"}
    roles_tl = {ps.player_name: ps.role for ps in parsed.player_stats if ps.team_id == "TL"}
    assert roles_tl == {"Morgan": "TOP", "Josedeodo": "JGL", "Quid": "MID", "Yeon": "BOT", "CoreJJ": "SUP"}


def test_starter_preset_endpoint_errors_explicitly_and_loads_live(monkeypatch):
    import json
    import httpx
    import zstandard as zstd
    from app.main import STARTER_PRESET_MAP

    LIVE_STORE.series_by_id.clear()
    LIVE_STORE.team_names.clear()

    # Unknown preset returns explicit 400
    with TestClient(app) as client:
        bad = client.post("/api/live/load-starter", json={"preset": "invalid-key"})
        assert bad.status_code == 422

        # Simulate upstream GitHub failure -> must return 502 (NEVER synthetic demo fallback)
        def _fail_stream(self, method, url, *args, **kwargs):
            class _ErrCtx:
                async def __aenter__(self_ctx):
                    raise httpx.ConnectError("simulated offline")
                async def __aexit__(self_ctx, exc_type, exc, tb):
                    return False
            return _ErrCtx()

        monkeypatch.setattr(httpx.AsyncClient, "stream", _fail_stream)
        err_resp = client.post("/api/live/load-starter", json={"preset": "cloud9-fly-bo3"})
        assert err_resp.status_code == 502
        assert client.get("/api/series?data_mode=live").json() == []

        # Simulate successful stream -> returns is_synthetic=False & raw_preview_lines without touching LIVE_STORE
        sample_line = json.dumps({
            "seriesId": "2754509",
            "occurredAt": "2025-02-03T00:08:00.000Z",
            "events": [
                {"type": "tournament-started-series", "actor": {"type": "tournament", "state": {"name": "LTA North"}}, "seriesState": {"format": "best-of-3", "teams": [{"id": "47351", "name": "Cloud9 Kia"}, {"id": "340", "name": "FlyQuest"}]}},
                {"type": "series-started-game", "gameNumber": 1, "blueTeamId": "47351", "redTeamId": "340"},
                {"type": "team-picked-character", "actor": {"type": "team", "id": "47351", "state": {"side": "blue"}}, "target": {"state": {"name": "Azir"}}},
                {"type": "team-picked-character", "actor": {"type": "team", "id": "340", "state": {"side": "red"}}, "target": {"state": {"name": "Corki"}}},
            ],
        }).encode("utf-8")
        zst_payload = zstd.ZstdCompressor().compress(sample_line)

        def _make_stream(status_code: int, payload: bytes, headers: dict | None = None):
            def _stream_fn(self, method, url, *args, **kwargs):
                class _Ctx:
                    async def __aenter__(self_ctx):
                        class _Resp:
                            def __init__(self_r):
                                self_r.status_code = status_code
                                self_r.headers = headers or {}
                            async def aiter_bytes(self_r, chunk_size=65536):
                                for i in range(0, len(payload), chunk_size):
                                    yield payload[i : i + chunk_size]
                        return _Resp()
                    async def __aexit__(self_ctx, exc_type, exc, tb):
                        return False
                return _Ctx()
            return _stream_fn

        monkeypatch.setattr(httpx.AsyncClient, "stream", _make_stream(200, zst_payload))
        ok_resp = client.post("/api/live/load-starter", json={"preset": "cloud9-fly-bo3"})
        assert ok_resp.status_code == 200
        data = ok_resp.json()
        assert data["loaded_count"] == len(STARTER_PRESET_MAP["cloud9-fly-bo3"])
        assert data["series"][0]["is_synthetic"] is False
        assert len(data["series"][0]["raw_preview_lines"]) >= 2

        # Must NEVER leak starter series into global LIVE_STORE across sessions
        assert client.get("/api/series?data_mode=live").json() == []
        assert client.get("/api/health").json()["live_series_loaded"] == 0

        # Empty-games archive must fail with explicit 422
        empty_zst = zstd.ZstdCompressor().compress(
            json.dumps({
                "seriesId": "2754510",
                "occurredAt": "2025-02-03T00:08:00.000Z",
                "events": [{"type": "tournament-started-series", "seriesState": {"format": "best-of-3", "teams": [{"id": "47351", "name": "Cloud9 Kia"}, {"id": "340", "name": "FlyQuest"}]}}],
            }).encode("utf-8")
        )
        monkeypatch.setattr(httpx.AsyncClient, "stream", _make_stream(200, empty_zst))
        empty_resp = client.post("/api/live/load-starter", json={"preset": "cloud9-fly-bo3"})
        assert empty_resp.status_code == 422

        # Corrupt zst archive must fail explicitly with 502 (not 500)
        monkeypatch.setattr(httpx.AsyncClient, "stream", _make_stream(200, b"not-valid-zstd-payload"))
        corrupt_resp = client.post("/api/live/load-starter", json={"preset": "cloud9-fly-bo3"})
        assert corrupt_resp.status_code == 502

        # Compressed size limit check before decoding
        monkeypatch.setattr(
            httpx.AsyncClient,
            "stream",
            _make_stream(200, b"x", headers={"content-length": str(30 * 1024 * 1024)}),
        )
        oversized_resp = client.post("/api/live/load-starter", json={"preset": "cloud9-fly-bo3"})
        assert oversized_resp.status_code == 502


def test_starter_catalog_search_and_flex_threat_radar(monkeypatch):
    import httpx
    from app.main import _STARTER_CSV_CACHE

    _STARTER_CSV_CACHE["rows"] = []
    _STARTER_CSV_CACHE["fetched_at"] = 0.0

    csv_body = (
        "series_id,event,stage,scheduled_start,teams,file\n"
        "3000374,LCS - Split 3 2026,Playoffs,2026-09-27T20:00:00Z,Team Liquid Alienware vs Cloud9 Kia,lol/events_3000374_grid.jsonl.zst\n"
        "2847265,LCK - Split 3 2025,Playoffs,2025-09-21T06:00:00Z,T1 vs Gen.G Esports,lol/events_2847265_grid.jsonl.zst\n"
    )

    class _CsvResp:
        status_code = 200
        text = csv_body

    async def _get_csv(self, url, *args, **kwargs):
        return _CsvResp()

    monkeypatch.setattr(httpx.AsyncClient, "get", _get_csv)

    with TestClient(app) as client:
        cat = client.get("/api/starter/series?q=Cloud9&limit=5")
        assert cat.status_code == 200
        cjson = cat.json()
        assert cjson["total_catalog_count"] == 2
        assert cjson["matched_count"] == 1
        assert cjson["items"][0]["series_id"] == "3000374"

        # Path-traversal / SSRF filenames must be rejected with 400
        bad_file = client.post(
            "/api/live/load-starter-files",
            json={"filenames": ["https://evil.example/payload.zst"]},
        )
        assert bad_file.status_code == 400

    # Flex Threat Radar detects Aurora (MID/TOP) when both roles remain open on opponent side
    bootstrap_store()
    flex_res = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=3,
            my_side_current_game="BLUE",
            current_bans=["Skarner", "Vi", "Rumble", "Rell", "Braum", "Nautilus"],
            current_blue_picks=[DraftPick(champion="Azir", role="MID", side="BLUE")],
            current_red_picks=[DraftPick(champion="Aurora", side="RED")],
            active_draft_step=8,
        ),
    )
    assert any(ft.champion == "Aurora" and set(ft.possible_roles) == {"MID", "TOP"} for ft in flex_res.flex_threats)
    assert any("Flex Radar" in tip for tip in flex_res.how_to_win_insights)
    assert flex_res.red_comp.picks_count == 1
    assert flex_res.red_comp.win_condition == "Developing"

    # Full teamfight engage comp identity detection
    from app.champion_meta import analyze_comp

    tf_comp = analyze_comp(["Ornn", "Sejuani", "Orianna", "Rell"])
    assert tf_comp["win_condition"] == "Teamfight Engage"


def test_session_isolation_parser_six_players_and_unknown_comp():
    import json
    from app.champion_meta import analyze_comp

    # 1. Unknown champions do not falsely default to Teamfight Engage
    unknown_comp = analyze_comp(["UnknownAlpha", "UnknownBeta"])
    assert unknown_comp["win_condition"] == "Unclassified / Balanced"

    # 2. >5 roster entries do not raise StopIteration in role resolver
    six_player_line = json.dumps({
        "seriesId": "s-six-1",
        "occurredAt": "2026-10-01T12:00:00Z",
        "events": [
            {
                "type": "tournament-started-series",
                "seriesState": {
                    "format": "best-of-3",
                    "teams": [{"id": "A", "name": "Alpha"}, {"id": "B", "name": "Beta"}],
                },
            },
            {"type": "series-started-game", "gameNumber": 1, "blueTeamId": "A", "redTeamId": "B"},
            {
                "type": "team-picked-champion",
                "gameNumber": 1,
                "teamId": "A",
                "side": "BLUE",
                "playerName": "P1",
                "role": "TOP",
                "champion": "Ornn",
            },
            {
                "type": "series-ended-game",
                "sequenceNumber": 1,
                "seriesState": {
                    "games": [
                        {
                            "sequenceNumber": 1,
                            "teams": [
                                {
                                    "id": "A",
                                    "name": "Alpha",
                                    "side": "blue",
                                    "won": True,
                                    "players": [
                                        {"name": "P1", "character": {"name": "Ornn"}},
                                        {"name": "P2", "character": {"name": "Vi"}},
                                        {"name": "P3", "character": {"name": "Azir"}},
                                        {"name": "P4", "character": {"name": "Jhin"}},
                                        {"name": "P5", "character": {"name": "Rell"}},
                                        {"name": "Sub6", "character": {"name": "Braum"}},
                                    ],
                                },
                                {
                                    "id": "B",
                                    "name": "Beta",
                                    "side": "red",
                                    "won": False,
                                    "players": [
                                        {"name": "E1", "character": {"name": "Rumble"}},
                                        {"name": "E2", "character": {"name": "Skarner"}},
                                        {"name": "E3", "character": {"name": "Orianna"}},
                                        {"name": "E4", "character": {"name": "Corki"}},
                                        {"name": "E5", "character": {"name": "Nautilus"}},
                                    ],
                                },
                            ],
                        }
                    ]
                },
            },
        ],
    })
    parsed_six = parse_grid_jsonl_lines([six_player_line], is_synthetic=False, data_source="Six Test")
    assert len(parsed_six.games) == 1

    # 3. LIVE hydrate & simulate with caller live_series are isolated from global LIVE_STORE
    with TestClient(app) as client:
        sim = client.post(
            "/api/simulate/fearless",
            json={
                "data_mode": "live",
                "my_team_id": "A",
                "opponent_team_id": "B",
                "series_format": "Bo3",
                "fearless_mode": "hard",
                "current_game_number": 1,
                "live_series": [parsed_six.model_dump()],
            },
        )
        assert sim.status_code == 200
        assert len(LIVE_STORE.series_by_id) == 0

        # Empty hydrate AND GET live endpoints return empty even if global LIVE_STORE has data
        LIVE_STORE.add_series(parsed_six)
        empty_hydrate = client.post("/api/live/hydrate", json={"data_mode": "live", "live_series": []})
        assert empty_hydrate.status_code == 200
        assert empty_hydrate.json() == {"teams": [], "series": []}
        assert client.get("/api/series?data_mode=live").json() == []
        assert client.get("/api/teams?data_mode=live").json() == []

        # 4. Validate-action rejects PICK during Ban Phase 1 (step 0)
        invalid_pick = client.post(
            "/api/draft/validate-action",
            json={
                "champion": "Orianna",
                "action_type": "PICK",
                "acting_side": "BLUE",
                "role": "MID",
                "series_format": "Bo5",
                "fearless_mode": "hard",
                "current_game_number": 3,
                "my_team_id": "A",
                "opponent_team_id": "B",
                "my_side_current_game": "BLUE",
                "active_draft_step": 0,
            },
        )
        assert invalid_pick.status_code == 200
        assert invalid_pick.json()["valid"] is False

        # 5. Demo provenance includes exact direct H2H counts alongside team coverage
        bootstrap_store()
        c9_tl = client.post(
            "/api/simulate/fearless",
            json={
                "data_mode": "demo",
                "my_team_id": "C9",
                "opponent_team_id": "TL",
                "series_format": "Bo5",
                "fearless_mode": "hard",
                "current_game_number": 3,
            },
        ).json()
        assert c9_tl["provenance"]["matches_count"] == 10
        assert c9_tl["provenance"]["series_count"] == 4
        assert c9_tl["provenance"]["head_to_head_matches"] == 7
        assert c9_tl["provenance"]["head_to_head_series"] == 2


def test_stateless_grid_import_never_mutates_global_live_store(monkeypatch):
    async def _fake_download(self, series_id: str):
        return parse_grid_jsonl_lines(
            [
                '{"seriesId":"grid-imp-1","events":[{"type":"tournament-started-series","teams":[{"id":"T1","name":"T1"},{"id":"GEN","name":"Gen.G"}]}]}',
                '{"seriesId":"grid-imp-1","events":[{"type":"series-started-game","gameNumber":1,"blueTeamId":"T1","redTeamId":"GEN"},{"type":"team-picked-champion","gameNumber":1,"teamId":"T1","side":"BLUE","playerName":"Faker","role":"MID","champion":"Azir"},{"type":"game-ended","gameNumber":1,"winnerTeamId":"T1","winnerSide":"BLUE","durationSec":1800}]}',
            ],
            source_file="grid-imp-1.jsonl",
            is_synthetic=False,
            data_source="GRID Live Import",
        )

    monkeypatch.setattr(GridClient, "download_and_parse_series", _fake_download)
    with TestClient(app) as client:
        res = client.post("/api/grid/import", json={"series_id": "grid-imp-1"})
        assert res.status_code == 200
        assert res.json()["series_id"] == "grid-imp-1"
        # Global LIVE_STORE must stay empty across callers/endpoints
        assert len(LIVE_STORE.series_by_id) == 0
        assert client.get("/api/health").json()["live_series_loaded"] == 0
        assert client.get("/api/series?data_mode=live").json() == []


def test_empirical_pro_series_evaluator_causal_metrics():
    from pathlib import Path
    import sys

    scripts_dir = str(Path(__file__).resolve().parents[1] / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)

    from eval_pro_series import evaluate_cohort

    bootstrap_store()
    cohort = list(DEMO_STORE.series_by_id.values())
    report = evaluate_cohort(cohort)
    assert report["series_count"] == len(cohort)
    assert report["games_count"] >= 20
    assert report["unknown_champions_count"] == 0
    assert report["ban_eval_perspectives"] > 0
    assert 0.0 <= report["ban_hit_rate_pct"] <= 100.0
    assert 0.0 <= report["contested_hit_rate_pct"] <= 100.0
    assert report["ban_eval_distinct_games"] > 0
    assert "critical" in report["collapse_calibration"]
    assert "warning_or_healthy" in report["collapse_calibration"]
    assert "by_risk" in report["collapse_calibration"]
    for baseline in ("random_uniform", "opp_raw_pick_freq_top3", "meta_ban_freq_top3", "repeat_series_bans_top3"):
        assert baseline in report["baselines"]
    for baseline in ("opp_raw_pick_freq_top3", "meta_ban_freq_top3", "repeat_series_bans_top3"):
        data = report["baselines"][baseline]
        assert "own_ban" in data and "own_top1_ban" in data
        assert data["disposition"]["total"] > 0
    ci = report["ban_hit_ci95_pct"]
    assert ci[0] is not None and ci[1] is not None and ci[0] <= report["ban_hit_rate_pct"] <= ci[1]
    rd = report["recommendation_disposition"]
    assert rd["total"] > 0 and sum(rd["counts"].values()) == rd["total"]
    assert round(sum(rd["pct"].values()), 1) <= 100.2
    assert report["top1_disposition"]["total"] == report["ban_eval_perspectives"]
    assert 0.0 <= rd["left_up_punish_rate_pct"] <= 100.0



def test_adaptive_draft_signals_and_counterfactual_outputs():
    from app.adaptive_draft import compute_series_repeat_bans

    bootstrap_store()
    prior_g1 = GameDraft(
        game_number=1,
        blue_team_id="C9",
        red_team_id="TL",
        blue_bans=["Skarner", "Vi", "Ashe"],
        red_bans=["Aurora", "Azir", "Rell"],
        blue_picks=[DraftPick(champion="Gnar", role="TOP", side="BLUE")],
        red_picks=[DraftPick(champion="Sejuani", role="JGL", side="RED")],
    )
    future_g3 = GameDraft(
        game_number=3,
        blue_team_id="C9",
        red_team_id="TL",
        blue_bans=["Ziggs", "K'Sante", "Orianna"],
        red_bans=[],
    )
    rep_counts, n_prior = compute_series_repeat_bans([prior_g1, future_g3], current_game_number=2)
    assert n_prior == 1
    assert "skarner" in rep_counts
    assert "ziggs" not in rep_counts  # Strictly causal: future game 3 ignored

    res_ban = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=2,
            my_side_current_game="BLUE",
            prior_games=[prior_g1],
            active_draft_step=0,
        ),
    )
    assert len(res_ban.ban_recommendations) >= 3
    top_rec = res_ban.ban_recommendations[0]
    assert top_rec.priority_score is not None
    assert top_rec.counterfactual_impact != ""
    assert top_rec.opportunity_cost != ""
    locked_names = {r.champion for r in res_ban.locked_champions}
    assert all(r.champion not in locked_names for r in res_ban.ban_recommendations)

    # Pick step (step 6 = B1 Pick) populates counterfactual Hard Fearless lockout note
    res_pick = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=2,
            my_side_current_game="BLUE",
            prior_games=[prior_g1],
            current_bans=["Skarner", "Vi", "Ashe", "Aurora", "Azir", "Rell"],
            active_draft_step=6,
        ),
    )
    assert res_pick.draft_step_advice is not None
    assert res_pick.draft_step_advice.action == "PICK"
    assert len(res_pick.draft_step_advice.recommendations) >= 1
    assert all(
        "Hard Fearless" in r.counterfactual_impact
        for r in res_pick.draft_step_advice.recommendations
    )
    assert all(r.champion not in locked_names for r in res_pick.draft_step_advice.recommendations)


def test_series_cluster_bootstrap_reproducible():
    from pathlib import Path
    import sys

    scripts_dir = str(Path(__file__).resolve().parents[1] / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)

    from audit_sprint1_1 import series_cluster_bootstrap

    # Build 8 synthetic series with correlated perspectives inside each series
    per_series = {}
    for i in range(8):
        rec_a = {
            "adaptive_full__top1_any": 1.0,
            "adaptive_full__top3_any": 1.0,
            "adaptive_full__top1_own": 0.5 if i % 2 == 0 else 1.0,
            "adaptive_full__top3_own": 1.0,
            "adaptive_full__ndcg3": 0.8,
            "adaptive_full__untouched": 0.0,
            "adaptive_full__my_pick": 0.0,
            "repeat_ban__top1_any": 0.0,
            "repeat_ban__top3_any": 1.0,
            "repeat_ban__top1_own": 0.0,
            "repeat_ban__top3_own": 0.0,
            "repeat_ban__ndcg3": 0.4,
            "repeat_ban__untouched": 0.3,
            "repeat_ban__my_pick": 0.0,
            "meta_ban__top1_any": 0.0,
            "meta_ban__top3_any": 0.5,
            "meta_ban__top1_own": 0.0,
            "meta_ban__top3_own": 0.0,
            "meta_ban__ndcg3": 0.3,
            "meta_ban__untouched": 0.4,
            "meta_ban__my_pick": 0.0,
            "old_engine__top1_any": 0.0,
            "old_engine__top3_any": 0.0,
            "old_engine__top1_own": 0.0,
            "old_engine__top3_own": 0.0,
            "old_engine__ndcg3": 0.1,
            "old_engine__untouched": 0.6,
            "old_engine__my_pick": 0.3,
            "adaptive_no_pinch__top1_any": 0.5,
            "adaptive_no_pinch__top3_any": 1.0,
            "adaptive_no_pinch__top1_own": 0.5,
            "adaptive_no_pinch__top3_own": 1.0,
            "adaptive_no_pinch__ndcg3": 0.7,
            "adaptive_no_pinch__untouched": 0.1,
            "adaptive_no_pinch__my_pick": 0.0,
        }
        per_series[f"s-{i}"] = [rec_a, dict(rec_a)]

    b1 = series_cluster_bootstrap(per_series, n_boot=500, seed=20261231)
    b2 = series_cluster_bootstrap(per_series, n_boot=500, seed=20261231)
    assert b1 == b2
    assert b1["n_series"] == 8
    assert b1["n_perspectives"] == 16
    diff_top1 = b1["paired_diffs"]["adaptive_full_vs_repeat_ban"]["top1_any"]
    assert diff_top1["diff"] == 100.0
    assert diff_top1["excludes_zero"] is True
    diff_top3 = b1["paired_diffs"]["adaptive_full_vs_repeat_ban"]["top3_any"]
    assert diff_top3["diff"] == 0.0
    assert diff_top3["excludes_zero"] is False


def test_sprint2_counterfactual_decision_and_flex_tiers():
    from pathlib import Path
    import sys

    scripts_dir = str(Path(__file__).resolve().parents[1] / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)

    from eval_sprint2_counterfactual import run_scenarios

    res = run_scenarios()
    ban_rec = res["ban_scenario"]["recommended"]
    assert ban_rec is not None
    assert ban_rec["action"] == "BAN"
    assert res["ban_scenario"]["alternatives_count"] == 2
    assert "Opponent open comfort" in ban_rec["opponent_impact"] or "Denies contested" in ban_rec["opponent_impact"]
    assert "Early blind-safe priority" in res["early_vs_late_pick"]["early_future_note"]
    assert "Late-phase targeted pick" in res["early_vs_late_pick"]["late_future_note"]
    assert "Hard Fearless" in res["hard_vs_soft_pick"]["hard_own_cost"]
    assert "Soft Fearless" in res["hard_vs_soft_pick"]["soft_own_cost"]
    assert res["flex_tiers"]["aurora_tier"] == "META_CHAMPION_FLEX"
    assert res["flex_tiers"]["unknown_tier"] == "SINGLE_ROLE_OR_INSUFFICIENT"
    assert res["composition_uncertainty"]["has_uncertainty"] is True
    assert res["demo_live_isolated"] is True
    assert res["invariants"]["breakdown_sum_matches_utility"] is True
    assert res["invariants"]["hard_exceeds_soft_lock"] is True
    assert sum(ban_rec["utility_breakdown"].values()) > 0


def test_p1_counterfactual_opponent_turn_sync_and_runtime_causality():
    bootstrap_store()
    active_series = DEMO_STORE.series_by_id["grid-c9-tl-bo5-01"]
    prior_g1_g3 = [g for g in active_series.games if g.game_number < 4]

    # 1. Opponent turn (step 1 = Red Ban 1 when my_side=BLUE): counterfactual_decision must be None
    opp_turn = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=4,
            my_side_current_game="BLUE",
            prior_games=prior_g1_g3,
            active_draft_step=1,
        ),
    )
    assert opp_turn.counterfactual_decision is None

    # 2. My turn BAN (step 0) & PICK (step 6): main #1 recommendation == counterfactual #1
    my_ban = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=4,
            my_side_current_game="BLUE",
            prior_games=prior_g1_g3,
            active_draft_step=0,
        ),
    )
    assert my_ban.counterfactual_decision is not None
    assert my_ban.ban_recommendations[0].champion == my_ban.counterfactual_decision.recommended.champion
    assert my_ban.draft_step_advice.recommendations[0].champion == my_ban.counterfactual_decision.recommended.champion

    my_pick = simulate_fearless_draft(
        DEMO_STORE,
        FearlessSimulationRequest(
            data_mode="demo",
            my_team_id="C9",
            opponent_team_id="TL",
            series_format="Bo5",
            fearless_mode="hard",
            current_game_number=4,
            my_side_current_game="BLUE",
            prior_games=prior_g1_g3,
            current_bans=["Braum", "Vi", "Kai'Sa", "Skarner", "Ziggs", "Neeko"],
            active_draft_step=6,
        ),
    )
    assert my_pick.counterfactual_decision is not None
    assert my_pick.draft_step_advice.recommendations[0].champion == my_pick.counterfactual_decision.recommended.champion

    # 3. Runtime meta_stats excludes active series G4 future bans/picks
    from app.fearless_engine import _series_matches_active_prior
    req_g4 = FearlessSimulationRequest(
        data_mode="demo",
        my_team_id="C9",
        opponent_team_id="TL",
        series_format="Bo5",
        fearless_mode="hard",
        current_game_number=4,
        my_side_current_game="BLUE",
        prior_games=prior_g1_g3,
        active_draft_step=0,
    )
    assert _series_matches_active_prior(active_series, req_g4) is True
