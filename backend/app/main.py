from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .fearless_engine import (
    FearlessDataStore,
    compute_macro_fingerprint,
    generate_scouting_dossier,
    simulate_fearless_draft,
)
from .grid_client import GridApiError, GridClient
from .jsonl_parser import decode_jsonl_payload, load_jsonl_file, parse_grid_jsonl_lines
from .models import (
    FearlessSimulationRequest,
    FearlessSimulationResponse,
    GridImportRequest,
    MacroFingerprintResponse,
    ParsedSeries,
    ScoutingDossierResponse,
    TeamSummary,
)
from .seed_sample_jsonl import seed_all_sample_jsonl

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

STORE = FearlessDataStore()


def bootstrap_store() -> None:
    seed_all_sample_jsonl(DATA_DIR)
    for path in sorted(DATA_DIR.glob("*.jsonl")):
        series = load_jsonl_file(path)
        STORE.add_series(series)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bootstrap_store()
    yield


app = FastAPI(
    title="FearlessEdge API",
    description=(
        "Zero-AI-Credit Pro LoL Fearless Draft Pool Depletion Simulator, "
        "20-Step Draft Advisor, & Early-Game Macro Scouting Engine (Cloud9 x JetBrains Hackathon)"
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> Dict[str, object]:
    return {
        "status": "ok",
        "engine": "deterministic-statistical-zero-ai-credit",
        "version": "2.0.0",
        "series_loaded": len(STORE.series_by_id),
        "teams_loaded": len(STORE.list_teams()),
        "grid_api_configured": bool(os.getenv("GRID_API_KEY", "").strip()),
    }


@app.get("/api/teams", response_model=List[TeamSummary])
def list_teams() -> List[TeamSummary]:
    return STORE.list_teams()


@app.get("/api/series", response_model=List[ParsedSeries])
def list_series() -> List[ParsedSeries]:
    return STORE.list_series()


@app.get("/api/series/{series_id}", response_model=ParsedSeries)
def get_series(series_id: str) -> ParsedSeries:
    s = STORE.series_by_id.get(series_id)
    if not s:
        raise HTTPException(status_code=404, detail=f"Series '{series_id}' not found")
    return s


@app.get("/api/series/{series_id}/raw")
def get_series_raw_preview(
    series_id: str, limit: int = Query(default=25, ge=1, le=200)
) -> Dict[str, object]:
    s = STORE.series_by_id.get(series_id)
    if not s:
        raise HTTPException(status_code=404, detail=f"Series '{series_id}' not found")
    if s.source_file:
        fp = DATA_DIR / s.source_file
        if fp.is_file():
            lines = fp.read_text(encoding="utf-8").splitlines()[:limit]
            return {"series_id": series_id, "source_file": s.source_file, "lines": lines}
    return {"series_id": series_id, "source_file": s.source_file, "lines": []}


@app.post("/api/simulate/fearless", response_model=FearlessSimulationResponse)
def simulate_fearless(req: FearlessSimulationRequest) -> FearlessSimulationResponse:
    if req.my_team_id == req.opponent_team_id:
        raise HTTPException(
            status_code=400, detail="my_team_id and opponent_team_id must differ"
        )
    return simulate_fearless_draft(STORE, req)


@app.post("/api/report/dossier", response_model=ScoutingDossierResponse)
def build_scouting_dossier(req: FearlessSimulationRequest) -> ScoutingDossierResponse:
    if req.my_team_id == req.opponent_team_id:
        raise HTTPException(
            status_code=400, detail="my_team_id and opponent_team_id must differ"
        )
    return generate_scouting_dossier(STORE, req)


@app.get("/api/macro/{team_id}", response_model=MacroFingerprintResponse)
def get_macro_fingerprint(team_id: str) -> MacroFingerprintResponse:
    if team_id not in STORE.team_names:
        raise HTTPException(status_code=404, detail=f"Team '{team_id}' not found")
    return compute_macro_fingerprint(STORE, team_id)


@app.post("/api/upload-jsonl", response_model=ParsedSeries)
async def upload_jsonl(file: UploadFile = File(...)) -> ParsedSeries:
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    try:
        text = decode_jsonl_payload(raw)
        parsed = parse_grid_jsonl_lines(
            text.splitlines(), source_file=file.filename or "uploaded.jsonl"
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSONL format: {exc}") from exc

    if not parsed.games:
        raise HTTPException(
            status_code=400, detail="No valid game events found in uploaded JSONL"
        )
    STORE.add_series(parsed)
    return parsed


@app.get("/api/grid/series")
async def search_grid_series(
    first: int = Query(default=12, ge=1, le=50),
    api_key: Optional[str] = Query(default=None),
) -> Dict[str, object]:
    client = GridClient(api_key=api_key)
    try:
        items = await client.list_recent_lol_series(first=first)
        return {"series": items}
    except GridApiError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/grid/series-state/{series_id}")
async def get_grid_series_state(
    series_id: str,
    api_key: Optional[str] = Query(default=None),
) -> Dict[str, object]:
    client = GridClient(api_key=api_key)
    try:
        state = await client.fetch_series_state(series_id)
        return {"series_state": state}
    except GridApiError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/grid/import", response_model=ParsedSeries)
async def import_grid_series(req: GridImportRequest) -> ParsedSeries:
    client = GridClient(api_key=req.api_key)
    try:
        parsed = await client.download_and_parse_series(req.series_id)
    except GridApiError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not parsed.games:
        raise HTTPException(
            status_code=422, detail="GRID series returned no parseable games"
        )
    STORE.add_series(parsed)
    return parsed


@app.post("/api/report/export")
def export_scouting_brief(req: FearlessSimulationRequest) -> Dict[str, object]:
    sim = simulate_fearless_draft(STORE, req)
    opp_macro = compute_macro_fingerprint(STORE, req.opponent_team_id)
    my_macro = compute_macro_fingerprint(STORE, req.my_team_id)
    dossier = generate_scouting_dossier(STORE, req)
    return {
        "generated_by": "FearlessEdge Deterministic Engine (0 AI Credits)",
        "matchup": f"{sim.my_team_name} vs {sim.opponent_team_name}",
        "recommended_side": dossier.recommended_side,
        "executive_verdict": dossier.executive_verdict,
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
            "first_blood_rate_pct": opp_macro.first_blood_rate_pct,
            "voidgrub_over_dragon_priority_pct": opp_macro.voidgrub_over_dragon_priority_pct,
            "early_aggression_index": opp_macro.early_aggression_index,
            "blue_win_rate_pct": opp_macro.blue_win_rate_pct,
            "red_win_rate_pct": opp_macro.red_win_rate_pct,
        },
        "my_team_macro_summary": {
            "first_blood_rate_pct": my_macro.first_blood_rate_pct,
            "voidgrub_over_dragon_priority_pct": my_macro.voidgrub_over_dragon_priority_pct,
            "early_aggression_index": my_macro.early_aggression_index,
        },
    }


if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        target = FRONTEND_DIST / full_path
        if target.is_file():
            return FileResponse(target)
        return FileResponse(FRONTEND_DIST / "index.html")
