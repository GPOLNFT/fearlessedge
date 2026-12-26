from __future__ import annotations

import asyncio
import csv
import io
import logging
import os
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .draft_rules import validate_next_draft_action
from .fearless_engine import (
    DraftRuleError,
    FearlessDataStore,
    MissingDataError,
    compute_macro_fingerprint,
    generate_scouting_dossier,
    simulate_fearless_draft,
)
from .grid_client import GridApiError, GridClient
from .jsonl_parser import (
    MAX_UPLOAD_BYTES,
    JsonlParseError,
    decode_jsonl_payload,
    load_jsonl_file,
    parse_grid_jsonl_lines,
)
from .models import (
    DataMode,
    DraftActionCheckRequest,
    DraftValidationResult,
    FearlessSimulationRequest,
    FearlessSimulationResponse,
    GridImportRequest,
    LiveMacroRequest,
    MacroFingerprintResponse,
    ParsedSeries,
    ScoutingDossierResponse,
    StarterFilesLoadRequest,
    StarterPresetRequest,
    StarterSeriesCatalogItem,
    TeamSummary,
)
from .seed_sample_jsonl import seed_all_sample_jsonl

logger = logging.getLogger(__name__)

STARTER_GITHUB_BASE = "https://raw.githubusercontent.com/cloud9esports/stl-hackathon-2026-grid-starter/main/lol"
STARTER_CSV_URL = f"{STARTER_GITHUB_BASE}/series.csv"
STARTER_FILE_RE = re.compile(r"^(?:lol/)?(events_\d+_grid\.jsonl\.zst)$")
MAX_COMPRESSED_STARTER_BYTES = 25 * 1024 * 1024  # 25 MB archive safety limit
STARTER_PRESET_MAP: Dict[str, List[str]] = {
    "cloud9-bundle": ["events_3000374_grid.jsonl.zst", "events_2754509_grid.jsonl.zst"],
    "cloud9-tl-bo5": ["events_3000374_grid.jsonl.zst"],
    "cloud9-fly-bo3": ["events_2754509_grid.jsonl.zst"],
    "t1-geng-bo5": ["events_2847265_grid.jsonl.zst"],
}
_STARTER_CSV_CACHE: Dict[str, object] = {"rows": [], "fetched_at": 0.0}

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

DEMO_STORE = FearlessDataStore("demo")
LIVE_STORE = FearlessDataStore("live")

GRID_STATUS: Dict[str, object] = {
    "verified_connected": False,
    "last_verified_at": None,
    "last_error": None,
}


def _load_dotenv_if_present() -> None:
    if not ENV_FILE.is_file():
        return
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


def _get_store(mode: DataMode) -> FearlessDataStore:
    if mode == "demo":
        if not DEMO_STORE.series_by_id:
            bootstrap_store()
        return DEMO_STORE
    # LIVE GET endpoints also never fall back to shared process-global LIVE_STORE
    return FearlessDataStore("live")


def _resolve_store_for_request(
    mode: DataMode,
    live_series: Optional[List[ParsedSeries]] = None,
) -> FearlessDataStore:
    """
    Keep LIVE mode 100% stateless per request: never read or write global LIVE_STORE on
    multi-tenant deployments when handling request-scoped live_series payloads.
    """
    if mode != "live":
        return _get_store("demo")
    series_input = live_series or []
    for s in series_input:
        if s.is_synthetic:
            raise HTTPException(
                status_code=400,
                detail="Synthetic demo series cannot be injected into LIVE mode.",
            )
    request_store = FearlessDataStore("live")
    for item in series_input:
        request_store.add_series(item)
    return request_store


def _allowed_origins() -> List[str]:
    raw = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://127.0.0.1:8000,http://localhost:8000",
    )
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or ["http://127.0.0.1:8000"]


