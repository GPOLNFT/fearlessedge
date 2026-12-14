import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Lock,
  Pause,
  Play,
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
import { ChampAvatar, getChampSplashUrl } from "./ChampAvatar";
import { RoleIcon } from "./RoleIcon";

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
  stageNotice: string | null;
  onExecuteStageAction: (champion: string, role?: Role) => void;
  onTimeoutAction: () => void;
  onUndoStage: () => void;
  onClearStage: () => void;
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
      background: "rgba(5, 7, 12, 0.72)",
      border: "1px solid var(--border)",
      borderRadius: 9,
      padding: "8px 10px",
      marginTop: "auto",
    }}
  >
    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 10.5, marginBottom: 6 }}>
      <strong style={{ color: accent }}>
        {label} COMP ({comp.picks_count}/5)
      </strong>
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
          <div className="bar-track" style={{ height: 4 }}>
            <div className="bar-fill" style={{ width: `${val}%` }} />
          </div>
        </div>
      ))}
    </div>
    {comp.warnings.length > 0 && (
      <div style={{ marginTop: 6, fontSize: 10.5, color: "#fda4af" }}>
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
  stageNotice,
  onExecuteStageAction,
  onTimeoutAction,
  onUndoStage,
  onClearStage,
}) => {
  const [timerRunning, setTimerRunning] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(STAGE_SECONDS);
  const [searchTerm, setSearchTerm] = useState("");
  const [roleFilter, setRoleFilter] = useState<Role | "ALL">("ALL");
  const [alertsExpanded, setAlertsExpanded] = useState(false);

  const deadlineMsRef = useRef<number | null>(null);
  const timeoutFiredStepRef = useRef<number | null>(null);
  const onTimeoutRef = useRef(onTimeoutAction);
  onTimeoutRef.current = onTimeoutAction;

  useEffect(() => {
    setSecondsLeft(STAGE_SECONDS);
    timeoutFiredStepRef.current = null;
    if (timerRunning && activeStep < 20) {
      deadlineMsRef.current = Date.now() + STAGE_SECONDS * 1000;
    } else {
      deadlineMsRef.current = null;
    }
  }, [activeStep, currentGameNumber, timerRunning]);

  useEffect(() => {
    if (!timerRunning || activeStep >= 20) {
      deadlineMsRef.current = null;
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
    document.addEventListener("visibilitychange", handleVisibility);

    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, [timerRunning, activeStep, secondsLeft]);

  const handleToggleTimer = () => {
    setTimerRunning((prev) => {
      const next = !prev;
      if (next) {
        const baseSec = secondsLeft > 0 ? secondsLeft : STAGE_SECONDS;
        deadlineMsRef.current = Date.now() + baseSec * 1000;
      } else {
        deadlineMsRef.current = null;
      }
      return next;
    });
  };

  const blueTeamId = mySide === "BLUE" ? simResult.my_team_id : simResult.opponent_team_id;
  const redTeamId = mySide === "RED" ? simResult.my_team_id : simResult.opponent_team_id;
  const blueTeamLabel = mySide === "BLUE" ? simResult.my_team_name : simResult.opponent_team_name;
  const redTeamLabel = mySide === "RED" ? simResult.my_team_name : simResult.opponent_team_name;

  const blueBans = currentBans.filter((_, i) => i % 2 === 0).slice(0, 5);
  const redBans = currentBans.filter((_, i) => i % 2 === 1).slice(0, 5);
  const advice = simResult.draft_step_advice;

  // Timer SVG ring geometry
  const radius = 22;
  const circumference = 2 * Math.PI * radius;
  const ringOffset = circumference * (1 - secondsLeft / STAGE_SECONDS);
  const urgentClock = secondsLeft <= 8 && timerRunning && activeStep < 20;

  return (
    <>
      {stageNotice && (
        <div className="alert-banner" role="alert">
          <AlertTriangle size={16} />
          <span>{stageNotice}</span>
        </div>
      )}

      {/* LCK Broadcast 20-Step Stage Simulator (Above the fold!) */}
      <div className="panel" style={{ padding: "14px 16px" }}>
        <div className="panel-header" style={{ marginBottom: 12 }}>
          <h3 className="panel-title">
            <Sparkles size={15} color="var(--c9-cyan)" />
            Live 20-Step Broadcast Stage — Game {currentGameNumber}
            <span className="conf-pill mono">
              {fearlessMode.toUpperCase()} FEARLESS · {simResult.total_locked_count} LOCKED
            </span>
          </h3>
          <div style={{ display: "flex", alignItems: "center", gap: 7, flexWrap: "wrap" }}>
            <button
              className={`btn btn-sm ${timerRunning ? "btn-gold" : ""}`}
              onClick={handleToggleTimer}
              disabled={activeStep >= 20}
              title="Toggle 30-second stage timer (auto-executes top valid recommendation on timeout)"
            >
              {timerRunning ? <Pause size={12} /> : <Play size={12} />}
              {timerRunning ? "Pause 30s Clock" : "Start 30s Clock"}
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
          {/* BLUE SIDE */}
          <div className="stage-side blue">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span className="team-crest blue">{blueTeamId}</span>
                <div>
                  <div style={{ fontSize: 13, fontWeight: 800, color: "#bfdbfe" }}>
                    {blueTeamLabel}
                  </div>
                  <div style={{ fontSize: 10, color: "var(--text-muted)" }}>
                    BLUE SIDE · {mySide === "BLUE" ? "YOUR DRAFT" : "OPPONENT"}
                  </div>
                </div>
              </div>
              <span className="conf-pill mono">BANS 1–5</span>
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
                    {champ ? <ChampAvatar name={champ} size={36} banned /> : `B${idx + 1}`}
                  </div>
                );
              })}
            </div>

            <div style={{ marginBottom: 8 }}>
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
                        gap: 9,
                        width: "100%",
                        justifyContent: "space-between",
                      }}
                    >
                      {pick ? (
                        <>
                          <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
                            <ChampAvatar name={pick.champion} size={30} />
                            <div>
                              <div style={{ fontSize: 13, fontWeight: 700 }}>{pick.champion}</div>
                              <div style={{ fontSize: 10, color: "#93c5fd" }}>
                                {pick.role || "FLEX"} PICK #{idx + 1}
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
                          <span style={{ fontSize: 12, color: "var(--text-muted)", fontWeight: 600 }}>
                            Blue Pick {idx + 1} {isNextPick ? "· ACTIVE TURN" : ""}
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
                  gap: 10,
                }}
              >
                <div>
                  <div style={{ fontSize: 10.5, color: "var(--c9-cyan)", fontWeight: 800, letterSpacing: "0.06em" }}>
                    {advice
                      ? `${advice.phase.toUpperCase()} · STEP ${Math.min(20, activeStep + 1)} / 20`
                      : "STAGE"}
                  </div>
                  <div style={{ fontSize: 15, fontWeight: 800, marginTop: 2, letterSpacing: "-0.02em" }}>
                    {advice?.label || "Draft Ready"}
                  </div>
                </div>

                {/* Circular SVG Countdown Ring */}
                <div
                  className={`timer-ring-wrap ${urgentClock ? "urgent" : ""}`}
                  data-testid="stage-timer"
                  title="30-second broadcast stage clock"
                >
                  <svg
                    width="56"
                    height="56"
                    viewBox="0 0 56 56"
                    style={{ position: "absolute", inset: 0, transform: "rotate(-90deg)" }}
                  >
                    <circle
                      cx="28"
                      cy="28"
                      r={radius}
                      fill="rgba(5, 7, 12, 0.85)"
                      stroke="rgba(255,255,255,0.1)"
                      strokeWidth="3.5"
                    />
                    <circle
                      cx="28"
                      cy="28"
                      r={radius}
                      fill="none"
                      stroke={urgentClock ? "#f43f5e" : "#38bdf8"}
                      strokeWidth="3.5"
                      strokeLinecap="round"
                      strokeDasharray={circumference}
                      strokeDashoffset={ringOffset}
                      style={{ transition: "stroke-dashoffset 0.25s linear" }}
                    />
                  </svg>
                  <span className="timer-ring-text mono">{secondsLeft}s</span>
                </div>
              </div>

              {urgentClock && (
                <div style={{ fontSize: 11, color: "#fda4af", fontWeight: 700, marginBottom: 6 }}>
                  ⚠ FINAL SECONDS — Auto-executes #1 valid turn option at 0s.
                </div>
              )}

              <div className="bar-track" style={{ marginBottom: 12, height: 4 }}>
                <div className="bar-fill" style={{ width: `${(activeStep / 20) * 100}%` }} />
              </div>

              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  fontSize: 10.5,
                  fontWeight: 700,
                  color: "var(--text-muted)",
                  letterSpacing: "0.04em",
                  marginBottom: 8,
                }}
              >
                <span>EXPLAINABLE COACH ENGINE</span>
                <span>HEURISTIC · NOT WIN PROB</span>
              </div>

              {advice?.fallback_note && (
                <div className="alert-banner warn" style={{ fontSize: 11.5, padding: "7px 10px" }}>
                  {advice.fallback_note}
                </div>
              )}

              {advice?.recommendations.slice(0, 3).map((rec, i) => (
                <div
                  key={`${rec.champion}-${rec.target_role}-${i}`}
                  className="rec-item"
                  style={{ padding: "8px 10px", marginBottom: 7 }}
                >
                  <div className="rec-top">
                    <div style={{ display: "flex", alignItems: "center", gap: 7, flexWrap: "wrap" }}>
                      <ChampAvatar name={rec.champion} ddragon={rec.ddragon} size={28} />
                      <div>
                        <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                          <strong style={{ fontSize: 13 }}>{rec.champion}</strong>
                          <span className="role-tag">
                            <RoleIcon role={rec.target_role} size={10} />
                            {rec.target_role}
                          </span>
                          <span className="conf-pill">{rec.confidence}</span>
                          <span className="basis-pill">{rec.basis.toUpperCase()}</span>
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
                  <div style={{ fontSize: 11.5, color: "var(--text-primary)", marginTop: 3 }}>
                    {rec.reason}
                  </div>
                  <div style={{ fontSize: 10.5, color: "var(--text-secondary)", marginTop: 2 }}>
                    <strong>Evidence ({rec.sample_size}G):</strong> {rec.evidence_summary}
                  </div>
                  <div style={{ fontSize: 10.5, color: "var(--text-muted)" }}>
                    {rec.pool_impact}
                    {rec.alternatives.length > 0 && ` · Alts: ${rec.alternatives.join(", ")}`}
                  </div>
                </div>
              ))}
              {(!advice || advice.recommendations.length === 0) && (
                <div style={{ fontSize: 12, color: "var(--text-secondary)", padding: "8px 0" }}>
                  {activeStep >= 20
                    ? "Draft phase complete (20/20). Export the Coach Brief or Scouting Dossier."
                    : "No recommendations available for this turn."}
                </div>
              )}
            </div>

            <div
              style={{
                borderTop: "1px solid var(--border)",
                paddingTop: 8,
                marginTop: 6,
                fontSize: 10.5,
                color: "var(--text-muted)",
                display: "flex",
                justifyContent: "space-between",
                flexWrap: "wrap",
                gap: 6,
              }}
            >
              <span>
                <Lock size={11} style={{ verticalAlign: "middle", marginRight: 4 }} />
                {simResult.total_locked_count} Fearless Locked
              </span>
              <span>Timeout: Auto-{advice?.action === "BAN" ? "Ban" : "Pick"} #1 valid option</span>
            </div>
          </div>

          {/* RED SIDE */}
          <div className="stage-side red">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span className="team-crest red">{redTeamId}</span>
                <div>
                  <div style={{ fontSize: 13, fontWeight: 800, color: "#fecdd3" }}>
                    {redTeamLabel}
                  </div>
                  <div style={{ fontSize: 10, color: "var(--text-muted)" }}>
                    RED SIDE · {mySide === "RED" ? "YOUR DRAFT" : "OPPONENT"}
                  </div>
                </div>
              </div>
              <span className="conf-pill mono">BANS 1–5</span>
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
                    {champ ? <ChampAvatar name={champ} size={36} banned /> : `R${idx + 1}`}
                  </div>
                );
              })}
            </div>

            <div style={{ marginBottom: 8 }}>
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
                        gap: 9,
                        width: "100%",
                        justifyContent: "space-between",
                      }}
                    >
                      {pick ? (
                        <>
                          <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
                            <ChampAvatar name={pick.champion} size={30} />
                            <div>
                              <div style={{ fontSize: 13, fontWeight: 700 }}>{pick.champion}</div>
                              <div style={{ fontSize: 10, color: "#fda4af" }}>
                                {pick.role || "FLEX"} PICK #{idx + 1}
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
                          <span style={{ fontSize: 12, color: "var(--text-muted)", fontWeight: 600 }}>
                            Red Pick {idx + 1} {isNextPick ? "· ACTIVE TURN" : ""}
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

      {/* Compact Tactical Risk Bar (Expandable — keeps UI sleek & clean) */}
      {simResult.critical_pinch_alerts.length > 0 && (
        <div className="risk-strip">
          <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 6 }}>
            <span style={{ fontSize: 11, fontWeight: 800, color: "#fda4af", marginRight: 4 }}>
              <AlertTriangle size={13} style={{ verticalAlign: "middle", marginRight: 4 }} />
              {simResult.critical_pinch_alerts.length} TACTICAL ALERTS:
            </span>
            {simResult.critical_pinch_alerts.slice(0, 4).map((a, idx) => {
              const short = a.split(":")[0];
              const isWarn =
                a.startsWith("POOL PRESSURE") ||
                a.startsWith("BLIND-PICK") ||
                a.startsWith("INSUFFICIENT");
              return (
                <span key={idx} className={`risk-chip ${isWarn ? "warn" : ""}`} title={a}>
                  {short}
                </span>
              );
            })}
          </div>
          <button
            className="btn btn-sm"
            onClick={() => setAlertsExpanded((v) => !v)}
          >
            {alertsExpanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            {alertsExpanded ? "Hide Details" : "Inspect All"}
          </button>
          {alertsExpanded && (
            <div style={{ width: "100%", marginTop: 8, fontSize: 12, color: "var(--text-secondary)" }}>
              {simResult.critical_pinch_alerts.map((a, i) => (
                <div key={i} style={{ padding: "3px 0" }}>
                  • {a}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Fearless Graveyard Strip (Portrait Tiles!) */}
      <div className="panel" style={{ padding: "12px 16px" }}>
        <div className="panel-header" style={{ marginBottom: 10 }}>
          <h3 className="panel-title">
            <Lock size={15} color="var(--gold)" />
            Fearless Graveyard — Prior Series Games ({visiblePriorGames.length} Games ·{" "}
            {simResult.total_locked_count} Locked)
          </h3>
          <span style={{ fontSize: 11.5, color: "var(--text-muted)" }}>
            {fearlessMode === "hard"
              ? "Hard Fearless: Champions picked by EITHER team are permanently locked"
              : "Soft Fearless: Each team locks only its OWN prior picks"}
          </span>
        </div>
        {visiblePriorGames.length === 0 ? (
          <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
            Game 1 — Switch to Game 2–5 in the command bar above to view multi-game Fearless lockouts.
          </div>
        ) : (
          <div className="graveyard-grid">
            {visiblePriorGames.map((g) => (
              <div key={g.game_number} className="game-card">
                <div className="game-card-head">
                  <span>
                    Game {g.game_number} · {g.blue_team_id} vs {g.red_team_id}
                  </span>
                  <span className="mono" style={{ color: "var(--gold)" }}>
                    {g.blue_picks.length + g.red_picks.length} LOCKED
                  </span>
                </div>
                <div className="graveyard-icons">
                  {g.blue_picks.map((p) => (
                    <span
                      key={`b-${p.champion}`}
                      className="graveyard-tile blue"
                      title={`G${g.game_number} ${g.blue_team_id}: ${p.champion} (${p.role || ""})`}
                    >
                      <ChampAvatar name={p.champion} size={28} locked />
                    </span>
                  ))}
                  {g.red_picks.map((p) => (
                    <span
                      key={`r-${p.champion}`}
                      className="graveyard-tile red"
                      title={`G${g.game_number} ${g.red_team_id}: ${p.champion} (${p.role || ""})`}
                    >
                      <ChampAvatar name={p.champion} size={28} locked />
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
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <Shield size={15} color="var(--crimson)" />
              Opponent Pool Depletion Matrix — {simResult.opponent_team_name}
            </h3>
            <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <input
                type="text"
                placeholder="Search champion..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                style={{
                  padding: "6px 10px",
                  borderRadius: 7,
                  border: "1px solid var(--border)",
                  background: "var(--bg-void)",
                  color: "var(--text-primary)",
                  fontSize: 12,
                  width: 140,
                }}
              />
              <select
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value as Role | "ALL")}
                style={{
                  padding: "6px 9px",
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
                    <span className="role-tag">
                      <RoleIcon role={pool.role} size={11} />
                      {pool.role}
                    </span>
                    <strong>{pool.player_name}</strong>
                    <span className="mono" style={{ fontSize: 11.5, color: "var(--text-secondary)" }}>
                      {pool.remaining_champions}/{pool.total_unique_champions} Left ·{" "}
                      {pool.remaining_comfort_champions} Comfort · {pool.total_games_analyzed}G sample
                    </span>
                  </div>
                  <span className={`risk-badge ${pool.depletion_risk}`}>
                    {pool.depletion_risk} ({pool.pool_survival_pct}%)
                  </span>
                </div>

                {pool.champions.length === 0 && (
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                    No historical picks recorded for this role in the active dataset.
                  </div>
                )}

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
                            : c.status === "PICKED"
                              ? "is-picked"
                              : ""
                      }`}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
                        <ChampAvatar
                          name={c.champion}
                          ddragon={c.ddragon}
                          size={28}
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
                        {c.games}G · {c.raw_win_rate}% WR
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
                      <div>
                        <button
                          className="btn btn-sm"
                          disabled={c.status !== "AVAILABLE" || activeStep >= 20}
                          onClick={() => onExecuteStageAction(c.champion, pool.role)}
                          title={
                            advice
                              ? `Assign ${c.champion} to active turn (${advice.label})`
                              : "Draft complete"
                          }
                        >
                          {advice?.action === "BAN" ? "Stage Ban" : "Stage Pick"}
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
                <Zap size={15} color="var(--gold)" />
                Explainable Ban Targets (Pinch Heuristic)
              </h3>
              <span className="basis-pill">HEURISTIC RANKING</span>
            </div>
            {simResult.ban_recommendations.map((rec, idx) => (
              <div key={`${rec.target_role}-${rec.champion}`} className="rec-item">
                <div className="rec-top">
                  <div style={{ display: "flex", alignItems: "center", gap: 7, flexWrap: "wrap" }}>
                    <span className="mono" style={{ color: "var(--gold)", fontWeight: 800 }}>
                      #{idx + 1}
                    </span>
                    <ChampAvatar name={rec.champion} ddragon={rec.ddragon} size={24} />
                    <span className="role-tag">
                      <RoleIcon role={rec.target_role} size={10} />
                      {rec.target_role}
                    </span>
                    <strong>{rec.champion}</strong>
                    <span className="conf-pill">{rec.confidence}</span>
                  </div>
                  <button
                    className="btn btn-sm btn-gold"
                    disabled={advice?.action !== "BAN" || activeStep >= 20}
                    onClick={() => onExecuteStageAction(rec.champion, rec.target_role)}
                  >
                    <Ban size={12} />
                    Ban
                  </button>
                </div>
                <div style={{ fontSize: 12, color: "var(--text-primary)", marginBottom: 3 }}>
                  {rec.reason}
                </div>
                <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                  <strong>Evidence ({rec.sample_size}G):</strong> {rec.evidence_summary}
                </div>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                  <strong>Pool Effect:</strong> {rec.pool_impact}
                  {rec.alternatives.length > 0 && ` · Alternatives: ${rec.alternatives.join(", ")}`}
                </div>
              </div>
            ))}
          </div>

          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">
                <Users size={15} color="var(--c9-cyan)" />
                Observed Duo Synergies ({simResult.opponent_team_name})
              </h3>
            </div>
            {simResult.opponent_duos.map((d, i) => (
              <div
                key={i}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "8px 0",
                  borderBottom: "1px solid var(--border)",
                  fontSize: 12,
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <ChampAvatar name={d.champ_a} size={24} />
                  <ChampAvatar name={d.champ_b} size={24} />
                  <div>
                    <div>
                      <span className="role-tag" style={{ marginRight: 6 }}>
                        {d.pair_type}
                      </span>
                      <strong>
                        {d.champ_a} + {d.champ_b}
                      </strong>
                    </div>
                    <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                      {d.player_a} &amp; {d.player_b} ·{" "}
                      <span className="conf-pill">{d.confidence}</span>
                    </div>
                  </div>
                </div>
                <div style={{ textAlign: "right" }} className="mono">
                  <div>
                    {d.games}G · {d.win_rate_pct}% WR
                  </div>
                  <div
                    style={{
                      fontSize: 10,
                      color: d.available_now ? "var(--emerald)" : "var(--gold)",
                    }}
                  >
                    {d.available_now ? "OPEN" : "BROKEN/LOCKED"}
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="panel">
            <div className="panel-header">
              <h3 className="panel-title">
                <CheckCircle2 size={15} color="var(--emerald)" />
                Flex Pick Denials ({myTeamId})
              </h3>
            </div>
            {simResult.pick_denial_recommendations.map((rec) => (
              <div key={`deny-${rec.champion}-${rec.target_role}`} className="rec-item">
                <div className="rec-top">
                  <div style={{ display: "flex", alignItems: "center", gap: 7, flexWrap: "wrap" }}>
                    <ChampAvatar name={rec.champion} ddragon={rec.ddragon} size={24} />
                    <strong style={{ color: "var(--c9-cyan)" }}>{rec.champion}</strong>
                    <span className="conf-pill">{rec.confidence}</span>
                  </div>
                  <button
                    className="btn btn-sm btn-primary"
                    disabled={advice?.action !== "PICK" || activeStep >= 20}
                    onClick={() => onExecuteStageAction(rec.champion, rec.target_role)}
                  >
                    Stage Pick
                  </button>
                </div>
                <div style={{ fontSize: 12, color: "var(--text-primary)" }}>{rec.reason}</div>
                <div style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                  {rec.evidence_summary} · {rec.pool_impact}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
};
