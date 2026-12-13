import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  Clock,
  Lock,
  Play,
  Pause,
  RotateCcw,
  Shield,
  Sparkles,
  Users,
  Zap,
} from "lucide-react";
import {
  CompAnalysis,
  DraftPick,
  FearlessMode,
  FearlessSimulationResponse,
  GameDraft,
  Role,
  Side,
} from "../types";
import { ChampAvatar } from "./ChampAvatar";

interface DraftWarRoomProps {
  simResult: FearlessSimulationResponse;
  myTeamId: string;
  mySide: Side;
  fearlessMode: FearlessMode;
  currentGameNumber: number;
  visiblePriorGames: GameDraft[];
  currentBans: string[];
  currentBluePicks: DraftPick[];
  currentRedPicks: DraftPick[];
  activeStep: number;
  onExecuteStageAction: (champion: string, role?: Role) => void;
  onToggleBan: (champion: string) => void;
  onQuickPick: (champion: string, role: Role, forMyTeam: boolean) => void;
  onUndoStage: () => void;
  onClearStage: () => void;
}

const CompMeter: React.FC<{ label: string; comp: CompAnalysis; accent: string }> = ({
  label,
  comp,
  accent,
}) => (
  <div
    style={{
      background: "rgba(6, 9, 16, 0.65)",
      border: "1px solid var(--border)",
      borderRadius: 10,
      padding: "8px 10px",
      marginTop: 8,
    }}
  >
    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 6 }}>
      <strong style={{ color: accent }}>{label} COMP ({comp.picks_count}/5)</strong>
      <span className="mono" style={{ color: "var(--text-secondary)" }}>
        AD {comp.ad_count} · AP {comp.ap_count} · MIX {comp.mixed_count}
      </span>
    </div>
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 6, fontSize: 10 }}>
      {[
        ["Engage", comp.engage_score],
        ["Front", comp.frontline_score],
        ["Wave", comp.waveclear_score],
      ].map(([k, val]) => (
        <div key={String(k)}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 2 }}>
            <span style={{ color: "var(--text-muted)" }}>{k}</span>
            <span className="mono">{val}%</span>
          </div>
          <div className="bar-track" style={{ height: 5 }}>
            <div className="bar-fill" style={{ width: `${val}%` }} />
          </div>
        </div>
      ))}
    </div>
    {comp.warnings.length > 0 && (
      <div style={{ marginTop: 6, fontSize: 11, color: "#fca5a5" }}>
        {comp.warnings.map((w, i) => (
          <div key={i}>⚠ {w}</div>
        ))}
      </div>
    )}
  </div>
);

