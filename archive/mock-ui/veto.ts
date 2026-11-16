export type MarketRegime =
  | "SELECTIVE_MOMENTUM"
  | "TRENDING_CALM"
  | "CHOPPY_MEAN_REVERT"
  | "HIGH_VOL_DEFENSIVE"
  | "BLACK_SWAN_LOCKDOWN";

export type CircuitBreakerStatus = "ARMED" | "WARNING" | "ENGAGED";

export type HealthStatus = "HEALTHY" | "DEGRADED" | "INVALIDATED";

export type VerdictType = "APPROVED" | "DOWNSIZED_50" | "VETOED";

export interface InvalidationCondition {
  id: string;
  metric: string;
  mcp_tool: string;
  threshold_label: string;
  current_value: string;
  health_pct: number;
  status: HealthStatus;
}

export interface ActiveThesis {
  id: string;
  ticker: string;
  name: string;
  market: "US" | "SG";
  sector: string;
  direction: "LONG" | "SHORT";
  shares: number;
  entry_price: number;
  current_price: number;
  currency: "USD" | "SGD";
  unrealized_pnl_usd: number;
  unrealized_pnl_pct: number;
  account_risk_pct: number;
  atr_14: number;
  hard_stop_price: number;
  thesis_summary: string;
  integrity_score: number;
  thesis_status: "ACTIVE" | "DEGRADED" | "INVALIDATED_EXITING" | "LIQUIDATED";
  opened_at: string;
  invalidation_conditions: InvalidationCondition[];
}

export interface ShadowTracking {
  price_at_decision: number;
  price_now: number;
  hypothetical_shares: number;
  counterfactual_pnl_usd: number;
  counterfactual_pnl_pct: number;
  tracking_window_hrs: number;
  outcome_label: string;
}

export interface CourtroomDebate {
  id: string;
  timestamp: string;
  ticker: string;
  name: string;
  market: "US" | "SG";
  sector: string;
  proposed_direction: "LONG" | "SHORT";
  proposed_shares: number;
  proposed_notional_usd: number;
  catalyst_score: number;
  bull_agent: {
    name: string;
    skill_id: string;
    pitch: string;
    mcp_signals: string[];
  };
  prosecutor_agent: {
    name: string;
    skill_id: string;
    rebuttal: string;
    risk_flags: string[];
    mcp_evidence: string[];
  };
  cro_agent: {
    name: string;
    skill_id: string;
    verdict: VerdictType;
    sizing_adjustment: string;
    verdict_rationale: string;
    sector_exposure_after_pct: number;
  };
  shadow_tracking?: ShadowTracking;
}

export interface QoderSkillSpec {
  id: string;
  path: string;
  title: string;
  role: string;
  schedule_or_trigger: string;
  moomoo_mcp_tools: string[];
  output_contract: string;
  status: "READY_FOR_QODER" | "ACTIVE" | "TRIGGERED";
}

export interface PortfolioTelemetry {
  account_id: string;
  broker_env: string;
  initial_equity_usd: number;
  equity_usd: number;
  total_return_pct: number;
  daily_pnl_usd: number;
  daily_pnl_pct: number;
  daily_drawdown_pct: number;
  max_daily_drawdown_limit_pct: number;
  cumulative_drawdown_pct: number;
  max_cumulative_drawdown_limit_pct: number;
  sharpe_estimate: number;
  sortino_estimate: number;
  win_rate_pct: number;
  veto_rate_pct: number;
  regime: MarketRegime;
  regime_rationale: string;
  risk_multiplier: number;
  circuit_breaker_status: CircuitBreakerStatus;
  counterfactual_capital_saved_usd: number;
  vetoed_trades_count: number;
  executed_trades_count: number;
  sector_exposure: {
    sector: string;
    exposure_pct: number;
    cap_pct: number;
  }[];
}

export interface DailyPostMortem {
  date: string;
  headline: string;
  what_worked: string[];
  what_failed: string[];
  veto_highlight: string;
  rule_refinement_proposed: string;
}

export interface CockpitState {
  schema_version: string;
  last_updated: string;
  portfolio_telemetry: PortfolioTelemetry;
  active_theses: ActiveThesis[];
  courtroom_debates: CourtroomDebate[];
  qoder_skills: QoderSkillSpec[];
  daily_post_mortem: DailyPostMortem;
}

export type ChaosScenarioId =
  | "FLASH_CRASH_QQQ"
  | "EARNINGS_GUIDANCE_MISS"
  | "LIQUIDITY_FREEZE_SGX";

export interface ChaosTimelineStep {
  delay_ms: number;
  agent: "MOOMOO_MCP" | "REGIME_RADAR" | "THESIS_PROSECUTOR" | "CRO_GOVERNOR";
  severity: "INFO" | "WARN" | "CRITICAL" | "ACTION";
  message: string;
  mcp_call?: string;
}

export interface ChaosScenario {
  id: ChaosScenarioId;
  label: string;
  short_label: string;
  subtitle: string;
  shock_badge: string;
  steps: ChaosTimelineStep[];
}
