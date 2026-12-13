import React from "react";
import { Download, FileText, Printer, ShieldAlert, TrendingDown } from "lucide-react";
import { ScoutingDossierResponse } from "../types";
import { ChampAvatar } from "./ChampAvatar";

interface ScoutingDossierViewProps {
  dossier: ScoutingDossierResponse | null;
}

export const ScoutingDossierView: React.FC<ScoutingDossierViewProps> = ({ dossier }) => {
  if (!dossier) {
    return (
      <div className="panel">
        <p style={{ color: "var(--text-secondary)" }}>Generating automated scouting dossier...</p>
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
              AUTOMATED COACH SCOUTING DOSSIER · {dossier.series_format} ({dossier.fearless_mode.toUpperCase()})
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
            <div className="kpi-label">Executive Verdict</div>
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
                  : "rgba(239, 68, 68, 0.5)",
            }}
          >
            <div className="kpi-label">Recommended Side Selection</div>
            <div
              className="kpi-value mono"
              style={{
                color: dossier.recommended_side === "BLUE" ? "#93c5fd" : "#fca5a5",
                fontSize: 24,
              }}
            >
              {dossier.recommended_side} SIDE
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
            Multi-Game Fearless Pool Collapse Matrix (G1 → G{dossier.series_format === "Bo3" ? 3 : 5})
          </h3>
          <span className="badge-zero">Deterministic Survival Curve</span>
        </div>

        <table className="table">
          <thead>
            <tr>
              <th>Role</th>
              <th>Player</th>
              <th>Baseline Pool</th>
              {dossier.opponent_collapse_curves[0]?.points.map((pt) => (
                <th key={pt.game_number}>Game {pt.game_number}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {dossier.opponent_collapse_curves.map((curve) => (
              <tr key={curve.role}>
                <td>
                  <span className="role-tag">{curve.role}</span>
                </td>
                <td>
                  <strong>{curve.player_name}</strong>
                </td>
                <td className="mono">
                  {curve.baseline_comfort} comfort / {curve.baseline_total} total
                </td>
                {curve.points.map((pt) => (
                  <td key={pt.game_number}>
                    <div className={`risk-badge ${pt.risk}`} style={{ display: "inline-block" }}>
                      {pt.remaining_comfort} comfort ({pt.survival_pct}%)
                    </div>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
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
                </div>
                <span className="mono" style={{ fontSize: 12 }}>
                  Pinch {b.pinch_score}
                </span>
              </div>
              <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{b.reason}</div>
            </div>
          ))}
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">0–15m Early-Game Macro Counter-Blueprint</h3>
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
