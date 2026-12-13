import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Database,
  Download,
  FileText,
  Radar,
  RotateCcw,
  Swords,
} from "lucide-react";
import { api } from "./api";
import { DraftWarRoom } from "./components/DraftWarRoom";
import { GridHubView } from "./components/GridHubView";
import { MacroView } from "./components/MacroView";
import { ScoutingDossierView } from "./components/ScoutingDossierView";
import {
  DraftPick,
  FearlessMode,
  FearlessSimulationRequest,
  FearlessSimulationResponse,
  GameDraft,
  MacroFingerprintResponse,
  ParsedSeries,
  Role,
  ScoutingDossierResponse,
  SeriesFormat,
  Side,
  TeamSummary,
} from "./types";

type ActiveTab = "fearless" | "dossier" | "macro" | "grid";

const COMPETITIVE_STEP_META: Array<{ action: "BAN" | "PICK"; side: Side }> = [
  { action: "BAN", side: "BLUE" },
  { action: "BAN", side: "RED" },
  { action: "BAN", side: "BLUE" },
  { action: "BAN", side: "RED" },
  { action: "BAN", side: "BLUE" },
  { action: "BAN", side: "RED" },
  { action: "PICK", side: "BLUE" },
  { action: "PICK", side: "RED" },
  { action: "PICK", side: "RED" },
  { action: "PICK", side: "BLUE" },
  { action: "PICK", side: "BLUE" },
  { action: "PICK", side: "RED" },
  { action: "BAN", side: "RED" },
  { action: "BAN", side: "BLUE" },
  { action: "BAN", side: "RED" },
  { action: "BAN", side: "BLUE" },
  { action: "PICK", side: "RED" },
  { action: "PICK", side: "BLUE" },
  { action: "PICK", side: "BLUE" },
  { action: "PICK", side: "RED" },
];

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<ActiveTab>("fearless");
  const [teams, setTeams] = useState<TeamSummary[]>([]);
  const [seriesList, setSeriesList] = useState<ParsedSeries[]>([]);

  const [myTeamId, setMyTeamId] = useState<string>("C9");
  const [oppTeamId, setOppTeamId] = useState<string>("TL");
  const [seriesFormat, setSeriesFormat] = useState<SeriesFormat>("Bo5");
  const [fearlessMode, setFearlessMode] = useState<FearlessMode>("hard");
  const [currentGameNumber, setCurrentGameNumber] = useState<number>(3);
  const [mySide, setMySide] = useState<Side>("BLUE");

  const [priorGames, setPriorGames] = useState<GameDraft[]>([]);
  const [currentBans, setCurrentBans] = useState<string[]>([]);
  const [currentBluePicks, setCurrentBluePicks] = useState<DraftPick[]>([]);
  const [currentRedPicks, setCurrentRedPicks] = useState<DraftPick[]>([]);
  const [stageHistory, setStageHistory] = useState<Array<{ action: "BAN" | "PICK"; side: Side; champion: string }>>([]);

  const [simResult, setSimResult] = useState<FearlessSimulationResponse | null>(null);
  const [dossier, setDossier] = useState<ScoutingDossierResponse | null>(null);
  const [myMacro, setMyMacro] = useState<MacroFingerprintResponse | null>(null);
  const [oppMacro, setOppMacro] = useState<MacroFingerprintResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadInitialData = useCallback(async () => {
    try {
      const [tList, sList] = await Promise.all([api.listTeams(), api.listSeries()]);
      setTeams(tList);
      setSeriesList(sList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect to FearlessEdge API");
    }
  }, []);

  useEffect(() => {
    void loadInitialData();
  }, [loadInitialData]);

  const clearCurrentGameDraft = useCallback(() => {
    setCurrentBans([]);
    setCurrentBluePicks([]);
    setCurrentRedPicks([]);
    setStageHistory([]);
  }, []);

  const autoSeedPriorGames = useCallback(
    (myId: string, oppId: string, allSeries: ParsedSeries[]) => {
      const match =
        allSeries.find(
          (s) =>
            (s.blue_team_id === myId && s.red_team_id === oppId) ||
            (s.blue_team_id === oppId && s.red_team_id === myId)
        ) || allSeries[0];

      if (match) {
        setPriorGames(match.games);
        setCurrentGameNumber(Math.min(5, Math.max(3, Math.min(4, match.games.length))));
      } else {
        setPriorGames([]);
      }
      clearCurrentGameDraft();
    },
    [clearCurrentGameDraft]
  );

  useEffect(() => {
    if (seriesList.length > 0 && priorGames.length === 0) {
      autoSeedPriorGames(myTeamId, oppTeamId, seriesList);
    }
  }, [seriesList, myTeamId, oppTeamId, priorGames.length, autoSeedPriorGames]);

  const activeStep = stageHistory.length;

  const simPayload: FearlessSimulationRequest = useMemo(
    () => ({
      my_team_id: myTeamId,
      opponent_team_id: oppTeamId,
      series_format: seriesFormat,
      fearless_mode: fearlessMode,
      current_game_number: currentGameNumber,
      my_side_current_game: mySide,
      prior_games: priorGames.filter((g) => g.game_number < currentGameNumber),
      current_bans: currentBans,
      current_blue_picks: currentBluePicks,
      current_red_picks: currentRedPicks,
      active_draft_step: Math.min(20, activeStep),
    }),
    [
      myTeamId,
      oppTeamId,
      seriesFormat,
      fearlessMode,
      currentGameNumber,
      mySide,
      priorGames,
      currentBans,
      currentBluePicks,
      currentRedPicks,
      activeStep,
    ]
  );

  useEffect(() => {
    if (!myTeamId || !oppTeamId || myTeamId === oppTeamId) return;
    let cancelled = false;
    Promise.all([api.simulateFearless(simPayload), api.getDossier(simPayload)])
      .then(([simRes, dosRes]) => {
        if (!cancelled) {
          setSimResult(simRes);
          setDossier(dosRes);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Simulation failed");
      });
    return () => {
      cancelled = true;
    };
  }, [simPayload, myTeamId, oppTeamId]);

  useEffect(() => {
    if (!myTeamId || !oppTeamId || myTeamId === oppTeamId) return;
    let cancelled = false;
    Promise.all([api.getMacro(myTeamId), api.getMacro(oppTeamId)])
      .then(([m1, m2]) => {
        if (!cancelled) {
          setMyMacro(m1);
          setOppMacro(m2);
        }
      })
      .catch(() => {
        // ignore transient macro error
      });
    return () => {
      cancelled = true;
    };
  }, [myTeamId, oppTeamId]);

  const handleToggleBan = (champ: string) => {
    setCurrentBans((prev) =>
      prev.some((b) => b.toLowerCase() === champ.toLowerCase())
        ? prev.filter((b) => b.toLowerCase() !== champ.toLowerCase())
        : [...prev, champ]
    );
  };

  const handleQuickPick = (champ: string, role: Role, forMyTeam: boolean) => {
    const targetSide: Side = forMyTeam ? mySide : mySide === "BLUE" ? "RED" : "BLUE";
    const pick: DraftPick = { champion: champ, role, side: targetSide };
    if (targetSide === "BLUE") {
      setCurrentBluePicks((prev) =>
        prev.some((p) => p.champion.toLowerCase() === champ.toLowerCase())
          ? prev.filter((p) => p.champion.toLowerCase() !== champ.toLowerCase())
          : [...prev, pick]
      );
    } else {
      setCurrentRedPicks((prev) =>
        prev.some((p) => p.champion.toLowerCase() === champ.toLowerCase())
          ? prev.filter((p) => p.champion.toLowerCase() !== champ.toLowerCase())
          : [...prev, pick]
      );
    }
  };

  const handleExecuteStageAction = (champion: string, role?: Role) => {
    if (activeStep >= COMPETITIVE_STEP_META.length) return;
    const stepMeta = COMPETITIVE_STEP_META[activeStep];
    if (stepMeta.action === "BAN") {
      setCurrentBans((prev) =>
        prev.some((b) => b.toLowerCase() === champion.toLowerCase()) ? prev : [...prev, champion]
      );
    } else {
      const pick: DraftPick = { champion, role: role || null, side: stepMeta.side };
      if (stepMeta.side === "BLUE") {
        setCurrentBluePicks((prev) => [...prev, pick]);
      } else {
        setCurrentRedPicks((prev) => [...prev, pick]);
      }
    }
    setStageHistory((prev) => [...prev, { ...stepMeta, champion }]);
  };

  const handleUndoStage = () => {
    if (stageHistory.length === 0) return;
    const last = stageHistory[stageHistory.length - 1];
    if (last.action === "BAN") {
      setCurrentBans((prev) => prev.filter((b) => b.toLowerCase() !== last.champion.toLowerCase()));
    } else if (last.side === "BLUE") {
      setCurrentBluePicks((prev) => prev.slice(0, -1));
    } else {
      setCurrentRedPicks((prev) => prev.slice(0, -1));
    }
    setStageHistory((prev) => prev.slice(0, -1));
  };

  const handleExportBrief = async () => {
    try {
      const report = await api.exportReport(simPayload);
      const blob = new Blob([JSON.stringify(report, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `fearlessedge-${myTeamId}-vs-${oppTeamId}-G${currentGameNumber}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    }
  };

  const handleLoadSeriesIntoSimulator = (s: ParsedSeries) => {
    setMyTeamId(s.blue_team_id);
    setOppTeamId(s.red_team_id);
    setSeriesFormat(s.format);
    setPriorGames(s.games);
    setCurrentGameNumber(Math.min(5, Math.max(2, s.games.length)));
    clearCurrentGameDraft();
    setActiveTab("fearless");
  };

  const maxGames = seriesFormat === "Bo3" ? 3 : 5;
  const visiblePriorGames = priorGames.filter((g) => g.game_number < currentGameNumber);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">FE</div>
          <div>
            <div className="brand-title">
              FearlessEdge
              <span className="badge-zero">0 AI CREDITS · GRID TELEMETRY ENGINE</span>
            </div>
            <div className="brand-sub">
              Cloud9 × JetBrains Hackathon · 20-Step Fearless Draft War Room &amp; Early Macro Scouting
            </div>
          </div>
        </div>

        <nav className="nav-tabs">
          <button
            className={`nav-tab ${activeTab === "fearless" ? "active" : ""}`}
            onClick={() => setActiveTab("fearless")}
          >
            <Swords size={15} />
            Live Draft War Room
          </button>
          <button
            className={`nav-tab ${activeTab === "dossier" ? "active" : ""}`}
            onClick={() => setActiveTab("dossier")}
          >
            <FileText size={15} />
            Scouting Dossier &amp; G1–G5
          </button>
          <button
            className={`nav-tab ${activeTab === "macro" ? "active" : ""}`}
            onClick={() => setActiveTab("macro")}
          >
            <Radar size={15} />
            Macro Fingerprint (0–15m)
          </button>
          <button
            className={`nav-tab ${activeTab === "grid" ? "active" : ""}`}
            onClick={() => setActiveTab("grid")}
          >
            <Database size={15} />
            GRID API &amp; JSONL ({seriesList.length})
          </button>
        </nav>
      </header>

      <section className="controls-bar">
        <div className="field">
          <label>My Team</label>
          <select
            value={myTeamId}
            onChange={(e) => {
              const next = e.target.value;
              const nextOpp = next === oppTeamId ? myTeamId : oppTeamId;
              if (next === oppTeamId) setOppTeamId(myTeamId);
              setMyTeamId(next);
              autoSeedPriorGames(next, nextOpp, seriesList);
            }}
          >
            {teams.map((t) => (
              <option key={t.team_id} value={t.team_id}>
                {t.team_name} ({t.region})
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label>Opponent Team</label>
          <select
            value={oppTeamId}
            onChange={(e) => {
              const next = e.target.value;
              const nextMy = next === myTeamId ? oppTeamId : myTeamId;
              if (next === myTeamId) setMyTeamId(oppTeamId);
              setOppTeamId(next);
              autoSeedPriorGames(nextMy, next, seriesList);
            }}
          >
            {teams.map((t) => (
              <option key={t.team_id} value={t.team_id}>
                {t.team_name} ({t.region})
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label>Series Format &amp; Game</label>
          <div style={{ display: "flex", gap: 6 }}>
            <select
              value={seriesFormat}
              onChange={(e) => {
                const fmt = e.target.value as SeriesFormat;
                setSeriesFormat(fmt);
                if (fmt === "Bo3" && currentGameNumber > 3) setCurrentGameNumber(3);
              }}
            >
              <option value="Bo5">Bo5</option>
              <option value="Bo3">Bo3</option>
            </select>
            <select
              value={currentGameNumber}
              onChange={(e) => setCurrentGameNumber(Number(e.target.value))}
            >
              {Array.from({ length: maxGames }, (_, i) => i + 1).map((g) => (
                <option key={g} value={g}>
                  Game {g}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="field">
          <label>Fearless Rule &amp; Side</label>
          <div style={{ display: "flex", gap: 6 }}>
            <select
              value={fearlessMode}
              onChange={(e) => setFearlessMode(e.target.value as FearlessMode)}
            >
              <option value="hard">Hard Fearless (Mutual)</option>
              <option value="soft">Soft Fearless (Team)</option>
            </select>
            <select value={mySide} onChange={(e) => setMySide(e.target.value as Side)}>
              <option value="BLUE">Blue Side</option>
              <option value="RED">Red Side</option>
            </select>
          </div>
        </div>

        <div className="field" style={{ display: "flex", alignItems: "flex-end", gap: 8 }}>
          <button
            className="btn"
            style={{ flex: 1 }}
            onClick={() => autoSeedPriorGames(myTeamId, oppTeamId, seriesList)}
          >
            <RotateCcw size={14} />
            Reset
          </button>
          <button className="btn btn-primary" style={{ flex: 1.2 }} onClick={handleExportBrief}>
            <Download size={14} />
            JSON
          </button>
        </div>
      </section>

      {error && <div className="alert-banner">{error}</div>}

      {activeTab === "fearless" && simResult && (
        <DraftWarRoom
          simResult={simResult}
          myTeamId={myTeamId}
          mySide={mySide}
          fearlessMode={fearlessMode}
          currentGameNumber={currentGameNumber}
          visiblePriorGames={visiblePriorGames}
          currentBans={currentBans}
          currentBluePicks={currentBluePicks}
          currentRedPicks={currentRedPicks}
          activeStep={activeStep}
          onExecuteStageAction={handleExecuteStageAction}
          onToggleBan={handleToggleBan}
          onQuickPick={handleQuickPick}
          onUndoStage={handleUndoStage}
          onClearStage={clearCurrentGameDraft}
        />
      )}

      {activeTab === "dossier" && <ScoutingDossierView dossier={dossier} />}

      {activeTab === "macro" && <MacroView myMacro={myMacro} oppMacro={oppMacro} />}

      {activeTab === "grid" && (
        <GridHubView
          seriesList={seriesList}
          onDataUpdated={loadInitialData}
          onLoadSeriesIntoSimulator={handleLoadSeriesIntoSimulator}
        />
      )}
    </div>
  );
};

export default App;
