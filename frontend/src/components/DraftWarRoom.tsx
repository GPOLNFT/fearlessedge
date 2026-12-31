import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, Check, Copy, Database, FileText, Info, Pause, Play, Radar, RotateCcw, Shield, Sparkles } from "lucide-react";
import {
  CompAnalysis,
  DraftPick,
  FearlessMode,
  FearlessSimulationResponse,
  Role,
  Side,
} from "../types";
import { ChampAvatar, getChampSplashUrl } from "./ChampAvatar";
import { RoleIcon } from "./RoleIcon";
import { formatTeamTag } from "../utils/teamTag";

interface DraftWarRoomProps {
  simResult: FearlessSimulationResponse;
  mySide: Side;
  fearlessMode: FearlessMode;
  currentGameNumber: number;
  currentBans: string[];
  currentBluePicks: DraftPick[];
  currentRedPicks: DraftPick[];
  activeStep: number;
  stageNotice: string | null;
  onExecuteStageAction: (champion: string, role?: Role) => void;
  onTimeoutAction: () => void;
  onUndoStage: () => void;
  onClearStage: () => void;
  onOpenPoolMatrix?: () => void;
  onOpenDossier?: () => void;
  onOpenMacro?: () => void;
  onOpenGrid?: () => void;
}

const STAGE_SECONDS = 30;
const DEFAULT_SLOT_ROLES: Role[] = ["TOP", "JGL", "MID", "BOT", "SUP"];

const CompMeter: React.FC<{ label: string; comp: CompAnalysis; accent: string }> = ({
  label,
  comp,
  accent,
}) => (
  <div
    style={{
      background: "rgba(11, 14, 20, 0.72)",
      borderRadius: 10,
      padding: "10px 12px",
      marginTop: "auto",
    }}
  >
    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 6 }}>
      <strong style={{ color: accent }}>
        {label} ({comp.picks_count}/5)
      </strong>
      <span className="mono" style={{ color: "var(--text-secondary)" }}>
        AD {comp.ad_count} · AP {comp.ap_count} · MIX {comp.mixed_count}
      </span>
    </div>
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8, fontSize: 10.5 }}>
      {[
        ["Engage", comp.engage_score],
        ["Frontline", comp.frontline_score],
        ["Wave", comp.waveclear_score],
      ].map(([k, val]) => (
        <div key={String(k)}>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 6, marginBottom: 3 }}>
            <span style={{ color: "var(--text-muted)" }}>{k}</span>
            <span className="mono">{val}%</span>
          </div>
          <div className="bar-track" style={{ height: 5 }}>
            <div className="bar-fill" style={{ width: `${val}%` }} />
          </div>
        </div>
      ))}
    </div>
    {comp.picks_count >= 2 && comp.win_condition && (
      <div
        style={{
          marginTop: 7,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          fontSize: 10.5,
          color: "var(--text-secondary)",
          gap: 6,
          flexWrap: "wrap",
        }}
      >
        <span className="conf-pill">{comp.win_condition}</span>
        {comp.tempo_window && <span className="mono">{comp.tempo_window}</span>}
      </div>
    )}
    {comp.warnings.length > 0 && (
      <div style={{ marginTop: 6, fontSize: 11, color: "#fda4af" }}>
        ⚠ {comp.warnings[0]}
      </div>
    )}
  </div>
);