def bootstrap_store() -> None:
    _load_dotenv_if_present()
    seed_all_sample_jsonl(DATA_DIR)
    for path in sorted(DATA_DIR.glob("*.jsonl")):
        series = load_jsonl_file(
            path,
            is_synthetic=True,
            data_source=f"Synthetic Demo JSONL ({path.name})",
        )
        DEMO_STORE.add_series(series)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bootstrap_store()
    yield


app = FastAPI(
    title="FearlessEdge API",
    description=(
        "Zero-AI-Credit Pro LoL Fearless Draft Pool Depletion Simulator, "
        "20-Step Draft Rule Engine, & Early-Game Macro Scouting Engine"
    ),
    version="2.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.get("/api/health")
def health() -> Dict[str, object]:
    return {
        "status": "ok",
        "engine": "deterministic-statistical-zero-ai-credit",
        "version": "2.1.0",
        "demo_series_loaded": len(DEMO_STORE.series_by_id),
        "live_series_loaded": len(LIVE_STORE.series_by_id),
        "demo_teams_loaded": len(DEMO_STORE.list_teams()),
        "live_teams_loaded": len(LIVE_STORE.list_teams()),
        "grid_api_key_configured": bool(os.getenv("GRID_API_KEY", "").strip()),
        "grid_verified_connected": bool(GRID_STATUS["verified_connected"]),
        "grid_last_verified_at": GRID_STATUS["last_verified_at"],
    }


@app.get("/api/grid/status")
def grid_status() -> Dict[str, object]:
    return {
        "key_configured": bool(os.getenv("GRID_API_KEY", "").strip()),
        "verified_connected": bool(GRID_STATUS["verified_connected"]),
        "last_verified_at": GRID_STATUS["last_verified_at"],
        "last_error": GRID_STATUS["last_error"],
        "live_series_loaded": len(LIVE_STORE.series_by_id),
    }


@app.post("/api/grid/verify")
async def verify_grid_connection() -> Dict[str, object]:
    client = GridClient()
    try:
        res = await client.verify_connection()
        GRID_STATUS["verified_connected"] = True
        GRID_STATUS["last_verified_at"] = res["verified_at"]
        GRID_STATUS["last_error"] = None
        return res
    except GridApiError as exc:
        GRID_STATUS["verified_connected"] = False
        GRID_STATUS["last_error"] = str(exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/teams", response_model=List[TeamSummary])
def list_teams(data_mode: DataMode = Query(default="demo")) -> List[TeamSummary]:
    return _get_store(data_mode).list_teams()


@app.get("/api/series", response_model=List[ParsedSeries])
def list_series(data_mode: DataMode = Query(default="demo")) -> List[ParsedSeries]:
    return _get_store(data_mode).list_series()


@app.get("/api/series/{series_id}", response_model=ParsedSeries)
def get_series(series_id: str, data_mode: DataMode = Query(default="demo")) -> ParsedSeries:
    s = _get_store(data_mode).series_by_id.get(series_id)
    if not s:
        raise HTTPException(
            status_code=404,
            detail=f"Series '{series_id}' not found in '{data_mode}' dataset.",
        )
    return s


@app.get("/api/series/{series_id}/raw")
def get_series_raw_preview(
    series_id: str,
    data_mode: DataMode = Query(default="demo"),
    limit: int = Query(default=25, ge=1, le=200),
) -> Dict[str, object]:
    s = _get_store(data_mode).series_by_id.get(series_id)
    if not s:
        raise HTTPException(
            status_code=404,
            detail=f"Series '{series_id}' not found in '{data_mode}' dataset.",
        )
    if data_mode == "demo" and s.source_file:
        safe_name = Path(s.source_file).name
        fp = DATA_DIR / safe_name
        if fp.is_file():
            lines = fp.read_text(encoding="utf-8").splitlines()[:limit]
            return {
                "series_id": series_id,
                "data_mode": data_mode,
                "is_synthetic": True,
                "source_file": safe_name,
                "lines": lines,
            }
    return {
        "series_id": series_id,
        "data_mode": data_mode,
        "is_synthetic": s.is_synthetic,
        "source_file": s.source_file,
        "lines": s.raw_preview_lines[:limit],
    }


@app.get("/api/series/{series_id}/download")
def download_series_jsonl(
    series_id: str,
    data_mode: DataMode = Query(default="demo"),
) -> PlainTextResponse:
    s = _get_store(data_mode).series_by_id.get(series_id)
    if not s or not s.source_file:
        raise HTTPException(status_code=404, detail=f"Downloadable JSONL not found for '{series_id}'.")
    safe_name = Path(s.source_file).name
    fp = DATA_DIR / safe_name
    if not fp.is_file():
        raise HTTPException(status_code=404, detail=f"Source file '{safe_name}' missing on disk.")
    return PlainTextResponse(
        content=fp.read_text(encoding="utf-8"),
        media_type="application/x-ndjson",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@app.post("/api/draft/validate-action", response_model=DraftValidationResult)
def validate_draft_action(req: DraftActionCheckRequest) -> DraftValidationResult:
    return validate_next_draft_action(
        champion=req.champion,
        action_type=req.action_type,
        acting_side=req.acting_side,
        role=req.role,
        series_format=req.series_format,
        fearless_mode=req.fearless_mode,
        current_game_number=req.current_game_number,
        my_team_id=req.my_team_id,
        opponent_team_id=req.opponent_team_id,
        my_side_current_game=req.my_side_current_game,
        prior_games=req.prior_games,
        current_bans=req.current_bans,
        current_blue_picks=req.current_blue_picks,
        current_red_picks=req.current_red_picks,
        active_draft_step=req.active_draft_step,
    )


@app.post("/api/simulate/fearless", response_model=FearlessSimulationResponse)
def simulate_fearless(req: FearlessSimulationRequest) -> FearlessSimulationResponse:
    if req.my_team_id == req.opponent_team_id:
        raise HTTPException(
            status_code=400, detail="my_team_id and opponent_team_id must differ"
        )
    store = _resolve_store_for_request(req.data_mode, req.live_series)
    try:
        return simulate_fearless_draft(store, req)
    except MissingDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DraftRuleError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/report/dossier", response_model=ScoutingDossierResponse)
def build_scouting_dossier(req: FearlessSimulationRequest) -> ScoutingDossierResponse:
    if req.my_team_id == req.opponent_team_id:
        raise HTTPException(
            status_code=400, detail="my_team_id and opponent_team_id must differ"
        )
    store = _resolve_store_for_request(req.data_mode, req.live_series)
    try:
        return generate_scouting_dossier(store, req)
    except MissingDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DraftRuleError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/macro/{team_id}", response_model=MacroFingerprintResponse)
def get_macro_fingerprint(
    team_id: str, data_mode: DataMode = Query(default="demo")
) -> MacroFingerprintResponse:
    store = _get_store(data_mode)
    try:
        return compute_macro_fingerprint(store, team_id)
    except MissingDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/macro/{team_id}", response_model=MacroFingerprintResponse)
def post_macro_fingerprint(
    team_id: str, req: LiveMacroRequest
) -> MacroFingerprintResponse:
    store = _resolve_store_for_request(req.data_mode, req.live_series)
    try:
        return compute_macro_fingerprint(store, team_id)
    except MissingDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/live/hydrate")
def hydrate_live_session(req: LiveMacroRequest) -> Dict[str, object]:
    """Stateless session hydration: strictly uses caller-supplied live_series."""
    store = _resolve_store_for_request("live", req.live_series if req.live_series is not None else [])
    return {
        "teams": [t.model_dump() for t in store.list_teams()],
        "series": [s.model_dump() for s in store.list_series()],
    }


async def _fetch_starter_archive(client: httpx.AsyncClient, fname: str) -> ParsedSeries:
    url = f"{STARTER_GITHUB_BASE}/{fname}"
    chunks: List[bytes] = []
    total_bytes = 0
    try:
        async with client.stream("GET", url) as resp:
            if resp.status_code != 200:
                raise HTTPException(
                    status_code=502,
                    detail=f"Official starter archive '{fname}' returned HTTP {resp.status_code}.",
                )
            content_len = resp.headers.get("content-length")
            if content_len and content_len.isdigit() and int(content_len) > MAX_COMPRESSED_STARTER_BYTES:
                raise HTTPException(
                    status_code=502,
                    detail=f"Starter archive '{fname}' exceeds compressed size safety limit.",
                )
            async for chunk in resp.aiter_bytes(chunk_size=65536):
                total_bytes += len(chunk)
                if total_bytes > MAX_COMPRESSED_STARTER_BYTES:
                    raise HTTPException(
                        status_code=502,
                        detail=f"Starter archive '{fname}' exceeds compressed size safety limit.",
                    )
                chunks.append(chunk)
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to fetch official starter archive '{fname}' from GitHub: {exc}",
        ) from exc

    raw = b"".join(chunks)
    try:
        text = decode_jsonl_payload(raw, max_input_bytes=MAX_COMPRESSED_STARTER_BYTES)
        parsed = parse_grid_jsonl_lines(
            text.splitlines(),
            source_file=fname,
            is_synthetic=False,
            data_source=f"Official Cloud9 Starter GitHub ({fname})",
        )
    except JsonlParseError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Corrupt or invalid starter archive '{fname}': {exc}",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected failure parsing starter archive %s", fname)
        raise HTTPException(
            status_code=502,
            detail=f"Corrupt or invalid starter archive '{fname}'.",
        ) from exc
    if not parsed.games:
        raise HTTPException(
            status_code=422,
            detail=f"Starter archive '{fname}' contained no parseable games.",
        )
    return parsed


@app.get("/api/starter/series")
async def search_starter_catalog(
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=12, ge=1, le=30),
) -> Dict[str, object]:
    """
    Search all official LoL series from cloud9esports/stl-hackathon-2026-grid-starter/lol/series.csv.
    Uses a 15-minute in-memory TTL cache and fails explicitly on upstream network errors.
    """
    now = time.monotonic()
    cached_rows = _STARTER_CSV_CACHE.get("rows")
    fetched_at = float(_STARTER_CSV_CACHE.get("fetched_at") or 0.0)
    if not cached_rows or (now - fetched_at) > 900.0:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            try:
                resp = await client.get(STARTER_CSV_URL)
            except httpx.HTTPError as exc:
                raise HTTPException(
                    status_code=502,
                    detail=f"Failed to load official series catalog from GitHub: {exc}",
                ) from exc
            if resp.status_code != 200:
                raise HTTPException(
                    status_code=502,
                    detail=f"Official series catalog returned HTTP {resp.status_code}.",
                )
        reader = csv.DictReader(io.StringIO(resp.text))
        parsed_rows = [
            StarterSeriesCatalogItem(
                series_id=str(row.get("series_id") or "").strip(),
                event=str(row.get("event") or "").strip(),
                stage=str(row.get("stage") or "").strip(),
                scheduled_start=str(row.get("scheduled_start") or "").strip(),
                teams=str(row.get("teams") or "").strip(),
                file=str(row.get("file") or "").strip(),
            )
            for row in reader
            if row.get("series_id") and row.get("file")
        ]
        parsed_rows.sort(key=lambda r: r.scheduled_start, reverse=True)
        _STARTER_CSV_CACHE["rows"] = parsed_rows
        _STARTER_CSV_CACHE["fetched_at"] = now
        cached_rows = parsed_rows

    rows_list: List[StarterSeriesCatalogItem] = cached_rows  # type: ignore[assignment]
    needle = q.strip().lower()
    if needle:
        filtered = [
            r
            for r in rows_list
            if needle in r.teams.lower()
            or needle in r.event.lower()
            or needle in r.stage.lower()
            or needle in r.series_id.lower()
        ]
    else:
        filtered = rows_list

    return {
        "total_catalog_count": len(rows_list),
        "matched_count": len(filtered),
        "items": [r.model_dump() for r in filtered[:limit]],
    }


