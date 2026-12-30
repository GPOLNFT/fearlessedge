from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

Role = Literal["TOP", "JGL", "MID", "BOT", "SUP"]
Side = Literal["BLUE", "RED"]
FearlessMode = Literal["hard", "soft"]
SeriesFormat = Literal["Bo3", "Bo5"]
DamageType = Literal["AD", "AP", "MIXED", "UTIL"]
DataMode = Literal["demo", "live"]
ConfidenceLevel = Literal["HIGH", "MEDIUM", "LOW", "INSUFFICIENT"]
EvidenceBasis = Literal["observed", "statistical", "heuristic", "insufficient_data"]


class DataProvenance(BaseModel):
    data_mode: DataMode
    is_synthetic: bool
    data_source: str
    matches_count: int
    series_count: int
    head_to_head_matches: int = 0
    head_to_head_series: int = 0
    observations_count: int = 0
    last_updated: str
    basis: EvidenceBasis
    confidence_level: ConfidenceLevel
    note: str = ""


class DraftPick(BaseModel):
    champion: str
    role: Optional[Role] = None
    player_name: Optional[str] = None
    side: Side
    order: int = 0


class GameDraft(BaseModel):
    game_number: int = Field(ge=1, le=5)
    blue_team_id: str
    red_team_id: str
    winner_side: Optional[Side] = None
    duration_seconds: int = 0
    blue_bans: List[str] = Field(default_factory=list)
    red_bans: List[str] = Field(default_factory=list)
    blue_picks: List[DraftPick] = Field(default_factory=list)
    red_picks: List[DraftPick] = Field(default_factory=list)


class MacroEvent(BaseModel):
    game_number: int
    timestamp_sec: float
    event_type: Literal[
        "first_blood",
        "kill",
        "dragon",
        "voidgrub",
        "herald",
        "baron",
        "tower",
    ]
    team_id: str
    side: Side
    lane: Optional[Literal["TOP", "JGL", "MID", "BOT", "RIVER"]] = None
    actor_name: Optional[str] = None
    target_name: Optional[str] = None
    x: Optional[float] = None
    y: Optional[float] = None


class PlayerGameStat(BaseModel):
    game_number: int
    team_id: str
    player_id: str
    player_name: str
    role: Role
    champion: str
    won: bool
    kills: int = 0
    deaths: int = 0
    assists: int = 0
    cs_at_15: int = 0
    gold_diff_at_15: int = 0


class ParsedSeries(BaseModel):
    series_id: str
    tournament_name: str
    date: str
    format: SeriesFormat = "Bo3"
    patch: str = "16.2"
    blue_team_id: str
    blue_team_name: str
    red_team_id: str
    red_team_name: str
    games: List[GameDraft] = Field(default_factory=list)
    macro_events: List[MacroEvent] = Field(default_factory=list)
    player_stats: List[PlayerGameStat] = Field(default_factory=list)
    source_file: Optional[str] = None
    is_synthetic: bool = False
    data_source: str = "Uploaded GRID JSONL"
    imported_at: str = ""
    raw_preview_lines: List[str] = Field(default_factory=list)


class ChampionPoolEntry(BaseModel):
    champion: str
    ddragon: str = ""
    damage_type: DamageType = "AD"
    traits: List[str] = Field(default_factory=list)
    blind_safe: bool = True
    games: int
    wins: int
    raw_win_rate: float
    smoothed_win_rate: float
    avg_kda: float
    avg_gold_diff_15: float
    comfort_score: float
    last_played_date: str
    is_locked: bool = False
    locked_in_game: Optional[int] = None
    locked_by_side: Optional[Side] = None
    is_current_banned: bool = False
    is_current_picked: bool = False
    status: Literal["AVAILABLE", "LOCKED_FEARLESS", "BANNED", "PICKED"] = "AVAILABLE"


class PlayerPoolSummary(BaseModel):
    player_name: str
    role: Role
    total_games_analyzed: int
    total_unique_champions: int
    remaining_champions: int
    remaining_comfort_champions: int
    remaining_blind_safe: int = 0
    pool_survival_pct: float
    depletion_risk: Literal["HEALTHY", "WARNING", "CRITICAL", "INSUFFICIENT_DATA"]
    confidence: ConfidenceLevel = "MEDIUM"
    champions: List[ChampionPoolEntry]


class BanRecommendation(BaseModel):
    action: Literal["BAN", "PICK"] = "BAN"
    champion: str
    ddragon: str = ""
    target_role: Role
    target_player: str
    comfort_score: float
    smoothed_win_rate: float
    games_played: int
    comfort_share_removed_pct: float
    pinch_score: float
    reason: str
    evidence_summary: str = ""
    pool_impact: str = ""
    alternatives: List[str] = Field(default_factory=list)
    sample_size: int = 0
    confidence: ConfidenceLevel = "LOW"
    basis: EvidenceBasis = "heuristic"
    priority_score: Optional[float] = None
    opportunity_cost: str = ""
    counterfactual_impact: str = ""


