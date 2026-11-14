"use client";

import React, { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import initialCockpitJson from "../../public/data/cockpit_state.json";
import initialEventsJson from "../../public/data/events.json";
import {
  ActiveThesis,
  ChaosScenario,
  ChaosScenarioId,
  ChaosTimelineStep,
  CockpitState,
  CourtroomDebate,
} from "@/types/veto";
import {
  RotateCcw,
  Terminal,
  Flame,
  Wifi,
  Plus,
  X,
  Sun,
  Moon,
  SlidersHorizontal,
} from "lucide-react";
import { PortfolioChartPanel } from "@/components/PortfolioChartPanel";
import { PositionsPanel } from "@/components/PositionsPanel";
import AgentFeedPanel from "@/components/AgentFeedPanel";
import { ContractInspectorModal } from "@/components/ContractInspectorModal";

const EASE_OUT = [0.22, 1, 0.36, 1] as const;

const PITCH_PRESETS: {
  ticker: string;
  name: string;
  market: "US" | "SG";
  sector: string;
  shares: number;
  price: number;
  hint: string;
}[] = [
  {
    ticker: "SG.Z74",
    name: "Singtel",
    market: "SG",
    sector: "SGX Telecom",
    shares: 3000,
    price: 3.24,
    hint: "Institutional inflow · Likely cleared",
  },
  {
    ticker: "US.AMD",
    name: "AMD",
    market: "US",
    sector: "Semiconductors & AI",
    shares: 80,
    price: 142.5,
    hint: "Breaches 25% tech cap · Likely vetoed",
  },
  {
    ticker: "US.MSTR",
    name: "MicroStrategy",
    market: "US",
    sector: "Crypto & High Beta",
    shares: 35,
    price: 318.0,
    hint: "High IV skew + outflow · Likely vetoed",
  },
];

export default function VetoCockpitPage() {
  const [cockpitState, setCockpitState] = useState<CockpitState>(
    () => structuredClone(initialCockpitJson) as unknown as CockpitState
  );
  const [chaosScenarios] = useState<ChaosScenario[]>(
    () => initialEventsJson.chaos_scenarios as unknown as ChaosScenario[]
  );

  // Live Qoder /api/cockpit Sync toggle
  const [isLiveSync, setIsLiveSync] = useState(false);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);

  // Interactive Sandbox States
  const [overriddenDebateIds, setOverriddenDebateIds] = useState<string[]>([]);
  const [sectorCapOverridePct, setSectorCapOverridePct] = useState<number>(25);
  const [dailyDdOverridePct, setDailyDdOverridePct] = useState<number>(2.5);
  const [regimeMultiplierOverride, setRegimeMultiplierOverride] =
    useState<number>(0.75);

  // Popovers & Modals
  const [isPitchMenuOpen, setIsPitchMenuOpen] = useState(false);
  const [customTicker, setCustomTicker] = useState("SG.Z74");
  const [customName, setCustomName] = useState("Singtel");
  const [customMarket, setCustomMarket] = useState<"US" | "SG">("SG");
  const [customSector, setCustomSector] = useState("SGX Telecom");
  const [customShares, setCustomShares] = useState(3000);
  const [customPrice, setCustomPrice] = useState(3.24);

  const [isChaosMenuOpen, setIsChaosMenuOpen] = useState(false);
  const [activeChaosId, setActiveChaosId] = useState<ChaosScenarioId | null>(
    null
  );
  const [chaosLogs, setChaosLogs] = useState<ChaosTimelineStep[]>([]);
  const [customPitchCounter, setCustomPitchCounter] = useState(109);
  const [isContractModalOpen, setIsContractModalOpen] = useState(false);
  const [isDarkMode, setIsDarkMode] = useState(false);

  const handleToggleTheme = () => {
    setIsDarkMode((prev) => {
      const next = !prev;
      if (typeof document !== "undefined") {
        document.documentElement.classList.toggle("dark", next);
      }
      return next;
    });
  };

  const timersRef = useRef<NodeJS.Timeout[]>([]);

  const clearTimers = () => {
    timersRef.current.forEach((t) => clearTimeout(t));
    timersRef.current = [];
  };

  useEffect(() => {
    return () => clearTimers();
  }, []);

  useEffect(() => {
    if (!isLiveSync) return;

    const fetchLatest = async () => {
      try {
        const res = await fetch("/api/cockpit", { cache: "no-store" });
        if (!res.ok) return;
        const data = await res.json();
        if (data?.cockpit_state) {
          setCockpitState(data.cockpit_state);
          setLastSyncedAt(new Date().toLocaleTimeString());
        }
      } catch {
        // Ignore transient network errors during local dev
      }
    };

    fetchLatest();
    const interval = setInterval(fetchLatest, 2500);
    return () => clearInterval(interval);
  }, [isLiveSync]);

  const handleResetRiskRules = () => {
    setSectorCapOverridePct(25);
    setDailyDdOverridePct(2.5);
    setRegimeMultiplierOverride(0.75);
  };

  const handleResetCockpit = () => {
    clearTimers();
    setActiveChaosId(null);
    setChaosLogs([]);
    setOverriddenDebateIds([]);
    handleResetRiskRules();
    setCockpitState(
      structuredClone(initialCockpitJson) as unknown as CockpitState
    );
  };

  const handleToggleCircuitBreaker = () => {
    setCockpitState((prev) => {
      const nextStatus =
        prev.portfolio_telemetry.circuit_breaker_status === "ENGAGED"
          ? "ARMED"
          : "ENGAGED";
      return {
        ...prev,
        portfolio_telemetry: {
          ...prev.portfolio_telemetry,
          circuit_breaker_status: nextStatus,
          regime:
            nextStatus === "ENGAGED"
              ? "BLACK_SWAN_LOCKDOWN"
              : "SELECTIVE_MOMENTUM",
          risk_multiplier: nextStatus === "ENGAGED" ? 0.0 : 0.75,
        },
      };
    });
  };

  const handleToggleOverrideVeto = (debateId: string) => {
    setOverriddenDebateIds((prev) =>
      prev.includes(debateId)
        ? prev.filter((id) => id !== debateId)
        : [...prev, debateId]
    );
  };

  const handleForceInvalidateThesis = (thesisId: string) => {
    setCockpitState((prev) => ({
      ...prev,
      active_theses: prev.active_theses.map((t) => {
        if (t.id !== thesisId) return t;
        return {
          ...t,
          integrity_score: 0,
          thesis_status: "LIQUIDATED",
          invalidation_conditions: t.invalidation_conditions.map((c, idx) =>
            idx === 1
              ? {
                  ...c,
                  current_value: "BREACHED (-$64.2M Outflow)",
                  health_pct: 0,
                  status: "INVALIDATED",
                }
              : c
          ),
        };
      }),
    }));
  };

  const handleRestoreThesis = (thesisId: string) => {
    const original = (
      initialCockpitJson as unknown as CockpitState
    ).active_theses.find((t) => t.id === thesisId);
    setCockpitState((prev) => ({
      ...prev,
      active_theses: prev.active_theses.map((t) =>
        t.id === thesisId && original
          ? structuredClone(original)
          : t.id === thesisId
            ? { ...t, integrity_score: 85, thesis_status: "ACTIVE" }
            : t
      ),
    }));
  };

  const handlePitchCustomTrade = (input: {
    ticker: string;
    name: string;
    market: "US" | "SG";
    sector: string;
    shares: number;
    price: number;
  }) => {
    clearTimers();
    setIsPitchMenuOpen(false);
    const newId = `DEB-${customPitchCounter}`;
    setCustomPitchCounter((c) => c + 1);

    const notional = Number((input.shares * input.price).toFixed(2));
    const currentSector = cockpitState.portfolio_telemetry.sector_exposure.find(
      (s) => s.sector === input.sector
    );
    const existingSectorPct = currentSector?.exposure_pct ?? 0;
    const addedPct = Number(((notional / 100000) * 100).toFixed(1));
    const projectedSectorPct = Number(
      (existingSectorPct + addedPct).toFixed(1)
    );

    const isHighBetaTrap =
      input.ticker === "US.MSTR" ||
      input.ticker === "US.AMD" ||
      projectedSectorPct > sectorCapOverridePct;

    const scaledShares = Math.max(
      1,
      Math.round(input.shares * regimeMultiplierOverride)
    );

    const newDebate: CourtroomDebate = isHighBetaTrap
      ? {
          id: newId,
          timestamp: "NOW",
          ticker: input.ticker,
          name: input.name,
          market: input.market,
          sector: input.sector,
          proposed_direction: "LONG",
          proposed_shares: input.shares,
          proposed_notional_usd: notional,
          catalyst_score: 0.81,
          bull_agent: {
            name: "Bull Analyst",
            skill_id: "moomoo-adversarial-underwriter",
            pitch: `Strong intraday breakout impulse on ${input.ticker} with rising turnover and momentum acceleration above VWAP.`,
            mcp_signals: [
              `get_klines(${input.ticker}, 15m): Breakout impulse`,
              `get_market_snapshot(${input.ticker}): Volume 1.9x 20d avg`,
            ],
          },
          prosecutor_agent: {
            name: "Bear Prosecutor",
            skill_id: "moomoo-adversarial-underwriter",
            rebuttal:
              projectedSectorPct > sectorCapOverridePct
                ? `Adding ${input.ticker} pushes ${input.sector} exposure to ${projectedSectorPct}%, breaching your ${sectorCapOverridePct}% CRO sector cap.`
                : `Moomoo capital distribution shows XL institutional net selling (-$19.4M) into retail buying, with elevated implied volatility skew.`,
            risk_flags: [
              projectedSectorPct > sectorCapOverridePct
                ? `Sector Cap Breach (${projectedSectorPct}% > ${sectorCapOverridePct}% Cap)`
                : "High Volatility / IV Skew Risk",
              "Negative XL Institutional Capital Flow Divergence",
            ],
            mcp_evidence: [
              `get_capital_distribution(${input.ticker}): Net XL outflow`,
              `kelly-atr-guardrail: Risk threshold exceeded`,
            ],
          },
          cro_agent: {
            name: "Risk Manager (CRO)",
            skill_id: "kelly-atr-guardrail",
            verdict: "VETOED",
            sizing_adjustment: `${input.shares.toLocaleString()} sh -> 0 sh (Blocked)`,
            verdict_rationale:
              projectedSectorPct > sectorCapOverridePct
                ? `VETOED under Rule §1.2 (${sectorCapOverridePct}% Sector Cap Breach). Logged to Shadow Veto Ledger.`
                : `VETOED under Rule §2.4 (Institutional Flow Divergence). Logged to Shadow Veto Ledger.`,
            sector_exposure_after_pct: existingSectorPct,
          },
          shadow_tracking: {
            price_at_decision: input.price,
            price_now: Number((input.price * 0.962).toFixed(2)),
            hypothetical_shares: input.shares,
            counterfactual_pnl_usd: Math.round(notional * 0.038),
            counterfactual_pnl_pct: 3.8,
            tracking_window_hrs: 4,
            outcome_label: `SAVED +$${Math.round(notional * 0.038).toLocaleString()} (-3.80% post-veto)`,
          },
        }
      : {
          id: newId,
          timestamp: "NOW",
          ticker: input.ticker,
          name: input.name,
          market: input.market,
          sector: input.sector,
          proposed_direction: "LONG",
          proposed_shares: input.shares,
          proposed_notional_usd: notional,
          catalyst_score: 0.89,
          bull_agent: {
            name: "Bull Analyst",
            skill_id: "moomoo-adversarial-underwriter",
            pitch: `Sustained institutional block accumulation on ${input.ticker} with tight 15m ATR compression and supportive bid-side order-book depth.`,
            mcp_signals: [
              `get_capital_flow(${input.ticker}): Net institutional inflow`,
              `get_order_book(${input.ticker}): 1.85x Bid/Ask support`,
            ],
          },
          prosecutor_agent: {
            name: "Bear Prosecutor",
            skill_id: "moomoo-adversarial-underwriter",
            rebuttal: `Unable to falsify institutional flow or order-book depth. Enforcing ${regimeMultiplierOverride.toFixed(
              2
            )}x regime scaling and hard 1.5x ATR stop.`,
            risk_flags: [
              `Apply ${regimeMultiplierOverride.toFixed(2)}x regime trim (${input.shares} -> ${scaledShares} sh)`,
              `Enforce 3 live Moomoo MCP invalidation triggers`,
            ],
            mcp_evidence: [
              `get_capital_distribution(${input.ticker}): 76% institutional buy`,
              `kelly-atr-guardrail: Sector cap OK (${projectedSectorPct}% <= ${sectorCapOverridePct}%)`,
            ],
          },
          cro_agent: {
            name: "Risk Manager (CRO)",
            skill_id: "kelly-atr-guardrail",
            verdict:
              regimeMultiplierOverride < 0.95 ? "DOWNSIZED_50" : "APPROVED",
            sizing_adjustment: `${input.shares.toLocaleString()} sh -> ${scaledShares.toLocaleString()} sh (${regimeMultiplierOverride.toFixed(
              2
            )}x)`,
            verdict_rationale: `CLEARED FOR EXECUTION: Passed Prosecutor stress-test. Position added with 3 active invalidation guardrails.`,
            sector_exposure_after_pct: projectedSectorPct,
          },
        };

    setCockpitState((prev) => {
      const nextDebates = [newDebate, ...prev.courtroom_debates];

      if (newDebate.cro_agent.verdict === "VETOED") {
        return {
          ...prev,
          courtroom_debates: nextDebates,
          portfolio_telemetry: {
            ...prev.portfolio_telemetry,
            vetoed_trades_count:
              prev.portfolio_telemetry.vetoed_trades_count + 1,
            counterfactual_capital_saved_usd:
              prev.portfolio_telemetry.counterfactual_capital_saved_usd +
              (newDebate.shadow_tracking?.counterfactual_pnl_usd ?? 0),
          },
        };
      }

      const newThesis: ActiveThesis = {
        id: `THS-${newId}`,
        ticker: input.ticker,
        name: input.name,
        market: input.market,
        sector: input.sector,
        direction: "LONG",
        shares: scaledShares,
        entry_price: input.price,
        current_price: Number((input.price * 1.008).toFixed(2)),
        currency: input.market === "SG" ? "SGD" : "USD",
        unrealized_pnl_usd: Math.round(scaledShares * input.price * 0.008),
        unrealized_pnl_pct: 0.8,
        account_risk_pct: 0.72,
        atr_14: Number((input.price * 0.025).toFixed(2)),
        hard_stop_price: Number((input.price * 0.962).toFixed(2)),
        thesis_summary: `Adversarially cleared ${input.ticker} position (${scaledShares.toLocaleString()} sh) backed by Moomoo institutional inflow & order-book depth.`,
        integrity_score: 90,
        thesis_status: "ACTIVE",
        opened_at: new Date().toISOString(),
        invalidation_conditions: [
          {
            id: `INV-${newId}-1`,
            metric: "Hard 1.5x ATR(14) Stop Buffer",
            mcp_tool: "get_market_snapshot",
            threshold_label: `> ${(input.price * 0.962).toFixed(2)}`,
            current_value: `${(input.price * 1.008).toFixed(2)} (+4.8% buffer)`,
            health_pct: 91,
            status: "HEALTHY",
          },
          {
            id: `INV-${newId}-2`,
            metric: "Moomoo Net Big-Order Inflow",
            mcp_tool: "get_capital_flow",
            threshold_label: "> 0 Net Institutional",
            current_value: "+$14.8M Inflow",
            health_pct: 88,
            status: "HEALTHY",
          },
          {
            id: `INV-${newId}-3`,
            metric: "Order-Book Bid/Ask Support",
            mcp_tool: "get_order_book",
            threshold_label: ">= 1.0x Depth Ratio",
            current_value: "1.85x Bid Support",
            health_pct: 89,
            status: "HEALTHY",
          },
        ],
      };

      const updatedSectors = prev.portfolio_telemetry.sector_exposure.some(
        (s) => s.sector === input.sector
      )
        ? prev.portfolio_telemetry.sector_exposure.map((s) =>
            s.sector === input.sector
              ? { ...s, exposure_pct: projectedSectorPct }
              : s
          )
        : [
            ...prev.portfolio_telemetry.sector_exposure,
            {
              sector: input.sector,
              exposure_pct: projectedSectorPct,
              cap_pct: sectorCapOverridePct,
            },
          ];

      return {
        ...prev,
        courtroom_debates: nextDebates,
        active_theses: [newThesis, ...prev.active_theses],
        portfolio_telemetry: {
          ...prev.portfolio_telemetry,
          executed_trades_count:
            prev.portfolio_telemetry.executed_trades_count + 1,
          sector_exposure: updatedSectors,
        },
      };
    });
  };

  const handleTriggerChaos = (scenarioId: ChaosScenarioId) => {
    clearTimers();
    setIsChaosMenuOpen(false);
    const base = structuredClone(initialCockpitJson) as unknown as CockpitState;
    setCockpitState(base);
    setActiveChaosId(scenarioId);
    setChaosLogs([]);

    const scenario = chaosScenarios.find((s) => s.id === scenarioId);
    if (!scenario) return;

    scenario.steps.forEach((step, idx) => {
      const timer = setTimeout(() => {
        setChaosLogs((prev) => [...prev, step]);

        if (
          scenarioId === "FLASH_CRASH_QQQ" &&
          idx === scenario.steps.length - 1
        ) {
          setCockpitState((prev) => ({
            ...prev,
            portfolio_telemetry: {
              ...prev.portfolio_telemetry,
              daily_pnl_pct: -1.85,
              daily_drawdown_pct: 2.74,
              cumulative_drawdown_pct: 2.74,
              regime: "BLACK_SWAN_LOCKDOWN",
              risk_multiplier: 0.0,
              circuit_breaker_status: "ENGAGED",
            },
            active_theses: prev.active_theses.map((t) =>
              t.market === "US"
                ? {
                    ...t,
                    integrity_score: 0,
                    thesis_status: "LIQUIDATED",
                    invalidation_conditions: t.invalidation_conditions.map(
                      (c) => ({
                        ...c,
                        current_value: "SHOCK BREACH (0% Health)",
                        health_pct: 0,
                        status: "INVALIDATED",
                      })
                    ),
                  }
                : {
                    ...t,
                    integrity_score: 74,
                    hard_stop_price: 43.1,
                  }
            ),
          }));
        }

        if (
          scenarioId === "EARNINGS_GUIDANCE_MISS" &&
          idx === scenario.steps.length - 1
        ) {
          setCockpitState((prev) => ({
            ...prev,
            active_theses: prev.active_theses.map((t) =>
              t.ticker === "US.NVDA"
                ? {
                    ...t,
                    current_price: 143.1,
                    unrealized_pnl_usd: 97.5,
                    unrealized_pnl_pct: 0.92,
                    integrity_score: 0,
                    thesis_status: "LIQUIDATED",
                    invalidation_conditions: t.invalidation_conditions.map(
                      (c, cIdx) =>
                        cIdx === 1
                          ? {
                              ...c,
                              current_value: "-$95.2M Net Block Dump",
                              health_pct: 0,
                              status: "INVALIDATED",
                            }
                          : c
                    ),
                  }
                : t
            ),
          }));
        }

        if (
          scenarioId === "LIQUIDITY_FREEZE_SGX" &&
          idx === scenario.steps.length - 1
        ) {
          setCockpitState((prev) => ({
            ...prev,
            portfolio_telemetry: {
              ...prev.portfolio_telemetry,
              regime: "HIGH_VOL_DEFENSIVE",
              risk_multiplier: 0.5,
            },
            active_theses: prev.active_theses.map((t) => {
              if (t.ticker === "US.PLTR") {
                return {
                  ...t,
                  integrity_score: 0,
                  thesis_status: "LIQUIDATED",
                  invalidation_conditions: t.invalidation_conditions.map(
                    (c, i) =>
                      i === 1
                        ? {
                            ...c,
                            current_value: "Spread 4.5x / Outflow -$18M",
                            health_pct: 0,
                            status: "INVALIDATED",
                          }
                        : c
                  ),
                };
              }
              if (t.ticker === "SG.D05") {
                return {
                  ...t,
                  shares: 225,
                  integrity_score: 58,
                  thesis_status: "DEGRADED",
                  invalidation_conditions: t.invalidation_conditions.map(
                    (c, i) =>
                      i === 1
                        ? {
                            ...c,
                            current_value: "0.52x Bid/Ask (Degraded)",
                            health_pct: 38,
                            status: "DEGRADED",
                          }
                        : c
                  ),
                };
              }
              return t;
            }),
          }));
        }
      }, step.delay_ms);

      timersRef.current.push(timer);
    });
  };

  const overrideLossUsd = cockpitState.courtroom_debates
    .filter((d) => overriddenDebateIds.includes(d.id) && d.shadow_tracking)
    .reduce(
      (sum, d) => sum + (d.shadow_tracking?.counterfactual_pnl_usd ?? 0),
      0
    );

  const telemetry = cockpitState.portfolio_telemetry;
  const effectiveEquity = telemetry.equity_usd - overrideLossUsd;
  const effectiveSaved = Math.max(
    0,
    telemetry.counterfactual_capital_saved_usd - overrideLossUsd
  );
  const effectiveDailyPnlPct =
    telemetry.daily_pnl_pct - (overrideLossUsd / 100000) * 100;
  const isEngaged = telemetry.circuit_breaker_status === "ENGAGED";

  return (
    <div className="min-h-screen flex flex-col bg-[#FAFAFB] text-[#111827] dark:bg-[#0B0C0E] dark:text-[#F4F5F7] transition-colors duration-150">
      {/* QUIET EDITORIAL HEADER */}
      <header
        className={`sticky top-0 z-30 border-b backdrop-blur-md transition-colors ${
          isEngaged
            ? "bg-rose-50/95 dark:bg-rose-950/35 border-rose-200 dark:border-rose-500/35"
            : "bg-white/90 dark:bg-[#0B0C0E]/90 border-slate-200/80 dark:border-white/[0.06]"
        }`}
      >
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-3">
          {/* Left: Bespoke VETO Mark, Paper Account ID & Inline Guardrail Status */}
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2.5">
              <svg
                width="18"
                height="18"
                viewBox="0 0 20 20"
                fill="none"
                aria-hidden="true"
                className="text-slate-950 dark:text-white shrink-0"
              >
                <rect
                  x="1.5"
                  y="1.5"
                  width="17"
                  height="17"
                  rx="4"
                  stroke="currentColor"
                  strokeWidth="1.6"
                />
                <path
                  d="M6.2 6.8L10 13.4L13.8 6.8"
                  stroke="currentColor"
                  strokeWidth="1.7"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <span className="font-medium text-[15px] tracking-[-0.01em] text-slate-950 dark:text-[#F4F5F7]">
                VETO
              </span>
              <span className="hidden sm:inline text-xs font-mono text-slate-400 dark:text-slate-500">
                {telemetry.account_id}
              </span>
            </div>

            <span className="hidden sm:inline-block h-3.5 w-px bg-slate-200 dark:bg-white/10" />

            <button
              onClick={handleToggleCircuitBreaker}
              title="Toggle Master Risk Kill-Switch"
              className={`btn-tactile text-xs font-medium flex items-center gap-1.5 cursor-pointer transition-colors ${
                isEngaged
                  ? "text-rose-600 dark:text-rose-400"
                  : "text-slate-600 dark:text-slate-300 hover:text-slate-950 dark:hover:text-white"
              }`}
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  isEngaged ? "bg-rose-500 animate-pulse" : "bg-emerald-500"
                }`}
              />
              <span>
                {isEngaged ? "Kill-switch locked" : "Guardrails armed"}
              </span>
            </button>
          </div>

          {/* Right: Single Primary CTA + Consolidated Sandbox Controls */}
          <div className="flex items-center gap-2 relative">
            {/* Primary Action: Pitch Trade */}
            <div className="relative">
              <button
                onClick={() => {
                  setIsPitchMenuOpen((v) => !v);
                  setIsChaosMenuOpen(false);
                }}
                className="btn-tactile px-3 py-1.5 rounded-md text-xs font-medium bg-slate-950 hover:bg-slate-800 text-white dark:bg-white dark:hover:bg-slate-100 dark:text-slate-950 flex items-center gap-1.5 cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>Pitch trade</span>
              </button>

              <AnimatePresence>
                {isPitchMenuOpen && (
                  <motion.div
                    initial={{ opacity: 0, scale: 0.96, y: -4 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.96, y: -4 }}
                    transition={{ duration: 0.16, ease: EASE_OUT }}
                    style={{ transformOrigin: "top right" }}
                    className="absolute right-0 mt-2 w-80 card-surface rounded-lg p-3.5 shadow-xl z-50 border border-slate-200 dark:border-white/[0.1]"
                  >
                    <div className="flex items-center justify-between mb-2.5">
                      <span className="text-xs font-semibold text-slate-900 dark:text-[#F4F5F7]">
                        Submit Trade Pitch to Committee
                      </span>
                      <button
                        onClick={() => setIsPitchMenuOpen(false)}
                        className="text-slate-400 hover:text-slate-900 dark:text-[#6B7280] dark:hover:text-[#F4F5F7]"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {/* Quick Presets */}
                    <div className="space-y-1.5 mb-3">
                      <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400 dark:text-[#6B7280]">
                        Quick Scenarios
                      </div>
                      {PITCH_PRESETS.map((preset) => (
                        <button
                          key={preset.ticker}
                          onClick={() => handlePitchCustomTrade(preset)}
                          className="w-full text-left px-2.5 py-2 rounded-lg bg-slate-50 hover:bg-slate-100 dark:bg-[#0D0E12] dark:hover:bg-[#161920] border border-slate-200 dark:border-white/[0.06] btn-tactile transition-colors"
                        >
                          <div className="flex items-center justify-between text-xs font-mono">
                            <span className="font-semibold text-slate-900 dark:text-[#F4F5F7]">
                              {preset.ticker} · {preset.name}
                            </span>
                            <span className="text-slate-500 dark:text-[#9CA3AF] tabular-nums">
                              {preset.shares} sh @ ${preset.price}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-500 dark:text-[#6B7280] mt-0.5">
                            {preset.hint}
                          </div>
                        </button>
                      ))}
                    </div>

                    {/* Custom Form */}
                    <div className="pt-2.5 border-t border-slate-200 dark:border-white/[0.06] space-y-2">
                      <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400 dark:text-[#6B7280]">
                        Custom Ticket
                      </div>
                      <div className="grid grid-cols-2 gap-1.5">
                        <input
                          value={customTicker}
                          onChange={(e) =>
                            setCustomTicker(e.target.value.toUpperCase())
                          }
                          placeholder="US.AAPL"
                          className="px-2 py-1.5 rounded bg-slate-50 dark:bg-[#0D0E12] border border-slate-200 dark:border-white/[0.08] text-xs font-mono text-slate-900 dark:text-[#F4F5F7]"
                        />
                        <input
                          value={customName}
                          onChange={(e) => setCustomName(e.target.value)}
                          placeholder="Company"
                          className="px-2 py-1.5 rounded bg-slate-50 dark:bg-[#0D0E12] border border-slate-200 dark:border-white/[0.08] text-xs text-slate-900 dark:text-[#F4F5F7]"
                        />
                        <select
                          value={customMarket}
                          onChange={(e) =>
                            setCustomMarket(e.target.value as "US" | "SG")
                          }
                          className="px-2 py-1.5 rounded bg-slate-50 dark:bg-[#0D0E12] border border-slate-200 dark:border-white/[0.08] text-xs font-mono text-slate-900 dark:text-[#F4F5F7]"
                        >
                          <option value="US">US</option>
                          <option value="SG">SG</option>
                        </select>
                        <input
                          value={customSector}
                          onChange={(e) => setCustomSector(e.target.value)}
                          placeholder="Sector"
                          className="px-2 py-1.5 rounded bg-slate-50 dark:bg-[#0D0E12] border border-slate-200 dark:border-white/[0.08] text-xs text-slate-900 dark:text-[#F4F5F7]"
                        />
                        <input
                          type="number"
                          value={customShares}
                          onChange={(e) =>
                            setCustomShares(Math.max(1, Number(e.target.value)))
                          }
                          placeholder="Shares"
                          className="px-2 py-1.5 rounded bg-slate-50 dark:bg-[#0D0E12] border border-slate-200 dark:border-white/[0.08] text-xs font-mono tabular-nums text-slate-900 dark:text-[#F4F5F7]"
                        />
                        <input
                          type="number"
                          step="0.01"
                          value={customPrice}
                          onChange={(e) =>
                            setCustomPrice(Math.max(0.1, Number(e.target.value)))
                          }
                          placeholder="Price"
                          className="px-2 py-1.5 rounded bg-slate-50 dark:bg-[#0D0E12] border border-slate-200 dark:border-white/[0.08] text-xs font-mono tabular-nums text-slate-900 dark:text-[#F4F5F7]"
                        />
                      </div>
                      <button
                        onClick={() =>
                          handlePitchCustomTrade({
                            ticker: customTicker || "US.NVDA",
                            name: customName || "Custom Equity",
                            market: customMarket,
                            sector: customSector || "Technology",
                            shares: customShares || 100,
                            price: customPrice || 50,
                          })
                        }
                        className="w-full py-1.5 rounded-md text-xs font-medium bg-slate-900 hover:bg-slate-800 text-white dark:bg-[#1B1F27] dark:hover:bg-[#232833] dark:text-[#F4F5F7] border border-transparent dark:border-white/10 btn-tactile"
                      >
                        Run Adversarial Debate
                      </button>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* Consolidated Sandbox & Controls Menu */}
            <div className="relative">
              <button
                onClick={() => {
                  setIsChaosMenuOpen((v) => !v);
                  setIsPitchMenuOpen(false);
                }}
                className="btn-tactile px-2.5 py-1.5 rounded-md text-xs font-medium bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 dark:bg-[#14171D] dark:hover:bg-[#1A1E26] dark:text-slate-200 dark:border-white/10 flex items-center gap-1.5 cursor-pointer"
              >
                <SlidersHorizontal className="w-3.5 h-3.5 text-slate-500 dark:text-slate-400" />
                <span>Sandbox</span>
                {isLiveSync && (
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                )}
              </button>

              <AnimatePresence>
                {isChaosMenuOpen && (
                  <motion.div
                    initial={{ opacity: 0, scale: 0.96, y: -4 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.96, y: -4 }}
                    transition={{ duration: 0.16, ease: EASE_OUT }}
                    style={{ transformOrigin: "top right" }}
                    className="absolute right-0 mt-2 w-80 card-surface rounded-lg shadow-xl z-50 border border-slate-200 dark:border-white/[0.1] divide-y divide-slate-100 dark:divide-white/[0.06] overflow-hidden"
                  >
                    {/* Section 1: Stress Test Scenarios */}
                    <div className="p-2.5 space-y-1">
                      <div className="px-2 py-1 text-[10px] font-mono uppercase tracking-wider text-slate-400 dark:text-slate-500 flex items-center gap-1.5">
                        <Flame className="w-3 h-3 text-rose-500" />
                        <span>Simulate market shock</span>
                      </div>
                      {chaosScenarios.map((scenario) => (
                        <button
                          key={scenario.id}
                          onClick={() => handleTriggerChaos(scenario.id)}
                          className="w-full text-left px-2.5 py-2 rounded-md hover:bg-slate-50 dark:hover:bg-white/[0.04] btn-tactile transition-colors cursor-pointer"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-medium text-slate-900 dark:text-slate-100">
                              {scenario.label}
                            </span>
                            <span className="text-[10px] font-mono text-rose-600 dark:text-rose-400">
                              {scenario.shock_badge}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 line-clamp-1">
                            {scenario.subtitle}
                          </div>
                        </button>
                      ))}
                    </div>

                    {/* Section 2: Desk Utilities */}
                    <div className="p-2 space-y-0.5 text-xs">
                      <button
                        onClick={() => setIsLiveSync((v) => !v)}
                        className="w-full px-2.5 py-2 rounded-md hover:bg-slate-50 dark:hover:bg-white/[0.04] flex items-center justify-between text-slate-700 dark:text-slate-200 cursor-pointer"
                      >
                        <span className="flex items-center gap-2">
                          <Wifi className="w-3.5 h-3.5 text-slate-400" />
                          <span>
                            Live /api/cockpit sync
                            {lastSyncedAt && isLiveSync
                              ? ` (${lastSyncedAt})`
                              : ""}
                          </span>
                        </span>
                        <span
                          className={`font-mono text-[10px] ${
                            isLiveSync
                              ? "text-emerald-600 dark:text-emerald-400"
                              : "text-slate-400"
                          }`}
                        >
                          {isLiveSync ? "ON" : "DEMO"}
                        </span>
                      </button>

                      <button
                        onClick={handleToggleTheme}
                        className="w-full px-2.5 py-2 rounded-md hover:bg-slate-50 dark:hover:bg-white/[0.04] flex items-center justify-between text-slate-700 dark:text-slate-200 cursor-pointer"
                      >
                        <span className="flex items-center gap-2">
                          {isDarkMode ? (
                            <Sun className="w-3.5 h-3.5 text-slate-400" />
                          ) : (
                            <Moon className="w-3.5 h-3.5 text-slate-400" />
                          )}
                          <span>Appearance</span>
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">
                          {isDarkMode ? "DARK" : "LIGHT"}
                        </span>
                      </button>

                      <button
                        onClick={() => {
                          setIsChaosMenuOpen(false);
                          setIsContractModalOpen(true);
                        }}
                        className="w-full px-2.5 py-2 rounded-md hover:bg-slate-50 dark:hover:bg-white/[0.04] flex items-center justify-between text-slate-700 dark:text-slate-200 cursor-pointer"
                      >
                        <span className="flex items-center gap-2">
                          <Terminal className="w-3.5 h-3.5 text-slate-400" />
                          <span>Inspect Qoder JSON contract</span>
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">
                          JSON
                        </span>
                      </button>

                      <button
                        onClick={() => {
                          setIsChaosMenuOpen(false);
                          handleResetCockpit();
                        }}
                        className="w-full px-2.5 py-2 rounded-md hover:bg-slate-50 dark:hover:bg-white/[0.04] flex items-center justify-between text-slate-700 dark:text-slate-200 cursor-pointer"
                      >
                        <span className="flex items-center gap-2">
                          <RotateCcw className="w-3.5 h-3.5 text-slate-400" />
                          <span>Reset baseline data</span>
                        </span>
                      </button>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </div>
      </header>

      {/* ACTIVE STRESS TEST LOG BANNER (ONLY SHOWN WHEN TRIGGERED) */}
      <AnimatePresence>
        {activeChaosId && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.2, ease: EASE_OUT }}
            className="border-b border-rose-200 dark:border-rose-500/25 bg-rose-50/80 dark:bg-rose-950/20 overflow-hidden"
          >
            <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-2.5 flex flex-col gap-1.5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs font-mono text-rose-700 dark:text-rose-300">
                  <Flame className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400" />
                  <span>Stress Test Active: {activeChaosId}</span>
                </div>
                <button
                  onClick={handleResetCockpit}
                  className="text-[11px] font-mono text-slate-500 hover:text-slate-900 dark:text-[#9CA3AF] dark:hover:text-[#F4F5F7] btn-tactile"
                >
                  Clear &amp; Restore
                </button>
              </div>
              <div className="flex flex-wrap gap-2">
                {chaosLogs.map((step, i) => (
                  <span
                    key={i}
                    className="text-[11px] font-mono px-2 py-0.5 rounded bg-white dark:bg-[#0D0E12] border border-slate-200 dark:border-white/[0.08] text-slate-700 dark:text-[#D1D5DB]"
                  >
                    [{step.agent}] {step.message}
                  </span>
                ))}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ALPHA ARENA SPLIT-SCREEN WORKSPACE */}
      <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-5">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* LEFT 60% (7 cols): Equity Performance Curve + Open Positions */}
          <div className="lg:col-span-7 flex flex-col gap-5">
            <PortfolioChartPanel
              telemetry={telemetry}
              effectiveEquity={effectiveEquity}
              effectiveSaved={effectiveSaved}
              effectiveDailyPnlPct={effectiveDailyPnlPct}
              overrideLossUsd={overrideLossUsd}
              dailyDdLimitPct={dailyDdOverridePct}
              regimeMultiplier={regimeMultiplierOverride}
            />

            <PositionsPanel
              theses={cockpitState.active_theses}
              telemetry={telemetry}
              sectorCapOverridePct={sectorCapOverridePct}
              onForceInvalidateThesis={handleForceInvalidateThesis}
              onRestoreThesis={handleRestoreThesis}
            />
          </div>

          {/* RIGHT 40% (5 cols): Sticky Agent Debates, Veto Ledger, Risk & Skills */}
          <div className="lg:col-span-5 lg:sticky lg:top-[76px] lg:h-[calc(100vh-96px)]">
            <AgentFeedPanel
              debates={cockpitState.courtroom_debates}
              skills={cockpitState.qoder_skills}
              postMortem={cockpitState.daily_post_mortem}
              telemetry={telemetry}
              overriddenDebateIds={overriddenDebateIds}
              onToggleOverrideVeto={handleToggleOverrideVeto}
              sectorCapOverridePct={sectorCapOverridePct}
              onChangeSectorCapPct={setSectorCapOverridePct}
              dailyDdLimitPct={dailyDdOverridePct}
              onChangeDailyDdLimitPct={setDailyDdOverridePct}
              regimeMultiplier={regimeMultiplierOverride}
              onChangeRegimeMultiplier={setRegimeMultiplierOverride}
              onResetRiskRules={handleResetRiskRules}
            />
          </div>
        </div>
      </main>

      <ContractInspectorModal
        isOpen={isContractModalOpen}
        onClose={() => setIsContractModalOpen(false)}
        cockpitState={cockpitState}
      />
    </div>
  );
}
