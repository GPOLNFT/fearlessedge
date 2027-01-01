import React from "react";
import { BookOpen, CheckCircle2, Database, Download, FileText, PlayCircle, Radar, Shield, Swords } from "lucide-react";

interface HowToUseViewProps {
  onNavigate: (tab: "fearless" | "pools" | "dossier" | "macro" | "grid") => void;
}

export const HowToUseView: React.FC<HowToUseViewProps> = ({ onNavigate }) => {
  const steps = [
    {
      num: "01",
      title: "Select Matchup & Fearless Mode",
      desc: "Open the Matchup & Rules drawer on the left sidebar to choose your team, opponent, Bo3/Bo5 format, active game (G1–G5), and Hard or Soft Fearless rules.",
      actionLabel: "Open Draft Stage",
      tab: "fearless" as const,
      icon: <Swords size={16} color="var(--c9-cyan)" />,
    },
    {
      num: "02",
      title: "Run the 30-Second Stage Draft",
      desc: "Prior-game picks lock automatically. Click Execute Ban / Lock Pick on recommended champions (or start the 30s clock) to track AD/AP comp balance, Draft Edge, and How to Win tips.",
      actionLabel: "Check Pool Matrix",
      tab: "pools" as const,
      icon: <Shield size={16} color="var(--c9-cyan)" />,
    },
    {
      num: "03",
      title: "Load Real Cloud9 / Pro Matches (Optional, No API Key)",
      desc: "Download any official .jsonl.zst match from cloud9esports/stl-hackathon-2026-grid-starter and upload it in GRID & JSONL. FearlessEdge decompresses Zstandard locally and isolates it inside LIVE GRID DATA.",
      actionLabel: "Open GRID & JSONL",
      tab: "grid" as const,
      icon: <Database size={16} color="var(--c9-cyan)" />,
    },
    {
      num: "04",
      title: "Export G1–G5 Dossier & Macro Plan",
      desc: "Inspect multi-game pool collapse projections in G1–G5 Dossier (print PDF or download Markdown) and verify 0–15m First Blood / Voidgrub vs. Dragon priorities in Macro 0–15m.",
      actionLabel: "Open G1–G5 Dossier",
      tab: "dossier" as const,
      icon: <FileText size={16} color="var(--c9-cyan)" />,
    },
  ];

  return (
    <div>
      <div className="panel">
        <div className="panel-header">
          <div>
            <div style={{ fontSize: 11, fontWeight: 800, color: "var(--c9-cyan)" }}>
              COACH QUICK-START GUIDE · ZERO RUNTIME AI CREDITS
            </div>
            <h2 className="panel-title" style={{ fontSize: 20, marginTop: 4 }}>
              <BookOpen size={19} color="var(--c9-cyan)" />
              How to Use FearlessEdge
            </h2>
          </div>
          <span className="badge-zero">Demo Ready · Live .jsonl.zst Supported</span>
        </div>
        <p style={{ fontSize: 13.5, color: "var(--text-secondary)", marginTop: 0, lineHeight: 1.55 }}>
          Built for <strong>League of Legends coaches and analysts on a 30-second draft clock</strong>:
          tracks multi-game lockouts and exposes shrinking opponent pools without spreadsheet guesswork.
        </p>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
            gap: 12,
            marginBottom: 14,
          }}
        >
          <div className="kpi-box" style={{ borderColor: "rgba(244, 63, 94, 0.35)" }}>
            <div className="kpi-label">BEFORE · MANUAL SPREADSHEETS</div>
            <div style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 4 }}>
              Manual Excel sheets, memory guesswork across 20-40 locked champions, and stale notes
              when a 30-second draft clock starts ticking.
            </div>
          </div>
          <div className="kpi-box" style={{ borderColor: "rgba(0, 174, 239, 0.5)" }}>
            <div className="kpi-label" style={{ color: "var(--c9-cyan)" }}>
              AFTER · FEARLESSEDGE SOLVER (DETERMINISTIC)
            </div>
            <div style={{ fontSize: 13, color: "var(--text-primary)", marginTop: 4 }}>
              Auto-locks Game 1-4 picks, flags collapsing opponent roles, explains every ban/pick
              target with real GRID evidence, and uses <strong>$0 runtime AI credits</strong>.
            </div>
          </div>
        </div>

        <div className="grid-equal">
          {steps.map((st) => (
            <div key={st.num} className="kpi-box" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                <span className="mono" style={{ fontSize: 12, fontWeight: 800, color: "var(--c9-cyan)" }}>
                  STEP {st.num}
                </span>
                {st.icon}
              </div>
              <div style={{ fontSize: 15, fontWeight: 700, color: "var(--text-primary)" }}>{st.title}</div>
              <p style={{ fontSize: 12.5, color: "var(--text-secondary)", margin: 0, lineHeight: 1.5, flex: 1 }}>
                {st.desc}
              </p>
              <div>
                <button className="btn btn-sm" onClick={() => onNavigate(st.tab)}>
                  <CheckCircle2 size={13} color="var(--c9-cyan)" />
                  {st.actionLabel}
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

        <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <PlayCircle size={16} color="var(--c9-cyan)" />
            2:29 Narrated Walkthrough (Cloud9 Live → Counterfactual Decision → G1–G5 Dossier)
          </h3>
          <a
            className="btn btn-sm"
            href="/demo/fearlessedge-demo.mp4"
            download="fearlessedge-demo.mp4"
            style={{ textDecoration: "none" }}
          >
            <Download size={13} />
            Download MP4
          </a>
        </div>
        <video
          controls
          preload="metadata"
          playsInline
          style={{
            width: "100%",
            maxHeight: 520,
            borderRadius: 12,
            border: "1px solid var(--border)",
            background: "#070b12",
          }}
          src="/demo/fearlessedge-demo.mp4"
        >
          Your browser does not support HTML5 video playback.
        </video>
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <Radar size={16} color="var(--gold)" />
            Data Integrity &amp; Scoring Rules
          </h3>
        </div>
        <div style={{ display: "grid", gap: 8, fontSize: 12.5, color: "var(--text-secondary)", lineHeight: 1.5 }}>
          <div>
            <strong>Demo vs. Live Isolation:</strong> <code>DEMO / SYNTHETIC</code> uses seeded sample
            series so every screen works offline. Switching to <code>LIVE GRID DATA</code> uses only
            uploaded <code>.jsonl.zst</code> / <code>.jsonl</code> / <code>.zip</code> files or backend{" "}
            <code>GRID_API_KEY</code> responses — never synthetic fallbacks.
          </div>
          <div>
            <strong>Hard vs. Soft Fearless:</strong> Hard Fearless locks champions picked by{" "}
            <em>either</em> team in earlier games; Soft Fearless locks only picks your own team already
            used.
          </div>
          <div>
            <strong>Transparent Heuristics:</strong> Comfort scores, Pinch rankings, and Draft Edge bars
            are deterministic coaching heuristics derived from observed match history — never fabricated
            win probabilities.
          </div>
        </div>
      </div>
    </div>
  );
};
