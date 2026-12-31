import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { DraftWarRoom } from "../components/DraftWarRoom";
import { GridHubView } from "../components/GridHubView";
import { PoolMatrixView } from "../components/PoolMatrixView";
import { ScoutingDossierView } from "../components/ScoutingDossierView";
import { FearlessSimulationResponse, ParsedSeries, ScoutingDossierResponse } from "../types";
import { validateNextDraftAction } from "../utils/draftRules";

const MOCK_SIM: FearlessSimulationResponse = {
  provenance: {
    data_mode: "demo",
    is_synthetic: true,
    data_source: "Synthetic Demo Dataset",
    matches_count: 8,
    series_count: 4,
    observations_count: 80,
    last_updated: "2026-12-14T00:00:00Z",
    basis: "heuristic",
    confidence_level: "HIGH",
    note: "Demo synthetic test",
  },
  my_team_id: "C9",
  my_team_name: "Cloud9",
  opponent_team_id: "TL",
  opponent_team_name: "Team Liquid",
  series_format: "Bo5",
  fearless_mode: "hard",
  current_game_number: 3,
  locked_champions: [],
  opponent_locked_count: 0,
  total_locked_count: 0,
  opponent_pools: [],
  my_pools: [],
  ban_recommendations: [],
  pick_denial_recommendations: [],
  critical_pinch_alerts: [],
  blue_comp: {
    picks_count: 0,
    ad_count: 0,
    ap_count: 0,
    mixed_count: 0,
    engage_score: 0,
    frontline_score: 0,
    waveclear_score: 0,
    early_score: 0,
    scaling_score: 0,
    warnings: [],
  },
  red_comp: {
    picks_count: 0,
    ad_count: 0,
    ap_count: 0,
    mixed_count: 0,
    engage_score: 0,
    frontline_score: 0,
    waveclear_score: 0,
    early_score: 0,
    scaling_score: 0,
    warnings: [],
  },
  opponent_duos: [],
  my_duos: [],
  draft_step_advice: {
    step_index: 0,
    phase: "Ban Phase 1",
    action: "BAN",
    side: "BLUE",
    label: "Blue Ban 1 (Your Turn — Pinch Opponent)",
    recommendations: [
      {
        action: "BAN",
        champion: "Ziggs",
        ddragon: "Ziggs",
        target_role: "MID",
        target_player: "APA",
        comfort_score: 82,
        smoothed_win_rate: 64,
        games_played: 5,
        comfort_share_removed_pct: 41,
        pinch_score: 85,
        reason: "Targets APA MID pool.",
        evidence_summary: "5G · 4W-1L",
        pool_impact: "Drops comfort 3 -> 2",
        alternatives: ["Corki"],
        sample_size: 5,
        confidence: "MEDIUM",
        basis: "heuristic",
      },
    ],
  },
};

describe("Draft Rule Engine (Frontend Parity)", () => {
  it("prevents duplicate bans and enforces stage turn order", () => {
    const dupBan = validateNextDraftAction({
      champion: "Azir",
      actionType: "BAN",
      actingSide: "BLUE",
      seriesFormat: "Bo5",
      fearlessMode: "hard",
      currentGameNumber: 1,
      myTeamId: "C9",
      opponentTeamId: "TL",
      mySideCurrentGame: "BLUE",
      priorGames: [],
      currentBans: ["Azir"],
      currentBluePicks: [],
      currentRedPicks: [],
      activeDraftStep: 2,
    });
    expect(dupBan.valid).toBe(false);
    expect(dupBan.reason).toMatch(/Duplicate ban/i);

    const wrongTurn = validateNextDraftAction({
      champion: "Orianna",
      actionType: "PICK",
      actingSide: "BLUE",
      role: "MID",
      seriesFormat: "Bo5",
      fearlessMode: "hard",
      currentGameNumber: 1,
      myTeamId: "C9",
      opponentTeamId: "TL",
      mySideCurrentGame: "BLUE",
      priorGames: [],
      currentBans: [],
      currentBluePicks: [],
      currentRedPicks: [],
      activeDraftStep: 0,
    });
    expect(wrongTurn.valid).toBe(false);
    expect(wrongTurn.reason).toMatch(/Blue Ban 1/i);
  });

  it("enforces Hard vs Soft Fearless restrictions cleanly", () => {
    const prior = [
      {
        game_number: 1,
        blue_team_id: "C9",
        red_team_id: "TL",
        duration_seconds: 1800,
        blue_bans: [],
        red_bans: [],
        blue_picks: [{ champion: "Azir", role: "MID" as const, side: "BLUE" as const }],
        red_picks: [{ champion: "Ziggs", role: "MID" as const, side: "RED" as const }],
      },
    ];

    const hardBlocked = validateNextDraftAction({
      champion: "Azir",
      actionType: "PICK",
      actingSide: "RED",
      role: "MID",
      seriesFormat: "Bo5",
      fearlessMode: "hard",
      currentGameNumber: 2,
      myTeamId: "C9",
      opponentTeamId: "TL",
      mySideCurrentGame: "BLUE",
      priorGames: prior,
      currentBans: [],
      currentBluePicks: [],
      currentRedPicks: [],
      activeDraftStep: 7,
    });
    expect(hardBlocked.valid).toBe(false);
    expect(hardBlocked.reason).toMatch(/Fearless rule violation/i);

    const softAllowed = validateNextDraftAction({
      champion: "Azir",
      actionType: "PICK",
      actingSide: "RED",
      role: "MID",
      seriesFormat: "Bo5",
      fearlessMode: "soft",
      currentGameNumber: 2,
      myTeamId: "C9",
      opponentTeamId: "TL",
      mySideCurrentGame: "BLUE",
      priorGames: prior,
      currentBans: [],
      currentBluePicks: [],
      currentRedPicks: [],
      activeDraftStep: 7,
    });
    expect(softAllowed.valid).toBe(true);
  });
});

