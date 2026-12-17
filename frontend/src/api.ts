import {
  DataMode,
  FearlessSimulationRequest,
  FearlessSimulationResponse,
  GridSeriesItem,
  GridStatus,
  MacroFingerprintResponse,
  ParsedSeries,
  ScoutingDossierResponse,
  StarterSeriesCatalogItem,
  TeamSummary,
} from "./types";

const BASE = "/api";

function slimLiveSeries(list?: ParsedSeries[]): ParsedSeries[] | undefined {
  if (!list) return undefined;
  return list.map((s) =>
    s.raw_preview_lines && s.raw_preview_lines.length > 0
      ? { ...s, raw_preview_lines: [] }
      : s
  );
}

function slimSimPayload(payload: FearlessSimulationRequest): FearlessSimulationRequest {
  if (!payload.live_series) return payload;
  return { ...payload, live_series: slimLiveSeries(payload.live_series) };
}

async function reqJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore json parse error
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () =>
    reqJson<{
      status: string;
      engine: string;
      version: string;
      demo_series_loaded: number;
      live_series_loaded: number;
      demo_teams_loaded: number;
      live_teams_loaded: number;
      grid_api_key_configured: boolean;
      grid_verified_connected: boolean;
      grid_last_verified_at: string | null;
    }>(`${BASE}/health`),

  gridStatus: () => reqJson<GridStatus>(`${BASE}/grid/status`),

  verifyGrid: () =>
    reqJson<{ connected: boolean; lol_title_id: string; verified_at: string }>(
      `${BASE}/grid/verify`,
      { method: "POST" }
    ),

  listTeams: (dataMode: DataMode) =>
    reqJson<TeamSummary[]>(`${BASE}/teams?data_mode=${encodeURIComponent(dataMode)}`),

  listSeries: (dataMode: DataMode) =>
    reqJson<ParsedSeries[]>(`${BASE}/series?data_mode=${encodeURIComponent(dataMode)}`),

  getRawSeriesPreview: (seriesId: string, dataMode: DataMode) =>
    reqJson<{
      series_id: string;
      data_mode: DataMode;
      is_synthetic: boolean;
      source_file?: string;
      lines: string[];
    }>(`${BASE}/series/${encodeURIComponent(seriesId)}/raw?data_mode=${encodeURIComponent(dataMode)}`),

  simulateFearless: (payload: FearlessSimulationRequest) =>
    reqJson<FearlessSimulationResponse>(`${BASE}/simulate/fearless`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(slimSimPayload(payload)),
    }),

  getDossier: (payload: FearlessSimulationRequest) =>
    reqJson<ScoutingDossierResponse>(`${BASE}/report/dossier`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(slimSimPayload(payload)),
    }),

  getMacro: (teamId: string, dataMode: DataMode, liveSeries?: ParsedSeries[]) =>
    dataMode === "live" && liveSeries && liveSeries.length > 0
      ? reqJson<MacroFingerprintResponse>(`${BASE}/macro/${encodeURIComponent(teamId)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ data_mode: "live", live_series: slimLiveSeries(liveSeries) }),
        })
      : reqJson<MacroFingerprintResponse>(
          `${BASE}/macro/${encodeURIComponent(teamId)}?data_mode=${encodeURIComponent(dataMode)}`
        ),

  hydrateLive: (liveSeries: ParsedSeries[]) =>
    reqJson<{ teams: TeamSummary[]; series: ParsedSeries[] }>(`${BASE}/live/hydrate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ data_mode: "live", live_series: slimLiveSeries(liveSeries) ?? [] }),
    }),

  loadStarterLive: (preset: "cloud9-bundle" | "cloud9-tl-bo5" | "cloud9-fly-bo3" | "t1-geng-bo5" = "cloud9-bundle") =>
    reqJson<{ loaded_count: number; series: ParsedSeries[]; teams: TeamSummary[] }>(
      `${BASE}/live/load-starter`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ preset }),
      }
    ),

  searchStarterCatalog: (q: string = "", limit: number = 12) =>
    reqJson<{
      total_catalog_count: number;
      matched_count: number;
      items: StarterSeriesCatalogItem[];
    }>(`${BASE}/starter/series?q=${encodeURIComponent(q)}&limit=${limit}`),

  loadStarterFiles: (filenames: string[]) =>
    reqJson<{ loaded_count: number; series: ParsedSeries[]; teams: TeamSummary[] }>(
      `${BASE}/live/load-starter-files`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ filenames }),
      }
    ),

  uploadJsonl: async (file: File): Promise<ParsedSeries> => {
    const fd = new FormData();
    fd.append("file", file);
    return reqJson<ParsedSeries>(`${BASE}/upload-jsonl`, {
      method: "POST",
      body: fd,
    });
  },

  searchGridSeries: () =>
    reqJson<{ series: GridSeriesItem[] }>(`${BASE}/grid/series?first=12`),

  fetchGridSeriesState: (seriesId: string) =>
    reqJson<{ series_state: Record<string, unknown> }>(
      `${BASE}/grid/series-state/${encodeURIComponent(seriesId)}`
    ),

  importGridSeries: (seriesId: string) =>
    reqJson<ParsedSeries>(`${BASE}/grid/import`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ series_id: seriesId }),
    }),

  exportReport: (payload: FearlessSimulationRequest) =>
    reqJson<Record<string, unknown>>(`${BASE}/report/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(slimSimPayload(payload)),
    }),
};
