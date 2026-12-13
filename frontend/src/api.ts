import {
  FearlessSimulationRequest,
  FearlessSimulationResponse,
  GridSeriesItem,
  MacroFingerprintResponse,
  ParsedSeries,
  ScoutingDossierResponse,
  TeamSummary,
} from "./types";

const BASE = "/api";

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
      series_loaded: number;
      teams_loaded: number;
      grid_api_configured: boolean;
    }>(`${BASE}/health`),

  listTeams: () => reqJson<TeamSummary[]>(`${BASE}/teams`),

  listSeries: () => reqJson<ParsedSeries[]>(`${BASE}/series`),

  getRawSeriesPreview: (seriesId: string) =>
    reqJson<{ series_id: string; source_file?: string; lines: string[] }>(
      `${BASE}/series/${encodeURIComponent(seriesId)}/raw`
    ),

  simulateFearless: (payload: FearlessSimulationRequest) =>
    reqJson<FearlessSimulationResponse>(`${BASE}/simulate/fearless`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getDossier: (payload: FearlessSimulationRequest) =>
    reqJson<ScoutingDossierResponse>(`${BASE}/report/dossier`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getMacro: (teamId: string) =>
    reqJson<MacroFingerprintResponse>(`${BASE}/macro/${encodeURIComponent(teamId)}`),

  uploadJsonl: async (file: File): Promise<ParsedSeries> => {
    const fd = new FormData();
    fd.append("file", file);
    return reqJson<ParsedSeries>(`${BASE}/upload-jsonl`, {
      method: "POST",
      body: fd,
    });
  },

  searchGridSeries: (apiKey?: string) => {
    const params = new URLSearchParams({ first: "12" });
    if (apiKey?.trim()) params.set("api_key", apiKey.trim());
    return reqJson<{ series: GridSeriesItem[] }>(`${BASE}/grid/series?${params.toString()}`);
  },

  fetchGridSeriesState: (seriesId: string, apiKey?: string) => {
    const params = new URLSearchParams();
    if (apiKey?.trim()) params.set("api_key", apiKey.trim());
    return reqJson<{ series_state: Record<string, unknown> }>(
      `${BASE}/grid/series-state/${encodeURIComponent(seriesId)}?${params.toString()}`
    );
  },

  importGridSeries: (seriesId: string, apiKey?: string) =>
    reqJson<ParsedSeries>(`${BASE}/grid/import`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ series_id: seriesId, api_key: apiKey || null }),
    }),

  exportReport: (payload: FearlessSimulationRequest) =>
    reqJson<Record<string, unknown>>(`${BASE}/report/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
};
