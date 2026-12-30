import React, { useState } from "react";
import { Ban, CheckCircle2, Lock, Shield, Users, Zap } from "lucide-react";
import { FearlessSimulationResponse, Role } from "../types";
import { ChampAvatar } from "./ChampAvatar";
import { RoleIcon } from "./RoleIcon";
import { formatTeamTag } from "../utils/teamTag";

interface PoolMatrixViewProps {
  simResult: FearlessSimulationResponse | null;
  myTeamId: string;
  activeStep: number;
  onExecuteStageAction: (champion: string, role?: Role) => void;
}

export const PoolMatrixView: React.FC<PoolMatrixViewProps> = ({
  simResult,
  myTeamId,
  activeStep,
  onExecuteStageAction,
}) => {
  const [searchTerm, setSearchTerm] = useState("");
  const [roleFilter, setRoleFilter] = useState<Role | "ALL">("ALL");

  if (!simResult) {
    return (
      <div className="panel">
        <p style={{ color: "var(--text-secondary)", margin: 0 }}>
          No matchup pool data available in this data mode.
        </p>
      </div>
    );
  }

  const advice = simResult.draft_step_advice;

  return (
    <div className="grid-2">
      {/* Left: Opponent Role Depletion Matrix */}
      <div className="panel">
        <div className="panel-header">
            <h3 className="panel-title">
            <Shield size={15} color="var(--crimson)" />
            Opponent Pool Depletion: {simResult.opponent_team_name}
          </h3>
          <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <input
              type="text"
              placeholder="Search champion..."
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
                  <span className="role-tag">
                    <RoleIcon role={pool.role} size={11} />
                    {pool.role}
                  </span>
                  <strong>{pool.player_name}</strong>
                  <span className="mono" style={{ fontSize: 11, color: "var(--text-secondary)" }}>
                    {pool.remaining_champions}/{pool.total_unique_champions} Left ·{" "}
                    {pool.remaining_comfort_champions} Comfort · {pool.total_games_analyzed}G
                  </span>
                </div>
                <span className={`risk-badge ${pool.depletion_risk}`}>
                  {pool.depletion_risk} ({pool.pool_survival_pct}%)
                </span>
              </div>

              <div className="bar-track" style={{ marginBottom: 9, height: 4 }}>
                <div
                  className="bar-fill"
                  style={{
                    width: `${pool.pool_survival_pct}%`,
                    background:
                      pool.depletion_risk === "CRITICAL"
                        ? "#f43f5e"
                        : pool.depletion_risk === "WARNING"
                          ? "#eab308"
                          : pool.depletion_risk === "HEALTHY"
                            ? "#10b981"
                            : "#64748b",
                  }}
                />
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
                          : c.status === "PICKED"
                            ? "is-picked"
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
                        <div
                          style={{
                            fontSize: 10.5,
                            color: "var(--text-muted)",
                            display: "inline-flex",
                            alignItems: "center",
                            gap: 4,
                          }}
                        >
                          {c.status === "LOCKED_FEARLESS" ? (
                            <>
                              <Lock size={10} color="#fca5a5" />
                              <span>LOCKED G{c.locked_in_game}</span>
                            </>
                          ) : c.status !== "AVAILABLE" ? (
                            c.status
                          ) : (
                            c.traits.slice(0, 2).join(" / ")
                          )}
                        </div>
                      </div>
                    </div>
                    <div className="mono" style={{ color: "var(--text-secondary)" }}>
                      {c.games}G · {c.raw_win_rate}%
                    </div>
                    <div className="mono" style={{ color: "var(--text-secondary)" }}>
                      {c.avg_kda} KDA
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                      <div className="bar-track">
                        <div className="bar-fill" style={{ width: `${c.comfort_score}%` }} />
                      </div>
                      <span className="mono" style={{ minWidth: 30, textAlign: "right" }}>
                        {c.comfort_score}
                      </span>
                    </div>
                    <button
                      className="btn btn-sm"
                      disabled={c.status !== "AVAILABLE" || activeStep >= 20}
                      onClick={() => onExecuteStageAction(c.champion, pool.role)}
                    >
                      {advice?.action === "BAN" ? "Ban" : "Pick"}
                    </button>
                  </div>
                ))}
            </div>
          ))}
      </div>

      {/* Right: Compact Ban Targets, Duos & Flex Denials */}
      <div>
        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <Zap size={15} color="var(--gold)" />
              Pinch Bans
            </h3>
            <span className="basis-pill">HEURISTIC</span>
          </div>
          {simResult.ban_recommendations.map((rec, idx) => (
            <div key={`${rec.target_role}-${rec.champion}`} className="rec-item" title={rec.reason}>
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
                  <Ban size={11} />
                  Ban
                </button>
              </div>
              <div className="mono" style={{ fontSize: 10.5, color: "var(--text-secondary)", marginTop: 4 }}>
                {rec.sample_size}G · {rec.comfort_share_removed_pct}% pool share ·{" "}
                {rec.target_player}
              </div>
            </div>
          ))}
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <Users size={15} color="var(--c9-cyan)" />
              Duo Synergies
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
              <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
                <ChampAvatar name={d.champ_a} size={22} />
                <ChampAvatar name={d.champ_b} size={22} />
                <div>
                  <strong>
                    {d.champ_a} + {d.champ_b}
                  </strong>
                  <div style={{ fontSize: 10, color: "var(--text-muted)" }}>
                    {d.pair_type} · {d.player_a} &amp; {d.player_b}
                  </div>
                </div>
              </div>
              <div style={{ textAlign: "right" }} className="mono">
                <div>
                  {d.games}G · {d.win_rate_pct}%
                </div>
                <div
                  style={{
                    fontSize: 10,
                    color: d.available_now ? "var(--emerald)" : "var(--gold)",
                  }}
                >
                  {d.available_now ? "OPEN" : "LOCKED"}
                </div>
              </div>
            </div>
          ))}
        </div>

        <div className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <CheckCircle2 size={15} color="var(--emerald)" />
              Flex Denials ({formatTeamTag(myTeamId, simResult.my_team_name)})
            </h3>
          </div>
          {simResult.pick_denial_recommendations.map((rec) => (
            <div key={`deny-${rec.champion}-${rec.target_role}`} className="rec-item" title={rec.reason}>
              <div className="rec-top">
                <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
                  <ChampAvatar name={rec.champion} ddragon={rec.ddragon} size={22} />
                  <strong style={{ color: "var(--c9-cyan)" }}>{rec.champion}</strong>
                  <span className="conf-pill">{rec.confidence}</span>
                </div>
                <button
                  className="btn btn-sm btn-primary"
                  disabled={advice?.action !== "PICK" || activeStep >= 20}
                  onClick={() => onExecuteStageAction(rec.champion, rec.target_role)}
                >
                  Pick
                </button>
              </div>
              <div className="mono" style={{ fontSize: 10.5, color: "var(--text-secondary)", marginTop: 3 }}>
                Denies {rec.target_player} ({rec.target_role}) · {rec.sample_size}G
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
