export type Role = "TOP" | "JGL" | "MID" | "BOT" | "SUP";
export type Side = "BLUE" | "RED";
export type FearlessMode = "hard" | "soft";
export type SeriesFormat = "Bo3" | "Bo5";
export type DamageType = "AD" | "AP" | "MIXED" | "UTIL";

export interface TeamSummary {
  team_id: string;
  team_name: string;
  region: string;
  games_played: number;
  series_played: number;
  win_rate_pct: number;
  roster: Record<string, string>;
}

export interface DraftPick {
  champion: string;
  role?: Role | null;
  player_name?: string | null;
  side: Side;
  order?: number;
}

export interface GameDraft {
  game_number: number;
  blue_team_id: string;
  red_team_id: string;
  winner_side?: Side | null;
  duration_seconds: number;
  blue_bans: string[];
  red_bans: string[];
  blue_picks: DraftPick[];
  red_picks: DraftPick[];
}

export interface ParsedSeries {
  series_id: string;
  tournament_name: string;
  date: string;
  format: SeriesFormat;
  patch: string;
  blue_team_id: string;
  blue_team_name: string;
  red_team_id: string;
  red_team_name: string;
  games: GameDraft[];
  source_file?: string | null;
}

export interface ChampionPoolEntry {
  champion: string;
  ddragon: string;
  damage_type: DamageType;
  traits: string[];
  blind_safe: boolean;
  games: number;
  wins: number;
  raw_win_rate: number;
  smoothed_win_rate: number;
  avg_kda: number;
  avg_gold_diff_15: number;
  comfort_score: number;
  last_played_date: string;
  is_locked: boolean;
  locked_in_game?: number | null;
  locked_by_side?: Side | null;
  is_current_banned: boolean;
  is_current_picked: boolean;
  status: "AVAILABLE" | "LOCKED_FEARLESS" | "BANNED" | "PICKED";
}

export interface PlayerPoolSummary {
  player_name: string;
  role: Role;
  total_games_analyzed: number;
  total_unique_champions: number;
  remaining_champions: number;
  remaining_comfort_champions: number;
  remaining_blind_safe: number;
  pool_survival_pct: number;
  depletion_risk: "HEALTHY" | "WARNING" | "CRITICAL";
  champions: ChampionPoolEntry[];
}

export interface BanRecommendation {
  champion: string;
  ddragon: string;
  target_role: Role;
  target_player: string;
  comfort_score: number;
  smoothed_win_rate: number;
  games_played: number;
  comfort_share_removed_pct: number;
  pinch_score: number;
  reason: string;
}

export interface CompAnalysis {
  picks_count: number;
  ad_count: number;
  ap_count: number;
  mixed_count: number;
  engage_score: number;
  frontline_score: number;
  waveclear_score: number;
  early_score: number;
  scaling_score: number;
  warnings: string[];
}

export interface DuoSynergy {
  pair_type: string;
  role_a: Role;
  player_a: string;
  champ_a: string;
  role_b: Role;
  player_b: string;
  champ_b: string;
  games: number;
  wins: number;
  win_rate_pct: number;
  available_now: boolean;
}

export interface DraftStepAdvice {
  step_index: number;
  phase: string;
  action: "BAN" | "PICK" | "COMPLETE";
  side?: Side | null;
  label: string;
  recommendations: BanRecommendation[];
}

export interface LockedChampionInfo {
  champion: string;
  game_number: number;
  team_id: string;
  side: Side;
  player_name?: string | null;
  role?: Role | null;
}

export interface FearlessSimulationRequest {
  my_team_id: string;
  opponent_team_id: string;
  series_format: SeriesFormat;
  fearless_mode: FearlessMode;
  current_game_number: number;
  my_side_current_game: Side;
  prior_games: GameDraft[];
  current_bans: string[];
  current_blue_picks: DraftPick[];
  current_red_picks: DraftPick[];
  active_draft_step: number;
}

export interface FearlessSimulationResponse {
  my_team_id: string;
  my_team_name: string;
  opponent_team_id: string;
  opponent_team_name: string;
  series_format: SeriesFormat;
  fearless_mode: FearlessMode;
  current_game_number: number;
  locked_champions: LockedChampionInfo[];
  opponent_locked_count: number;
  total_locked_count: number;
  opponent_pools: PlayerPoolSummary[];
  my_pools: PlayerPoolSummary[];
  ban_recommendations: BanRecommendation[];
  pick_denial_recommendations: BanRecommendation[];
  critical_pinch_alerts: string[];
  blue_comp: CompAnalysis;
  red_comp: CompAnalysis;
  opponent_duos: DuoSynergy[];
  my_duos: DuoSynergy[];
  draft_step_advice?: DraftStepAdvice | null;
}

export interface RoleCollapsePoint {
  game_number: number;
  remaining_comfort: number;
  remaining_total: number;
  survival_pct: number;
  risk: "HEALTHY" | "WARNING" | "CRITICAL";
}

export interface RoleCollapseCurve {
  role: Role;
  player_name: string;
  baseline_comfort: number;
  baseline_total: number;
  points: RoleCollapsePoint[];
}

export interface ScoutingDossierResponse {
  matchup_title: string;
  generated_by: string;
  series_format: SeriesFormat;
  fearless_mode: FearlessMode;
  recommended_side: Side;
  side_rationale: string;
  executive_verdict: string;
  opponent_collapse_curves: RoleCollapseCurve[];
  priority_ban_plan: BanRecommendation[];
  duo_threats: DuoSynergy[];
  macro_counter_bullets: string[];
  markdown_report: string;
}

export interface TimeWindowStat {
  window: string;
  avg_kills: number;
  avg_deaths: number;
  kill_share_pct: number;
  objective_count: number;
}

export interface LanePressureStat {
  lane: "TOP" | "JGL" | "MID" | "BOT";
  early_kill_participation_pct: number;
  first_blood_share_pct: number;
  first_tower_share_pct: number;
  avg_gold_diff_15: number;
  pressure_index: number;
}

export interface HeatmapPoint {
  x: number;
  y: number;
  event_type: string;
  timestamp_sec: number;
  lane: string;
}

export interface MacroFingerprintResponse {
  team_id: string;
  team_name: string;
  games_analyzed: number;
  series_analyzed: number;
  win_rate_pct: number;
  blue_win_rate_pct: number;
  red_win_rate_pct: number;
  first_blood_rate_pct: number;
  avg_first_blood_sec: number | null;
  first_dragon_rate_pct: number;
  avg_first_dragon_sec: number | null;
  first_voidgrub_rate_pct: number;
  avg_first_voidgrub_sec: number | null;
  voidgrub_over_dragon_priority_pct: number;
  first_tower_rate_pct: number;
  avg_first_tower_sec: number | null;
  avg_game_duration_sec: number;
  early_aggression_index: number;
  time_windows: TimeWindowStat[];
  lane_pressure: LanePressureStat[];
  early_heatmap_points: HeatmapPoint[];
}

export interface GridSeriesItem {
  series_id: string;
  scheduled?: string;
  format: string;
  tournament: string;
  teams: string[];
}