@app.post("/api/live/load-starter")
async def load_official_starter_live(req: StarterPresetRequest) -> Dict[str, object]:
    """
    Zero-friction stateless LIVE mode loader: fetches real .jsonl.zst match archives from
    Cloud9's official stl-hackathon-2026-grid-starter repository without mutating global LIVE_STORE.
    """
    filenames = STARTER_PRESET_MAP.get(req.preset)
    if not filenames:
        raise HTTPException(status_code=400, detail=f"Unknown starter preset '{req.preset}'.")

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        parsed_list = await asyncio.gather(*(_fetch_starter_archive(client, fn) for fn in filenames))

    req_store = FearlessDataStore("live")
    for parsed in parsed_list:
        req_store.add_series(parsed)

    return {
        "loaded_count": len(parsed_list),
        "series": [p.model_dump() for p in parsed_list],
        "teams": [t.model_dump() for t in req_store.list_teams()],
    }


@app.post("/api/live/load-starter-files")
async def load_selected_starter_files(req: StarterFilesLoadRequest) -> Dict[str, object]:
    """
    Stream user-selected .jsonl.zst series directly from Cloud9's official starter repository
    after strict filename allowlist validation (prevents SSRF / path traversal), isolated per request.
    """
    safe_files: List[str] = []
    for raw_name in req.filenames:
        m = STARTER_FILE_RE.match(raw_name.strip())
        if not m:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid starter filename '{raw_name}'. Must match events_<id>_grid.jsonl.zst.",
            )
        fname = m.group(1)
        if fname not in safe_files:
            safe_files.append(fname)

    async with httpx.AsyncClient(timeout=25.0, follow_redirects=True) as client:
        parsed_list = await asyncio.gather(*(_fetch_starter_archive(client, fn) for fn in safe_files))

    req_store = FearlessDataStore("live")
    for parsed in parsed_list:
        req_store.add_series(parsed)

    return {
        "loaded_count": len(parsed_list),
        "series": [p.model_dump() for p in parsed_list],
        "teams": [t.model_dump() for t in req_store.list_teams()],
    }


