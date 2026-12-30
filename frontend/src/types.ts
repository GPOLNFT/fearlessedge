export type Role = "TOP" | "JGL" | "MID" | "BOT" | "SUP";
export type Side = "BLUE" | "RED";
export type FearlessMode = "hard" | "soft";
export type SeriesFormat = "Bo3" | "Bo5";
export type DamageType = "AD" | "AP" | "MIXED" | "UTIL";
export type DataMode = "demo" | "live";
export type ConfidenceLevel = "HIGH" | "MEDIUM" | "LOW" | "INSUFFICIENT";
export type EvidenceBasis = "observed" | "statistical" | "heuristic" | "insufficient_data";

export interface DataProvenance {
  data_mode: DataMode;
  is_synthetic: boolean;
  data_source: string;
  matches_count: number;
  series_count: number;
  head_to_head_matches?: number;
  head_to_head_series?: number;
  observations_count: number;
  last_updated: string;
  basis: EvidenceBasis;
  confidence_level: ConfidenceLevel;
  note: string;
}

export interface TeamSummary {
  team_id: string;
  team_name: string;
  region: string;
  games_played: number;
  series_played: number;
  win_rate_pct: number;
  roster: Record<string, string>;
  data_mode: DataMode;
  is_synthetic: boolean;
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
  is_synthetic: boolean;
  data_source: string;
  imported_at: string;
  raw_preview_lines?: string[];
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
  depletion_risk: "HEALTHY" | "WARNING" | "CRITICAL" | "INSUFFICIENT_DATA";
  confidence: ConfidenceLevel;
  champions: ChampionPoolEntry[];
}

export interface BanRecommendation {
  action: "BAN" | "PICK";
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
  evidence_summary: string;
  pool_impact: string;
  alternatives: string[];
  sample_size: number;
  confidence: ConfidenceLevel;
  basis: EvidenceBasis;
  priority_score?: number | null;
  opportunity_cost?: string;
  counterfactual_impact?: string;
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
  win_condition?: string;
  tempo_window?: string;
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
  confidence: ConfidenceLevel;
}

export interface DraftEdgeSummary {
  blue_edge_pct: number;
  red_edge_pct: number;
  favored_side: "BLUE" | "RED" | "EVEN";
  headline: string;
  rationale: string;
  is_heuristic: boolean;
}

export interface FlexThreat {
  champion: string;
  possible_roles: Role[];
  constrained_roles: Role[];
  summary: string;
}

export interface StarterSeriesCatalogItem {
  series_id: string;
  event: string;
  stage: string;
  scheduled_start: string;
  teams: string;
  file: string;
}

export interface DraftStepAdvice {
  step_index: number;
  phase: string;
  action: "BAN" | "PICK" | "COMPLETE";
  side?: Side | null;
  label: string;
  recommendations: BanRecommendation[];
  fallback_note?: string | null;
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
  data_mode: DataMode;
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
  live_series?: ParsedSeries[];
}

export interface CounterfactualAlternative {
  action: "BAN" | "PICK";
  champion: string;
  target_role: Role;
  strategic_utility: number;
  opponent_impact: string;
  own_team_cost: string;
  flex_impact: string;
  future_series_impact: string;
  evidence_summary: string;
  uncertainty_note: string;
  confidence: ConfidenceLevel;
  why_chosen_or_rejected: string;
  utility_breakdown?: Record<string, number>;
}

export interface CounterfactualDecision {
  step_index: number;
  turn_label: string;
  recommended: CounterfactualAlternative;
  alternatives: CounterfactualAlternative[];
  decision_summary: string;
  my_comp_uncertainty: boolean;
  basis: EvidenceBasis;
}

export interface FearlessSimulationResponse {
  provenance: DataProvenance;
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
  draft_edge?: DraftEdgeSummary | null;
  how_to_win_insights?: string[];
  flex_threats?: FlexThreat[];
  counterfactual_decision?: CounterfactualDecision | null;
}

export interface RoleCollapsePoint {
  game_number: number;
  is_projection: boolean;
  remaining_comfort: number;
  remaining_total: number;
  survival_pct: number;
  assumed_picks: string[];
  risk: "HEALTHY" | "WARNING" | "CRITICAL" | "INSUFFICIENT_DATA";
}

export interface RoleCollapseCurve {
  role: Role;
  player_name: string;
  baseline_comfort: number;
  baseline_total: number;
  historical_evidence_games: number;
  points: RoleCollapsePoint[];
}

export interface ScoutingDossierResponse {
  provenance: DataProvenance;
  matchup_title: string;
  generated_by: string;
  series_format: SeriesFormat;
  fearless_mode: FearlessMode;
  recommended_side?: Side | null;
  side_rationale: string;
  executive_verdict: string;
  assumptions_summary: string[];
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
  avg_gold_diff_15: number | null;
  pressure_index: number | null;
}

export interface HeatmapPoint {
  x: number;
  y: number;
  event_type: string;
  timestamp_sec: number;
  lane: string;
}

export interface MacroFingerprintResponse {
  provenance: DataProvenance;
  team_id: string;
  team_name: string;
  games_analyzed: number;
  series_analyzed: number;
  sample_sufficient: boolean;
  win_rate_pct: number | null;
  blue_win_rate_pct: number | null;
  red_win_rate_pct: number | null;
  first_blood_rate_pct: number | null;
  avg_first_blood_sec: number | null;
  first_dragon_rate_pct: number | null;
  avg_first_dragon_sec: number | null;
  first_voidgrub_rate_pct: number | null;
  avg_first_voidgrub_sec: number | null;
  voidgrub_over_dragon_priority_pct: number | null;
  first_tower_rate_pct: number | null;
  avg_first_tower_sec: number | null;
  avg_game_duration_sec: number | null;
  early_aggression_index: number | null;
  calculation_notes: Record<string, string>;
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

export interface GridStatus {
  key_configured: boolean;
  verified_connected: boolean;
  last_verified_at: string | null;
  last_error: string | null;
  live_series_loaded: number;
}
