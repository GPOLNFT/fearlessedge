import { DraftPick, FearlessMode, GameDraft, Role, SeriesFormat, Side } from "../types";

export interface DraftStepDef {
  phase: string;
  action: "BAN" | "PICK";
  side: Side;
  label: string;
}

export const COMPETITIVE_DRAFT_ORDER: DraftStepDef[] = [
  { phase: "Ban Phase 1", action: "BAN", side: "BLUE", label: "Blue Ban 1" },
  { phase: "Ban Phase 1", action: "BAN", side: "RED", label: "Red Ban 1" },
  { phase: "Ban Phase 1", action: "BAN", side: "BLUE", label: "Blue Ban 2" },
  { phase: "Ban Phase 1", action: "BAN", side: "RED", label: "Red Ban 2" },
  { phase: "Ban Phase 1", action: "BAN", side: "BLUE", label: "Blue Ban 3" },
  { phase: "Ban Phase 1", action: "BAN", side: "RED", label: "Red Ban 3" },
  { phase: "Pick Phase 1", action: "PICK", side: "BLUE", label: "Blue Pick 1" },
  { phase: "Pick Phase 1", action: "PICK", side: "RED", label: "Red Pick 1" },
  { phase: "Pick Phase 1", action: "PICK", side: "RED", label: "Red Pick 2" },
  { phase: "Pick Phase 1", action: "PICK", side: "BLUE", label: "Blue Pick 2" },
  { phase: "Pick Phase 1", action: "PICK", side: "BLUE", label: "Blue Pick 3" },
  { phase: "Pick Phase 1", action: "PICK", side: "RED", label: "Red Pick 3" },
  { phase: "Ban Phase 2", action: "BAN", side: "RED", label: "Red Ban 4" },
  { phase: "Ban Phase 2", action: "BAN", side: "BLUE", label: "Blue Ban 4" },
  { phase: "Ban Phase 2", action: "BAN", side: "RED", label: "Red Ban 5" },
  { phase: "Ban Phase 2", action: "BAN", side: "BLUE", label: "Blue Ban 5" },
  { phase: "Pick Phase 2", action: "PICK", side: "RED", label: "Red Pick 4" },
  { phase: "Pick Phase 2", action: "PICK", side: "BLUE", label: "Blue Pick 4" },
  { phase: "Pick Phase 2", action: "PICK", side: "BLUE", label: "Blue Pick 5" },
  { phase: "Pick Phase 2", action: "PICK", side: "RED", label: "Red Pick 5" },
];

export function normalizeChampKey(name: string): string {
  return name.trim().toLowerCase().replace(/\s+/g, " ");
}

export function computeFearlessLocks(
  priorGames: GameDraft[],
  currentGameNumber: number,
  fearlessMode: FearlessMode,
  myTeamId: string,
  opponentTeamId: string
): { myLocks: Map<string, number>; oppLocks: Map<string, number> } {
  const globalLocks = new Map<string, number>();
  const teamLocks = new Map<string, Map<string, number>>([
    [myTeamId, new Map()],
    [opponentTeamId, new Map()],
  ]);

  const sorted = [...priorGames].sort((a, b) => a.game_number - b.game_number);
  for (const game of sorted) {
    if (game.game_number >= currentGameNumber) continue;
    for (const [tid, picks] of [
      [game.blue_team_id, game.blue_picks],
      [game.red_team_id, game.red_picks],
    ] as const) {
      if (!teamLocks.has(tid)) teamLocks.set(tid, new Map());
      const tMap = teamLocks.get(tid)!;
      for (const p of picks) {
        const ck = normalizeChampKey(p.champion);
        if (!ck) continue;
        if (!globalLocks.has(ck)) globalLocks.set(ck, game.game_number);
        if (!tMap.has(ck)) tMap.set(ck, game.game_number);
      }
    }
  }

  if (fearlessMode === "hard") {
    return { myLocks: new Map(globalLocks), oppLocks: new Map(globalLocks) };
  }
  return {
    myLocks: new Map(teamLocks.get(myTeamId) ?? []),
    oppLocks: new Map(teamLocks.get(opponentTeamId) ?? []),
  };
}