export const DraftWarRoom: React.FC<DraftWarRoomProps> = ({
  simResult,
  myTeamId,
  mySide,
  fearlessMode,
  currentGameNumber,
  visiblePriorGames,
  currentBans,
  currentBluePicks,
  currentRedPicks,
  activeStep,
  onExecuteStageAction,
  onToggleBan,
  onQuickPick,
  onUndoStage,
  onClearStage,
}) => {
  const [timerRunning, setTimerRunning] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(30);
  const [searchTerm, setSearchTerm] = useState("");
  const [roleFilter, setRoleFilter] = useState<Role | "ALL">("ALL");

  useEffect(() => {
    setSecondsLeft(30);
  }, [activeStep]);

  useEffect(() => {
    if (!timerRunning) return;
    const id = window.setInterval(() => {
      setSecondsLeft((s) => (s > 0 ? s - 1 : 0));
    }, 1000);
    return () => window.clearInterval(id);
  }, [timerRunning]);

  const blueTeamLabel = mySide === "BLUE" ? simResult.my_team_name : simResult.opponent_team_name;
  const redTeamLabel = mySide === "RED" ? simResult.my_team_name : simResult.opponent_team_name;

  const blueBans = currentBans.filter((_, i) => i % 2 === 0).slice(0, 5);
  const redBans = currentBans.filter((_, i) => i % 2 === 1).slice(0, 5);
  const advice = simResult.draft_step_advice;

  return (
    <>
      {/* Pinch & Trap Alerts */}
      {simResult.critical_pinch_alerts.map((alert, i) => (
        <div
          key={i}
          className={`alert-banner ${
            alert.startsWith("POOL PRESSURE") || alert.startsWith("BLIND-PICK") ? "warn" : ""
          }`}
        >
          <AlertTriangle size={16} />
          <span>{alert}</span>
        </div>
      ))}

      {/* Broadcast 20-Step Stage Simulator */}
      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <Sparkles size={16} color="var(--c9-cyan)" />
            Live 20-Step Competitive Draft Stage — Game {currentGameNumber}
          </h3>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <button
              className="btn btn-sm"
              onClick={() => setTimerRunning((v) => !v)}
              title="Toggle 30-second stage timer simulation"
            >
              {timerRunning ? <Pause size={12} /> : <Play size={12} />}
              {timerRunning ? "Pause 30s Clock" : "Start 30s Stage Clock"}
            </button>
            <button className="btn btn-sm" onClick={onUndoStage} disabled={activeStep === 0}>
              <RotateCcw size={12} />
              Undo Step
            </button>
            <button className="btn btn-sm" onClick={onClearStage}>
              Clear G{currentGameNumber}
            </button>
          </div>
        </div>

        <div className="stage-grid">
          {/* Blue Side */}
          <div className="stage-side blue">
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}>
              <strong style={{ color: "#93c5fd" }}>
                BLUE SIDE · {blueTeamLabel} {mySide === "BLUE" ? "(YOU)" : "(OPP)"}
              </strong>
              <span className="mono" style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                BANS &amp; PICKS
              </span>
            </div>
            <div className="ban-slots">
              {Array.from({ length: 5 }, (_, idx) => {
                const champ = blueBans[idx];
                const isNextBan = advice?.action === "BAN" && advice.side === "BLUE" && idx === blueBans.length;
                return (
                  <div
                    key={idx}
                    className={`ban-box ${champ ? "filled" : ""} ${isNextBan ? "active-ban" : ""}`}
                    onClick={() => champ && onToggleBan(champ)}
                    style={{ cursor: champ ? "pointer" : "default" }}
                    title={champ ? `Click to remove ban ${champ}` : `Blue Ban ${idx + 1}`}
                  >
                    {champ ? (
                      <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
                        <ChampAvatar name={champ} size={22} banned />
                        <span style={{ fontSize: 9, fontWeight: 700 }}>{champ.slice(0, 5)}</span>
                      </div>
                    ) : (
                      `B${idx + 1}`
                    )}
                  </div>
                );
              })}
            </div>
            {Array.from({ length: 5 }, (_, idx) => {
              const pick = currentBluePicks[idx];
              const isNextPick =
                advice?.action === "PICK" && advice.side === "BLUE" && idx === currentBluePicks.length;
              return (
                <div key={idx} className={`slot-row ${isNextPick ? "active-slot" : ""}`}>
                  {pick ? (
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <ChampAvatar name={pick.champion} size={24} />
                      <div>
                        <strong>{pick.champion}</strong>{" "}
                        <span className="role-tag" style={{ marginLeft: 4 }}>
                          {pick.role || "FLEX"}
                        </span>
                      </div>
                    </div>
                  ) : (
                    <span style={{ color: "var(--text-muted)" }}>
                      Blue Pick {idx + 1} {isNextPick ? "← ACTIVE TURN" : ""}
                    </span>
                  )}
                </div>
              );
            })}
            <CompMeter label="BLUE" comp={simResult.blue_comp} accent="#93c5fd" />
          </div>

          {/* Center Turn HUD & Live Recommendation */}
          <div className="stage-center">
            <div>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 8,
                }}
              >
                <div>
                  <div style={{ fontSize: 11, color: "var(--c9-cyan)", fontWeight: 800 }}>
                    {advice ? `${advice.phase.toUpperCase()} · STEP ${Math.min(20, activeStep + 1)}/20` : "STAGE"}
                  </div>
                  <div style={{ fontSize: 15, fontWeight: 800, marginTop: 2 }}>
                    {advice?.label || "Draft Ready"}
                  </div>
                </div>
                <div className={`timer-pill mono ${secondsLeft <= 8 ? "urgent" : ""}`}>
                  <Clock size={14} style={{ marginRight: 5, verticalAlign: "middle" }} />
                  {secondsLeft}s
                </div>
              </div>

              <div className="bar-track" style={{ marginBottom: 12 }}>
                <div
                  className="bar-fill"
                  style={{ width: `${(activeStep / 20) * 100}%` }}
                />
              </div>

              <div style={{ fontSize: 11, fontWeight: 700, color: "var(--text-secondary)", marginBottom: 6 }}>
                LIVE STEP-AWARE COACH ENGINE (CLICK TO EXECUTE ON STAGE)
              </div>

              {advice?.recommendations.map((rec, i) => (
                <div
                  key={`${rec.champion}-${rec.target_role}-${i}`}
                  className="rec-item"
                  style={{ padding: "8px 10px", marginBottom: 6 }}
                >
                  <div className="rec-top">
                    <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
                      <ChampAvatar name={rec.champion} ddragon={rec.ddragon} size={26} />
                      <div>
                        <strong style={{ fontSize: 13 }}>{rec.champion}</strong>{" "}
                        <span className="role-tag">{rec.target_role}</span>
                        <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                          {rec.target_player} · Score {rec.pinch_score}
                        </div>
                      </div>
                    </div>
                    <button
                      className={`btn btn-sm ${advice.action === "BAN" ? "btn-gold" : "btn-primary"}`}
                      onClick={() => onExecuteStageAction(rec.champion, rec.target_role)}
                    >
                      {advice.action === "BAN" ? "Execute Ban" : "Lock Pick"}
                    </button>
                  </div>
                </div>
              ))}
              {(!advice || advice.recommendations.length === 0) && (
                <div style={{ fontSize: 12, color: "var(--text-secondary)", padding: "8px 0" }}>
                  Draft phase complete. Export the Coach Brief or Scouting Dossier above.
                </div>
              )}
            </div>

            <div
              style={{
                borderTop: "1px solid var(--border)",
                paddingTop: 8,
                marginTop: 8,
                fontSize: 11,
                color: "var(--text-secondary)",
                display: "flex",
                justifyContent: "space-between",
              }}
            >
              <span>
                <Lock size={12} style={{ verticalAlign: "middle", marginRight: 4 }} />
                {simResult.total_locked_count} Fearless Locked
              </span>
              <span>Mode: {fearlessMode.toUpperCase()} FEARLESS</span>
            </div>
          </div>

          {/* Red Side */}
          <div className="stage-side red">
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}>
              <strong style={{ color: "#fca5a5" }}>
                RED SIDE · {redTeamLabel} {mySide === "RED" ? "(YOU)" : "(OPP)"}
              </strong>
              <span className="mono" style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                BANS &amp; PICKS
              </span>
            </div>
            <div className="ban-slots">
              {Array.from({ length: 5 }, (_, idx) => {
                const champ = redBans[idx];
                const isNextBan = advice?.action === "BAN" && advice.side === "RED" && idx === redBans.length;
                return (
                  <div
                    key={idx}
                    className={`ban-box ${champ ? "filled" : ""} ${isNextBan ? "active-ban" : ""}`}
                    onClick={() => champ && onToggleBan(champ)}
                    style={{ cursor: champ ? "pointer" : "default" }}
                    title={champ ? `Click to remove ban ${champ}` : `Red Ban ${idx + 1}`}
                  >
                    {champ ? (
                      <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
                        <ChampAvatar name={champ} size={22} banned />
                        <span style={{ fontSize: 9, fontWeight: 700 }}>{champ.slice(0, 5)}</span>
                      </div>
                    ) : (
                      `R${idx + 1}`
                    )}
                  </div>
                );
              })}
            </div>
            {Array.from({ length: 5 }, (_, idx) => {
              const pick = currentRedPicks[idx];
              const isNextPick =
                advice?.action === "PICK" && advice.side === "RED" && idx === currentRedPicks.length;
              return (
                <div key={idx} className={`slot-row ${isNextPick ? "active-slot" : ""}`}>
                  {pick ? (
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <ChampAvatar name={pick.champion} size={24} />
                      <div>
                        <strong>{pick.champion}</strong>{" "}
                        <span className="role-tag" style={{ marginLeft: 4 }}>
                          {pick.role || "FLEX"}
                        </span>
                      </div>
                    </div>
                  ) : (
                    <span style={{ color: "var(--text-muted)" }}>
                      Red Pick {idx + 1} {isNextPick ? "← ACTIVE TURN" : ""}
                    </span>
                  )}
                </div>
              );
            })}
            <CompMeter label="RED" comp={simResult.red_comp} accent="#fca5a5" />
          </div>
        </div>
      </div>

      {/* Prior Fearless Games Strip */}
      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <Lock size={16} color="var(--gold)" />
            Prior Series Games Locked ({visiblePriorGames.length} Games · {simResult.total_locked_count} Champions)
          </h3>
          <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>
            {fearlessMode === "hard"
              ? "Hard Fearless: Mutual lockout across both teams"
              : "Soft Fearless: Team-only lockout"}
          </span>
        </div>
        {visiblePriorGames.length === 0 ? (
          <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            Game 1 — Switch to Game 2–5 in the top bar to see multi-game Fearless lockouts.
          </div>
        ) : (
          <div className="games-strip">
            {visiblePriorGames.map((g) => (
              <div key={g.game_number} className="game-card locked-source">
                <div className="game-card-head">
                  <span>
                    Game {g.game_number} ({g.blue_team_id} vs {g.red_team_id})
                  </span>
                  <span className="mono" style={{ color: "var(--gold)" }}>
                    10 LOCKED
                  </span>
                </div>
                <div className="champ-pills">
                  {g.blue_picks.map((p) => (
                    <span key={`b-${p.champion}`} className="champ-pill blue">
                      {p.champion}
                    </span>
                  ))}
                  {g.red_picks.map((p) => (
                    <span key={`r-${p.champion}`} className="champ-pill red">
                      {p.champion}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Main Pool Depletion & Intelligence Workspace */}
      <div className="grid-2">
        {/* Opponent Pool Depletion Matrix */}
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <Shield size={16} color="var(--crimson)" />
              Opponent Pool Depletion Matrix — {simResult.opponent_team_name}
            </h3>
            <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <input
                type="text"
                placeholder="Filter champion..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                style={{
                  padding: "5px 9px",
                  borderRadius: 7,
                  border: "1px solid var(--border)",
                  background: "var(--bg-void)",
                  color: "var(--text-primary)",
                  fontSize: 12,
                  width: 135,
                }}
              />
              <select
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value as Role | "ALL")}
                style={{
                  padding: "5px 8px",
                  borderRadius: 7,
                  border: "1px solid var(--border)",
                  background: "var(--bg-void)",
                  color: "var(--text-primary)",
                  fontSize: 12,
                }}
              >
                <option value="ALL">All Roles</option>
                <option value="TOP">TOP</option>
                <option value="JGL">JGL</option>
                <option value="MID">MID</option>
                <option value="BOT">BOT</option>
                <option value="SUP">SUP</option>
              </select>
            </div>
          </div>

          {simResult.opponent_pools
            .filter((p) => roleFilter === "ALL" || p.role === roleFilter)
            .map((pool) => (
              <div key={pool.role} className={`role-card ${pool.depletion_risk}`}>
                <div className="role-header">
                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <span className="role-tag">{pool.role}</span>
                    <strong>{pool.player_name}</strong>
                    <span className="mono" style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                      {pool.remaining_champions}/{pool.total_unique_champions} Left ·{" "}
                      {pool.remaining_comfort_champions} Comfort · {pool.remaining_blind_safe} Blind-Safe
                    </span>
                  </div>
                  <span className={`risk-badge ${pool.depletion_risk}`}>
                    {pool.depletion_risk} ({pool.pool_survival_pct}%)
                  </span>
                </div>

                {pool.champions
                  .filter((c) =>
                    !searchTerm.trim()
                      ? true
                      : c.champion.toLowerCase().includes(searchTerm.trim().toLowerCase())
                  )
                  .map((c) => (
                    <div
                      key={c.champion}
                      className={`champ-row ${
                        c.status === "LOCKED_FEARLESS"
                          ? "is-locked"
                          : c.status === "BANNED"
                            ? "is-banned"
                            : ""
                      }`}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <ChampAvatar
                          name={c.champion}
                          ddragon={c.ddragon}
                          size={26}
                          locked={c.status === "LOCKED_FEARLESS"}
                          banned={c.status === "BANNED"}
                        />
                        <div>
                          <div style={{ fontWeight: 600 }}>
                            {c.champion}{" "}
                            <span className={`dmg-tag ${c.damage_type}`}>{c.damage_type}</span>
                          </div>
                          <div style={{ fontSize: 10, color: "var(--text-muted)" }}>
                            {c.traits.slice(0, 2).join(" · ")}
                            {c.status === "LOCKED_FEARLESS" && ` · LOCKED G${c.locked_in_game}`}
                            {c.status === "BANNED" && " · BANNED"}
                            {c.status === "PICKED" && " · PICKED"}
                          </div>
                        </div>
                      </div>
                      <div className="mono" style={{ color: "var(--text-secondary)" }}>
                        {c.games}G · {c.smoothed_win_rate}%
                      </div>
                      <div className="mono" style={{ color: "var(--text-secondary)" }}>
                        {c.avg_kda} KDA
                      </div>
                      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                        <div className="bar-track">
                          <div className="bar-fill" style={{ width: `${c.comfort_score}%` }} />
                        </div>
                        <span className="mono" style={{ minWidth: 32, textAlign: "right" }}>
                          {c.comfort_score}
                        </span>
                      </div>
                      <div style={{ display: "flex", gap: 4 }}>
                        <button
                          className="btn btn-sm"
                          disabled={c.status === "LOCKED_FEARLESS"}
                          onClick={() => onToggleBan(c.champion)}
                        >
                          {c.status === "BANNED" ? "Unban" : "Ban"}
                        </button>
                        <button
                          className="btn btn-sm"
                          disabled={c.status === "LOCKED_FEARLESS" || c.status === "BANNED"}
                          onClick={() => onQuickPick(c.champion, pool.role, false)}
                        >
                          Pick
                        </button>
                      </div>
                    </div>
                  ))}
              </div>
            ))}
        </div>

        {/* Right Intelligence Column */}
        <div>
          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">
                <Zap size={16} color="var(--gold)" />
                Optimal Target Bans (Pinch Solver)
              </h3>
              <span className="badge-zero">Marginal Comfort Share</span>
            </div>
            {simResult.ban_recommendations.map((rec, idx) => (
              <div key={`${rec.target_role}-${rec.champion}`} className="rec-item">
                <div className="rec-top">
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <span className="mono" style={{ color: "var(--gold)", fontWeight: 800 }}>
                      #{idx + 1}
                    </span>
                    <ChampAvatar name={rec.champion} ddragon={rec.ddragon} size={24} />
                    <span className="role-tag">{rec.target_role}</span>
                    <strong>{rec.champion}</strong>
                    <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                      ({rec.target_player})
                    </span>
                  </div>
                  <button
                    className="btn btn-sm btn-gold"
                    onClick={() => onToggleBan(rec.champion)}
                  >
                    <Ban size={12} />
                    Ban
                  </button>
                </div>
                <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 4 }}>
                  {rec.reason}
                </div>
                <div style={{ display: "flex", gap: 12, fontSize: 11 }} className="mono">
                  <span>Pinch: {rec.pinch_score}</span>
                  <span>Stripped: {rec.comfort_share_removed_pct}%</span>
                  <span>Comfort: {rec.comfort_score}</span>
                </div>
              </div>
            ))}
          </div>

          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">
                <Users size={16} color="var(--c9-cyan)" />
                Historical Duo Synergies ({simResult.opponent_team_name})
              </h3>
            </div>
            {simResult.opponent_duos.map((d, i) => (
              <div
                key={i}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "7px 0",
                  borderBottom: "1px solid var(--border)",
                  fontSize: 12,
                }}
              >
                <div>
                  <span className="role-tag" style={{ marginRight: 6 }}>
                    {d.pair_type}
                  </span>
                  <strong>
                    {d.champ_a} + {d.champ_b}
                  </strong>
                  <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                    {d.player_a} &amp; {d.player_b}
                  </div>
                </div>
                <div style={{ textAlign: "right" }} className="mono">
                  <div>
                    {d.games}G · {d.win_rate_pct}% WR
                  </div>
                  <div style={{ fontSize: 10, color: d.available_now ? "var(--emerald)" : "var(--gold)" }}>
                    {d.available_now ? "OPEN" : "BROKEN/LOCKED"}
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">
                <CheckCircle2 size={16} color="var(--emerald)" />
                Flex Pick Denials ({myTeamId})
              </h3>
            </div>
            {simResult.pick_denial_recommendations.map((rec) => (
              <div key={`deny-${rec.champion}-${rec.target_role}`} className="rec-item">
                <div className="rec-top">
                  <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
                    <ChampAvatar name={rec.champion} ddragon={rec.ddragon} size={24} />
                    <strong style={{ color: "var(--c9-cyan)" }}>{rec.champion}</strong>
                    <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                      vs {rec.target_player} ({rec.target_role})
                    </span>
                  </div>
                  <button
                    className="btn btn-sm btn-primary"
                    onClick={() => onQuickPick(rec.champion, rec.target_role, true)}
                  >
                    Pick
                  </button>
                </div>
                <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{rec.reason}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
};
