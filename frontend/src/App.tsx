import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CloudDownload,
  Database,
  Download,
  FileText,
  FlaskConical,
  Lock,
  Menu,
  Radar,
  Radio,
  RotateCcw,
  Shield,
  SlidersHorizontal,
  Swords,
  X,
} from "lucide-react";
import { api } from "./api";
import { BrandLogo } from "./components/BrandLogo";
import { ChampAvatar } from "./components/ChampAvatar";
import { DraftWarRoom } from "./components/DraftWarRoom";
import { GridHubView } from "./components/GridHubView";
import { HowToUseView } from "./components/HowToUseView";
import { MacroView } from "./components/MacroView";
import { PoolMatrixView } from "./components/PoolMatrixView";
import { ScoutingDossierView } from "./components/ScoutingDossierView";
import {
  DataMode,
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
import { COMPETITIVE_DRAFT_ORDER, validateNextDraftAction } from "./utils/draftRules";

type ActiveTab = "fearless" | "pools" | "dossier" | "macro" | "grid" | "guide";

const LIVE_CACHE_KEY = "fearlessedge_live_series_v1";
const MAX_CACHED_LIVE_SERIES = 8;

function readCachedLiveSeries(): ParsedSeries[] {
  try {
    const raw = sessionStorage.getItem(LIVE_CACHE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as ParsedSeries[]).slice(0, MAX_CACHED_LIVE_SERIES) : [];
  } catch {
    return [];
  }
}

function writeCachedLiveSeries(list: ParsedSeries[]): boolean {
  const capped = list.slice(0, MAX_CACHED_LIVE_SERIES);
  try {
    sessionStorage.setItem(LIVE_CACHE_KEY, JSON.stringify(capped));
    return true;
  } catch {
    // Retry once without cached raw preview lines before surfacing quota warning
    try {
      const compact = capped.map((s) => ({ ...s, raw_preview_lines: [] }));
      sessionStorage.setItem(LIVE_CACHE_KEY, JSON.stringify(compact));
      return true;
    } catch {
      return false;
    }
  }
}

export const App: React.FC = () => {
  const [dataMode, setDataMode] = useState<DataMode>("demo");
  const [activeTab, setActiveTab] = useState<ActiveTab>("fearless");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Left Collapsible Drawers ("solda açılır pencereler")
  const [drawerMatchupOpen, setDrawerMatchupOpen] = useState(true);
  const [drawerGraveyardOpen, setDrawerGraveyardOpen] = useState(false);
  const [drawerAlertsOpen, setDrawerAlertsOpen] = useState(false);

  const [teams, setTeams] = useState<TeamSummary[]>([]);
  const [seriesList, setSeriesList] = useState<ParsedSeries[]>([]);
  const [liveSeriesCache, setLiveSeriesCache] = useState<ParsedSeries[]>(() => readCachedLiveSeries());
  const liveSeriesRef = useRef<ParsedSeries[]>(liveSeriesCache);
  liveSeriesRef.current = liveSeriesCache;
  // Monotonic token so slow DEMO/LIVE responses can never overwrite the active data mode.
  const loadRequestSeqRef = useRef(0);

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
  const [stageHistory, setStageHistory] = useState<
    Array<{ action: "BAN" | "PICK"; side: Side; champion: string }>
  >([]);

  const [simResult, setSimResult] = useState<FearlessSimulationResponse | null>(null);
  const [dossier, setDossier] = useState<ScoutingDossierResponse | null>(null);
  const [myMacro, setMyMacro] = useState<MacroFingerprintResponse | null>(null);
  const [oppMacro, setOppMacro] = useState<MacroFingerprintResponse | null>(null);
  const [stageNotice, setStageNotice] = useState<string | null>(null);
  const [cacheNotice, setCacheNotice] = useState<string | null>(null);
  const [loadingStarter, setLoadingStarter] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const clearCurrentGameDraft = useCallback(() => {
    setCurrentBans([]);
    setCurrentBluePicks([]);
    setCurrentRedPicks([]);
    setStageHistory([]);
    setStageNotice(null);
  }, []);

  const autoSeedPriorGames = useCallback(
    (myId: string, oppId: string, allSeries: ParsedSeries[]) => {
      const match = allSeries.find(
        (s) =>
          (s.blue_team_id === myId && s.red_team_id === oppId) ||
          (s.blue_team_id === oppId && s.red_team_id === myId)
      );

      clearCurrentGameDraft();
      if (match) {
        setSeriesFormat(match.format);
        setPriorGames(match.games);
        setCurrentGameNumber(Math.min(5, Math.max(1, match.games.length)));
      } else {
        setPriorGames([]);
        setCurrentGameNumber(1);
        if (allSeries.length > 0 && myId && oppId) {
          setStageNotice(
            `No direct head-to-head series for ${myId} vs ${oppId}: starting clean at Game 1 (use Load Sim in GRID & JSONL to seed any series).`
          );
        }
      }
    },
    [clearCurrentGameDraft]
  );

  const loadModeData = useCallback(
    async (targetMode: DataMode, overrideLiveCache?: ParsedSeries[]) => {
      const requestSeq = ++loadRequestSeqRef.current;
      const isStale = () => loadRequestSeqRef.current !== requestSeq;
      setSimResult(null);
      setDossier(null);
      setMyMacro(null);
      setOppMacro(null);
      try {
        const activeCache = overrideLiveCache ?? liveSeriesRef.current;
        let tList: TeamSummary[] = [];
        let sList: ParsedSeries[] = [];
        if (targetMode === "live") {
          if (activeCache.length > 0) {
            const hydrated = await api.hydrateLive(activeCache);
            const rawById = new Map(
              activeCache.map((s) => [s.series_id, s.raw_preview_lines || []])
            );
            tList = hydrated.teams;
            sList = hydrated.series.map((s) => ({
              ...s,
              raw_preview_lines:
                s.raw_preview_lines && s.raw_preview_lines.length > 0
                  ? s.raw_preview_lines
                  : rawById.get(s.series_id) ?? [],
            }));
          }
        } else {
          [tList, sList] = await Promise.all([
            api.listTeams(targetMode),
            api.listSeries(targetMode),
          ]);
        }
        if (isStale()) return;
        setTeams(tList);
        setSeriesList(sList);
        setError(null);

        if (tList.length >= 2) {
          const hasCurrentPair =
            tList.some((t) => t.team_id === myTeamId) &&
            tList.some((t) => t.team_id === oppTeamId) &&
            myTeamId !== oppTeamId;
          const leadSeries = sList[0];
          const nextMy = hasCurrentPair ? myTeamId : leadSeries?.blue_team_id || tList[0].team_id;
          const nextOpp = hasCurrentPair ? oppTeamId : leadSeries?.red_team_id || tList[1].team_id;
          setMyTeamId(nextMy);
          setOppTeamId(nextOpp);
          autoSeedPriorGames(nextMy, nextOpp, sList);
        } else {
          setPriorGames([]);
          setCurrentGameNumber(1);
          clearCurrentGameDraft();
        }
      } catch (err) {
        if (isStale()) return;
        // Clear previous mode teams/series so Demo teams never linger in failed LIVE state
        setTeams([]);
        setSeriesList([]);
        setPriorGames([]);
        setCurrentGameNumber(1);
        clearCurrentGameDraft();
        setError(err instanceof Error ? err.message : "Failed to load FearlessEdge dataset");
      }
    },
    [myTeamId, oppTeamId, autoSeedPriorGames, clearCurrentGameDraft]
  );

  useEffect(() => {
    void loadModeData(dataMode);
    // Invalidate any in-flight mode load on unmount or mode change.
    return () => {
      loadRequestSeqRef.current += 1;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dataMode]);

  const activeStep = stageHistory.length;

  const simPayload: FearlessSimulationRequest = useMemo(
    () => ({
      data_mode: dataMode,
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
      live_series: dataMode === "live" ? liveSeriesCache : undefined,
    }),
    [
      dataMode,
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
      liveSeriesCache,
    ]
  );

  useEffect(() => {
    if (teams.length < 2 || !myTeamId || !oppTeamId || myTeamId === oppTeamId) return;
    if (!teams.every((t) => t.data_mode === dataMode)) return;
    if (dataMode === "live" && liveSeriesCache.length === 0) return;
    const validTeams =
      teams.some((t) => t.team_id === myTeamId) &&
      teams.some((t) => t.team_id === oppTeamId);
    if (!validTeams) return;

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
  }, [simPayload, teams, myTeamId, oppTeamId, dataMode, liveSeriesCache.length]);

  useEffect(() => {
    if (teams.length < 2 || !myTeamId || !oppTeamId || myTeamId === oppTeamId) return;
    if (!teams.every((t) => t.data_mode === dataMode)) return;
    if (dataMode === "live" && liveSeriesCache.length === 0) return;
    const validTeams =
      teams.some((t) => t.team_id === myTeamId) &&
      teams.some((t) => t.team_id === oppTeamId);
    if (!validTeams) return;

    let cancelled = false;
    Promise.all([
      api.getMacro(myTeamId, dataMode, liveSeriesCache),
      api.getMacro(oppTeamId, dataMode, liveSeriesCache),
    ])
      .then(([m1, m2]) => {
        if (!cancelled) {
          setMyMacro(m1);
          setOppMacro(m2);
        }
      })
      .catch(() => {
        // handled via empty state
      });
    return () => {
      cancelled = true;
    };
  }, [dataMode, teams, myTeamId, oppTeamId, liveSeriesCache]);

  const handleExecuteStageAction = useCallback(
    (champion: string, role?: Role) => {
      if (activeStep >= COMPETITIVE_DRAFT_ORDER.length) {
        setStageNotice("Draft is already complete (20/20 steps).");
        return;
      }
      const stepMeta = COMPETITIVE_DRAFT_ORDER[activeStep];
      const check = validateNextDraftAction({
        champion,
        actionType: stepMeta.action,
        actingSide: stepMeta.side,
        role: stepMeta.action === "PICK" ? role || null : null,
        seriesFormat,
        fearlessMode,
        currentGameNumber,
        myTeamId,
        opponentTeamId: oppTeamId,
        mySideCurrentGame: mySide,
        priorGames: priorGames.filter((g) => g.game_number < currentGameNumber),
        currentBans,
        currentBluePicks,
        currentRedPicks,
        activeDraftStep: activeStep,
      });

      if (!check.valid) {
        setStageNotice(`Rejected: ${check.reason}`);
        return;
      }

      setStageNotice(null);
      if (stepMeta.action === "BAN") {
        setCurrentBans((prev) => [...prev, champion]);
      } else {
        const pick: DraftPick = { champion, role: role || null, side: stepMeta.side };
        if (stepMeta.side === "BLUE") {
          setCurrentBluePicks((prev) => [...prev, pick]);
        } else {
          setCurrentRedPicks((prev) => [...prev, pick]);
        }
      }
      setStageHistory((prev) => [...prev, { ...stepMeta, champion }]);
    },
    [
      activeStep,
      seriesFormat,
      fearlessMode,
      currentGameNumber,
      myTeamId,
      oppTeamId,
      mySide,
      priorGames,
      currentBans,
      currentBluePicks,
      currentRedPicks,
    ]
  );

  const handleTimeoutAction = useCallback(() => {
    if (activeStep >= COMPETITIVE_DRAFT_ORDER.length) return;
    const recs = simResult?.draft_step_advice?.recommendations ?? [];
    for (const r of recs) {
      const stepMeta = COMPETITIVE_DRAFT_ORDER[activeStep];
      const check = validateNextDraftAction({
        champion: r.champion,
        actionType: stepMeta.action,
        actingSide: stepMeta.side,
        role: stepMeta.action === "PICK" ? r.target_role : null,
        seriesFormat,
        fearlessMode,
        currentGameNumber,
        myTeamId,
        opponentTeamId: oppTeamId,
        mySideCurrentGame: mySide,
        priorGames: priorGames.filter((g) => g.game_number < currentGameNumber),
        currentBans,
        currentBluePicks,
        currentRedPicks,
        activeDraftStep: activeStep,
      });
      if (check.valid) {
        handleExecuteStageAction(r.champion, r.target_role);
        setStageNotice(`Timeout (0s): Auto-locked ${stepMeta.label} -> ${r.champion}.`);
        return;
      }
    }
    setStageNotice(
      `Timeout (0s): No valid option for ${COMPETITIVE_DRAFT_ORDER[activeStep].label}.`
    );
  }, [
    activeStep,
    simResult,
    seriesFormat,
    fearlessMode,
    currentGameNumber,
    myTeamId,
    oppTeamId,
    mySide,
    priorGames,
    currentBans,
    currentBluePicks,
    currentRedPicks,
    handleExecuteStageAction,
  ]);

  const handleUndoStage = () => {
    if (stageHistory.length === 0) return;
    const last = stageHistory[stageHistory.length - 1];
    if (last.action === "BAN") {
      setCurrentBans((prev) => prev.slice(0, -1));
    } else if (last.side === "BLUE") {
      setCurrentBluePicks((prev) => prev.slice(0, -1));
    } else {
      setCurrentRedPicks((prev) => prev.slice(0, -1));
    }
    setStageHistory((prev) => prev.slice(0, -1));
    setStageNotice(null);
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
      a.download = `fearlessedge-${dataMode}-${myTeamId}-vs-${oppTeamId}-G${currentGameNumber}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    }
  };

  const handleDataUpdated = async (
    switchToLive?: boolean,
    addedSeries?: ParsedSeries | ParsedSeries[]
  ) => {
    let nextCache = liveSeriesRef.current;
    const incoming = addedSeries ? (Array.isArray(addedSeries) ? addedSeries : [addedSeries]) : [];
    const realIncoming = incoming.filter((s) => !s.is_synthetic);
    if (realIncoming.length > 0) {
      const incomingIds = new Set(realIncoming.map((s) => s.series_id));
      const merged = [
        ...realIncoming,
        ...liveSeriesRef.current.filter((s) => !incomingIds.has(s.series_id)),
      ];
      const evictedCount = Math.max(0, merged.length - MAX_CACHED_LIVE_SERIES);
      nextCache = merged.slice(0, MAX_CACHED_LIVE_SERIES);
      liveSeriesRef.current = nextCache;
      setLiveSeriesCache(nextCache);
      const saved = writeCachedLiveSeries(nextCache);
      if (!saved) {
        setCacheNotice(
          "Browser sessionStorage quota exceeded; loaded LIVE series remain active in memory for this tab only."
        );
      } else if (evictedCount > 0) {
        setCacheNotice(
          `Session cache keeps the latest ${MAX_CACHED_LIVE_SERIES} LIVE series (${evictedCount} older series trimmed).`
        );
      } else {
        setCacheNotice(null);
      }
    }
    if (switchToLive) {
      if (dataMode === "live") {
        await loadModeData("live", nextCache);
      } else {
        setDataMode("live");
      }
    } else {
      await loadModeData(dataMode, nextCache);
    }
  };

  const handleLoadOfficialStarter = async () => {
    setLoadingStarter(true);
    setError(null);
    try {
      const res = await api.loadStarterLive("cloud9-bundle");
      await handleDataUpdated(true, res.series);
      setActiveTab("fearless");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load official Cloud9 starter matches"
      );
    } finally {
      setLoadingStarter(false);
    }
  };

  const handleLoadSeriesIntoSimulator = (s: ParsedSeries) => {
    setMyTeamId(s.blue_team_id);
    setOppTeamId(s.red_team_id);
    setSeriesFormat(s.format);
    setPriorGames(s.games);
    setCurrentGameNumber(Math.min(5, Math.max(1, s.games.length)));
    clearCurrentGameDraft();
    setActiveTab("fearless");
  };

  const maxGames = seriesFormat === "Bo3" ? 3 : 5;
  const visiblePriorGames = priorGames.filter((g) => g.game_number < currentGameNumber);
  const liveEmpty = dataMode === "live" && teams.length < 2;

  const navItems: Array<{
    id: ActiveTab;
    label: string;
    icon: React.ReactNode;
    badge?: number | string;
  }> = [
    { id: "fearless", label: "Draft Stage", icon: <Swords size={16} /> },
    {
      id: "pools",
      label: "Pool Matrix",
      icon: <Shield size={16} />,
      badge: simResult ? simResult.critical_pinch_alerts.length || undefined : undefined,
    },
    { id: "dossier", label: "G1–G5 Dossier", icon: <FileText size={16} /> },
    { id: "macro", label: "Macro 0–15m", icon: <Radar size={16} /> },
    { id: "grid", label: "GRID & JSONL", icon: <Database size={16} />, badge: seriesList.length },
    { id: "guide", label: "How to Use", icon: <BookOpen size={16} /> },
  ];

  const selectTab = (tab: ActiveTab) => {
    setActiveTab(tab);
    setMobileMenuOpen(false);
  };

  return (
    <div className={`workstation ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
      {/* LEFT COLLAPSIBLE SIDEBAR & TOOL DRAWERS */}
      <aside className={`sidebar ${mobileMenuOpen ? "mobile-open" : ""}`}>
        <div className="sidebar-brand-row">
          <div
            onClick={() => {
              if (sidebarCollapsed) setSidebarCollapsed(false);
            }}
            style={{ cursor: sidebarCollapsed ? "pointer" : "default" }}
            title={sidebarCollapsed ? "Expand sidebar" : undefined}
          >
            <BrandLogo collapsed={sidebarCollapsed} />
          </div>
          <button
            className="icon-btn sidebar-toggle-btn"
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            onClick={() =>
              mobileMenuOpen ? setMobileMenuOpen(false) : setSidebarCollapsed((c) => !c)
            }
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {mobileMenuOpen ? (
              <X size={15} />
            ) : sidebarCollapsed ? (
              <ChevronRight size={15} />
            ) : (
              <ChevronLeft size={15} />
            )}
          </button>
        </div>

        {/* Workspace Navigation */}
        <nav className="side-nav" aria-label="Workspace tools">
          {navItems.map((item) => (
            <button
              key={item.id}
              className={`side-nav-item ${activeTab === item.id ? "active" : ""}`}
              onClick={() => selectTab(item.id)}
              title={item.label}
            >
              {item.icon}
              {!sidebarCollapsed && <span>{item.label}</span>}
              {!sidebarCollapsed && item.badge !== undefined && (
                <span className="nav-count mono">{item.badge}</span>
              )}
            </button>
          ))}
        </nav>

        {/* Left Collapsible Drawers ("solda açılır pencereler") */}
        {!sidebarCollapsed && !liveEmpty && (
          <div className="drawer-stack">
            {/* Drawer 1: Matchup & Series Rules */}
            <div className="side-drawer">
              <button
                className="side-drawer-trigger"
                onClick={() => setDrawerMatchupOpen((v) => !v)}
              >
                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <SlidersHorizontal size={13} color="var(--c9-cyan)" />
                  Matchup &amp; Rules
                </span>
                <ChevronDown
                  size={14}
                  style={{
                    transform: drawerMatchupOpen ? "rotate(180deg)" : "none",
                    transition: "transform 0.15s ease",
                  }}
                />
              </button>
              {drawerMatchupOpen && (
                <div className="side-drawer-body">
                  <div className="field">
                    <label htmlFor="fe-my-team">My Team</label>
                    <select
                      id="fe-my-team"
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
                    <label htmlFor="fe-opp-team">Opponent Team</label>
                    <select
                      id="fe-opp-team"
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
                    <label>Format &amp; Game</label>
                    <div className="seg-group" style={{ marginBottom: 4 }}>
                      {(["Bo3", "Bo5"] as const).map((fmt) => (
                        <button
                          key={fmt}
                          type="button"
                          className={`seg-btn ${seriesFormat === fmt ? "active" : ""}`}
                          onClick={() => {
                            setSeriesFormat(fmt);
                            if (fmt === "Bo3" && currentGameNumber > 3) setCurrentGameNumber(3);
                          }}
                        >
                          {fmt}
                        </button>
                      ))}
                    </div>
                    <div className="seg-group">
                      {Array.from({ length: maxGames }, (_, i) => i + 1).map((g) => (
                        <button
                          key={g}
                          type="button"
                          className={`seg-btn mono ${currentGameNumber === g ? "active" : ""}`}
                          onClick={() => {
                            setCurrentGameNumber(g);
                            clearCurrentGameDraft();
                          }}
                        >
                          G{g}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="field">
                    <label>Fearless &amp; Side</label>
                    <div className="seg-group" style={{ marginBottom: 4 }}>
                      {(["hard", "soft"] as const).map((mode) => (
                        <button
                          key={mode}
                          type="button"
                          className={`seg-btn ${fearlessMode === mode ? "active" : ""}`}
                          onClick={() => setFearlessMode(mode)}
                        >
                          {mode.toUpperCase()}
                        </button>
                      ))}
                    </div>
                    <div className="seg-group">
                      {(["BLUE", "RED"] as const).map((s) => (
                        <button
                          key={s}
                          type="button"
                          className={`seg-btn ${mySide === s ? `active ${s.toLowerCase()}` : ""}`}
                          onClick={() => setMySide(s)}
                        >
                          {s}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Drawer 2: Fearless Graveyard */}
            <div className="side-drawer">
              <button
                className="side-drawer-trigger"
                onClick={() => setDrawerGraveyardOpen((v) => !v)}
              >
                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <Lock size={13} color="var(--gold)" />
                  Fearless Graveyard
                  <span className="drawer-pill-count gold mono">
                    {simResult?.total_locked_count ?? 0}
                  </span>
                </span>
                <ChevronDown
                  size={14}
                  style={{
                    transform: drawerGraveyardOpen ? "rotate(180deg)" : "none",
                    transition: "transform 0.15s ease",
                  }}
                />
              </button>
              {drawerGraveyardOpen && (
                <div className="side-drawer-body">
                  {visiblePriorGames.length === 0 ? (
                    <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                      Game 1 — no prior picks locked.
                    </div>
                  ) : (
                    visiblePriorGames.map((g) => (
                      <div key={g.game_number}>
                        <div
                          className="mono"
                          style={{ fontSize: 10.5, color: "var(--text-secondary)", marginBottom: 4 }}
                        >
                          G{g.game_number} ({g.blue_team_id} vs {g.red_team_id})
                        </div>
                        <div className="graveyard-icons">
                          {g.blue_picks.map((p) => (
                            <span
                              key={`b-${p.champion}`}
                              className="graveyard-tile blue"
                              title={`G${g.game_number} ${g.blue_team_id}: ${p.champion}`}
                            >
                              <ChampAvatar name={p.champion} size={24} locked />
                            </span>
                          ))}
                          {g.red_picks.map((p) => (
                            <span
                              key={`r-${p.champion}`}
                              className="graveyard-tile red"
                              title={`G${g.game_number} ${g.red_team_id}: ${p.champion}`}
                            >
                              <ChampAvatar name={p.champion} size={24} locked />
                            </span>
                          ))}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>

            {/* Drawer 3: Tactical Alerts */}
            <div className="side-drawer">
              <button
                className="side-drawer-trigger"
                onClick={() => setDrawerAlertsOpen((v) => !v)}
              >
                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <AlertTriangle size={13} color="var(--crimson)" />
                  Tactical Alerts
                  <span className="drawer-pill-count danger mono">
                    {simResult?.critical_pinch_alerts.length ?? 0}
                  </span>
                </span>
                <ChevronDown
                  size={14}
                  style={{
                    transform: drawerAlertsOpen ? "rotate(180deg)" : "none",
                    transition: "transform 0.15s ease",
                  }}
                />
              </button>
              {drawerAlertsOpen && (
                <div className="side-drawer-body">
                  {(simResult?.critical_pinch_alerts.length ?? 0) === 0 ? (
                    <div style={{ fontSize: 11, color: "var(--text-muted)" }}>No alerts.</div>
                  ) : (
                    simResult?.critical_pinch_alerts.map((a, idx) => (
                      <div
                        key={idx}
                        style={{
                          fontSize: 11,
                          color: "var(--text-secondary)",
                          lineHeight: 1.4,
                          borderBottom: "1px solid var(--border)",
                          paddingBottom: 6,
                        }}
                      >
                        {a}
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {!sidebarCollapsed && (
          <div style={{ marginTop: "auto", fontSize: 10.5, color: "var(--text-muted)" }}>
            <span className="badge-zero">0 AI CREDITS · GRID READY</span>
          </div>
        )}
      </aside>

      {/* MAIN FOCUSED WORKSPACE */}
      <main className="main-stage">
        {/* Hero Top Header with 1-Sentence Clarity */}
        <header className="hero-topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
            <button
              className="icon-btn mobile-menu-btn"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open tools sidebar"
              title="Open tools sidebar"
            >
              <Menu size={16} />
            </button>

            <p className="hero-oneliner">
              <strong>For LoL coaches on a 30s clock:</strong> track Game 1-5 Fearless lockouts and
              expose collapsing roles before time runs out.
            </p>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <div className="mode-switcher" role="group" aria-label="Data mode selection">
              <button
                className={`mode-btn demo ${dataMode === "demo" ? "active" : ""}`}
                onClick={() => setDataMode("demo")}
              >
                <FlaskConical size={13} />
                DEMO / SYNTHETIC
              </button>
              <button
                className={`mode-btn live ${dataMode === "live" ? "active" : ""}`}
                onClick={() => setDataMode("live")}
              >
                <Radio size={13} />
                LIVE GRID DATA
              </button>
            </div>

            <button
              className="btn btn-sm btn-primary"
              onClick={() => void handleLoadOfficialStarter()}
              disabled={loadingStarter}
              title="Stream official Cloud9 Kia .jsonl.zst pro matches into LIVE GRID DATA (no API key required)"
            >
              <CloudDownload size={13} />
              {loadingStarter ? "Loading Live..." : "1-Click Cloud9 Live"}
            </button>

            <div
              className={`provenance-pill ${dataMode === "demo" ? "is-demo" : "is-live"}`}
              data-testid="data-mode-banner"
              title={
                dataMode === "demo"
                  ? `Synthetic demo coverage: min ${simResult?.provenance.matches_count ?? 0} games / up to ${simResult?.provenance.series_count ?? 0} series per team${simResult?.provenance.head_to_head_matches ? ` (${simResult.provenance.head_to_head_matches} direct H2H games / ${simResult.provenance.head_to_head_series ?? 0} H2H series)` : ""} out of ${seriesList.length} seeded series - NOT real pro match stats.`
                  : `Live GRID / Uploaded coverage: min ${simResult?.provenance.matches_count ?? 0} games / up to ${simResult?.provenance.series_count ?? 0} series per team${simResult?.provenance.head_to_head_matches ? ` (${simResult.provenance.head_to_head_matches} direct H2H games / ${simResult.provenance.head_to_head_series ?? 0} H2H series)` : ""} across ${seriesList.length} session series - zero synthetic fallback.`
              }
            >
              <strong>
                {dataMode === "demo" ? "DEMO / SYNTHETIC DATA" : "LIVE GRID / UPLOADED DATA"}
              </strong>
              {simResult?.provenance && (
                <span className="mono" style={{ opacity: 0.9 }}>
                  {` (${simResult.provenance.matches_count} Games / ${simResult.provenance.series_count} Series${simResult.provenance.head_to_head_matches ? ` · ${simResult.provenance.head_to_head_matches} H2H` : ""})`}
                </span>
              )}
            </div>

            {!liveEmpty && (
              <>
                <button
                  className="btn btn-sm"
                  onClick={() => autoSeedPriorGames(myTeamId, oppTeamId, seriesList)}
                >
                  <RotateCcw size={12} />
                  Reset
                </button>
                <button
                  className="btn btn-sm btn-primary"
                  onClick={handleExportBrief}
                  disabled={!simResult}
                >
                  <Download size={12} />
                  Export
                </button>
              </>
            )}
          </div>
        </header>

        {error && (
          <div className="alert-banner" role="alert">
            {error}
          </div>
        )}
        {dataMode === "live" && cacheNotice && (
          <div className="alert-banner warn" role="status">
            {cacheNotice}
          </div>
        )}

        {liveEmpty && activeTab !== "grid" && activeTab !== "guide" ? (
          <div className="panel" style={{ textAlign: "center", padding: "36px 24px" }}>
            <AlertTriangle size={28} color="var(--gold)" style={{ marginBottom: 10 }} />
            <h3 style={{ margin: "0 0 8px" }}>No Live GRID or Uploaded JSONL Data Loaded</h3>
            <p
              style={{
                color: "var(--text-secondary)",
                maxWidth: 590,
                margin: "0 auto 16px",
                fontSize: 13,
                lineHeight: 1.55,
              }}
            >
              FearlessEdge never fakes live data. Click below to stream real Cloud9 Kia{" "}
              <code>.jsonl.zst</code> matches directly from Cloud9&apos;s starter repo (no API key
              needed), or drag &amp; drop your own file.
            </p>
            <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
              <button
                className="btn btn-primary"
                onClick={() => void handleLoadOfficialStarter()}
                disabled={loadingStarter}
              >
                <CloudDownload size={14} />
                {loadingStarter
                  ? "Streaming Cloud9 .jsonl.zst..."
                  : "1-Click Load Official Cloud9 Matches (7 Games · No Key)"}
              </button>
              <button className="btn" onClick={() => setActiveTab("grid")}>
                <Database size={14} />
                Open GRID &amp; JSONL Hub
              </button>
              <button className="btn btn-gold" onClick={() => setDataMode("demo")}>
                <FlaskConical size={14} />
                Switch to Demo Mode
              </button>
            </div>
          </div>
        ) : (
          <>
            {activeTab === "fearless" && simResult && (
              <DraftWarRoom
                simResult={simResult}
                mySide={mySide}
                fearlessMode={fearlessMode}
                currentGameNumber={currentGameNumber}
                currentBans={currentBans}
                currentBluePicks={currentBluePicks}
                currentRedPicks={currentRedPicks}
                activeStep={activeStep}
                stageNotice={stageNotice}
                onExecuteStageAction={handleExecuteStageAction}
                onTimeoutAction={handleTimeoutAction}
                onUndoStage={handleUndoStage}
                onClearStage={clearCurrentGameDraft}
                onOpenPoolMatrix={() => setActiveTab("pools")}
                onOpenDossier={() => setActiveTab("dossier")}
                onOpenMacro={() => setActiveTab("macro")}
                onOpenGrid={() => setActiveTab("grid")}
              />
            )}

            {activeTab === "pools" && (
              <PoolMatrixView
                simResult={simResult}
                myTeamId={myTeamId}
                activeStep={activeStep}
                onExecuteStageAction={handleExecuteStageAction}
              />
            )}

            {activeTab === "dossier" && <ScoutingDossierView dossier={dossier} />}

            {activeTab === "macro" && <MacroView myMacro={myMacro} oppMacro={oppMacro} />}
          </>
        )}

        {activeTab === "grid" && (
          <GridHubView
            dataMode={dataMode}
            seriesList={seriesList}
            onDataUpdated={handleDataUpdated}
            onLoadSeriesIntoSimulator={handleLoadSeriesIntoSimulator}
          />
        )}

        {activeTab === "guide" && <HowToUseView onNavigate={(tab) => selectTab(tab)} />}

        <footer className="disclaimer-footer">
          FearlessEdge isn&apos;t endorsed by Riot Games. Trademarks belong to Riot Games, Inc.
        </footer>
      </main>
    </div>
  );
};

export default App;