export function validateNextDraftAction(params: {
  champion: string;
  actionType: "BAN" | "PICK";
  actingSide: Side;
  role?: Role | null;
  seriesFormat: SeriesFormat;
  fearlessMode: FearlessMode;
  currentGameNumber: number;
  myTeamId: string;
  opponentTeamId: string;
  mySideCurrentGame: Side;
  priorGames: GameDraft[];
  currentBans: string[];
  currentBluePicks: DraftPick[];
  currentRedPicks: DraftPick[];
  activeDraftStep?: number | null;
}): { valid: boolean; reason: string } {
  const ck = normalizeChampKey(params.champion);
  if (!ck) {
    return { valid: false, reason: "Champion identifier cannot be empty." };
  }

  const maxGames = params.seriesFormat === "Bo3" ? 3 : 5;
  if (params.currentGameNumber < 1 || params.currentGameNumber > maxGames) {
    return {
      valid: false,
      reason: `Game ${params.currentGameNumber} is invalid for ${params.seriesFormat} format.`,
    };
  }

  if (params.activeDraftStep !== undefined && params.activeDraftStep !== null) {
    if (params.activeDraftStep < 0 || params.activeDraftStep >= COMPETITIVE_DRAFT_ORDER.length) {
      return { valid: false, reason: "Draft is already complete (20/20 steps)." };
    }
    const step = COMPETITIVE_DRAFT_ORDER[params.activeDraftStep];
    if (params.actionType !== step.action || params.actingSide !== step.side) {
      return {
        valid: false,
        reason: `Invalid stage turn: current turn is ${step.label} (${step.side} ${step.action}), not ${params.actingSide} ${params.actionType}.`,
      };
    }
  }

  const bannedSet = new Set(params.currentBans.map(normalizeChampKey));
  const pickedSet = new Set(
    [...params.currentBluePicks, ...params.currentRedPicks].map((p) =>
      normalizeChampKey(p.champion)
    )
  );

  if (params.actionType === "BAN") {
    if (params.currentBans.length >= 10) {
      return { valid: false, reason: "Maximum 10 bans per game reached." };
    }
    if (bannedSet.has(ck)) {
      return { valid: false, reason: `Duplicate ban: '${params.champion}' is already banned.` };
    }
    if (pickedSet.has(ck)) {
      return {
        valid: false,
        reason: `Invalid ban: '${params.champion}' has already been picked in Game ${params.currentGameNumber}.`,
      };
    }
    return { valid: true, reason: "Valid ban." };
  }

  // PICK validation
  const sidePicks =
    params.actingSide === "BLUE" ? params.currentBluePicks : params.currentRedPicks;
  if (sidePicks.length >= 5) {
    return { valid: false, reason: `${params.actingSide} side already has 5 picks.` };
  }
  if (bannedSet.has(ck)) {
    return {
      valid: false,
      reason: `Invalid pick: '${params.champion}' is banned in Game ${params.currentGameNumber}.`,
    };
  }
  if (pickedSet.has(ck)) {
    return {
      valid: false,
      reason: `Duplicate pick: '${params.champion}' is already selected in Game ${params.currentGameNumber}.`,
    };
  }

  const { myLocks, oppLocks } = computeFearlessLocks(
    params.priorGames,
    params.currentGameNumber,
    params.fearlessMode,
    params.myTeamId,
    params.opponentTeamId
  );
  const sideLocks = params.actingSide === params.mySideCurrentGame ? myLocks : oppLocks;
  const lockedInGame = sideLocks.get(ck);
  if (lockedInGame !== undefined) {
    return {
      valid: false,
      reason: `Fearless rule violation (${params.fearlessMode.toUpperCase()}): '${params.champion}' was locked in Game ${lockedInGame} and cannot be picked by ${params.actingSide} in Game ${params.currentGameNumber}.`,
    };
  }

  if (params.role && sidePicks.some((p) => p.role === params.role)) {
    return {
      valid: false,
      reason: `Duplicate role on ${params.actingSide}: ${params.role} is already filled.`,
    };
  }

  return { valid: true, reason: "Valid pick." };
}