class CompAnalysis(BaseModel):
    picks_count: int
    ad_count: int
    ap_count: int
    mixed_count: int
    engage_score: int
    frontline_score: int
    waveclear_score: int
    early_score: int
    scaling_score: int
    win_condition: str = "Developing"
    tempo_window: str = "Pending picks"
    warnings: List[str] = Field(default_factory=list)


class DuoSynergy(BaseModel):
    pair_type: str
    role_a: Role
    player_a: str
    champ_a: str
    role_b: Role
    player_b: str
    champ_b: str
    games: int
    wins: int
    win_rate_pct: float
    available_now: bool
    confidence: ConfidenceLevel = "LOW"


class DraftEdgeSummary(BaseModel):
    blue_edge_pct: float = 50.0
    red_edge_pct: float = 50.0
    favored_side: Literal["BLUE", "RED", "EVEN"] = "EVEN"
    headline: str = "Even draft state (heuristic)"
    rationale: str = ""
    is_heuristic: bool = True


class FlexThreat(BaseModel):
    champion: str
    possible_roles: List[Role]
    constrained_roles: List[Role] = Field(default_factory=list)
    summary: str


class DraftStepAdvice(BaseModel):
    step_index: int
    phase: str
    action: Literal["BAN", "PICK", "COMPLETE"]
    side: Optional[Side] = None
    label: str
    recommendations: List[BanRecommendation] = Field(default_factory=list)
    fallback_note: Optional[str] = None


class LockedChampionInfo(BaseModel):
    champion: str
    game_number: int
    team_id: str
    side: Side
    player_name: Optional[str] = None
    role: Optional[Role] = None


class DraftValidationResult(BaseModel):
    valid: bool
    reason: str


class DraftActionCheckRequest(BaseModel):
    champion: str
    action_type: Literal["BAN", "PICK"]
    acting_side: Side
    role: Optional[Role] = None
    series_format: SeriesFormat = "Bo5"
    fearless_mode: FearlessMode = "hard"
    current_game_number: int = Field(default=1, ge=1, le=5)
    my_team_id: str
    opponent_team_id: str
    my_side_current_game: Side = "BLUE"
    prior_games: List[GameDraft] = Field(default_factory=list)
    current_bans: List[str] = Field(default_factory=list)
    current_blue_picks: List[DraftPick] = Field(default_factory=list)
    current_red_picks: List[DraftPick] = Field(default_factory=list)
    active_draft_step: Optional[int] = None


class FearlessSimulationRequest(BaseModel):
    data_mode: DataMode = "demo"
    my_team_id: str
    opponent_team_id: str
    series_format: SeriesFormat = "Bo5"
    fearless_mode: FearlessMode = "hard"
    current_game_number: int = Field(default=3, ge=1, le=5)
    my_side_current_game: Side = "BLUE"
    prior_games: List[GameDraft] = Field(default_factory=list)
    current_bans: List[str] = Field(default_factory=list)
    current_blue_picks: List[DraftPick] = Field(default_factory=list)
    current_red_picks: List[DraftPick] = Field(default_factory=list)
    active_draft_step: int = Field(default=0, ge=0, le=20)
    live_series: Optional[List[ParsedSeries]] = None


class LiveMacroRequest(BaseModel):
    data_mode: DataMode = "live"
    live_series: Optional[List[ParsedSeries]] = None


class StarterPresetRequest(BaseModel):
    preset: Literal["cloud9-bundle", "cloud9-tl-bo5", "cloud9-fly-bo3", "t1-geng-bo5"] = "cloud9-bundle"


class StarterSeriesCatalogItem(BaseModel):
    series_id: str
    event: str
    stage: str
    scheduled_start: str
    teams: str
    file: str


class StarterFilesLoadRequest(BaseModel):
    filenames: List[str] = Field(min_length=1, max_length=4)


class CounterfactualAlternative(BaseModel):
    action: Literal["BAN", "PICK"]
    champion: str
    target_role: Role
    strategic_utility: float
    opponent_impact: str
    own_team_cost: str
    flex_impact: str
    future_series_impact: str
    evidence_summary: str
    uncertainty_note: str
    confidence: ConfidenceLevel = "LOW"
    why_chosen_or_rejected: str = ""
    utility_breakdown: Dict[str, float] = Field(default_factory=dict)