@app.post("/api/upload-jsonl", response_model=ParsedSeries)
async def upload_jsonl(file: UploadFile = File(...)) -> ParsedSeries:
    filename = Path(file.filename or "uploaded.jsonl").name
    ext = Path(filename).suffix.lower()
    if ext not in (".jsonl", ".json", ".zip", ".zst"):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Only .jsonl, .json, .zip, or .jsonl.zst archives are accepted.",
        )

    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded file exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB maximum limit.",
        )

    try:
        text = decode_jsonl_payload(raw)
        parsed = parse_grid_jsonl_lines(
            text.splitlines(),
            source_file=filename,
            is_synthetic=False,
            data_source=f"Uploaded JSONL ({filename})",
        )
    except JsonlParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected failure parsing uploaded JSONL '%s'", filename)
        raise HTTPException(
            status_code=400,
            detail=f"Invalid JSONL payload '{filename}': malformed GRID series-event structure.",
        ) from exc

    if not parsed.games:
        raise HTTPException(
            status_code=400, detail="No valid game events found in uploaded JSONL."
        )
    # Fully stateless: never mutate process-global LIVE_STORE across sessions/workers
    return parsed


@app.get("/api/grid/series")
async def search_grid_series(
    first: int = Query(default=12, ge=1, le=50),
) -> Dict[str, object]:
    client = GridClient()
    try:
        items = await client.list_recent_lol_series(first=first)
        GRID_STATUS["verified_connected"] = True
        GRID_STATUS["last_error"] = None
        return {"series": items}
    except GridApiError as exc:
        GRID_STATUS["verified_connected"] = False
        GRID_STATUS["last_error"] = str(exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/grid/series-state/{series_id}")
async def get_grid_series_state(series_id: str) -> Dict[str, object]:
    client = GridClient()
    try:
        state = await client.fetch_series_state(series_id)
        GRID_STATUS["verified_connected"] = True
        GRID_STATUS["last_error"] = None
        return {"series_state": state}
    except GridApiError as exc:
        GRID_STATUS["verified_connected"] = False
        GRID_STATUS["last_error"] = str(exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/grid/import", response_model=ParsedSeries)
async def import_grid_series(req: GridImportRequest) -> ParsedSeries:
    client = GridClient()
    try:
        parsed = await client.download_and_parse_series(req.series_id)
        GRID_STATUS["verified_connected"] = True
        GRID_STATUS["last_error"] = None
    except GridApiError as exc:
        GRID_STATUS["verified_connected"] = False
        GRID_STATUS["last_error"] = str(exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    if not parsed.games:
        raise HTTPException(
            status_code=422, detail="GRID series returned no parseable games."
        )
    # Stateless return to caller session; never leak imported series into global LIVE_STORE
    return parsed


@app.post("/api/report/export")
def export_scouting_brief(req: FearlessSimulationRequest) -> Dict[str, object]:
    store = _resolve_store_for_request(req.data_mode, req.live_series)
    try:
        sim = simulate_fearless_draft(store, req)
        opp_macro = compute_macro_fingerprint(store, req.opponent_team_id)
        my_macro = compute_macro_fingerprint(store, req.my_team_id)
        dossier = generate_scouting_dossier(store, req)
    except MissingDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DraftRuleError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "provenance": sim.provenance.model_dump(),
        "generated_by": "FearlessEdge Deterministic Engine (0 AI Credits)",
        "matchup": f"{sim.my_team_name} vs {sim.opponent_team_name}",
        "recommended_side": dossier.recommended_side,
        "executive_verdict": dossier.executive_verdict,
        "assumptions_summary": dossier.assumptions_summary,
        "series_context": {
            "format": sim.series_format,
            "fearless_mode": sim.fearless_mode,
            "game_number": sim.current_game_number,
            "locked_champions_count": sim.total_locked_count,
        },
        "critical_pinch_alerts": sim.critical_pinch_alerts,
        "top_ban_targets": [b.model_dump() for b in sim.ban_recommendations],
        "pick_denial_targets": [p.model_dump() for p in sim.pick_denial_recommendations],
        "opponent_macro_summary": {
            "sample_sufficient": opp_macro.sample_sufficient,
            "games_analyzed": opp_macro.games_analyzed,
            "first_blood_rate_pct": opp_macro.first_blood_rate_pct,
            "voidgrub_over_dragon_priority_pct": opp_macro.voidgrub_over_dragon_priority_pct,
            "early_aggression_index": opp_macro.early_aggression_index,
            "blue_win_rate_pct": opp_macro.blue_win_rate_pct,
            "red_win_rate_pct": opp_macro.red_win_rate_pct,
        },
        "my_team_macro_summary": {
            "sample_sufficient": my_macro.sample_sufficient,
            "games_analyzed": my_macro.games_analyzed,
            "first_blood_rate_pct": my_macro.first_blood_rate_pct,
            "voidgrub_over_dragon_priority_pct": my_macro.voidgrub_over_dragon_priority_pct,
            "early_aggression_index": my_macro.early_aggression_index,
        },
    }


if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    dist_root = FRONTEND_DIST.resolve()

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        # Resolve before serving and reject any path that escapes the built SPA directory
        # (blocks encoded ../ traversal against uvicorn/Render/local deployments).
        try:
            target = (dist_root / full_path).resolve()
            target.relative_to(dist_root)
        except (ValueError, OSError):
            raise HTTPException(status_code=404, detail="Not found")
        if target.is_file():
            return FileResponse(target)
        return FileResponse(dist_root / "index.html")