export const DraftWarRoom: React.FC<DraftWarRoomProps> = ({
  simResult,
  mySide,
  fearlessMode,
  currentGameNumber,
  currentBans,
  currentBluePicks,
  currentRedPicks,
  activeStep,
  stageNotice,
  onExecuteStageAction,
  onTimeoutAction,
  onUndoStage,
  onClearStage,
  onOpenPoolMatrix,
  onOpenDossier,
  onOpenMacro,
  onOpenGrid,
}) => {
  const [timerRunning, setTimerRunning] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(STAGE_SECONDS);
  const [expandedRecIdx, setExpandedRecIdx] = useState<number | null>(null);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "failed">("idle");

  const deadlineMsRef = useRef<number | null>(null);
  const timeoutFiredStepRef = useRef<number | null>(null);
  const onTimeoutRef = useRef(onTimeoutAction);
  onTimeoutRef.current = onTimeoutAction;

  // Reset the 30s clock only when the draft step or game changes — pausing must freeze the remaining time.
  useEffect(() => {
    setSecondsLeft(STAGE_SECONDS);
    timeoutFiredStepRef.current = null;
    deadlineMsRef.current =
      timerRunning && activeStep < 20 ? Date.now() + STAGE_SECONDS * 1000 : null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeStep, currentGameNumber]);

  useEffect(() => {
    if (!timerRunning || activeStep >= 20) {
      return;
    }
    if (deadlineMsRef.current === null) {
      deadlineMsRef.current = Date.now() + secondsLeft * 1000;
    }

    const syncClock = () => {
      if (deadlineMsRef.current === null) return;
      const rem = Math.max(0, Math.ceil((deadlineMsRef.current - Date.now()) / 1000));
      setSecondsLeft(rem);
      if (rem === 0 && timeoutFiredStepRef.current !== activeStep) {
        timeoutFiredStepRef.current = activeStep;
        onTimeoutRef.current();
      }
    };

    const intervalId = window.setInterval(syncClock, 250);
    const handleVisibility = () => {
      if (document.visibilityState === "visible") {
        syncClock();
      }
    };
    syncClock();
    document.addEventListener("visibilitychange", handleVisibility);

    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [timerRunning, activeStep]);

  const handleToggleTimer = () => {
    if (timerRunning) {
      deadlineMsRef.current = null;
      setTimerRunning(false);
      return;
    }
    const restartExpiredClock = secondsLeft <= 0;
    const baseSec = restartExpiredClock ? STAGE_SECONDS : secondsLeft;
    deadlineMsRef.current = Date.now() + baseSec * 1000;
    if (restartExpiredClock) {
      setSecondsLeft(STAGE_SECONDS);
      timeoutFiredStepRef.current = null;
    }
    setTimerRunning(true);
  };

  const blueTeamId = mySide === "BLUE" ? simResult.my_team_id : simResult.opponent_team_id;
  const redTeamId = mySide === "RED" ? simResult.my_team_id : simResult.opponent_team_id;
  const blueTeamLabel = mySide === "BLUE" ? simResult.my_team_name : simResult.opponent_team_name;
  const redTeamLabel = mySide === "RED" ? simResult.my_team_name : simResult.opponent_team_name;

  const blueBans = currentBans.filter((_, i) => i % 2 === 0).slice(0, 5);
  const redBans = currentBans.filter((_, i) => i % 2 === 1).slice(0, 5);
  const advice = simResult.draft_step_advice;

  const radius = 32;
  const circumference = 2 * Math.PI * radius;
  const ringOffset = circumference * (1 - secondsLeft / STAGE_SECONDS);
  const urgentClock = secondsLeft <= 8 && timerRunning && activeStep < 20;

  const oppObservedPools = simResult.opponent_pools.filter((p) => p.total_games_analyzed > 0);
  const tightestPool = [...oppObservedPools].sort(
    (a, b) =>
      a.remaining_comfort_champions - b.remaining_comfort_champions ||
      a.pool_survival_pct - b.pool_survival_pct
  )[0];
  const topTarget = simResult.ban_recommendations[0] ?? simResult.pick_denial_recommendations[0];
  const boardPicksCount = currentBluePicks.length + currentRedPicks.length;
  const oppBoardPicksCount =
    mySide === "BLUE" ? currentRedPicks.length : currentBluePicks.length;
  const effectiveFearlessMode = simResult.fearless_mode ?? fearlessMode;

  return (
    <>
      {stageNotice && (
        <div className="alert-banner" role="alert">
          <AlertTriangle size={16} />
          <span>{stageNotice}</span>
        </div>
      )}

      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <Sparkles size={16} color="var(--c9-cyan)" />
            Game {currentGameNumber} · {fearlessMode.toUpperCase()} Fearless
            <span className="conf-pill mono">{simResult.total_locked_count} Locked</span>
          </h3>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <button
              className={`btn btn-sm ${timerRunning ? "btn-gold" : ""}`}
              onClick={handleToggleTimer}
              disabled={activeStep >= 20}
            >
              {timerRunning ? <Pause size={13} /> : <Play size={13} />}
              {timerRunning ? "Pause 30s Clock" : "Start 30s Clock"}
            </button>
            <button className="btn btn-sm" onClick={onUndoStage} disabled={activeStep === 0}>
              <RotateCcw size={13} />
              Undo
            </button>
            <button className="btn btn-sm" onClick={onClearStage}>
              Clear
            </button>
            {onOpenPoolMatrix && (
              <button className="btn btn-sm" onClick={onOpenPoolMatrix}>
                <Shield size={13} />
                Pool Matrix
              </button>
            )}
            {onOpenDossier && (
              <button className="btn btn-sm" onClick={onOpenDossier}>
                <FileText size={13} />
                Dossier / PDF
              </button>
            )}
            {onOpenMacro && (
              <button className="btn btn-sm" onClick={onOpenMacro}>
                <Radar size={13} />
                Macro Map
              </button>
            )}
            {onOpenGrid && (
              <button className="btn btn-sm" onClick={onOpenGrid}>
                <Database size={13} />
                Upload .zst
              </button>
            )}
          </div>
        </div>

        {/* 10-Second Coach Brief: concise scannable overview, zero duplication with HOW TO WIN PLAN */}
        <div className="coach-brief-strip" aria-label="10-Second Coach Brief">
          <div
            className={`coach-brief-card ${
              tightestPool?.depletion_risk === "CRITICAL"
                ? "critical"
                : tightestPool?.depletion_risk === "WARNING"
                ? "warning"
                : ""
            }`}
          >
            <span className="coach-brief-kicker">Tightest Enemy Role</span>
            <span className="coach-brief-value">
              {tightestPool
                ? `${tightestPool.role} (${tightestPool.player_name})`
                : "Insufficient Data"}
            </span>
            <span className="coach-brief-sub">
              {tightestPool
                ? `${tightestPool.remaining_comfort_champions} comfort left (${tightestPool.depletion_risk})`
                : `No match history for ${simResult.opponent_team_name}`}
            </span>
          </div>

          <div className="coach-brief-card">
            <span className="coach-brief-kicker">Opening Pressure Target</span>
            <span className="coach-brief-value">
              {topTarget ? `${topTarget.action} ${topTarget.champion}` : "No Clear Target"}
            </span>
            <span className="coach-brief-sub">
              {topTarget
                ? `-${topTarget.comfort_share_removed_pct}% ${topTarget.target_role} comfort (${topTarget.sample_size}G sample)`
                : "Gather 2+ team games to unlock pinch targets"}
            </span>
          </div>

          <div className="coach-brief-card">
            <span className="coach-brief-kicker">Fearless Cascade</span>
            <span className="coach-brief-value mono">
              {effectiveFearlessMode === "hard"
                ? `${simResult.total_locked_count} Series-Locked`
                : `${simResult.opponent_locked_count} Enemy Locked`}
            </span>
            <span className="coach-brief-sub">
              {effectiveFearlessMode === "hard"
                ? boardPicksCount > 0
                  ? `+${boardPicksCount} live picks lock next game`
                  : "Removed from both teams"
                : `Soft: opponent self-picks (${oppBoardPicksCount} live on board)`}
            </span>
          </div>
        </div>

        <div className="stage-grid">
          {/* BLUE SIDE */}
          <div className="stage-side blue">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span className="team-crest blue">{formatTeamTag(blueTeamId, blueTeamLabel)}</span>
                <div>
                  <div style={{ fontSize: 15, fontWeight: 800, color: "#bfdbfe" }}>
                    {blueTeamLabel}
                  </div>
                  <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                    Blue Side · {mySide === "BLUE" ? "You" : "Opponent"}
                  </div>
                </div>
              </div>
            </div>

            <div className="ban-slots">
              {Array.from({ length: 5 }, (_, idx) => {
                const champ = blueBans[idx];
                const isNextBan =
                  advice?.action === "BAN" && advice.side === "BLUE" && idx === blueBans.length;
                return (
                  <div
                    key={idx}
                    className={`ban-box ${champ ? "filled" : ""} ${isNextBan ? "active-ban" : ""}`}
                    title={champ ? `Blue Ban: ${champ}` : `Blue Ban ${idx + 1}`}
                  >
                    {champ ? <ChampAvatar name={champ} size={38} banned /> : `B${idx + 1}`}
                  </div>
                );
              })}
            </div>

            <div style={{ marginBottom: 10 }}>
              {Array.from({ length: 5 }, (_, idx) => {
                const pick = currentBluePicks[idx];
                const isNextPick =
                  advice?.action === "PICK" &&
                  advice.side === "BLUE" &&
                  idx === currentBluePicks.length;
                const slotRole = pick?.role || DEFAULT_SLOT_ROLES[idx];
                return (
                  <div key={idx} className={`pick-slot ${isNextPick ? "active-slot" : ""}`}>
                    {pick && (
                      <>
                        <div
                          className="pick-slot-splash"
                          style={{ backgroundImage: `url("${getChampSplashUrl(pick.champion)}")` }}
                        />
                        <div className="pick-slot-scrim" />
                      </>
                    )}
                    <div
                      style={{
                        position: "relative",
                        zIndex: 1,
                        display: "flex",
                        alignItems: "center",
                        gap: 10,
                        width: "100%",
                        justifyContent: "space-between",
                      }}
                    >
                      {pick ? (
                        <>
                          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                            <ChampAvatar name={pick.champion} size={34} />
                            <div>
                              <div style={{ fontSize: 14, fontWeight: 700 }}>{pick.champion}</div>
                              <div style={{ fontSize: 10.5, color: "#93c5fd" }}>
                                {pick.role || "FLEX"} · Pick {idx + 1}
                              </div>
                            </div>
                          </div>
                          <span className="role-tag">
                            <RoleIcon role={slotRole} size={12} />
                            {slotRole}
                          </span>
                        </>
                      ) : (
                        <>
                          <span style={{ fontSize: 12.5, color: "var(--text-muted)", fontWeight: 600 }}>
                            {isNextPick ? "Active Pick" : `Pick ${idx + 1}`}
                          </span>
                          <span style={{ color: "var(--text-muted)", opacity: 0.45 }}>
                            <RoleIcon role={slotRole} size={14} />
                          </span>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            <CompMeter label="BLUE" comp={simResult.blue_comp} accent="#93c5fd" />
          </div>

          {/* CENTER STAGE HUD */}
          <div className="stage-center">
            <div>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 10,
                  gap: 12,
                }}
              >
                <div>
                  <div
                    style={{
                      display: "inline-block",
                      fontSize: 10.5,
                      color: "var(--c9-cyan)",
                      fontWeight: 800,
                      letterSpacing: "0.06em",
                      padding: "2px 8px",
                      borderRadius: 999,
                      background: "rgba(56, 189, 248, 0.14)",
                      border: "1px solid rgba(56, 189, 248, 0.3)",
                      marginBottom: 4,
                    }}
                  >
                    {advice
                      ? `${advice.phase.toUpperCase()} · STEP ${Math.min(20, activeStep + 1)}/20`
                      : "STAGE"}
                  </div>
                  <div
                    style={{
                      fontFamily: "'Space Grotesk', sans-serif",
                      fontSize: 17.5,
                      fontWeight: 800,
                      marginTop: 2,
                    }}
                  >
                    {advice?.label || "Draft Ready"}
                  </div>
                </div>

                <div
                  className={`timer-ring-wrap ${urgentClock ? "urgent" : ""}`}
                  data-testid="stage-timer"
                >
                  <svg
                    width="76"
                    height="76"
                    viewBox="0 0 76 76"
                    style={{ position: "absolute", inset: 0, transform: "rotate(-90deg)" }}
                  >
                    <circle
                      cx="38"
                      cy="38"
                      r={radius}
                      fill="rgba(11, 14, 20, 0.85)"
                      stroke="rgba(255,255,255,0.08)"
                      strokeWidth="4.2"
                    />
                    <circle
                      cx="38"
                      cy="38"
                      r={radius}
                      fill="none"
                      stroke={urgentClock ? "#f43f5e" : "#38bdf8"}
                      strokeWidth="4.2"
                      strokeLinecap="round"
                      strokeDasharray={circumference}
                      strokeDashoffset={ringOffset}
                      style={{ transition: "stroke-dashoffset 0.25s linear" }}
                    />
                  </svg>
                  <span className="timer-ring-text mono">{secondsLeft}s</span>
                </div>
              </div>

              <div className="bar-track" style={{ marginBottom: 14, height: 5 }}>
                <div className="bar-fill" style={{ width: `${(activeStep / 20) * 100}%` }} />
              </div>

              {/* Lush, Clean Coach Recommendations */}
              {advice?.recommendations.slice(0, 3).map((rec, i) => {
                const isOpen = expandedRecIdx === i;
                return (
                  <div key={`${rec.champion}-${rec.target_role}-${i}`} className="rec-item">
                    <div className="rec-top">
                      <div style={{ display: "flex", alignItems: "center", gap: 11 }}>
                        <ChampAvatar name={rec.champion} ddragon={rec.ddragon} size={38} />
                        <div>
                          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                            <strong style={{ fontSize: 14.5 }}>{rec.champion}</strong>
                            <span className="role-tag">
                              <RoleIcon role={rec.target_role} size={11} />
                              {rec.target_role}
                            </span>
                          </div>
                          <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>
                            {advice?.action === "BAN"
                              ? `Strips ${rec.comfort_share_removed_pct}% of ${rec.target_player}'s pool`
                              : `Top ${rec.target_role} fit for ${rec.target_player}`}{" "}
                            <span className="mono" style={{ color: "var(--text-muted)" }}>
                              · {rec.sample_size}G, {rec.smoothed_win_rate}%{" "}
                              {rec.sample_size < 3 ? "Bay. WR" : "WR"}
                            </span>
                          </div>
                        </div>
                      </div>
                      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                        <button
                          className="icon-btn"
                          onClick={() => setExpandedRecIdx(isOpen ? null : i)}
                          title={`Details (${rec.confidence} confidence · ${rec.basis})`}
                        >
                          <Info size={14} />
                        </button>
                        <button
                          className={`btn btn-sm ${
                            i === 0
                              ? advice.action === "BAN"
                                ? "btn-gold"
                                : "btn-primary"
                              : ""
                          }`}
                          onClick={() => onExecuteStageAction(rec.champion, rec.target_role)}
                        >
                          {advice.action === "BAN" ? "Execute Ban" : "Lock Pick"}
                        </button>
                      </div>
                    </div>
                    {isOpen && (
                      <div
                        style={{
                          marginTop: 8,
                          paddingTop: 8,
                          borderTop: "1px solid var(--border)",
                          fontSize: 11.5,
                          color: "var(--text-secondary)",
                          lineHeight: 1.5,
                        }}
                      >
                        <div>
                          <span className="conf-pill">{rec.confidence}</span>{" "}
                          <span className="basis-pill">{rec.basis.toUpperCase()}</span> {rec.reason}
                        </div>
                        <div style={{ marginTop: 3 }}>
                          <strong>Evidence:</strong> {rec.evidence_summary}
                        </div>
                        <div>
                          <strong>Impact:</strong> {rec.pool_impact}
                          {rec.alternatives.length > 0 && ` · Alts: ${rec.alternatives.join(", ")}`}
                        </div>
                        {rec.counterfactual_impact && (
                          <div style={{ marginTop: 3 }}>
                            <strong>Counterfactual:</strong> {rec.counterfactual_impact}
                          </div>
                        )}
                        {rec.opportunity_cost && (
                          <div style={{ marginTop: 2 }}>
                            <strong>Own-Pool Cost:</strong> {rec.opportunity_cost}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}

              {(!advice || advice.recommendations.length === 0) && (
                <div style={{ fontSize: 13, color: "var(--text-secondary)", padding: "10px 0" }}>
                  {activeStep >= 20
                    ? "Draft complete (20/20). Open G1–G5 Dossier to print your coach brief."
                    : "No recommendations available for this turn."}
                </div>
              )}

              {/* Live Heuristic Draft Impact & Data-Backed How-to-Win */}
              {simResult.draft_edge && (
                <div
                  style={{
                    marginTop: 12,
                    padding: "9px 11px",
                    borderRadius: 10,
                    background: "rgba(11, 14, 20, 0.72)",
                    border: "1px solid var(--border)",
                  }}
                  title={simResult.draft_edge.rationale}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      fontSize: 11,
                      marginBottom: 5,
                      gap: 8,
                    }}
                  >
                    <strong style={{ color: "var(--text-primary)" }}>
                      {simResult.draft_edge.headline}
                    </strong>
                    <span className="basis-pill">HEURISTIC IMPACT</span>
                  </div>
                  <div
                    style={{
                      display: "flex",
                      height: 6,
                      borderRadius: 999,
                      overflow: "hidden",
                      background: "rgba(244, 63, 94, 0.55)",
                    }}
                  >
                    <div
                      style={{
                        width: `${simResult.draft_edge.blue_edge_pct}%`,
                        background: "linear-gradient(90deg, #2563eb, #38bdf8)",
                        transition: "width 0.25s ease",
                      }}
                    />
                  </div>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      fontSize: 10,
                      color: "var(--text-muted)",
                      marginTop: 4,
                    }}
                    className="mono"
                  >
                    <span style={{ color: "#93c5fd" }}>BLUE {simResult.draft_edge.blue_edge_pct}%</span>
                    <span style={{ color: "#fda4af" }}>RED {simResult.draft_edge.red_edge_pct}%</span>
                  </div>
                </div>
              )}

              {simResult.how_to_win_insights && simResult.how_to_win_insights.length > 0 && (
                <div
                  style={{
                    marginTop: 9,
                    padding: "8px 11px",
                    borderRadius: 9,
                    borderLeft: "3px solid var(--c9-cyan)",
                    background: "rgba(0, 174, 239, 0.06)",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      marginBottom: 4,
                    }}
                  >
                    <span
                      style={{
                        fontSize: 10.5,
                        fontWeight: 700,
                        color: "var(--c9-cyan)",
                        letterSpacing: "0.04em",
                      }}
                    >
                      HOW TO WIN PLAN
                    </span>
                    <button
                      type="button"
                      className="btn btn-sm"
                      style={{ padding: "2px 8px", fontSize: 10.5 }}
                      onClick={async () => {
                        const txt = [
                          `FearlessEdge G${currentGameNumber} (${fearlessMode.toUpperCase()}) - ${blueTeamLabel} vs ${redTeamLabel}`,
                          simResult.draft_edge ? `Edge: ${simResult.draft_edge.headline}` : "",
                          ...(simResult.how_to_win_insights || []).map((t) => `- ${t}`),
                        ]
                          .filter(Boolean)
                          .join("\n");
                        try {
                          if (!navigator.clipboard?.writeText) {
                            throw new Error("Clipboard API unavailable");
                          }
                          await navigator.clipboard.writeText(txt);
                          setCopyStatus("copied");
                          window.setTimeout(() => setCopyStatus("idle"), 1800);
                        } catch {
                          setCopyStatus("failed");
                          window.setTimeout(() => setCopyStatus("idle"), 2400);
                        }
                      }}
                    >
                      {copyStatus === "copied" ? (
                        <Check size={11} color="var(--emerald)" />
                      ) : copyStatus === "failed" ? (
                        <AlertTriangle size={11} color="var(--danger)" />
                      ) : (
                        <Copy size={11} />
                      )}
                      {copyStatus === "copied"
                        ? "Copied"
                        : copyStatus === "failed"
                        ? "Copy Blocked"
                        : "Copy Plan"}
                    </button>
                  </div>
                  {simResult.how_to_win_insights.slice(0, 3).map((tip, idx) => (
                    <div
                      key={idx}
                      style={{
                        fontSize: 11.5,
                        color: "var(--text-secondary)",
                        lineHeight: 1.45,
                        marginTop: idx > 0 ? 3 : 0,
                      }}
                    >
                      - {tip}
                    </div>
                  ))}
                </div>
              )}

              {simResult.flex_threats && simResult.flex_threats.length > 0 && (
                <div
                  style={{
                    marginTop: 8,
                    padding: "7px 10px",
                    borderRadius: 9,
                    borderLeft: "3px solid var(--gold)",
                    background: "rgba(245, 158, 11, 0.08)",
                    fontSize: 11,
                    color: "#fde68a",
                    lineHeight: 1.45,
                  }}
                >
                  <strong style={{ letterSpacing: "0.04em" }}>FLEX THREAT RADAR: </strong>
                  {simResult.flex_threats.slice(0, 2).map((ft) => (
                    <div key={ft.champion} style={{ marginTop: 2 }}>
                      <strong>
                        {ft.champion} ({ft.possible_roles.join("/")})
                      </strong>
                      {ft.constrained_roles.length > 0 && (
                        <span style={{ color: "#fca5a5", marginLeft: 6 }}>
                          [Pinched: {ft.constrained_roles.join(", ")}]
                        </span>
                      )}
                      <span style={{ color: "var(--text-secondary)", marginLeft: 6 }}>
                        {ft.summary}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {simResult.counterfactual_decision && advice?.side === mySide && (() => {
                const cf = simResult.counterfactual_decision;
                const cfRec = cf.recommended;
                const breakdownEntries = Object.entries(cfRec.utility_breakdown ?? {});
                const maxAbsBreakdown = Math.max(1, ...breakdownEntries.map(([, v]) => Math.abs(v)));
                return (
                  <div
                    style={{
                      marginTop: 10,
                      padding: "10px 12px",
                      borderRadius: 10,
                      border: "1px solid rgba(16, 185, 129, 0.28)",
                      borderLeft: "3px solid var(--emerald)",
                      background: "linear-gradient(180deg, rgba(16, 185, 129, 0.08), rgba(15, 23, 42, 0.45))",
                      fontSize: 11.5,
                      color: "var(--text-secondary)",
                      lineHeight: 1.45,
                    }}
                  >
                    {/* Header */}
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
                      <strong style={{ color: "var(--emerald)", letterSpacing: "0.05em", fontSize: 11 }}>
                        COUNTERFACTUAL DECISION
                      </strong>
                      <span
                        className="mono"
                        style={{
                          fontSize: 10.5,
                          color: "var(--text-primary)",
                          background: "rgba(16, 185, 129, 0.14)",
                          border: "1px solid rgba(16, 185, 129, 0.3)",
                          borderRadius: 999,
                          padding: "2px 8px",
                        }}
                      >
                        Utility {cfRec.strategic_utility.toFixed(1)} ({cfRec.confidence})
                      </span>
                    </div>

                    {/* Top Row: Recommended Decision + Side-by-Side Alternatives */}
                    <div
                      style={{
                        display: "grid",
                        gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
                        gap: 8,
                        marginBottom: 8,
                      }}
                    >
                      <div
                        style={{
                          display: "flex",
                          alignItems: "flex-start",
                          gap: 9,
                          padding: "8px 9px",
                          borderRadius: 8,
                          background: "rgba(15, 23, 42, 0.65)",
                          border: "1px solid rgba(56, 189, 248, 0.22)",
                        }}
                      >
                        <ChampAvatar name={cfRec.champion} size={44} />
                        <div style={{ minWidth: 0, flex: 1 }}>
                          <div style={{ color: "var(--text-primary)", fontWeight: 700, fontSize: 12.5 }}>
                            {cfRec.action} {cfRec.champion} ({cfRec.target_role})
                          </div>
                          <div style={{ color: "var(--text-muted)", fontSize: 10.5, marginTop: 2 }}>
                            {cfRec.why_chosen_or_rejected} ({cfRec.uncertainty_note})
                          </div>
                        </div>
                      </div>

                      {cf.alternatives.length > 0 && (
                        <div
                          style={{
                            padding: "7px 9px",
                            borderRadius: 8,
                            background: "rgba(15, 23, 42, 0.45)",
                            border: "1px solid var(--border)",
                          }}
                        >
                          <div style={{ fontSize: 9.5, fontWeight: 700, letterSpacing: "0.05em", color: "var(--text-muted)", marginBottom: 5 }}>
                            ALTERNATIVES COMPARED:
                          </div>
                          <div
                            style={{
                              display: "grid",
                              gridTemplateColumns: "repeat(auto-fit, minmax(120px, 1fr))",
                              gap: 6,
                            }}
                          >
                            {cf.alternatives.slice(0, 2).map((alt) => (
                              <div
                                key={`${alt.action}-${alt.champion}`}
                                style={{
                                  padding: "5px 6px",
                                  borderRadius: 6,
                                  background: "rgba(255, 255, 255, 0.03)",
                                  border: "1px solid rgba(255, 255, 255, 0.07)",
                                  fontSize: 10.5,
                                }}
                              >
                                <div style={{ display: "flex", alignItems: "center", gap: 5, marginBottom: 2 }}>
                                  <ChampAvatar name={alt.champion} size={22} />
                                  <div style={{ minWidth: 0 }}>
                                    <strong style={{ color: "var(--text-primary)", fontSize: 10.5 }}>
                                      {alt.action} {alt.champion}
                                    </strong>{" "}
                                    <span className="mono" style={{ fontSize: 10, color: "var(--c9-cyan)" }}>
                                      ({alt.strategic_utility.toFixed(1)})
                                    </span>
                                  </div>
                                </div>
                                <div style={{ color: "var(--text-muted)", fontSize: 10, lineHeight: 1.3 }}>
                                  {alt.why_chosen_or_rejected}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Utility Breakdown Horizontal Contribution Bars (Consistent Shared Scale) */}
                    {breakdownEntries.length > 0 && (
                      <div
                        style={{
                          padding: "7px 9px",
                          borderRadius: 8,
                          background: "rgba(15, 23, 42, 0.5)",
                          border: "1px solid var(--border)",
                          marginBottom: 8,
                        }}
                      >
                        <div style={{ display: "grid", gap: 4 }}>
                          {breakdownEntries.map(([k, v]) => {
                            const widthPct = v === 0 ? 0 : Math.max(4, Math.min(100, (Math.abs(v) / maxAbsBreakdown) * 100));
                            const isNeg = v < 0;
                            return (
                              <div
                                key={k}
                                className="mono"
                                style={{
                                  display: "grid",
                                  gridTemplateColumns: "118px 1fr 48px",
                                  alignItems: "center",
                                  gap: 8,
                                  fontSize: 10,
                                }}
                              >
                                <span style={{ color: "var(--text-secondary)", textTransform: "capitalize", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                                  {k.replace(/_/g, " ")}:
                                </span>
                                <div
                                  style={{
                                    height: 6,
                                    borderRadius: 999,
                                    background: "rgba(255, 255, 255, 0.08)",
                                    overflow: "hidden",
                                  }}
                                >
                                  <div
                                    style={{
                                      width: `${widthPct}%`,
                                      height: "100%",
                                      borderRadius: 999,
                                      background: isNeg ? "#f43f5e" : "linear-gradient(90deg, var(--emerald), var(--c9-cyan))",
                                      transition: "width 180ms ease",
                                    }}
                                  />
                                </div>
                                <span style={{ textAlign: "right", color: isNeg ? "#fda4af" : "var(--c9-cyan)", fontWeight: 600 }}>
                                  {v >= 0 ? "+" : ""}{v.toFixed(1)}
                                </span>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {/* Opp Impact vs Own Team Cost Split */}
                    <div
                      style={{
                        display: "grid",
                        gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
                        gap: 6,
                        marginBottom: 6,
                      }}
                    >
                      <div
                        style={{
                          padding: "6px 8px",
                          borderRadius: 7,
                          background: "rgba(245, 158, 11, 0.07)",
                          borderLeft: "2px solid #f59e0b",
                          fontSize: 10.5,
                        }}
                      >
                        <strong style={{ color: "#fbbf24" }}>Opp:</strong> {cfRec.opponent_impact}
                      </div>
                      <div
                        style={{
                          padding: "6px 8px",
                          borderRadius: 7,
                          background: "rgba(56, 189, 248, 0.07)",
                          borderLeft: "2px solid var(--c9-cyan)",
                          fontSize: 10.5,
                        }}
                      >
                        <strong style={{ color: "var(--c9-cyan)" }}>Own Cost:</strong> {cfRec.own_team_cost}
                      </div>
                    </div>

                    {/* Future Series Impact Strip */}
                    <div
                      style={{
                        padding: "5px 8px",
                        borderRadius: 6,
                        background: "rgba(255, 255, 255, 0.03)",
                        border: "1px solid var(--border)",
                        fontSize: 10.5,
                        color: "var(--text-secondary)",
                      }}
                    >
                      <strong style={{ color: "var(--text-primary)" }}>Series:</strong> {cfRec.future_series_impact}
                    </div>
                  </div>
                );
              })()}
            </div>

            <div
              style={{
                borderTop: "1px solid var(--border)",
                paddingTop: 9,
                marginTop: 8,
                fontSize: 11,
                color: "var(--text-muted)",
                display: "flex",
                justifyContent: "space-between",
                gap: 8,
                flexWrap: "wrap",
              }}
            >
              <span>Zero AI credits · Instant stage solver</span>
              <span>Timeout: Auto-{advice?.action === "BAN" ? "Ban" : "Pick"} #1</span>
            </div>
          </div>

          {/* RED SIDE */}
          <div className="stage-side red">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span className="team-crest red">{formatTeamTag(redTeamId, redTeamLabel)}</span>
                <div>
                  <div style={{ fontSize: 15, fontWeight: 800, color: "#fecdd3" }}>
                    {redTeamLabel}
                  </div>
                  <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                    Red Side · {mySide === "RED" ? "You" : "Opponent"}
                  </div>
                </div>
              </div>
            </div>

            <div className="ban-slots">
              {Array.from({ length: 5 }, (_, idx) => {
                const champ = redBans[idx];
                const isNextBan =
                  advice?.action === "BAN" && advice.side === "RED" && idx === redBans.length;
                return (
                  <div
                    key={idx}
                    className={`ban-box ${champ ? "filled" : ""} ${isNextBan ? "active-ban" : ""}`}
                    title={champ ? `Red Ban: ${champ}` : `Red Ban ${idx + 1}`}
                  >
                    {champ ? <ChampAvatar name={champ} size={38} banned /> : `R${idx + 1}`}
                  </div>
                );
              })}
            </div>

            <div style={{ marginBottom: 10 }}>
              {Array.from({ length: 5 }, (_, idx) => {
                const pick = currentRedPicks[idx];
                const isNextPick =
                  advice?.action === "PICK" &&
                  advice.side === "RED" &&
                  idx === currentRedPicks.length;
                const slotRole = pick?.role || DEFAULT_SLOT_ROLES[idx];
                return (
                  <div key={idx} className={`pick-slot ${isNextPick ? "active-slot" : ""}`}>
                    {pick && (
                      <>
                        <div
                          className="pick-slot-splash"
                          style={{ backgroundImage: `url("${getChampSplashUrl(pick.champion)}")` }}
                        />
                        <div className="pick-slot-scrim" />
                      </>
                    )}
                    <div
                      style={{
                        position: "relative",
                        zIndex: 1,
                        display: "flex",
                        alignItems: "center",
                        gap: 10,
                        width: "100%",
                        justifyContent: "space-between",
                      }}
                    >
                      {pick ? (
                        <>
                          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                            <ChampAvatar name={pick.champion} size={34} />
                            <div>
                              <div style={{ fontSize: 14, fontWeight: 700 }}>{pick.champion}</div>
                              <div style={{ fontSize: 10.5, color: "#fda4af" }}>
                                {pick.role || "FLEX"} · Pick {idx + 1}
                              </div>
                            </div>
                          </div>
                          <span className="role-tag">
                            <RoleIcon role={slotRole} size={12} />
                            {slotRole}
                          </span>
                        </>
                      ) : (
                        <>
                          <span style={{ fontSize: 12.5, color: "var(--text-muted)", fontWeight: 600 }}>
                            {isNextPick ? "Active Pick" : `Pick ${idx + 1}`}
                          </span>
                          <span style={{ color: "var(--text-muted)", opacity: 0.45 }}>
                            <RoleIcon role={slotRole} size={14} />
                          </span>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            <CompMeter label="RED" comp={simResult.red_comp} accent="#fda4af" />
          </div>
        </div>
      </div>
    </>
  );
};
