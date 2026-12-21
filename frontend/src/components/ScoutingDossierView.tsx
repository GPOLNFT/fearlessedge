import React from "react";
import { Download, FileText, Info, Printer, ShieldAlert, TrendingDown } from "lucide-react";
import { Role, ScoutingDossierResponse } from "../types";
import { ChampAvatar } from "./ChampAvatar";
import { RoleIcon } from "./RoleIcon";

const ROLE_CHART_COLORS: Record<Role, string> = {
  TOP: "#38bdf8",
  JGL: "#34d399",
  MID: "#a78bfa",
  BOT: "#f43f5e",
  SUP: "#f59e0b",
};

interface ScoutingDossierViewProps {
  dossier: ScoutingDossierResponse | null;
}

export const ScoutingDossierView: React.FC<ScoutingDossierViewProps> = ({ dossier }) => {
  if (!dossier) {
    return (
      <div className="panel">
        <p style={{ color: "var(--text-secondary)" }}>No dossier available in the active dataset.</p>
      </div>
    );
  }

  const downloadMarkdown = () => {
    const blob = new Blob([dossier.markdown_report], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${dossier.matchup_title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div>
      {/* Executive Header */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <div style={{ fontSize: 11, color: "var(--c9-cyan)", fontWeight: 800 }}>
              AUTOMATED COACH SCOUTING DOSSIER · {dossier.series_format} ({dossier.fearless_mode.toUpperCase()}) ·{" "}
              {dossier.provenance.is_synthetic ? "SYNTHETIC DEMO" : "LIVE DATA"}
            </div>
            <h2 className="panel-title" style={{ fontSize: 20, marginTop: 4 }}>
              <FileText size={19} color="var(--c9-cyan)" />
              {dossier.matchup_title}
            </h2>
          </div>
          <div style={{ display: "flex", gap: 8 }} className="no-print">
            <button className="btn" onClick={() => window.print()}>
              <Printer size={14} />
              Print / Save PDF
            </button>
            <button className="btn btn-primary" onClick={downloadMarkdown}>
              <Download size={14} />
              Download .md Dossier
            </button>
          </div>
        </div>

        <div className="grid-equal">
          <div className="kpi-box">
            <div className="kpi-label">Executive Verdict ({dossier.provenance.confidence_level} Confidence)</div>
            <p style={{ fontSize: 13, lineHeight: 1.55, margin: "8px 0 0" }}>
              {dossier.executive_verdict}
            </p>
          </div>
          <div
            className="kpi-box"
            style={{
              borderColor:
                dossier.recommended_side === "BLUE"
                  ? "rgba(59, 130, 246, 0.5)"
                  : dossier.recommended_side === "RED"
                    ? "rgba(239, 68, 68, 0.5)"
                    : "rgba(245, 158, 11, 0.5)",
            }}
          >
            <div className="kpi-label">Side Selection Analysis</div>
            <div
              className="kpi-value mono"
              style={{
                color:
                  dossier.recommended_side === "BLUE"
                    ? "#93c5fd"
                    : dossier.recommended_side === "RED"
                      ? "#fca5a5"
                      : "var(--gold)",
                fontSize: 22,
              }}
            >
              {dossier.recommended_side ? `${dossier.recommended_side} SIDE` : "INSUFFICIENT DATA"}
            </div>
            <p style={{ fontSize: 12, color: "var(--text-secondary)", margin: "6px 0 0" }}>
              {dossier.side_rationale}
            </p>
          </div>
        </div>
      </div>

      {/* Game 1 -> Game 5 Pool Collapse Forecast */}
      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <TrendingDown size={16} color="var(--gold)" />
            Multi-Game Fearless Pool Collapse Matrix (G1 to G{dossier.series_format === "Bo3" ? 3 : 5})
          </h3>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            <span className="badge-zero">Observed up to Current Game</span>
            <span className="proj-pill">PROJ = Simulated Assumptions</span>
          </div>
        </div>

        {/* Visual G1 -> G5 Multi-Role Survival Chart (Solid = Observed, Dashed = Projected) */}
        {(() => {
          const chartCurves = dossier.opponent_collapse_curves.filter(
            (c) => c.points.length > 0 && c.points.some((p) => p.risk !== "INSUFFICIENT_DATA")
          );
          if (chartCurves.length === 0) {
            return (
              <div
                style={{
                  padding: "10px 12px",
                  marginBottom: 12,
                  borderRadius: 10,
                  background: "var(--bg-card)",
                  border: "1px solid var(--border)",
                  fontSize: 12,
                  color: "var(--text-secondary)",
                }}
              >
                No multi-game pool trajectory points available yet for collapse chart rendering.
              </div>
            );
          }

          const refPoints = chartCurves[0].points;
          const nCols = refPoints.length;
          const W = 680;
          const H = 186;
          const padL = 42;
          const padR = 26;
          const padT = 18;
          const padB = 30;
          const plotW = W - padL - padR;
          const plotH = H - padT - padB;
          const xForIdx = (i: number) =>
            nCols <= 1 ? padL + plotW / 2 : padL + (i / (nCols - 1)) * plotW;
          const yForPct = (pct: number) =>
            padT + (1 - Math.max(0, Math.min(100, pct)) / 100) * plotH;
          const firstProjIdx = refPoints.findIndex((p) => p.is_projection);

          return (
            <div
              style={{
                background: "#0a0e16",
                border: "1px solid var(--border-strong)",
                borderRadius: 12,
                padding: "12px 14px 10px",
                marginBottom: 12,
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 10,
                  marginBottom: 8,
                  fontSize: 11.5,
                }}
              >
                <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center" }}>
                  {chartCurves.map((c) => (
                    <span
                      key={c.role}
                      style={{ display: "inline-flex", alignItems: "center", gap: 5, fontWeight: 700 }}
                    >
                      <span
                        style={{
                          width: 10,
                          height: 3,
                          borderRadius: 2,
                          background: ROLE_CHART_COLORS[c.role],
                          display: "inline-block",
                        }}
                      />
                      <span>{c.role}</span>
                      <span style={{ color: "var(--text-secondary)", fontWeight: 500 }}>
                        {c.player_name}
                      </span>
                    </span>
                  ))}
                </div>
                <span className="mono" style={{ fontSize: 10.5, color: "var(--text-muted)" }}>
                  Solid = Observed · Dashed = Projected
                </span>
              </div>

              <svg
                viewBox={`0 0 ${W} ${H}`}
                role="img"
                aria-label="Game 1 to Game 5 Pool Survival Curve"
                style={{ width: "100%", height: "auto", maxHeight: 200, display: "block" }}
              >
                {[0, 50, 100].map((pct) => {
                  const y = yForPct(pct);
                  return (
                    <g key={pct}>
                      <line
                        x1={padL}
                        y1={y}
                        x2={W - padR}
                        y2={y}
                        stroke="rgba(255,255,255,0.08)"
                        strokeWidth={1}
                      />
                      <text
                        x={padL - 8}
                        y={y + 3.5}
                        textAnchor="end"
                        fill="#93a1b5"
                        fontSize="10"
                        fontFamily="JetBrains Mono, monospace"
                      >
                        {pct}%
                      </text>
                    </g>
                  );
                })}

                {firstProjIdx > 0 && (
                  <line
                    x1={(xForIdx(firstProjIdx - 1) + xForIdx(firstProjIdx)) / 2}
                    y1={padT}
                    x2={(xForIdx(firstProjIdx - 1) + xForIdx(firstProjIdx)) / 2}
                    y2={H - padB}
                    stroke="rgba(234, 179, 8, 0.35)"
                    strokeWidth={1.2}
                    strokeDasharray="3 3"
                  />
                )}

                {refPoints.map((pt, idx) => (
                  <text
                    key={pt.game_number}
                    x={xForIdx(idx)}
                    y={H - 10}
                    textAnchor="middle"
                    fill={pt.is_projection ? "#fde047" : "#cbd5e1"}
                    fontSize="10.5"
                    fontWeight="700"
                    fontFamily="JetBrains Mono, monospace"
                  >
                    {`G${pt.game_number}${pt.is_projection ? " PROJ" : ""}`}
                  </text>
                ))}

                {chartCurves.map((curve) => {
                  const color = ROLE_CHART_COLORS[curve.role];
                  return (
                    <g key={curve.role}>
                      {curve.points.slice(0, -1).map((pt, idx) => {
                        const next = curve.points[idx + 1];
                        const isProjSeg = pt.is_projection || next.is_projection;
                        return (
                          <line
                            key={`${curve.role}-seg-${idx}`}
                            x1={xForIdx(idx)}
                            y1={yForPct(pt.survival_pct)}
                            x2={xForIdx(idx + 1)}
                            y2={yForPct(next.survival_pct)}
                            stroke={color}
                            strokeWidth={2.4}
                            strokeDasharray={isProjSeg ? "5 4" : undefined}
                            strokeOpacity={isProjSeg ? 0.85 : 0.96}
                          />
                        );
                      })}
                      {curve.points.map((pt, idx) => {
                        const cx = xForIdx(idx);
                        const cy = yForPct(pt.survival_pct);
                        const alertColor =
                          pt.risk === "CRITICAL"
                            ? "#f43f5e"
                            : pt.risk === "WARNING"
                              ? "#eab308"
                              : null;
                        return (
                          <g key={`${curve.role}-pt-${pt.game_number}`}>
                            {alertColor && (
                              <circle
                                cx={cx}
                                cy={cy}
                                r={6.5}
                                fill="none"
                                stroke={alertColor}
                                strokeWidth={1.3}
                                strokeOpacity={0.75}
                              />
                            )}
                            <circle cx={cx} cy={cy} r={3.6} fill={color} stroke="#0a0e16" strokeWidth={1.2}>
                              <title>{`${curve.role} (${curve.player_name}) G${pt.game_number}: ${pt.remaining_comfort} comfort (${pt.survival_pct}%) [${pt.risk}]`}</title>
                            </circle>
                          </g>
                        );
                      })}
                    </g>
                  );
                })}
              </svg>
            </div>
          );
        })()}

        <div
          style={{
            background: "rgba(245, 158, 11, 0.08)",
            border: "1px solid rgba(245, 158, 11, 0.28)",
            borderRadius: 10,
            padding: "10px 12px",
            marginBottom: 12,
            fontSize: 12,
          }}
        >
          <div style={{ fontWeight: 700, color: "var(--gold)", marginBottom: 4, display: "flex", alignItems: "center", gap: 6 }}>
            <Info size={14} /> Forecast Assumptions (Transparent Stress-Test Model)
          </div>
          <ul style={{ margin: 0, paddingLeft: 18, color: "var(--text-secondary)", lineHeight: 1.5 }}>
            {dossier.assumptions_summary.map((a, idx) => (
              <li key={idx}>{a}</li>
            ))}
          </ul>
        </div>

        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Role</th>
                <th>Player</th>
                <th>Historical Evidence</th>
                {dossier.opponent_collapse_curves[0]?.points.map((pt) => (
                  <th key={pt.game_number}>
                    Game {pt.game_number}{" "}
                    {pt.is_projection && <span className="proj-pill">PROJ</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dossier.opponent_collapse_curves.map((curve) => (
                <tr key={curve.role}>
                  <td>
                    <span className="role-tag">
                      <RoleIcon role={curve.role} size={11} />
                      {curve.role}
                    </span>
                  </td>
                  <td>
                    <strong>{curve.player_name}</strong>
                  </td>
                  <td className="mono">
                    {curve.historical_evidence_games}G · {curve.baseline_comfort} comfort /{" "}
                    {curve.baseline_total} total
                  </td>
                  {curve.points.map((pt) => (
                    <td
                      key={pt.game_number}
                      className={pt.is_projection ? "projected-cell" : ""}
                    >
                      <div className={`risk-badge ${pt.risk}`} style={{ display: "inline-block" }}>
                        {pt.remaining_comfort} comfort ({pt.survival_pct}%)
                      </div>
                      {pt.is_projection && pt.assumed_picks.length > 0 && (
                        <div style={{ fontSize: 10, color: "var(--text-muted)", marginTop: 4 }}>
                          Assumed: {pt.assumed_picks.join(" · ")}
                        </div>
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Ban Plan + Macro Blueprint */}
      <div className="grid-equal">
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <ShieldAlert size={16} color="var(--crimson)" />
              Priority Stage Ban Plan
            </h3>
          </div>
          {dossier.priority_ban_plan.map((b, i) => (
            <div key={`${b.champion}-${i}`} className="rec-item">
              <div className="rec-top">
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span className="mono" style={{ color: "var(--gold)", fontWeight: 800 }}>
                    #{i + 1}
                  </span>
                  <ChampAvatar name={b.champion} ddragon={b.ddragon} size={24} />
                  <strong>{b.champion}</strong>
                  <span className="role-tag">{b.target_role}</span>
                  <span className="conf-pill">{b.confidence}</span>
                </div>
                <span className="mono" style={{ fontSize: 12 }}>
                  {b.sample_size}G
                </span>
              </div>
              <div style={{ fontSize: 12, color: "var(--text-primary)" }}>{b.reason}</div>
              <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                {b.evidence_summary} · {b.pool_impact}
              </div>
            </div>
          ))}
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">0-15m Early-Game Macro Blueprint</h3>
          </div>
          <ul style={{ paddingLeft: 18, margin: 0, lineHeight: 1.65, fontSize: 13 }}>
            {dossier.macro_counter_bullets.map((bullet, idx) => (
              <li key={idx} style={{ marginBottom: 10 }}>
                {bullet}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
};
