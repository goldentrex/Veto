import metaJson from "../../assets/data/meta.json";
import cockpitJson from "../../assets/data/cockpit.json";
import accountJson from "../../assets/data/account.json";
import scorecardsJson from "../../assets/data/scorecards.json";
import universeJson from "../../assets/data/universe.json";
import policyJson from "../../assets/data/policy.json";
import backtestJson from "../../assets/data/backtest.json";
import equityHistoryJson from "../../assets/data/equity_history.json";
import metricsJson from "../../assets/data/metrics.json";

export const metrics = metricsJson;

export const meta = metaJson;
export const cockpit = cockpitJson as any;
export const account = accountJson as any;
export const scorecards = scorecardsJson as any;
export const universe = universeJson;
export const policy = policyJson as any;
export const backtest = backtestJson as any;
export const equityHistory = equityHistoryJson as { ts: string; equity: number }[];

export const provisional: boolean = meta.provisional;

// Mechanism constants — verified against docs/risk-policy.v1.md (gate table)
// and config/policy.yaml. Labels only; all counts come from real data below.
export const GATES: { id: string; label: string; action: string }[] = [
  { id: "R1", label: "account / market", action: "VETO" },
  { id: "R2", label: "price & cap floors", action: "HOLD/VETO" },
  { id: "R3", label: "single-name cap", action: "DOWNSIZE" },
  { id: "R4", label: "diversification", action: "VETO" },
  { id: "R5", label: "order count", action: "VETO" },
  { id: "R6", label: "position count", action: "VETO" },
  { id: "R7", label: "risk per trade", action: "DOWNSIZE" },
  { id: "R8", label: "portfolio heat", action: "HOLD/DOWNSIZE" },
  { id: "R9", label: "gross exposure", action: "DOWNSIZE" },
  { id: "R10", label: "daily loss", action: "VETO/FLATTEN" },
  { id: "R11", label: "drawdown", action: "DOWNSIZE/VETO" },
  { id: "R12", label: "loser streak", action: "DOWNSIZE" },
  { id: "R13", label: "session windows", action: "VETO" },
  { id: "R14", label: "calendar / cutoffs", action: "VETO" },
  { id: "R15", label: "evidence freshness", action: "HOLD" },
  { id: "R16", label: "stop required", action: "VETO" },
  { id: "R17", label: "no re-entry / average-down", action: "VETO" },
  { id: "R18", label: "leveraged products", action: "VETO/DOWNSIZE" },
  { id: "R19", label: "edge vs friction", action: "SKIP" },
  { id: "R20", label: "fill verification", action: "VETO/HOLD" },
];

export type Sleeve = { key: string; name: string; weight: number; note: string };
export const sleeves: Sleeve[] = [
  ...Object.entries(policy.sleeves as Record<string, any>)
    .filter(([key]) => /^[A-F]$/.test(key))
    .map(([key, s]) => ({
    key,
    name: s.name as string,
    weight: s.weight as number,
    note:
      key === "B"
        ? "disabled — negative OOS"
        : key === "A"
          ? "intraday · flat 15:50 ET"
          : key === "C"
            ? "2–5 day swing"
            : key === "D"
              ? "event-driven"
              : "weekly ETF core",
  })),
  { key: "F", name: "VWAP mean reversion (researched)", weight: 0, note: "rejected — 0 OOS trades" },
];

// Real gate flags, live sessions only (scorecard gate.by_rule.<rule>.live.flagged)
export const gateFlagsLive: { id: string; flagged: number }[] = GATES.map((g) => ({
  id: g.id,
  flagged: scorecards?.gate?.by_rule?.[g.id]?.live?.flagged ?? 0,
}));
export const totalGateFlagsLive = gateFlagsLive.reduce((a, g) => a + g.flagged, 0);

export const usage = cockpit.usage as {
  totals: { runs: number; credits: number; model_credits: number; sandbox_credits: number };
  by_model: { model: string; runs: number; credits: number; agents: string[] }[];
  latest_phase_runs: { phase: string; credits: number | null; status: string; model: string | null }[];
};

export const curves = cockpit.curves as {
  date: string;
  points: { as_of_et: string; veto: number | null; shadow: number | null; agent_veto: number | null; baseline: number | null; label?: string | null }[];
}[];

export const competitionEquity: number = metrics.performance?.final_equity ?? cockpit.competition?.equity ?? account.total_equity;
export const START_EQUITY = 100000;
export const distinctTickers: string[] = metrics.trading?.distinct_tickers ?? [];
export const roundTrips: number = metrics.trading?.round_trips ?? 0;
export const submissionStatus = metrics.submission_status?.state ?? (provisional ? "window_open" : "final_verified");
export const spyReturn: number | null = metrics.spy_buy_hold?.return_pct ?? null;
export const vsSpy: number | null = metrics.vs_spy_pct_points ?? null;

export const decisions = cockpit.decisions as {
  date: string;
  ts: string;
  phase: string;
  action: string;
  rule_ids: string[];
  symbol?: string;
  side?: string;
  qty?: number;
  proposal_id?: string;
  sleeve?: string;
}[];
export const liveDecisions = decisions.filter((d) => d.date >= "2026-11-17");
export const liveHolds = liveDecisions.filter((d) => d.action === "HOLD").length;
export const liveVetoes = liveDecisions.filter((d) => d.action === "VETO").length;
export const firstVeto = liveDecisions.find((d) => d.action === "VETO" && d.symbol) ?? null;

const competitionOrders = (cockpit.competition?.orders_raw ?? []) as any[];
export const competitionFills = metrics.trading.fills;
export const competitionOrdersToday = cockpit.competition?.orders_today ?? account.orders_today ?? 0;

export const fmtUsd = (v: number, digits = 0) =>
  "$" + v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const fmtPct = (v: number, digits = 2) =>
  (v >= 0 ? "+" : "") + v.toFixed(digits) + "%";