describe("DraftWarRoom 30s Stage Timer", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("counts down and fires timeout callback once at 0s", () => {
    const onTimeout = vi.fn();
    render(
      <DraftWarRoom
        simResult={MOCK_SIM}
        mySide="BLUE"
        fearlessMode="hard"
        currentGameNumber={3}
        currentBans={[]}
        currentBluePicks={[]}
        currentRedPicks={[]}
        activeStep={0}
        stageNotice={null}
        onExecuteStageAction={vi.fn()}
        onTimeoutAction={onTimeout}
        onUndoStage={vi.fn()}
        onClearStage={vi.fn()}
      />
    );

    expect(screen.getByTestId("stage-timer")).toHaveTextContent("30s");
    fireEvent.click(screen.getByRole("button", { name: /Start 30s Clock/i }));

    act(() => {
      vi.advanceTimersByTime(30250);
    });

    expect(screen.getByTestId("stage-timer")).toHaveTextContent("0s");
    expect(onTimeout).toHaveBeenCalledTimes(1);

    // Extra ticks must not trigger duplicate timeout actions
    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(onTimeout).toHaveBeenCalledTimes(1);
  });

  it("freezes remaining time on pause and resumes from the remaining seconds", () => {
    const onTimeout = vi.fn();
    render(
      <DraftWarRoom
        simResult={MOCK_SIM}
        mySide="BLUE"
        fearlessMode="hard"
        currentGameNumber={3}
        currentBans={[]}
        currentBluePicks={[]}
        currentRedPicks={[]}
        activeStep={0}
        stageNotice={null}
        onExecuteStageAction={vi.fn()}
        onTimeoutAction={onTimeout}
        onUndoStage={vi.fn()}
        onClearStage={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Start 30s Clock/i }));
    act(() => {
      vi.advanceTimersByTime(10000);
    });
    expect(screen.getByTestId("stage-timer")).toHaveTextContent("20s");

    fireEvent.click(screen.getByRole("button", { name: /Pause 30s Clock/i }));
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(screen.getByTestId("stage-timer")).toHaveTextContent("20s");

    fireEvent.click(screen.getByRole("button", { name: /Start 30s Clock/i }));
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(screen.getByTestId("stage-timer")).toHaveTextContent("15s");

    act(() => {
      vi.advanceTimersByTime(15000);
    });
    expect(screen.getByTestId("stage-timer")).toHaveTextContent("0s");
    expect(onTimeout).toHaveBeenCalledTimes(1);
  });
});

