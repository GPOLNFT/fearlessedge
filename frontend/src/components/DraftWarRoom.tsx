import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, Pause, Play, RotateCcw, Shield, Sparkles } from "lucide-react";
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
      borderRadius: 8,
      padding: "7px 9px",
      marginTop: "auto",
    }}
  >
    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 10, marginBottom: 5 }}>
      <strong style={{ color: accent }}>
        {label} ({comp.picks_count}/5)
      </strong>
      <span className="mono" style={{ color: "var(--text-secondary)" }}>
        AD {comp.ad_count} · AP {comp.ap_count} · MIX {comp.mixed_count}
      </span>
    </div>
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 6, fontSize: 9.5 }}>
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
      <div style={{ marginTop: 5, fontSize: 10, color: "#fda4af" }}>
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
}) => {
  const [timerRunning, setTimerRunning] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(STAGE_SECONDS);
  const [expandedRecIdx, setExpandedRecIdx] = useState<number | null>(null);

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

  const radius = 21;
  const circumference = 2 * Math.PI * radius;
  const ringOffset = circumference * (1 - secondsLeft / STAGE_SECONDS);
  const urgentClock = secondsLeft <= 8 && timerRunning && activeStep < 20;

  return (
    <>
      {stageNotice && (
        <div className="alert-banner" role="alert">
          <AlertTriangle size={15} />
          <span>{stageNotice}</span>
        </div>
      )}

      {/* Focused Single-Screen LCK Broadcast Stage */}
      <div className="panel" style={{ padding: "14px 16px" }}>
        <div className="panel-header" style={{ marginBottom: 11 }}>
          <h3 className="panel-title">
            <Sparkles size={15} color="var(--c9-cyan)" />
            Game {currentGameNumber} · {fearlessMode.toUpperCase()} FEARLESS
            <span className="conf-pill mono">{simResult.total_locked_count} LOCKED</span>
          </h3>
          <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
            <button
              className={`btn btn-sm ${timerRunning ? "btn-gold" : ""}`}
              onClick={handleToggleTimer}
              disabled={activeStep >= 20}
            >
              {timerRunning ? <Pause size={12} /> : <Play size={12} />}
              {timerRunning ? "Pause 30s Clock" : "Start 30s Clock"}
            </button>
            <button className="btn btn-sm" onClick={onUndoStage} disabled={activeStep === 0}>
              <RotateCcw size={12} />
              Undo
            </button>
            <button className="btn btn-sm" onClick={onClearStage}>
              Clear
            </button>
            {onOpenPoolMatrix && (
              <button className="btn btn-sm" onClick={onOpenPoolMatrix}>
                <Shield size={12} />
                Open Pool Matrix
              </button>
            )}
          </div>
        </div>

        <div className="stage-grid">
          {/* BLUE SIDE */}
          <div className="stage-side blue">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 9 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span className="team-crest blue">{blueTeamId}</span>
                <div>
                  <div style={{ fontSize: 13, fontWeight: 800, color: "#bfdbfe" }}>
                    {blueTeamLabel}
                  </div>
                  <div style={{ fontSize: 9.5, color: "var(--text-muted)" }}>
                    BLUE · {mySide === "BLUE" ? "YOU" : "OPP"}
                  </div>
                </div>
              </div>
              <span className="conf-pill mono">BANS</span>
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
                    {champ ? <ChampAvatar name={champ} size={34} banned /> : `B${idx + 1}`}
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
                        gap: 8,
                        width: "100%",
                        justifyContent: "space-between",
                      }}
                    >
                      {pick ? (
                        <>
                          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                            <ChampAvatar name={pick.champion} size={28} />
                            <div>
                              <div style={{ fontSize: 12.5, fontWeight: 700 }}>{pick.champion}</div>
                              <div style={{ fontSize: 9.5, color: "#93c5fd" }}>
                                {pick.role || "FLEX"} #{idx + 1}
                              </div>
                            </div>
                          </div>
                          <span className="role-tag">
                            <RoleIcon role={slotRole} size={11} />
                            {slotRole}
                          </span>
                        </>
                      ) : (
                        <>
                          <span style={{ fontSize: 11.5, color: "var(--text-muted)", fontWeight: 600 }}>
                            {isNextPick ? "ACTIVE PICK" : `Pick ${idx + 1}`}
                          </span>
                          <span style={{ color: "var(--text-muted)", opacity: 0.45 }}>
                            <RoleIcon role={slotRole} size={13} />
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
                  marginBottom: 8,
                  gap: 10,
                }}
              >
                <div>
                  <div style={{ fontSize: 10, color: "var(--c9-cyan)", fontWeight: 800, letterSpacing: "0.06em" }}>
                    {advice
                      ? `${advice.phase.toUpperCase()} · ${Math.min(20, activeStep + 1)}/20`
                      : "STAGE"}
                  </div>
                  <div style={{ fontSize: 14.5, fontWeight: 800, marginTop: 2 }}>
                    {advice?.label || "Draft Ready"}
                  </div>
                </div>

                <div
                  className={`timer-ring-wrap ${urgentClock ? "urgent" : ""}`}
                  data-testid="stage-timer"
                >
                  <svg
                    width="54"
                    height="54"
                    viewBox="0 0 54 54"
                    style={{ position: "absolute", inset: 0, transform: "rotate(-90deg)" }}
                  >
                    <circle
                      cx="27"
                      cy="27"
                      r={radius}
                      fill="rgba(5, 7, 12, 0.85)"
                      stroke="rgba(255,255,255,0.1)"
                      strokeWidth="3.5"
                    />
                    <circle
                      cx="27"
                      cy="27"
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

              <div className="bar-track" style={{ marginBottom: 10, height: 4 }}>
                <div className="bar-fill" style={{ width: `${(activeStep / 20) * 100}%` }} />
              </div>

              {advice?.fallback_note && (
                <div className="alert-banner warn" style={{ fontSize: 11, padding: "6px 9px" }}>
                  {advice.fallback_note}
                </div>
              )}

              {/* Clean, Scannable Telemetry Recommendations (No prose clutter!) */}
              {advice?.recommendations.slice(0, 4).map((rec, i) => {
                const isOpen = expandedRecIdx === i;
                return (
                  <div key={`${rec.champion}-${rec.target_role}-${i}`} className="rec-item">
                    <div className="rec-top">
                      <div style={{ display: "flex", alignItems: "center", gap: 7, flexWrap: "wrap" }}>
                        <ChampAvatar name={rec.champion} ddragon={rec.ddragon} size={26} />
                        <div>
                          <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                            <strong style={{ fontSize: 12.5 }}>{rec.champion}</strong>
                            <span className="role-tag">
                              <RoleIcon role={rec.target_role} size={10} />
                              {rec.target_role}
                            </span>
                            <span className="conf-pill">{rec.confidence}</span>
                          </div>
                          <div style={{ fontSize: 11, color: "var(--text-secondary)", marginTop: 2 }}>
                            {advice?.action === "BAN"
                              ? `Removes ${rec.comfort_share_removed_pct}% of ${rec.target_player}'s pool`
                              : `Strong ${rec.target_role} pick for ${rec.target_player}`}{" "}
                            <span className="mono" style={{ color: "var(--text-muted)" }}>
                              ({rec.sample_size}G · {rec.smoothed_win_rate}% WR)
                            </span>
                          </div>
                        </div>
                      </div>
                      <div style={{ display: "flex", gap: 5 }}>
                        <button
                          className="btn btn-sm"
                          onClick={() => setExpandedRecIdx(isOpen ? null : i)}
                          title="Inspect evidence & alternatives"
                        >
                          Why?
                        </button>
                        <button
                          className={`btn btn-sm ${advice.action === "BAN" ? "btn-gold" : "btn-primary"}`}
                          onClick={() => onExecuteStageAction(rec.champion, rec.target_role)}
                        >
                          {advice.action === "BAN" ? "Execute Ban" : "Lock Pick"}
                        </button>
                      </div>
                    </div>
                    {isOpen && (
                      <div
                        style={{
                          marginTop: 6,
                          paddingTop: 6,
                          borderTop: "1px solid var(--border)",
                          fontSize: 11,
                          color: "var(--text-secondary)",
                          lineHeight: 1.45,
                        }}
                      >
                        <div>{rec.reason}</div>
                        <div>
                          <strong>Evidence:</strong> {rec.evidence_summary}
                        </div>
                        <div>
                          <strong>Impact:</strong> {rec.pool_impact}
                          {rec.alternatives.length > 0 && ` · Alts: ${rec.alternatives.join(", ")}`}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}

              {(!advice || advice.recommendations.length === 0) && (
                <div style={{ fontSize: 12, color: "var(--text-secondary)", padding: "8px 0" }}>
                  {activeStep >= 20
                    ? "Draft complete (20/20)."
                    : "No recommendations available for this turn."}
                </div>
              )}
            </div>

            <div
              style={{
                borderTop: "1px solid var(--border)",
                paddingTop: 7,
                marginTop: 6,
                fontSize: 10,
                color: "var(--text-muted)",
                display: "flex",
                justifyContent: "space-between",
              }}
            >
              <span>Heuristic scores ≠ win probability</span>
              <span>0s: Auto-{advice?.action === "BAN" ? "Ban" : "Pick"} #1</span>
            </div>
          </div>

          {/* RED SIDE */}
          <div className="stage-side red">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 9 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span className="team-crest red">{redTeamId}</span>
                <div>
                  <div style={{ fontSize: 13, fontWeight: 800, color: "#fecdd3" }}>
                    {redTeamLabel}
                  </div>
                  <div style={{ fontSize: 9.5, color: "var(--text-muted)" }}>
                    RED · {mySide === "RED" ? "YOU" : "OPP"}
                  </div>
                </div>
              </div>
              <span className="conf-pill mono">BANS</span>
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
                    {champ ? <ChampAvatar name={champ} size={34} banned /> : `R${idx + 1}`}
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
                        gap: 8,
                        width: "100%",
                        justifyContent: "space-between",
                      }}
                    >
                      {pick ? (
                        <>
                          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                            <ChampAvatar name={pick.champion} size={28} />
                            <div>
                              <div style={{ fontSize: 12.5, fontWeight: 700 }}>{pick.champion}</div>
                              <div style={{ fontSize: 9.5, color: "#fda4af" }}>
                                {pick.role || "FLEX"} #{idx + 1}
                              </div>
                            </div>
                          </div>
                          <span className="role-tag">
                            <RoleIcon role={slotRole} size={11} />
                            {slotRole}
                          </span>
                        </>
                      ) : (
                        <>
                          <span style={{ fontSize: 11.5, color: "var(--text-muted)", fontWeight: 600 }}>
                            {isNextPick ? "ACTIVE PICK" : `Pick ${idx + 1}`}
                          </span>
                          <span style={{ color: "var(--text-muted)", opacity: 0.45 }}>
                            <RoleIcon role={slotRole} size={13} />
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