class CounterfactualDecision(BaseModel):
    step_index: int
    turn_label: str
    recommended: CounterfactualAlternative
    alternatives: List[CounterfactualAlternative] = Field(default_factory=list)
    decision_summary: str
    my_comp_uncertainty: bool = False
    basis: EvidenceBasis = "heuristic"


class FearlessSimulationResponse(BaseModel):
    provenance: DataProvenance
    my_team_id: str
    my_team_name: str
    opponent_team_id: str
    opponent_team_name: str
    series_format: SeriesFormat
    fearless_mode: FearlessMode
    current_game_number: int
    locked_champions: List[LockedChampionInfo]
    opponent_locked_count: int
    total_locked_count: int
    opponent_pools: List[PlayerPoolSummary]
    my_pools: List[PlayerPoolSummary]
    ban_recommendations: List[BanRecommendation]
    pick_denial_recommendations: List[BanRecommendation]
    critical_pinch_alerts: List[str]
    blue_comp: CompAnalysis
    red_comp: CompAnalysis
    opponent_duos: List[DuoSynergy] = Field(default_factory=list)
    my_duos: List[DuoSynergy] = Field(default_factory=list)
    draft_step_advice: Optional[DraftStepAdvice] = None
    draft_edge: Optional[DraftEdgeSummary] = None
    how_to_win_insights: List[str] = Field(default_factory=list)
    flex_threats: List[FlexThreat] = Field(default_factory=list)
    counterfactual_decision: Optional[CounterfactualDecision] = None


class RoleCollapsePoint(BaseModel):
    game_number: int
    is_projection: bool
    remaining_comfort: int
    remaining_total: int
    survival_pct: float
    assumed_picks: List[str] = Field(default_factory=list)
    risk: Literal["HEALTHY", "WARNING", "CRITICAL", "INSUFFICIENT_DATA"]


class RoleCollapseCurve(BaseModel):
    role: Role
    player_name: str
    baseline_comfort: int
    baseline_total: int
    historical_evidence_games: int
    points: List[RoleCollapsePoint]


class ScoutingDossierResponse(BaseModel):
    provenance: DataProvenance
    matchup_title: str
    generated_by: str
    series_format: SeriesFormat
    fearless_mode: FearlessMode
    recommended_side: Optional[Side] = None
    side_rationale: str
    executive_verdict: str
    assumptions_summary: List[str] = Field(default_factory=list)
    opponent_collapse_curves: List[RoleCollapseCurve]
    priority_ban_plan: List[BanRecommendation]
    duo_threats: List[DuoSynergy]
    macro_counter_bullets: List[str]
    markdown_report: str


class TimeWindowStat(BaseModel):
    window: str
    avg_kills: float
    avg_deaths: float
    kill_share_pct: float
    objective_count: float


class LanePressureStat(BaseModel):
    lane: Literal["TOP", "JGL", "MID", "BOT"]
    early_kill_participation_pct: float
    first_blood_share_pct: float
    first_tower_share_pct: float
    avg_gold_diff_15: Optional[float] = None
    pressure_index: Optional[float] = None


class HeatmapPoint(BaseModel):
    x: float
    y: float
    event_type: str
    timestamp_sec: float
    lane: str


class MacroFingerprintResponse(BaseModel):
    provenance: DataProvenance
    team_id: str
    team_name: str
    games_analyzed: int
    series_analyzed: int
    sample_sufficient: bool
    win_rate_pct: Optional[float] = None
    blue_win_rate_pct: Optional[float] = None
    red_win_rate_pct: Optional[float] = None
    first_blood_rate_pct: Optional[float] = None
    avg_first_blood_sec: Optional[float] = None
    first_dragon_rate_pct: Optional[float] = None
    avg_first_dragon_sec: Optional[float] = None
    first_voidgrub_rate_pct: Optional[float] = None
    avg_first_voidgrub_sec: Optional[float] = None
    voidgrub_over_dragon_priority_pct: Optional[float] = None
    first_tower_rate_pct: Optional[float] = None
    avg_first_tower_sec: Optional[float] = None
    avg_game_duration_sec: Optional[float] = None
    early_aggression_index: Optional[float] = None
    calculation_notes: Dict[str, str] = Field(default_factory=dict)
    time_windows: List[TimeWindowStat]
    lane_pressure: List[LanePressureStat]
    early_heatmap_points: List[HeatmapPoint]


class TeamSummary(BaseModel):
    team_id: str
    team_name: str
    region: str
    games_played: int
    series_played: int
    win_rate_pct: float
    roster: Dict[Role, str]
    data_mode: DataMode = "demo"
    is_synthetic: bool = True


class GridImportRequest(BaseModel):
    series_id: str