describe("App Data Modes & Empty Live State", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("displays explicit DEMO banner and switches to empty LIVE state without synthetic fallback", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/teams?data_mode=demo")) {
        return new Response(
          JSON.stringify([
            {
              team_id: "C9",
              team_name: "Cloud9",
              region: "LTA",
              games_played: 8,
              series_played: 4,
              win_rate_pct: 62.5,
              roster: {},
              data_mode: "demo",
              is_synthetic: true,
            },
            {
              team_id: "TL",
              team_name: "Team Liquid",
              region: "LTA",
              games_played: 8,
              series_played: 4,
              win_rate_pct: 50,
              roster: {},
              data_mode: "demo",
              is_synthetic: true,
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/teams?data_mode=live") || url.includes("/api/series?data_mode=live")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (url.includes("/api/series?data_mode=demo")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (url.includes("/api/simulate/fearless")) {
        return new Response(JSON.stringify(MOCK_SIM), { status: 200 });
      }
      if (url.includes("/api/report/dossier")) {
        return new Response(
          JSON.stringify({
            provenance: MOCK_SIM.provenance,
            matchup_title: "C9 vs TL",
            generated_by: "FearlessEdge",
            series_format: "Bo5",
            fearless_mode: "hard",
            recommended_side: "BLUE",
            side_rationale: "Blue WR higher",
            executive_verdict: "Verdict",
            assumptions_summary: [],
            opponent_collapse_curves: [],
            priority_ban_plan: [],
            duo_threats: [],
            macro_counter_bullets: [],
            markdown_report: "# Dossier",
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByTestId("data-mode-banner")).toHaveTextContent("DEMO / SYNTHETIC DATA");
    });

    fireEvent.click(screen.getByRole("button", { name: /LIVE GRID DATA/i }));

    await waitFor(() => {
      expect(screen.getByTestId("data-mode-banner")).toHaveTextContent("LIVE GRID / UPLOADED DATA");
      expect(screen.getByText(/No Live GRID or Uploaded JSONL Data Loaded/i)).toBeInTheDocument();
    });

    // Sidebar collapse & expand toggle must always remain accessible and toggle cleanly
    const collapseBtn = screen.getByRole("button", { name: /Collapse sidebar/i });
    fireEvent.click(collapseBtn);
    const expandBtn = screen.getByRole("button", { name: /Expand sidebar/i });
    expect(expandBtn).toBeInTheDocument();
    fireEvent.click(expandBtn);
    expect(screen.getByRole("button", { name: /Collapse sidebar/i })).toBeInTheDocument();
  });

  it("ignores a stale DEMO teams response after switching to LIVE", async () => {
    sessionStorage.clear();
    let resolveDemoTeams: ((response: Response) => void) | undefined;
    const demoTeamsPromise = new Promise<Response>((resolve) => {
      resolveDemoTeams = resolve;
    });

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/teams?data_mode=demo")) {
        return demoTeamsPromise;
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(<App />);
    await waitFor(() => expect(resolveDemoTeams).toBeDefined());

    fireEvent.click(screen.getByRole("button", { name: /LIVE GRID DATA/i }));
    await waitFor(() => {
      expect(screen.getByTestId("data-mode-banner")).toHaveTextContent("LIVE GRID / UPLOADED DATA");
      expect(screen.getByText(/No Live GRID or Uploaded JSONL Data Loaded/i)).toBeInTheDocument();
    });

    const staleDemoTeams = [
      { team_id: "C9", team_name: "Cloud9", region: "LTA", games_played: 8, series_played: 4, win_rate_pct: 62.5, roster: {}, data_mode: "demo", is_synthetic: true },
      { team_id: "TL", team_name: "Team Liquid", region: "LTA", games_played: 8, series_played: 4, win_rate_pct: 50, roster: {}, data_mode: "demo", is_synthetic: true },
    ];
    await act(async () => {
      resolveDemoTeams?.(new Response(JSON.stringify(staleDemoTeams), { status: 200 }));
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(screen.getByTestId("data-mode-banner")).toHaveTextContent("LIVE GRID / UPLOADED DATA");
    expect(screen.getByText(/No Live GRID or Uploaded JSONL Data Loaded/i)).toBeInTheDocument();
  });

  it("supports drag-and-drop upload of multiple .jsonl.zst files in GridHubView", async () => {
    const fakeParsed = (id: string): ParsedSeries => ({
      series_id: id,
      tournament_name: "LCS Split 3",
      date: "2026-09-27",
      format: "Bo5",
      patch: "16.2",
      blue_team_id: "C9",
      blue_team_name: "Cloud9 Kia",
      red_team_id: "TL",
      red_team_name: "Team Liquid Alienware",
      games: [],
      is_synthetic: false,
      data_source: "Uploaded JSONL",
      imported_at: "2026-12-15T00:00:00Z",
    });

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/upload-jsonl")) {
        return new Response(JSON.stringify(fakeParsed("3000374")), { status: 200 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    const onDataUpdated = vi.fn().mockResolvedValue(undefined);
    render(
      <GridHubView
        dataMode="live"
        seriesList={[]}
        onDataUpdated={onDataUpdated}
        onLoadSeriesIntoSimulator={vi.fn()}
      />
    );

    const dropzone = screen.getByTestId("jsonl-dropzone");
    const file1 = new File(["stub"], "events_3000374_grid.jsonl.zst", { type: "application/zstd" });
    const file2 = new File(["stub"], "events_3000378_grid.jsonl.zst", { type: "application/zstd" });

    fireEvent.dragOver(dropzone);
    expect(screen.getByText(/Drop .jsonl.zst \/ .jsonl files here to load into LIVE DATA!/i)).toBeInTheDocument();

    fireEvent.drop(dropzone, { dataTransfer: { files: [file1, file2] } });

    await waitFor(() => {
      expect(onDataUpdated).toHaveBeenCalledWith(true, expect.any(Array));
      const callArgs = onDataUpdated.mock.calls[0];
      expect(callArgs[1]).toHaveLength(2);
    });
  });

  it("never sends empty live_series when 1-Click Cloud9 Starter loads on LIVE mode", async () => {
    sessionStorage.clear();
    const c9Series: ParsedSeries = {
      series_id: "3000374",
      tournament_name: "LCS Playoffs",
      date: "2026-09-27",
      format: "Bo5",
      patch: "16.2",
      blue_team_id: "47363",
      blue_team_name: "Team Liquid Alienware",
      red_team_id: "47351",
      red_team_name: "Cloud9 Kia",
      games: [
        {
          game_number: 1,
          blue_team_id: "47363",
          red_team_id: "47351",
          winner_side: "BLUE",
          duration_seconds: 1800,
          blue_bans: [],
          red_bans: [],
          blue_picks: [],
          red_picks: [],
        },
      ],
      is_synthetic: false,
      data_source: "Official Cloud9 Starter GitHub",
      imported_at: "2026-12-15T00:00:00Z",
    };
    const starterTeams = [
      {
        team_id: "47363",
        team_name: "Team Liquid Alienware",
        region: "GRID Pro",
        games_played: 1,
        series_played: 1,
        win_rate_pct: 100,
        roster: {},
        data_mode: "live",
        is_synthetic: false,
      },
      {
        team_id: "47351",
        team_name: "Cloud9 Kia",
        region: "GRID Pro",
        games_played: 1,
        series_played: 1,
        win_rate_pct: 0,
        roster: {},
        data_mode: "live",
        is_synthetic: false,
      },
    ];

    const simLivePayloads: Array<{ live_series?: unknown[] }> = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/api/teams?data_mode=demo")) {
        return new Response(
          JSON.stringify([
            { team_id: "C9", team_name: "Cloud9", region: "LTA", games_played: 4, series_played: 2, win_rate_pct: 50, roster: {}, data_mode: "demo", is_synthetic: true },
            { team_id: "TL", team_name: "Team Liquid", region: "LTA", games_played: 4, series_played: 2, win_rate_pct: 50, roster: {}, data_mode: "demo", is_synthetic: true },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/teams?data_mode=live") || url.includes("/api/series?data_mode=live")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (url.includes("/api/live/load-starter")) {
        return new Response(JSON.stringify({ loaded_count: 1, series: [c9Series], teams: starterTeams }), { status: 200 });
      }
      if (url.includes("/api/live/hydrate")) {
        return new Response(JSON.stringify({ teams: starterTeams, series: [c9Series] }), { status: 200 });
      }
      if (url.includes("/api/simulate/fearless")) {
        const body = JSON.parse(String(init?.body || "{}"));
        if (body.data_mode === "live") simLivePayloads.push(body);
        return new Response(
          JSON.stringify({
            ...MOCK_SIM,
            provenance: { ...MOCK_SIM.provenance, data_mode: body.data_mode, is_synthetic: body.data_mode === "demo" },
            my_team_id: body.my_team_id,
            my_team_name: body.my_team_id === "47363" ? "Team Liquid Alienware" : "Cloud9",
            opponent_team_id: body.opponent_team_id,
            opponent_team_name: body.opponent_team_id === "47351" ? "Cloud9 Kia" : "Team Liquid",
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/report/dossier")) {
        return new Response(
          JSON.stringify({
            provenance: MOCK_SIM.provenance,
            matchup_title: "TL vs C9",
            generated_by: "FearlessEdge",
            series_format: "Bo5",
            fearless_mode: "hard",
            recommended_side: "BLUE",
            side_rationale: "Blue",
            executive_verdict: "Verdict",
            assumptions_summary: [],
            opponent_collapse_curves: [],
            priority_ban_plan: [],
            duo_threats: [],
            macro_counter_bullets: [],
            markdown_report: "# Dossier",
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /LIVE GRID DATA/i }));
    const oneClickBtn = await screen.findByRole("button", { name: /1-Click Load Official Cloud9 Matches/i });
    fireEvent.click(oneClickBtn);

    await waitFor(() => {
      expect(simLivePayloads.length).toBeGreaterThanOrEqual(1);
    });
    expect(simLivePayloads[0].live_series).toHaveLength(1);
  });

  it("strips raw_preview_lines from API requests, avoids wrong-series fallback, displays provenance series_count, and clears Demo teams on LIVE hydrate failure", async () => {
    const seriesA: ParsedSeries = {
      series_id: "3000374",
      date: "2026-09-27",
      tournament_name: "LCS 2026",
      patch: "26.07",
      format: "Bo5",
      blue_team_id: "47363",
      blue_team_name: "Team Liquid Alienware",
      red_team_id: "47351",
      red_team_name: "Cloud9 Kia",
      source_file: "events_3000374_grid.jsonl.zst",
      data_source: "Official Starter",
      is_synthetic: false,
      imported_at: "2026-09-27T20:00:00Z",
      raw_preview_lines: ['{"line":"should-not-be-sent-to-simulate"}'],
      games: [
        {
          game_number: 1,
          blue_team_id: "47363",
          red_team_id: "47351",
          duration_seconds: 1800,
          blue_bans: ["Azir"],
          red_bans: ["Corki"],
          blue_picks: [{ champion: "Rumble", role: "TOP", side: "BLUE" }],
          red_picks: [{ champion: "Aurora", role: "MID", side: "RED" }],
        },
        {
          game_number: 2,
          blue_team_id: "47351",
          red_team_id: "47363",
          duration_seconds: 1850,
          blue_bans: [],
          red_bans: [],
          blue_picks: [{ champion: "Syndra", role: "MID", side: "BLUE" }],
          red_picks: [{ champion: "Jhin", role: "BOT", side: "RED" }],
        },
      ],
    };

    const capturedSims: Array<{
      prior_games: unknown[];
      current_game_number: number;
      my_team_id: string;
      opponent_team_id: string;
      live_series?: Array<{ raw_preview_lines?: string[] }>;
    }> = [];

    const teamsDemo = [
      { team_id: "C9", team_name: "Cloud9", region: "LTA", games_played: 4, series_played: 2, win_rate_pct: 50, roster: {}, data_mode: "demo", is_synthetic: true },
      { team_id: "TL", team_name: "Team Liquid", region: "LTA", games_played: 4, series_played: 2, win_rate_pct: 50, roster: {}, data_mode: "demo", is_synthetic: true },
      { team_id: "FLY", team_name: "FlyQuest", region: "LTA", games_played: 3, series_played: 1, win_rate_pct: 66, roster: {}, data_mode: "demo", is_synthetic: true },
    ];
    const demoSeries: ParsedSeries[] = [
      {
        ...seriesA,
        series_id: "demo-c9-tl",
        blue_team_id: "C9",
        blue_team_name: "Cloud9",
        red_team_id: "TL",
        red_team_name: "Team Liquid",
        is_synthetic: true,
        raw_preview_lines: [],
      },
      {
        ...seriesA,
        series_id: "demo-c9-fly",
        blue_team_id: "C9",
        blue_team_name: "Cloud9",
        red_team_id: "FLY",
        red_team_name: "FlyQuest",
        is_synthetic: true,
        raw_preview_lines: [],
      },
    ];

    sessionStorage.clear();
    let failNextHydrate = false;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/api/teams?data_mode=demo")) return new Response(JSON.stringify(teamsDemo), { status: 200 });
      if (url.includes("/api/series?data_mode=demo")) return new Response(JSON.stringify(demoSeries), { status: 200 });
      if (url.includes("/api/live/load-starter")) {
        return new Response(JSON.stringify({ loaded_count: 1, series: [seriesA], teams: [] }), { status: 200 });
      }
      if (url.includes("/api/live/hydrate")) {
        if (failNextHydrate) {
          return new Response(JSON.stringify({ detail: "Simulated hydrate failure" }), { status: 502 });
        }
        return new Response(
          JSON.stringify({
            teams: [
              { team_id: "47363", team_name: "Team Liquid Alienware", region: "GRID Pro", games_played: 2, series_played: 1, win_rate_pct: 50, roster: {}, data_mode: "live", is_synthetic: false },
              { team_id: "47351", team_name: "Cloud9 Kia", region: "GRID Pro", games_played: 2, series_played: 1, win_rate_pct: 50, roster: {}, data_mode: "live", is_synthetic: false },
            ],
            series: [seriesA],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/simulate/fearless")) {
        const body = JSON.parse(String(init?.body || "{}"));
        capturedSims.push(body);
        return new Response(
          JSON.stringify({
            ...MOCK_SIM,
            provenance: {
              ...MOCK_SIM.provenance,
              data_mode: body.data_mode,
              is_synthetic: body.data_mode === "demo",
              matches_count: 10,
              series_count: 4,
            },
            my_team_id: body.my_team_id,
            opponent_team_id: body.opponent_team_id,
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/report/dossier")) {
        return new Response(
          JSON.stringify({
            provenance: MOCK_SIM.provenance,
            matchup_title: "Match",
            generated_by: "FearlessEdge",
            series_format: "Bo5",
            fearless_mode: "hard",
            recommended_side: "BLUE",
            side_rationale: "Blue",
            executive_verdict: "Verdict",
            assumptions_summary: [],
            opponent_collapse_curves: [],
            priority_ban_plan: [],
            duo_threats: [],
            macro_counter_bullets: [],
            markdown_report: "# Dossier",
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    render(<App />);

    // Provenance pill uses provenance.series_count (4), not demoSeries.length (2)
    await waitFor(() => {
      expect(screen.getByTestId("data-mode-banner")).toHaveTextContent(/10 Games \/ 4 Series/i);
    });

    // Switch My Team to FLY -> opponent is TL -> NO direct FLY vs TL series exists -> must NOT seed C9 vs TL prior games
    const mySelect = screen.getAllByRole("combobox")[0];
    fireEvent.change(mySelect, { target: { value: "FLY" } });
    await waitFor(() => {
      const flySim = capturedSims.find((s) => s.my_team_id === "FLY" && s.opponent_team_id === "TL");
      expect(flySim).toBeDefined();
      expect(flySim?.prior_games).toHaveLength(0);
      expect(flySim?.current_game_number).toBe(1);
    });

    // Load starter -> slimSimPayload strips raw_preview_lines before sending to /api/simulate/fearless
    fireEvent.click(screen.getByRole("button", { name: /LIVE GRID DATA/i }));
    fireEvent.click(await screen.findByRole("button", { name: /1-Click Load Official Cloud9 Matches/i }));
    await waitFor(() => {
      const liveCall = capturedSims.find((s) => s.live_series && s.live_series.length > 0);
      expect(liveCall).toBeDefined();
      expect(liveCall?.live_series?.[0]?.raw_preview_lines).toEqual([]);
    });

    // If LIVE hydrate fails from DEMO mode, Demo teams must be cleared and empty LIVE state shown
    sessionStorage.setItem("fearlessedge_live_series_v1", JSON.stringify([seriesA]));
    fireEvent.click(screen.getByRole("button", { name: /DEMO \/ SYNTHETIC/i }));
    await waitFor(() => expect(screen.getAllByRole("combobox")).toHaveLength(2));
    failNextHydrate = true;
    fireEvent.click(screen.getByRole("button", { name: /LIVE GRID DATA/i }));
    await waitFor(() => {
      expect(screen.getByText(/Simulated hydrate failure/i)).toBeInTheDocument();
      expect(screen.getByText(/No Live GRID or Uploaded JSONL Data Loaded/i)).toBeInTheDocument();
    });
  });

  it("displays persistent LIVE cache trim notice across loadModeData and quota warning on QuotaExceeded", async () => {
    const baseSeries: ParsedSeries = {
      series_id: "cap-0",
      date: "2026-09-27",
      tournament_name: "LCS 2026",
      patch: "26.07",
      format: "Bo5",
      blue_team_id: "47363",
      blue_team_name: "Team Liquid Alienware",
      red_team_id: "47351",
      red_team_name: "Cloud9 Kia",
      source_file: "events_3000374_grid.jsonl.zst",
      data_source: "Official Starter",
      is_synthetic: false,
      imported_at: "2026-09-27T20:00:00Z",
      raw_preview_lines: ['{"type":"init"}'],
      games: [],
    };
    const eightExisting = Array.from({ length: 8 }, (_, i) => ({
      ...baseSeries,
      series_id: `existing-${i}`,
    }));
    const ninthSeries: ParsedSeries = { ...baseSeries, series_id: "3000374-new" };

    sessionStorage.setItem("fearlessedge_live_series_v1", JSON.stringify(eightExisting));
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/teams?data_mode=demo") || url.includes("/api/series?data_mode=demo")) {
        return new Response(JSON.stringify([]), { status: 200 });
      }
      if (url.includes("/api/live/load-starter")) {
        return new Response(JSON.stringify({ loaded_count: 1, series: [ninthSeries], teams: [] }), { status: 200 });
      }
      if (url.includes("/api/live/hydrate")) {
        return new Response(
          JSON.stringify({
            teams: [
              { team_id: "47363", team_name: "Team Liquid Alienware", region: "GRID Pro", games_played: 1, series_played: 1, win_rate_pct: 50, roster: {}, data_mode: "live", is_synthetic: false },
              { team_id: "47351", team_name: "Cloud9 Kia", region: "GRID Pro", games_played: 1, series_played: 1, win_rate_pct: 50, roster: {}, data_mode: "live", is_synthetic: false },
            ],
            series: [ninthSeries, ...eightExisting.slice(0, 7)],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/simulate/fearless")) {
        return new Response(
          JSON.stringify({ ...MOCK_SIM, my_team_id: "47363", opponent_team_id: "47351" }),
          { status: 200 }
        );
      }
      if (url.includes("/api/report/dossier")) {
        return new Response(
          JSON.stringify({
            provenance: MOCK_SIM.provenance,
            matchup_title: "TL vs C9",
            generated_by: "FearlessEdge",
            series_format: "Bo5",
            fearless_mode: "hard",
            recommended_side: "BLUE",
            side_rationale: "Blue",
            executive_verdict: "Verdict",
            assumptions_summary: [],
            opponent_collapse_curves: [],
            priority_ban_plan: [],
            duo_threats: [],
            macro_counter_bullets: [],
            markdown_report: "# Dossier",
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    render(<App />);
    // Clicking 1-Click Cloud9 Live pushes a 9th series into cache, triggers loadModeData (which clears error),
    // yet cacheNotice MUST remain visible in the DOM
    fireEvent.click(screen.getByRole("button", { name: /1-Click Cloud9 Live/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/Session cache keeps the latest 8 LIVE series \(1 older series trimmed\)\./i)
      ).toBeInTheDocument();
    });
    expect(JSON.parse(sessionStorage.getItem("fearlessedge_live_series_v1") || "[]")).toHaveLength(8);

    // Simulate sessionStorage quota exceeded error on subsequent upload/stream
    const setItemSpy = vi.spyOn(Object.getPrototypeOf(sessionStorage), "setItem").mockImplementation(() => {
      throw new DOMException("Quota exceeded", "QuotaExceededError");
    });
    const instSpy = vi.spyOn(sessionStorage, "setItem").mockImplementation(() => {
      throw new DOMException("Quota exceeded", "QuotaExceededError");
    });
    fireEvent.click(screen.getByRole("button", { name: /1-Click Cloud9 Live/i }));
    await waitFor(() => {
      expect(screen.getByText(/Browser sessionStorage quota exceeded/i)).toBeInTheDocument();
    });
    setItemSpy.mockRestore();
    instSpy.mockRestore();
  });

  it("handles Copy Plan clipboard failures without falsely showing Copied", async () => {
    const richSimCopy: FearlessSimulationResponse = {
      ...MOCK_SIM,
      how_to_win_insights: ["Pinch APA (MID): Ban Ziggs."],
    };
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: vi.fn().mockRejectedValue(new Error("Permission denied")) },
      configurable: true,
    });
    render(
      <DraftWarRoom
        simResult={richSimCopy}
        mySide="BLUE"
        fearlessMode="hard"
        currentGameNumber={3}
        currentBans={[]}
        currentBluePicks={[]}
        currentRedPicks={[]}
        activeStep={0}
        stageNotice={null}
        onExecuteStageAction={vi.fn()}
        onTimeoutAction={vi.fn()}
        onUndoStage={vi.fn()}
        onClearStage={vi.fn()}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /Copy Plan/i }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Copy Blocked/i })).toBeInTheDocument();
    });
  });

  it("surfaces explicit notice when cached LIVE Raw JSONL lines are unavailable", async () => {
    const trimmedLiveSeries: ParsedSeries = {
      series_id: "3000374",
      date: "2026-09-27",
      tournament_name: "LCS 2026",
      patch: "26.07",
      format: "Bo5",
      blue_team_id: "47363",
      blue_team_name: "Team Liquid Alienware",
      red_team_id: "47351",
      red_team_name: "Cloud9 Kia",
      source_file: "events_3000374_grid.jsonl.zst",
      data_source: "Official Starter",
      is_synthetic: false,
      imported_at: "2026-09-27T20:00:00Z",
      raw_preview_lines: [],
      games: [],
    };
    render(
      <GridHubView
        dataMode="live"
        seriesList={[trimmedLiveSeries]}
        onDataUpdated={vi.fn(async () => {})}
        onLoadSeriesIntoSimulator={vi.fn()}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /Raw JSONL/i }));
    await waitFor(() => {
      expect(screen.getByText(/Raw JSONL preview lines are only retained/i)).toBeInTheDocument();
    });
  });

  it("renders all 3 HOW TO WIN insights, 10-Second Coach Brief cards, and Flex Threat summary in DraftWarRoom", () => {
    const richSim: FearlessSimulationResponse = {
      ...MOCK_SIM,
      opponent_locked_count: 30,
      total_locked_count: 30,
      opponent_pools: [
        {
          player_name: "APA",
          role: "MID",
          total_games_analyzed: 6,
          total_unique_champions: 5,
          remaining_champions: 3,
          remaining_comfort_champions: 2,
          remaining_blind_safe: 1,
          pool_survival_pct: 40,
          depletion_risk: "CRITICAL",
          confidence: "MEDIUM",
          champions: [],
        },
      ],
      ban_recommendations: [
        {
          action: "BAN",
          champion: "Ziggs",
          ddragon: "Ziggs",
          target_role: "MID",
          target_player: "APA",
          comfort_score: 82,
          smoothed_win_rate: 64,
          games_played: 5,
          comfort_share_removed_pct: 41,
          pinch_score: 85,
          reason: "Targets APA MID pool.",
          evidence_summary: "5G · 4W-1L",
          pool_impact: "Drops comfort 3 -> 2",
          alternatives: ["Corki"],
          sample_size: 5,
          confidence: "MEDIUM",
          basis: "heuristic",
        },
      ],
      blue_comp: {
        ...MOCK_SIM.blue_comp,
        picks_count: 2,
        ap_count: 1,
        ad_count: 1,
        engage_score: 70,
        win_condition: "Teamfight Engage",
        tempo_window: "Balanced Curve",
      },
      draft_edge: {
        blue_edge_pct: 54.2,
        red_edge_pct: 45.8,
        favored_side: "BLUE",
        headline: "Blue +4.2% Draft Edge (Heuristic)",
        rationale: "Engage + comfort lead",
        is_heuristic: true,
      },
      how_to_win_insights: [
        "Pinch APA (MID): Ban Ziggs to strip 41% comfort pool.",
        "Punish AD-Heavy Draft: stack armor.",
        "Flex Radar: Aurora flexes MID / TOP; TOP has <=2 comfort picks left if flexed elsewhere.",
      ],
      flex_threats: [
        {
          champion: "Aurora",
          possible_roles: ["MID", "TOP"],
          constrained_roles: ["TOP"],
          summary: "Aurora flexes MID / TOP; TOP has <=2 comfort picks left if flexed elsewhere.",
        },
      ],
    };

    const { rerender } = render(
      <DraftWarRoom
        simResult={richSim}
        mySide="BLUE"
        fearlessMode="hard"
        currentGameNumber={4}
        currentBans={[]}
        currentBluePicks={[
          { champion: "Ornn", role: "TOP", side: "BLUE" },
          { champion: "Sejuani", role: "JGL", side: "BLUE" },
        ]}
        currentRedPicks={[{ champion: "Aurora", side: "RED" }]}
        activeStep={0}
        stageNotice={null}
        onExecuteStageAction={vi.fn()}
        onTimeoutAction={vi.fn()}
        onUndoStage={vi.fn()}
        onClearStage={vi.fn()}
      />
    );

    expect(screen.getByText(/Tightest Enemy Role/i)).toBeInTheDocument();
    expect(screen.getByText(/MID \(APA\)/i)).toBeInTheDocument();
    expect(screen.getByText(/2 comfort left \(CRITICAL\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Opening Pressure Target/i)).toBeInTheDocument();
    expect(screen.getByText(/^BAN Ziggs$/)).toBeInTheDocument();
    expect(screen.getByText(/-41% MID comfort \(5G sample\)/i)).toBeInTheDocument();
    expect(screen.getByText(/30 Series-Locked/i)).toBeInTheDocument();
    expect(screen.getByText(/\+3 live picks lock next game/i)).toBeInTheDocument();
    expect(screen.getByText(/HOW TO WIN PLAN/i)).toBeInTheDocument();
    expect(screen.getByText(/Pinch APA \(MID\): Ban Ziggs/i)).toBeInTheDocument();
    expect(screen.getByText(/Punish AD-Heavy Draft/i)).toBeInTheDocument();
    expect(screen.getByText(/FLEX THREAT RADAR:/i)).toBeInTheDocument();
    expect(screen.getByText(/Aurora \(MID\/TOP\)/i)).toBeInTheDocument();
    expect(screen.getByText(/\[Pinched: TOP\]/i)).toBeInTheDocument();
    expect(screen.getByText("Teamfight Engage")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Copy Plan/i })).toBeInTheDocument();

    // Hard + 0 board picks displays "Removed from both teams"
    rerender(
      <DraftWarRoom
        simResult={richSim}
        mySide="BLUE"
        fearlessMode="hard"
        currentGameNumber={4}
        currentBans={[]}
        currentBluePicks={[]}
        currentRedPicks={[]}
        activeStep={0}
        stageNotice={null}
        onExecuteStageAction={vi.fn()}
        onTimeoutAction={vi.fn()}
        onUndoStage={vi.fn()}
        onClearStage={vi.fn()}
      />
    );
    expect(screen.getByText(/30 Series-Locked/i)).toBeInTheDocument();
    expect(screen.getByText(/Removed from both teams/i)).toBeInTheDocument();

    // Transient Hard -> Soft click before async fetch returns must NOT flash "30 Enemy Locked"
    rerender(
      <DraftWarRoom
        simResult={richSim}
        mySide="BLUE"
        fearlessMode="soft"
        currentGameNumber={4}
        currentBans={[]}
        currentBluePicks={[]}
        currentRedPicks={[]}
        activeStep={0}
        stageNotice={null}
        onExecuteStageAction={vi.fn()}
        onTimeoutAction={vi.fn()}
        onUndoStage={vi.fn()}
        onClearStage={vi.fn()}
      />
    );
    expect(screen.getByText(/30 Series-Locked/i)).toBeInTheDocument();

    // Soft Fearless mode distinguishes opponent self-picks (e.g. 15/30) and tracks opponent live board picks
    rerender(
      <DraftWarRoom
        simResult={{ ...richSim, fearless_mode: "soft", opponent_locked_count: 15, total_locked_count: 30 }}
        mySide="BLUE"
        fearlessMode="soft"
        currentGameNumber={4}
        currentBans={[]}
        currentBluePicks={[{ champion: "Ornn", role: "TOP", side: "BLUE" }]}
        currentRedPicks={[{ champion: "Aurora", role: "MID", side: "RED" }]}
        activeStep={0}
        stageNotice={null}
        onExecuteStageAction={vi.fn()}
        onTimeoutAction={vi.fn()}
        onUndoStage={vi.fn()}
        onClearStage={vi.fn()}
      />
    );
    expect(screen.getByText(/15 Enemy Locked/i)).toBeInTheDocument();
    expect(screen.getByText(/Soft: opponent self-picks \(1 live on board\)/i)).toBeInTheDocument();
  });

  it("renders Raw JSONL preview button for LIVE series when raw_preview_lines are present", async () => {
    const liveSeriesWithRaw: ParsedSeries = {
      series_id: "grid-live-3000374",
      date: "2026-04-04",
      tournament_name: "LCS 2026",
      patch: "26.07",
      format: "Bo5",
      blue_team_id: "TL",
      blue_team_name: "Team Liquid Alienware",
      red_team_id: "C9",
      red_team_name: "Cloud9 Kia",
      source_file: "events_3000374_grid.jsonl.zst",
      data_source: "Official Cloud9 Starter Stream",
      is_synthetic: false,
      imported_at: "2026-04-04T20:00:00Z",
      raw_preview_lines: ['{"occurredAt":"2026-04-04T20:00:00Z","type":"series-started-game"}'],
      games: [],
    };

    render(
      <GridHubView
        dataMode="live"
        seriesList={[liveSeriesWithRaw]}
        onDataUpdated={vi.fn(async () => {})}
        onLoadSeriesIntoSimulator={vi.fn()}
      />
    );

    const rawBtn = screen.getByRole("button", { name: /Raw JSONL/i });
    expect(rawBtn).toBeInTheDocument();
    fireEvent.click(rawBtn);
    await waitFor(() => {
      expect(screen.getByText(/Raw JSONL Telemetry Preview - grid-live-3000374/i)).toBeInTheDocument();
      expect(screen.getByText(/series-started-game/i)).toBeInTheDocument();
    });
  });

  it("renders G1-G5 Pool Survival Curve SVG with observed/projected segments and handles empty curve gracefully", () => {
    const baseDossier: ScoutingDossierResponse = {
      provenance: MOCK_SIM.provenance,
      matchup_title: "Team Liquid Alienware vs Cloud9 Kia - Game 4 Dossier",
      generated_by: "FearlessEdge",
      series_format: "Bo5",
      fearless_mode: "hard",
      recommended_side: "BLUE",
      side_rationale: "Blue advantage",
      executive_verdict: "Target BOT",
      assumptions_summary: ["Assumption 1"],
      opponent_collapse_curves: [],
      priority_ban_plan: [],
      duo_threats: [],
      macro_counter_bullets: [],
      markdown_report: "# Dossier",
    };

    const { rerender } = render(<ScoutingDossierView dossier={baseDossier} />);
    expect(screen.getByText(/No multi-game pool trajectory points available yet/i)).toBeInTheDocument();

    const populatedDossier: ScoutingDossierResponse = {
      ...baseDossier,
      opponent_collapse_curves: [
        {
          role: "TOP",
          player_name: "Thanatos",
          baseline_comfort: 4,
          baseline_total: 7,
          historical_evidence_games: 7,
          points: [
            { game_number: 1, is_projection: false, remaining_comfort: 3, remaining_total: 6, survival_pct: 75, assumed_picks: [], risk: "HEALTHY" },
            { game_number: 2, is_projection: false, remaining_comfort: 2, remaining_total: 5, survival_pct: 50, assumed_picks: [], risk: "WARNING" },
            { game_number: 3, is_projection: true, remaining_comfort: 1, remaining_total: 4, survival_pct: 25, assumed_picks: ["Olaf"], risk: "CRITICAL" },
          ],
        },
      ],
    };

    rerender(<ScoutingDossierView dossier={populatedDossier} />);
    expect(screen.getByRole("img", { name: /Game 1 to Game 5 Pool Survival Curve/i })).toBeInTheDocument();
    expect(screen.getByText(/Solid = Observed/i)).toBeInTheDocument();
  });

  it("renders PoolMatrixView role survival bar cleanly", () => {
    const poolSim: FearlessSimulationResponse = {
      ...MOCK_SIM,
      opponent_pools: [
        {
          player_name: "Thanatos",
          role: "TOP",
          total_games_analyzed: 7,
          total_unique_champions: 7,
          remaining_champions: 2,
          remaining_comfort_champions: 0,
          remaining_blind_safe: 0,
          pool_survival_pct: 28.6,
          depletion_risk: "CRITICAL",
          confidence: "MEDIUM",
          champions: [
            {
              champion: "Varus",
              ddragon: "Varus",
              damage_type: "MIXED",
              traits: ["Poke"],
              blind_safe: true,
              games: 1,
              wins: 1,
              raw_win_rate: 100,
              smoothed_win_rate: 60.4,
              avg_kda: 3,
              avg_gold_diff_15: 200,
              comfort_score: 60.4,
              last_played_date: "2026-09-27",
              is_locked: true,
              locked_in_game: 3,
              locked_by_side: "RED",
              is_current_banned: false,
              is_current_picked: false,
              status: "LOCKED_FEARLESS",
            },
          ],
        },
      ],
    };
    render(
      <PoolMatrixView
        simResult={poolSim}
        myTeamId="47363"
        activeStep={0}
        onExecuteStageAction={vi.fn()}
      />
    );
    expect(screen.getByText(/CRITICAL \(28\.6%\)/i)).toBeInTheDocument();
    expect(screen.getByText(/LOCKED G3/i)).toBeInTheDocument();
  });

  it("renders Counterfactual Decision panel and alternatives in DraftWarRoom", () => {
    const cfSim: FearlessSimulationResponse = {
      ...MOCK_SIM,
      draft_step_advice: {
        ...MOCK_SIM.draft_step_advice!,
        side: "BLUE",
      },
      counterfactual_decision: {
        step_index: 0,
        turn_label: "Ban Phase 1 · Blue Ban 1",
        recommended: {
          action: "BAN",
          champion: "Nautilus",
          target_role: "SUP",
          strategic_utility: 216.9,
          utility_breakdown: {
            base_priority: 211.9,
            flex_modifier: 0.0,
            survival_modifier: 5.0,
          },
          opponent_impact: "Opponent open comfort 5->4 (SUP share -29.4%).",
          own_team_cost: "Zero comfort loss to your open roles (own comfort stays 26).",
          flex_impact: "Single-role profile.",
          future_series_impact: "1-game ban only; preserves Nautilus for G4+.",
          evidence_summary: "3G · 1W-2L",
          uncertainty_note: "Low sample (3G)",
          confidence: "LOW",
          why_chosen_or_rejected: "Highest strategic utility (216.9).",
        },
        alternatives: [
          {
            action: "BAN",
            champion: "Sejuani",
            target_role: "JGL",
            strategic_utility: 198.4,
            opponent_impact: "Opponent open comfort 5->4.",
            own_team_cost: "Moderate own-pool cost.",
            flex_impact: "Team observed flex.",
            future_series_impact: "1-game ban only.",
            evidence_summary: "4G · 2W-2L",
            uncertainty_note: "Adequate sample.",
            confidence: "MEDIUM",
            why_chosen_or_rejected: "Rejected (-18.5 utility vs Nautilus).",
          },
        ],
        decision_summary: "Recommend BAN Nautilus over Sejuani.",
        my_comp_uncertainty: true,
        basis: "heuristic",
      },
    };
    render(
      <DraftWarRoom
        simResult={cfSim}
        mySide="BLUE"
        fearlessMode="hard"
        currentGameNumber={3}
        currentBans={[]}
        currentBluePicks={[]}
        currentRedPicks={[]}
        activeStep={0}
        stageNotice={null}
        onExecuteStageAction={vi.fn()}
        onTimeoutAction={vi.fn()}
        onUndoStage={vi.fn()}
        onClearStage={vi.fn()}
      />
    );
    expect(screen.getByText(/COUNTERFACTUAL DECISION/i)).toBeInTheDocument();
    expect(screen.getByText(/ALTERNATIVES COMPARED/i)).toBeInTheDocument();
    expect(screen.getByText(/Zero comfort loss to your open roles/i)).toBeInTheDocument();
    expect(screen.getByText(/base priority:/i)).toBeInTheDocument();
  });

  it("hides Counterfactual Decision panel on opponent turn", () => {
    const oppTurnSim: FearlessSimulationResponse = {
      ...MOCK_SIM,
      draft_step_advice: {
        step_index: 1,
        phase: "Ban Phase 1",
        action: "BAN",
        side: "RED",
        label: "Red Ban 1 (Predict Opponent Ban)",
        recommendations: [],
      },
      counterfactual_decision: {
        step_index: 1,
        turn_label: "Red Ban 1",
        recommended: {
          action: "BAN",
          champion: "Jax",
          target_role: "TOP",
          strategic_utility: 84.0,
          opponent_impact: "Opp",
          own_team_cost: "Own",
          flex_impact: "Flex",
          future_series_impact: "Future",
          evidence_summary: "1G",
          uncertainty_note: "Low",
          confidence: "LOW",
          why_chosen_or_rejected: "Why",
        },
        alternatives: [],
        decision_summary: "Summary",
        my_comp_uncertainty: true,
        basis: "heuristic",
      },
    };
    render(
      <DraftWarRoom
        simResult={oppTurnSim}
        mySide="BLUE"
        fearlessMode="hard"
        currentGameNumber={3}
        currentBans={[]}
        currentBluePicks={[]}
        currentRedPicks={[]}
        activeStep={1}
        stageNotice={null}
        onExecuteStageAction={vi.fn()}
        onTimeoutAction={vi.fn()}
        onUndoStage={vi.fn()}
        onClearStage={vi.fn()}
      />
    );
    expect(screen.queryByText(/COUNTERFACTUAL DECISION/i)).not.toBeInTheDocument();
  });
});
