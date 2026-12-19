import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  CloudDownload,
  Database,
  Eye,
  FileJson,
  Search,
  ShieldCheck,
  Upload,
} from "lucide-react";
import { api } from "../api";
import {
  DataMode,
  GridSeriesItem,
  GridStatus,
  ParsedSeries,
  StarterSeriesCatalogItem,
} from "../types";

interface GridHubViewProps {
  dataMode: DataMode;
  seriesList: ParsedSeries[];
  onDataUpdated: (switchToLive?: boolean, addedSeries?: ParsedSeries | ParsedSeries[]) => Promise<void>;
  onLoadSeriesIntoSimulator: (series: ParsedSeries) => void;
}

export const GridHubView: React.FC<GridHubViewProps> = ({
  dataMode,
  seriesList,
  onDataUpdated,
  onLoadSeriesIntoSimulator,
}) => {
  const [gridStatus, setGridStatus] = useState<GridStatus | null>(null);
  const [gridResults, setGridResults] = useState<GridSeriesItem[]>([]);
  const [rawPreview, setRawPreview] = useState<{ seriesId: string; lines: string[] } | null>(null);
  const [statePreview, setStatePreview] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [catalogQuery, setCatalogQuery] = useState("Cloud9");
  const [catalogItems, setCatalogItems] = useState<StarterSeriesCatalogItem[]>([]);
  const [catalogMeta, setCatalogMeta] = useState<{ total: number; matched: number } | null>(null);
  const [catalogLoading, setCatalogLoading] = useState(false);

  const refreshGridStatus = async () => {
    try {
      const s = await api.gridStatus();
      setGridStatus(s);
    } catch {
      // ignore initial status fetch error
    }
  };

  useEffect(() => {
    void refreshGridStatus();
  }, []);

  const processUploadFiles = async (fileList: FileList | File[]) => {
    const files = Array.from(fileList);
    if (files.length === 0) return;
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    const parsedBatch: ParsedSeries[] = [];
    const failed: string[] = [];
    try {
      for (const file of files) {
        try {
          const parsed = await api.uploadJsonl(file);
          parsedBatch.push(parsed);
        } catch (err) {
          failed.push(`${file.name}: ${err instanceof Error ? err.message : "Upload failed"}`);
        }
      }
      if (parsedBatch.length > 0) {
        await onDataUpdated(true, parsedBatch);
        await refreshGridStatus();
        const totalGames = parsedBatch.reduce((acc, s) => acc + s.games.length, 0);
        if (parsedBatch.length === 1) {
          const p = parsedBatch[0];
          setStatusMsg(
            `Imported live match '${p.series_id}' (${p.blue_team_name} vs ${p.red_team_name}, ${p.games.length} games) into LIVE DATA store.`
          );
        } else {
          setStatusMsg(
            `Imported ${parsedBatch.length} live series (${totalGames} total games) into LIVE DATA store.`
          );
        }
      }
      if (failed.length > 0) {
        setErrorMsg(failed.join(" | "));
      }
    } finally {
      setBusy(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files || e.target.files.length === 0) return;
    const picked = Array.from(e.target.files);
    e.target.value = "";
    await processUploadFiles(picked);
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (!busy) setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (busy || !e.dataTransfer.files || e.dataTransfer.files.length === 0) return;
    void processUploadFiles(e.dataTransfer.files);
  };

  const handleVerifyGrid = async () => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await api.verifyGrid();
      await refreshGridStatus();
      setStatusMsg(`GRID connection verified (LoL Title ID ${res.lol_title_id}).`);
    } catch (err) {
      await refreshGridStatus();
      setErrorMsg(err instanceof Error ? err.message : "GRID verification failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSearchGrid = async () => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await api.searchGridSeries();
      setGridResults(res.series);
      await refreshGridStatus();
      setStatusMsg(`Fetched ${res.series.length} live LoL series from GRID Central Data GraphQL.`);
    } catch (err) {
      await refreshGridStatus();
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
      const parsed = await api.importGridSeries(seriesId);
      await onDataUpdated(true, parsed);
      await refreshGridStatus();
      setStatusMsg(
        `Downloaded & parsed real GRID series ${parsed.series_id} (${parsed.games.length} games) into LIVE DATA mode.`
      );
    } catch (err) {
      await refreshGridStatus();
      setErrorMsg(err instanceof Error ? err.message : "GRID import failed");
    } finally {
      setBusy(false);
    }
  };

  const handleFetchSeriesState = async (seriesId: string) => {
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await api.fetchGridSeriesState(seriesId);
      setStatePreview(JSON.stringify(res.series_state, null, 2));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Series State GraphQL failed");
    } finally {
      setBusy(false);
    }
  };

  const handlePreviewRaw = async (seriesId: string) => {
    const localCached = seriesList.find((s) => s.series_id === seriesId);
    if (localCached?.raw_preview_lines && localCached.raw_preview_lines.length > 0) {
      setRawPreview({ seriesId, lines: localCached.raw_preview_lines });
      return;
    }
    if (dataMode === "live") {
      setErrorMsg(
        "Raw JSONL preview lines are only retained for the active browser session cache and were cleared or trimmed. Re-upload the file or click 1-Click Cloud9 Live to reload preview telemetry."
      );
      return;
    }
    try {
      const res = await api.getRawSeriesPreview(seriesId, dataMode);
      setRawPreview({ seriesId: res.series_id, lines: res.lines });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load JSONL preview");
    }
  };

  const handleSearchStarterCatalog = async (qOverride?: string) => {
    const query = qOverride !== undefined ? qOverride : catalogQuery;
    setCatalogLoading(true);
    setErrorMsg(null);
    try {
      const res = await api.searchStarterCatalog(query, 8);
      setCatalogItems(res.items);
      setCatalogMeta({ total: res.total_catalog_count, matched: res.matched_count });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to search official series catalog");
    } finally {
      setCatalogLoading(false);
    }
  };

  const handleLoadStarterFiles = async (filenames: string[], label: string) => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await api.loadStarterFiles(filenames);
      await onDataUpdated(true, res.series);
      await refreshGridStatus();
      const totalG = res.series.reduce((acc, s) => acc + s.games.length, 0);
      setStatusMsg(
        `Streamed ${res.series.length} series (${label}, ${totalG} real pro games) directly into LIVE GRID DATA.`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to stream starter match");
    } finally {
      setBusy(false);
    }
  };

  const handleLoadStarterPreset = async (
    preset: "cloud9-bundle" | "t1-geng-bo5" = "cloud9-bundle"
  ) => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await api.loadStarterLive(preset);
      await onDataUpdated(true, res.series);
      await refreshGridStatus();
      const totalG = res.series.reduce((acc, s) => acc + s.games.length, 0);
      setStatusMsg(
        `Streamed ${res.series.length} official starter series (${totalG} real pro games, 0 API keys) directly into LIVE GRID DATA mode.`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to fetch official starter data");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <div
        className="panel"
        style={{
          borderColor: "rgba(0, 174, 239, 0.45)",
          background: "linear-gradient(135deg, rgba(0, 174, 239, 0.09), rgba(14, 20, 31, 0.96))",
        }}
      >
        <div className="panel-header">
          <h3 className="panel-title">
            <CloudDownload size={16} color="var(--c9-cyan)" />
            1-Click Real Pro Matches — Official Cloud9 Starter (Zero API Key)
          </h3>
          <span className="badge-zero">Instant Judge Quickstart · Real .jsonl.zst</span>
        </div>
        <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 0 }}>
          Experience <strong>LIVE GRID DATA</strong> in 3 seconds with zero setup or manual file
          downloads — streams real <code>.jsonl.zst</code> match telemetry directly from{" "}
          <code>cloud9esports/stl-hackathon-2026-grid-starter</code>.
        </p>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button
            className="btn btn-primary"
            onClick={() => void handleLoadStarterPreset("cloud9-bundle")}
            disabled={busy}
          >
            <CloudDownload size={15} />
            {busy ? "Streaming .jsonl.zst..." : "1-Click Load Cloud9 Kia Matches (7 Real Games)"}
          </button>
          <button
            className="btn"
            onClick={() => void handleLoadStarterPreset("t1-geng-bo5")}
            disabled={busy}
          >
            <CloudDownload size={15} />
            Load T1 vs Gen.G LCK Playoffs (5 Real Games)
          </button>
        </div>

        <div
          style={{
            marginTop: 14,
            paddingTop: 12,
            borderTop: "1px solid var(--border)",
          }}
        >
          <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 8, color: "var(--text-primary)" }}>
            Pro Team Scout — Search {catalogMeta ? catalogMeta.total : 745} Official Pro Series (LCK / LEC / LCS / LTA)
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            <input
              type="text"
              value={catalogQuery}
              onChange={(e) => setCatalogQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") void handleSearchStarterCatalog();
              }}
              placeholder="Search team or tournament (e.g. Cloud9, Gen.G, G2, FlyQuest)..."
              style={{
                flex: "1 1 240px",
                background: "rgba(11, 14, 20, 0.85)",
                border: "1px solid var(--border)",
                borderRadius: 8,
                padding: "7px 11px",
                color: "var(--text-primary)",
                fontSize: 12.5,
              }}
            />
            <button
              className="btn btn-sm btn-primary"
              onClick={() => void handleSearchStarterCatalog()}
              disabled={catalogLoading || busy}
            >
              <Search size={13} />
              {catalogLoading ? "Searching..." : "Search Archive"}
            </button>
            {["Cloud9", "FlyQuest", "Gen.G", "T1", "G2"].map((chip) => (
              <button
                key={chip}
                type="button"
                className="btn btn-sm"
                onClick={() => {
                  setCatalogQuery(chip);
                  void handleSearchStarterCatalog(chip);
                }}
                disabled={catalogLoading || busy}
              >
                {chip}
              </button>
            ))}
          </div>

          {catalogItems.length > 0 && (
            <div style={{ marginTop: 10 }}>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  fontSize: 11.5,
                  color: "var(--text-secondary)",
                  marginBottom: 6,
                }}
              >
                <span>
                  Showing top {catalogItems.length} of {catalogMeta?.matched ?? catalogItems.length}{" "}
                  matching series (newest first)
                </span>
                {catalogItems.length >= 2 && (
                  <button
                    className="btn btn-sm btn-gold"
                    disabled={busy}
                    onClick={() =>
                      void handleLoadStarterFiles(
                        catalogItems.slice(0, 3).map((x) => x.file),
                        `${catalogQuery || "Top"} Top 3`
                      )
                    }
                  >
                    <CloudDownload size={12} />
                    Stream Top {Math.min(3, catalogItems.length)} Matches
                  </button>
                )}
              </div>
              <div style={{ display: "grid", gap: 6 }}>
                {catalogItems.map((item) => (
                  <div
                    key={item.series_id}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 10,
                      padding: "7px 10px",
                      borderRadius: 8,
                      background: "rgba(11, 14, 20, 0.72)",
                      border: "1px solid var(--border)",
                      fontSize: 12,
                      flexWrap: "wrap",
                    }}
                  >
                    <div>
                      <strong>{item.teams}</strong>{" "}
                      <span style={{ color: "var(--text-secondary)" }}>
                        · {item.event} ({item.stage})
                      </span>{" "}
                      <span className="mono" style={{ color: "var(--text-muted)", fontSize: 11 }}>
                        · {item.scheduled_start.slice(0, 10)} · #{item.series_id}
                      </span>
                    </div>
                    <button
                      className="btn btn-sm btn-primary"
                      disabled={busy}
                      onClick={() => void handleLoadStarterFiles([item.file], item.teams)}
                    >
                      Stream Live
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="grid-equal">
        <div
          className="panel"
          data-testid="jsonl-dropzone"
          onDragEnter={handleDragOver}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          style={{
            borderColor: isDragging ? "var(--c9-cyan)" : undefined,
            boxShadow: isDragging ? "0 0 0 2px rgba(0, 174, 239, 0.35)" : undefined,
            transition: "border-color 0.15s ease, box-shadow 0.15s ease",
          }}
        >
          <div className="panel-header">
            <h3 className="panel-title">
              <Upload size={16} color="var(--c9-cyan)" />
              Import Real Match JSONL / .zst (Live Data)
            </h3>
            <span className="badge-zero">Max 10 MB/file · Drag &amp; Drop Multi-File</span>
          </div>
          <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 0 }}>
            <strong>Drag &amp; drop</strong> one or multiple <code>.jsonl.zst</code>,{" "}
            <code>.jsonl</code>, or <code>.zip</code> match files anywhere on this card — or click
            below. Grab free Pro series (Cloud9 Kia, LCK, LEC, LTA) from{" "}
            <a
              href="https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/tree/main/lol"
              target="_blank"
              rel="noreferrer"
              style={{ color: "var(--c9-cyan)" }}
            >
              cloud9esports/stl-hackathon-2026-grid-starter
            </a>
            .
          </p>
          <div
            style={{
              border: `1.5px dashed ${isDragging ? "var(--c9-cyan)" : "var(--border)"}`,
              borderRadius: 10,
              padding: "12px 14px",
              marginBottom: 12,
              background: isDragging ? "rgba(0, 174, 239, 0.1)" : "rgba(11, 14, 20, 0.45)",
              textAlign: "center",
              fontSize: 12.5,
              color: isDragging ? "var(--c9-cyan)" : "var(--text-muted)",
            }}
          >
            {isDragging
              ? "Drop .jsonl.zst / .jsonl files here to load into LIVE DATA!"
              : "Drop .jsonl.zst / .jsonl match archives here (multi-file supported)"}
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <label className="btn btn-primary" style={{ cursor: "pointer" }}>
              <FileJson size={15} />
              {busy ? "Decompressing & Parsing..." : "Select .jsonl.zst / .jsonl / .zip"}
              <input
                type="file"
                multiple
                accept=".jsonl,.json,.zip,.zst,.jsonl.zst"
                onChange={handleUpload}
                style={{ display: "none" }}
                disabled={busy}
              />
            </label>
            <a
              className="btn"
              href="/api/series/grid-c9-tl-bo5-01/download?data_mode=demo"
              download="grid-c9-tl-bo5-01.jsonl"
              style={{ textDecoration: "none" }}
            >
              Download Sample .jsonl
            </a>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <CloudDownload size={16} color="var(--gold)" />
              Backend GRID API Connector
            </h3>
            <span
              className={`risk-badge ${
                gridStatus?.verified_connected ? "HEALTHY" : "WARNING"
              }`}
            >
              {gridStatus?.verified_connected ? "VERIFIED CONNECTED" : "UNVERIFIED"}
            </span>
          </div>
          <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 0 }}>
            Credentials are stored strictly on the backend in <code>backend/.env</code> (
            <code>GRID_API_KEY</code>) and never exposed to the browser or query strings.
          </p>
          <div style={{ fontSize: 12, marginBottom: 10 }} className="mono">
            Backend Key Configured:{" "}
            <strong
              style={{
                color: gridStatus?.key_configured ? "var(--emerald)" : "var(--crimson)",
              }}
            >
              {gridStatus?.key_configured ? "YES" : "NO"}
            </strong>
            {" · "}Live Series Imported: <strong>{gridStatus?.live_series_loaded ?? 0}</strong>
          </div>
          {gridStatus?.last_error && (
            <div style={{ fontSize: 11, color: "#fca5a5", marginBottom: 8 }}>
              Last GRID Error: {gridStatus.last_error}
            </div>
          )}
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button className="btn" onClick={handleVerifyGrid} disabled={busy}>
              <ShieldCheck size={14} />
              Verify GRID Connection
            </button>
            <button className="btn btn-gold" onClick={handleSearchGrid} disabled={busy}>
              <CheckCircle2 size={14} />
              Fetch Live LoL Series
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
          <div className="table-wrap">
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
            Loaded Series in {dataMode === "demo" ? "DEMO / SYNTHETIC" : "LIVE"} Store (
            {seriesList.length})
          </h3>
        </div>
        {seriesList.length === 0 ? (
          <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            No series loaded in {dataMode.toUpperCase()} mode. Upload a real <code>.jsonl</code>{" "}
            file above or import from GRID API.
          </div>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Series ID</th>
                  <th>Date</th>
                  <th>Tournament</th>
                  <th>Matchup</th>
                  <th>Games</th>
                  <th>Provenance</th>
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
                    <td>
                      <span className={`risk-badge ${s.is_synthetic ? "WARNING" : "HEALTHY"}`}>
                        {s.is_synthetic ? "SYNTHETIC DEMO" : "REAL / IMPORTED"}
                      </span>
                    </td>
                    <td style={{ display: "flex", gap: 6 }}>
                      <button className="btn btn-sm" onClick={() => onLoadSeriesIntoSimulator(s)}>
                        Load Sim
                      </button>
                      {(s.is_synthetic || (s.raw_preview_lines && s.raw_preview_lines.length > 0)) && (
                        <button className="btn btn-sm" onClick={() => handlePreviewRaw(s.series_id)}>
                          <Eye size={12} />
                          Raw JSONL
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {rawPreview && (
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              Raw JSONL Telemetry Preview - {rawPreview.seriesId}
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
