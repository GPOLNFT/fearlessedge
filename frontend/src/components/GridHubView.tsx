import React, { useState } from "react";
import { CloudDownload, Database, Eye, FileJson, KeyRound, Upload } from "lucide-react";
import { api } from "../api";
import { GridSeriesItem, ParsedSeries } from "../types";

interface GridHubViewProps {
  seriesList: ParsedSeries[];
  onDataUpdated: () => Promise<void>;
  onLoadSeriesIntoSimulator: (series: ParsedSeries) => void;
}

export const GridHubView: React.FC<GridHubViewProps> = ({
  seriesList,
  onDataUpdated,
  onLoadSeriesIntoSimulator,
}) => {
  const [apiKey, setApiKey] = useState("");
  const [gridResults, setGridResults] = useState<GridSeriesItem[]>([]);
  const [rawPreview, setRawPreview] = useState<{ seriesId: string; lines: string[] } | null>(null);
  const [statePreview, setStatePreview] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const parsed = await api.uploadJsonl(file);
      await onDataUpdated();
      setStatusMsg(
        `Imported '${parsed.series_id}' (${parsed.blue_team_name} vs ${parsed.red_team_name}, ${parsed.games.length} games).`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSearchGrid = async () => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await api.searchGridSeries(apiKey);
      setGridResults(res.series);
      setStatusMsg(`Fetched ${res.series.length} live LoL series from GRID Central Data GraphQL.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "GRID API query failed");
    } finally {
      setBusy(false);
    }
  };

  const handleImportGridSeries = async (seriesId: string) => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const parsed = await api.importGridSeries(seriesId, apiKey);
      await onDataUpdated();
      setStatusMsg(
        `Downloaded & parsed GRID series ${parsed.series_id} (${parsed.games.length} games).`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "GRID import failed");
    } finally {
      setBusy(false);
    }
  };

  const handleFetchSeriesState = async (seriesId: string) => {
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await api.fetchGridSeriesState(seriesId, apiKey);
      setStatePreview(JSON.stringify(res.series_state, null, 2));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Series State GraphQL failed");
    } finally {
      setBusy(false);
    }
  };

  const handlePreviewRaw = async (seriesId: string) => {
    try {
      const res = await api.getRawSeriesPreview(seriesId);
      setRawPreview({ seriesId: res.series_id, lines: res.lines });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load JSONL preview");
    }
  };

  return (
    <div>
      <div className="grid-equal">
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <Upload size={16} color="var(--c9-cyan)" />
              Upload GRID Match JSONL / ZIP
            </h3>
            <span className="badge-zero">Offline &amp; Zero Credits</span>
          </div>
          <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 0 }}>
            Upload any official GRID Series Events <code>.jsonl</code> or <code>.zip</code> file.
            Parses draft picks/bans, player stats, First Blood, Dragons, Voidgrubs, and Towers.
          </p>
          <label className="btn btn-primary" style={{ cursor: "pointer" }}>
            <FileJson size={15} />
            {busy ? "Parsing..." : "Select .jsonl or .zip File"}
            <input
              type="file"
              accept=".jsonl,.json,.zip"
              onChange={handleUpload}
              style={{ display: "none" }}
              disabled={busy}
            />
          </label>
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <CloudDownload size={16} color="var(--gold)" />
              Official GRID API Connector (Central Data + Series State + File Download)
            </h3>
          </div>
          <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 0 }}>
            Queries <code>api-op.grid.gg/central-data/graphql</code>,{" "}
            <code>live-data-feed/series-state/graphql</code>, and{" "}
            <code>api.grid.gg/file-download</code> with your free hackathon key.
          </p>
          <div style={{ display: "flex", gap: 8 }}>
            <div className="field" style={{ flex: 1 }}>
              <input
                type="password"
                placeholder="Paste x-api-key (optional if set in backend .env)"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
              />
            </div>
            <button className="btn btn-gold" onClick={handleSearchGrid} disabled={busy}>
              <KeyRound size={14} />
              Fetch GRID Series
            </button>
          </div>
        </div>
      </div>

      {statusMsg && (
        <div
          className="alert-banner"
          style={{
            background: "var(--emerald-soft)",
            borderColor: "rgba(16,185,129,0.4)",
            color: "#a7f3d0",
          }}
        >
          {statusMsg}
        </div>
      )}
      {errorMsg && <div className="alert-banner">{errorMsg}</div>}

      {gridResults.length > 0 && (
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">Live GRID Central Data Results</h3>
          </div>
          <table className="table">
            <thead>
              <tr>
                <th>Series ID</th>
                <th>Tournament</th>
                <th>Matchup</th>
                <th>Format</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {gridResults.map((item) => (
                <tr key={item.series_id}>
                  <td className="mono">{item.series_id}</td>
                  <td>{item.tournament}</td>
                  <td>{item.teams.join(" vs ") || "TBD"}</td>
                  <td>{item.format}</td>
                  <td style={{ display: "flex", gap: 6 }}>
                    <button
                      className="btn btn-sm btn-primary"
                      onClick={() => handleImportGridSeries(item.series_id)}
                      disabled={busy}
                    >
                      Download JSONL
                    </button>
                    <button
                      className="btn btn-sm"
                      onClick={() => handleFetchSeriesState(item.series_id)}
                      disabled={busy}
                    >
                      Live Series State
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {statePreview && (
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">GRID Series State GraphQL Snapshot</h3>
            <button className="btn btn-sm" onClick={() => setStatePreview(null)}>
              Close
            </button>
          </div>
          <pre
            className="mono"
            style={{
              fontSize: 11,
              background: "#060910",
              padding: 12,
              borderRadius: 8,
              overflowX: "auto",
              maxHeight: 260,
            }}
          >
            {statePreview}
          </pre>
        </div>
      )}

      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <Database size={16} color="var(--c9-cyan)" />
            Loaded Pro JSONL Series Datasets ({seriesList.length})
          </h3>
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Series ID</th>
              <th>Date</th>
              <th>Tournament</th>
              <th>Matchup</th>
              <th>Games</th>
              <th>Source File</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {seriesList.map((s) => (
              <tr key={s.series_id}>
                <td className="mono">{s.series_id}</td>
                <td className="mono">{s.date}</td>
                <td>{s.tournament_name}</td>
                <td>
                  <strong>{s.blue_team_name}</strong> vs <strong>{s.red_team_name}</strong>
                </td>
                <td className="mono">
                  {s.games.length} ({s.format})
                </td>
                <td className="mono" style={{ color: "var(--text-secondary)", fontSize: 12 }}>
                  {s.source_file || "in-memory"}
                </td>
                <td style={{ display: "flex", gap: 6 }}>
                  <button className="btn btn-sm" onClick={() => onLoadSeriesIntoSimulator(s)}>
                    Load Sim
                  </button>
                  <button className="btn btn-sm" onClick={() => handlePreviewRaw(s.series_id)}>
                    <Eye size={12} />
                    Raw JSONL
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {rawPreview && (
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              Raw GRID JSONL Telemetry Preview — {rawPreview.seriesId}
            </h3>
            <button className="btn btn-sm" onClick={() => setRawPreview(null)}>
              Close
            </button>
          </div>
          <pre
            className="mono"
            style={{
              fontSize: 11,
              background: "#060910",
              padding: 12,
              borderRadius: 8,
              overflowX: "auto",
              maxHeight: 280,
              color: "#a5f3fc",
            }}
          >
            {rawPreview.lines.join("\n")}
          </pre>
        </div>
      )}
    </div>
  );
};
