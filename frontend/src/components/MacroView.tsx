import React, { useState } from "react";
import { Activity, AlertTriangle, Compass, Flame, Info, ShieldAlert, Swords } from "lucide-react";
import { MacroFingerprintResponse } from "../types";

interface MacroViewProps {
  myMacro: MacroFingerprintResponse | null;
  oppMacro: MacroFingerprintResponse | null;
}

function fmtSec(sec: number | null | undefined): string {
  if (sec === null || sec === undefined) return "-";
  const m = Math.floor(sec / 60);
  const s = Math.round(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function fmtPct(val: number | null | undefined): string {
  if (val === null || val === undefined) return "-";
  return `${val}%`;
}

export const MacroView: React.FC<MacroViewProps> = ({ myMacro, oppMacro }) => {
  const [mapLayer, setMapLayer] = useState<"ALL" | "kill" | "voidgrub" | "dragon" | "tower">("ALL");

  if (!myMacro || !oppMacro) {
    return (
      <div className="panel">
        <p style={{ color: "var(--text-secondary)" }}>
          No macro telemetry available for the active teams in this data mode.
        </p>
      </div>
    );
  }

  const filteredPoints = oppMacro.early_heatmap_points.filter(
    (pt) => mapLayer === "ALL" || pt.event_type === mapLayer
  );

  return (
    <div>
      {(!myMacro.sample_sufficient || !oppMacro.sample_sufficient) && (
        <div className="alert-banner warn">
          <AlertTriangle size={16} />
          <span>
            Insufficient sample warning: macro heuristic indices require at least 3 observed games per
            team ({myMacro.team_id}: {myMacro.games_analyzed}G, {oppMacro.team_id}:{" "}
            {oppMacro.games_analyzed}G). Suppressed indices are displayed as "-".
          </span>
        </div>
      )}

      {/* KPI Comparison Header */}
      <div className="grid-equal">
        {[
          { label: "YOUR TEAM", data: myMacro, accent: "var(--c9-cyan)" },
          { label: "OPPONENT SCOUTING", data: oppMacro, accent: "var(--crimson)" },
        ].map(({ label, data, accent }) => (
          <div className="panel" key={data.team_id}>
            <div className="panel-header">
              <div>
                <div style={{ fontSize: 11, color: accent, fontWeight: 800 }}>
                  {label} · {data.provenance.is_synthetic ? "SYNTHETIC DEMO" : "OBSERVED DATA"}
                </div>
                <h3 className="panel-title" style={{ fontSize: 18, marginTop: 2 }}>
                  <Activity size={18} color={accent} />
                  {data.team_name} ({data.games_analyzed}G / {data.series_analyzed} Series)
                </h3>
              </div>
              <div className="mono" style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                WR <strong style={{ color: "var(--text-primary)" }}>{fmtPct(data.win_rate_pct)}</strong>
                {" · "}B {fmtPct(data.blue_win_rate_pct)} / R {fmtPct(data.red_win_rate_pct)}
              </div>
            </div>

            <div className="kpi-grid">
              <div className="kpi-box">
                <div className="kpi-label">First Blood % (Observed)</div>
                <div className="kpi-value mono" style={{ color: accent }}>
                  {fmtPct(data.first_blood_rate_pct)}
                </div>
                <div className="kpi-sub">Avg Time: {fmtSec(data.avg_first_blood_sec)}</div>
              </div>
              <div className="kpi-box">
                <div className="kpi-label">Grub Priority (Observed)</div>
                <div className="kpi-value mono" style={{ color: "var(--gold)" }}>
                  {fmtPct(data.voidgrub_over_dragon_priority_pct)}
                </div>
                <div className="kpi-sub">
                  1st Grub {fmtPct(data.first_voidgrub_rate_pct)} ({fmtSec(data.avg_first_voidgrub_sec)})
                </div>
              </div>
              <div className="kpi-box">
                <div className="kpi-label">First Dragon % (Observed)</div>
                <div className="kpi-value mono" style={{ color: "var(--emerald)" }}>
                  {fmtPct(data.first_dragon_rate_pct)}
                </div>
                <div className="kpi-sub">Avg Time: {fmtSec(data.avg_first_dragon_sec)}</div>
              </div>
              <div className="kpi-box">
                <div className="kpi-label">Aggression Index (Heuristic)</div>
                <div className="kpi-value mono">
                  {data.early_aggression_index !== null ? data.early_aggression_index : "-"}
                </div>
                <div className="kpi-sub">
                  1st Tower {fmtSec(data.avg_first_tower_sec)} · Avg Len{" "}
                  {fmtSec(data.avg_game_duration_sec)}
                </div>
              </div>
            </div>

            {data.voidgrub_over_dragon_priority_pct !== null && (
              <div>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: 12,
                    marginBottom: 5,
                  }}
                >
                  <span style={{ color: "var(--gold)", fontWeight: 600 }}>
                    Voidgrub First ({data.voidgrub_over_dragon_priority_pct}%)
                  </span>
                  <span style={{ color: "var(--emerald)", fontWeight: 600 }}>
                    Dragon First (
                    {Math.max(0, 100 - data.voidgrub_over_dragon_priority_pct).toFixed(1)}%)
                  </span>
                </div>
                <div
                  style={{
                    height: 10,
                    borderRadius: 999,
                    background: "var(--emerald-soft)",
                    border: "1px solid var(--border)",
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      width: `${data.voidgrub_over_dragon_priority_pct}%`,
                      height: "100%",
                      background: "linear-gradient(90deg, #f59e0b, #fbbf24)",
                    }}
                  />
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Tempo Timeline + Rift Heatmap */}
      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <Swords size={16} color="var(--c9-cyan)" />
              Early-Game Tempo &amp; Lane Pressure ({oppMacro.team_name})
            </h3>
            <span className="conf-pill">{oppMacro.provenance.confidence_level} SAMPLE</span>
          </div>

          <div className="table-wrap" style={{ marginBottom: 12 }}>
            <table className="table" style={{ fontSize: 12.5 }}>
              <thead>
                <tr>
                  <th>Window</th>
                  <th>Avg Kills</th>
                  <th>Avg Deaths</th>
                  <th>Kill Share</th>
                  <th>Objectives/G</th>
                </tr>
              </thead>
              <tbody>
                {oppMacro.time_windows.map((tw) => (
                  <tr key={tw.window}>
                    <td className="mono" style={{ fontWeight: 700 }}>
                      {tw.window}
                    </td>
                    <td className="mono" style={{ color: "var(--emerald)" }}>
                      {tw.avg_kills.toFixed(2)}
                    </td>
                    <td className="mono" style={{ color: "var(--crimson)" }}>
                      {tw.avg_deaths.toFixed(2)}
                    </td>
                    <td>
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <div className="bar-track" style={{ width: 90 }}>
                          <div
                            className="bar-fill"
                            style={{ width: `${Math.min(100, tw.kill_share_pct * 2)}%` }}
                          />
                        </div>
                        <span className="mono">{tw.kill_share_pct}%</span>
                      </div>
                    </td>
                    <td className="mono">{tw.objective_count.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div>
            <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 8 }}>
              Lane Pressure Index (Heuristic, suppressed when &lt;3G) &amp; Observed GD@15
            </div>
            {oppMacro.lane_pressure.map((lp) => (
              <div key={lp.lane} className="lane-pressure-row">
                <span className="role-tag">{lp.lane}</span>
                <div>
                  <div className="bar-track">
                    <div
                      className="bar-fill"
                      style={{
                        width: `${lp.pressure_index ?? 0}%`,
                        background:
                          (lp.pressure_index ?? 0) >= 55
                            ? "linear-gradient(90deg, #f59e0b, #ef4444)"
                            : undefined,
                      }}
                    />
                  </div>
                </div>
                <span className="mono">KP {lp.early_kill_participation_pct}%</span>
                <span className="mono">FB {lp.first_blood_share_pct}%</span>
                <span
                  className="mono"
                  style={{
                    color:
                      lp.avg_gold_diff_15 === null
                        ? "var(--text-muted)"
                        : lp.avg_gold_diff_15 >= 0
                          ? "var(--emerald)"
                          : "var(--crimson)",
                  }}
                >
                  {lp.avg_gold_diff_15 !== null
                    ? `${lp.avg_gold_diff_15 >= 0 ? "+" : ""}${lp.avg_gold_diff_15}g@15`
                    : "-"}
                </span>
              </div>
            ))}
          </div>

          <div
            style={{
              marginTop: 14,
              padding: "10px 12px",
              borderRadius: 10,
              background: "var(--bg-card)",
              border: "1px solid var(--border)",
              fontSize: 11,
              color: "var(--text-secondary)",
            }}
          >
            <div style={{ fontWeight: 700, color: "var(--text-primary)", marginBottom: 4, display: "flex", alignItems: "center", gap: 6 }}>
              <Info size={13} /> Calculation Definitions (Observed vs Heuristic)
            </div>
            {Object.entries(oppMacro.calculation_notes).map(([k, desc]) => {
              const labelMap: Record<string, string> = {
                first_blood_rate_pct: "First Blood %",
                voidgrub_over_dragon_priority_pct: "Voidgrub Priority %",
                early_aggression_index: "Aggression Index",
                pressure_index: "Lane Pressure Index",
              };
              return (
                <div key={k} style={{ marginBottom: 2 }}>
                  <strong style={{ color: "var(--c9-cyan)" }}>{labelMap[k] || k}</strong>: {desc}
                </div>
              );
            })}
          </div>
        </div>

        {/* Tactical Summoner's Rift SVG Map */}
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <Compass size={16} color="var(--gold)" />
              0-15m Spatial Tactical Map ({oppMacro.team_name})
            </h3>
            <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
              {(["ALL", "kill", "voidgrub", "dragon", "tower"] as const).map((layer) => (
                <button
                  key={layer}
                  className={`btn btn-sm ${mapLayer === layer ? "btn-primary" : ""}`}
                  onClick={() => setMapLayer(layer)}
                >
                  {layer.toUpperCase()}
                </button>
              ))}
            </div>
          </div>

          <div
            style={{
              background: "#060a10",
              border: "1px solid var(--border)",
              borderRadius: 12,
              padding: 10,
            }}
          >
            <svg viewBox="0 0 100 100" style={{ width: "100%", height: "auto", maxHeight: 300 }}>
              <rect x="2" y="2" width="96" height="96" rx="4" fill="#09101c" stroke="#1e293b" strokeWidth="0.8" />
              <polyline
                points="10,84 10,12 86,12"
                fill="none"
                stroke="#1e293b"
                strokeWidth="3.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <polyline
                points="14,90 88,90 88,16"
                fill="none"
                stroke="#1e293b"
                strokeWidth="3.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <line x1="12" y1="88" x2="88" y2="12" stroke="#1e293b" strokeWidth="3.2" />
              <line
                x1="14"
                y1="14"
                x2="86"
                y2="86"
                stroke="rgba(0, 174, 239, 0.22)"
                strokeWidth="5"
                strokeDasharray="2 1.5"
              />

              <circle cx="34" cy="32" r="4.5" fill="rgba(245, 158, 11, 0.12)" stroke="#f59e0b" strokeWidth="0.6" />
              <text x="34" y="25.5" textAnchor="middle" fill="#fcd34d" fontSize="3.2" fontWeight="700">
                GRUBS
              </text>

              <circle cx="66" cy="68" r="4.5" fill="rgba(16, 185, 129, 0.12)" stroke="#10b981" strokeWidth="0.6" />
              <text x="66" y="76.5" textAnchor="middle" fill="#6ee7b7" fontSize="3.2" fontWeight="700">
                DRAGON
              </text>

              {filteredPoints.map((pt, idx) => {
                const isObj =
                  pt.event_type === "voidgrub" || pt.event_type === "dragon" || pt.event_type === "tower";
                const color =
                  pt.event_type === "voidgrub"
                    ? "#f59e0b"
                    : pt.event_type === "dragon"
                      ? "#10b981"
                      : pt.event_type === "tower"
                        ? "#00aeef"
                        : "#ef4444";
                return (
                  <circle
                    key={idx}
                    cx={pt.x}
                    cy={pt.y}
                    r={isObj ? 2.2 : 1.7}
                    fill={color}
                    fillOpacity={0.82}
                    stroke="#04080f"
                    strokeWidth={0.4}
                  >
                    <title>{`${pt.event_type} @ ${fmtSec(pt.timestamp_sec)} (${pt.lane})`}</title>
                  </circle>
                );
              })}
            </svg>
          </div>

          <div
            style={{
              display: "flex",
              gap: 14,
              flexWrap: "wrap",
              marginTop: 10,
              fontSize: 11,
              color: "var(--text-secondary)",
            }}
          >
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <Flame size={13} color="#ef4444" /> Early Kills
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <ShieldAlert size={13} color="#f59e0b" /> Voidgrubs
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <Activity size={13} color="#10b981" /> Dragons
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
              <Compass size={13} color="#00aeef" /> First Towers
            </span>
            <span className="mono" style={{ marginLeft: "auto" }}>
              Showing {filteredPoints.length} events
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};
