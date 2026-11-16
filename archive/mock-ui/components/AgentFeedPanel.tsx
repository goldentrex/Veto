"use client";

import React, { useState, useEffect, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Play,
  SlidersHorizontal,
  Copy,
  Check,
  Terminal,
  RotateCcw,
  Eye,
  Zap,
  ChevronRight,
  ArrowUpRight,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import type {
  CourtroomDebate,
  QoderSkillSpec,
  DailyPostMortem,
  PortfolioTelemetry,
} from "@/types/veto";

interface AgentFeedPanelProps {
  debates: CourtroomDebate[];
  skills: QoderSkillSpec[];
  postMortem: DailyPostMortem;
  telemetry: PortfolioTelemetry;
  overriddenDebateIds: string[];
  onToggleOverrideVeto: (debateId: string) => void;
  sectorCapOverridePct: number;
  onChangeSectorCapPct: (val: number) => void;
  dailyDdLimitPct: number;
  onChangeDailyDdLimitPct: (val: number) => void;
  regimeMultiplier: number;
  onChangeRegimeMultiplier: (val: number) => void;
  onResetRiskRules: () => void;
}

type FeedTab = "debates" | "vetoes" | "risk_skills";

const EASE_OUT: [number, number, number, number] = [0.22, 1, 0.36, 1];

export default function AgentFeedPanel({
  debates,
  skills,
  postMortem,
  telemetry,
  overriddenDebateIds,
  onToggleOverrideVeto,
  sectorCapOverridePct,
  onChangeSectorCapPct,
  dailyDdLimitPct,
  onChangeDailyDdLimitPct,
  regimeMultiplier,
  onChangeRegimeMultiplier,
  onResetRiskRules,
}: AgentFeedPanelProps) {
  const [activeTab, setActiveTab] = useState<FeedTab>("debates");
  const [selectedDebateId, setSelectedDebateId] = useState<string>(
    debates[0]?.id ?? ""
  );
  const [playbackMode, setPlaybackMode] = useState<"instant" | "replay">(
    "instant"
  );
  const [replayStage, setReplayStage] = useState<number>(3);
  const [copiedSlide, setCopiedSlide] = useState<boolean>(false);
  const [expandedReceipts, setExpandedReceipts] = useState<
    Record<string, boolean>
  >({});

  const toggleReceipts = (key: string) => {
    setExpandedReceipts((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  useEffect(() => {
    if (debates.length > 0 && !debates.some((d) => d.id === selectedDebateId)) {
      setSelectedDebateId(debates[0].id);
    }
  }, [debates, selectedDebateId]);

  const activeDebate = useMemo(
    () => debates.find((d) => d.id === selectedDebateId) ?? debates[0],
    [debates, selectedDebateId]
  );

  useEffect(() => {
    if (playbackMode === "instant") {
      setReplayStage(3);
      return;
    }
    setReplayStage(1);
    const t1 = setTimeout(() => setReplayStage(2), 650);
    const t2 = setTimeout(() => setReplayStage(3), 1350);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
    };
  }, [playbackMode, selectedDebateId]);

  const vetoedDebates = useMemo(
    () => debates.filter((d) => d.cro_agent.verdict === "VETOED"),
    [debates]
  );

  const totalAvoidedUsd = useMemo(() => {
    return vetoedDebates.reduce((sum, d) => {
      if (overriddenDebateIds.includes(d.id)) return sum;
      const saved = d.shadow_tracking?.counterfactual_pnl_usd ?? 0;
      return saved > 0 ? sum + saved : sum;
    }, 0);
  }, [vetoedDebates, overriddenDebateIds]);

  const policySimulation = useMemo(() => {
    let cleared = 0;
    let scaled = 0;
    let vetoed = 0;
    for (const d of debates) {
      const exceedsSector =
        d.cro_agent.sector_exposure_after_pct > sectorCapOverridePct;
      const exceedsDd =
        Math.abs(telemetry.daily_drawdown_pct) >= dailyDdLimitPct;
      if (exceedsSector || exceedsDd || d.cro_agent.verdict === "VETOED") {
        vetoed += 1;
      } else if (
        d.cro_agent.verdict === "DOWNSIZED_50" ||
        regimeMultiplier < 0.85
      ) {
        scaled += 1;
      } else {
        cleared += 1;
      }
    }
    return { cleared, scaled, vetoed };
  }, [
    debates,
    sectorCapOverridePct,
    dailyDdLimitPct,
    regimeMultiplier,
    telemetry.daily_drawdown_pct,
  ]);

  const handleTriggerReplay = () => {
    setPlaybackMode("replay");
    setReplayStage(1);
  };

  const handleSelectDebate = (id: string) => {
    setSelectedDebateId(id);
    if (playbackMode === "replay") {
      setReplayStage(1);
    }
  };

  const handleCopyPostMortemSlide = async () => {
    const md = [
      `# VETO Daily Risk & Execution Post-Mortem (${postMortem.date})`,
      `**${postMortem.headline}**`,
      ``,
      `## Portfolio Snapshot`,
      `- Net Liquidation: $${telemetry.equity_usd.toLocaleString()}`,
      `- Daily Return: ${telemetry.daily_pnl_pct >= 0 ? "+" : ""}${telemetry.daily_pnl_pct.toFixed(2)}% | Sharpe: ${telemetry.sharpe_estimate.toFixed(2)}`,
      `- Avoided Drawdown via CRO Vetoes: +$${telemetry.counterfactual_capital_saved_usd.toLocaleString()} (${telemetry.veto_rate_pct.toFixed(1)}% veto rate)`,
      ``,
      `## What Worked`,
      ...postMortem.what_worked.map((item) => `- ${item}`),
      ``,
      `## What Failed / Caught`,
      ...postMortem.what_failed.map((item) => `- ${item}`),
      ``,
      `## Key Veto Highlight`,
      `> ${postMortem.veto_highlight}`,
      ``,
      `## Proposed Rule Refinement`,
      `- ${postMortem.rule_refinement_proposed}`,
    ].join("\n");

    try {
      await navigator.clipboard.writeText(md);
      setCopiedSlide(true);
      setTimeout(() => setCopiedSlide(false), 2000);
    } catch {
      setCopiedSlide(true);
      setTimeout(() => setCopiedSlide(false), 2000);
    }
  };

  const isCustomDefaultSliders =
    sectorCapOverridePct !== 25 ||
    dailyDdLimitPct !== 2.5 ||
    Math.abs(regimeMultiplier - 0.75) > 0.01;

  return (
    <div className="card-surface rounded-lg flex flex-col h-full overflow-hidden">
      {/* Clean Underline Navigation Strip (Linear / GitHub style) */}
      <div className="px-5 border-b border-slate-100 dark:border-white/[0.06] flex items-center justify-between gap-2">
        <div className="flex items-center gap-5">
          {(
            [
              { id: "debates", label: "Committee", count: debates.length },
              {
                id: "vetoes",
                label: "Veto ledger",
                count: vetoedDebates.length,
              },
              { id: "risk_skills", label: "Risk & skills" },
            ] as const
          ).map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`relative py-3.5 text-[13px] font-medium transition-colors btn-tactile flex items-center gap-1.5 cursor-pointer ${
                  active
                    ? "text-slate-950 dark:text-white"
                    : "text-slate-400 dark:text-slate-500 hover:text-slate-700 dark:hover:text-slate-300"
                }`}
              >
                <span>{tab.label}</span>
                {"count" in tab && (
                  <span className="text-[11px] font-mono tabular-nums text-slate-400 dark:text-slate-500">
                    {tab.count}
                  </span>
                )}
                {active && (
                  <motion.span
                    layoutId="feed-underline"
                    transition={{ duration: 0.18, ease: EASE_OUT }}
                    className="absolute bottom-0 left-0 right-0 h-[1.5px] bg-slate-900 dark:bg-white rounded-full"
                  />
                )}
              </button>
            );
          })}
        </div>

        <span className="text-[11px] text-slate-400 dark:text-slate-500 hidden sm:inline">
          Underwriting feed
        </span>
      </div>

      {/* Tab Body */}
      <div className="flex-1 overflow-y-auto">
        <AnimatePresence mode="wait">
          {/* TAB 1: COMMITTEE VERTICAL DECISION RAIL */}
          {activeTab === "debates" && activeDebate && (
            <motion.div
              key="tab-debates"
              initial={{ opacity: 0, filter: "blur(2px)" }}
              animate={{ opacity: 1, filter: "blur(0px)" }}
              exit={{ opacity: 0, filter: "blur(2px)" }}
              transition={{ duration: 0.18, ease: EASE_OUT }}
              className="divide-y divide-slate-100 dark:divide-white/[0.06]"
            >
              {/* Ticker Selector Strip */}
              <div className="px-5 py-3 flex flex-wrap items-center justify-between gap-2 bg-[#FAFAFB] dark:bg-[#0D0F13]">
                <div className="flex flex-wrap items-center gap-1.5">
                  {debates.map((d) => {
                    const isSelected = d.id === activeDebate.id;
                    const isVeto = d.cro_agent.verdict === "VETOED";
                    const isScaled = d.cro_agent.verdict === "DOWNSIZED_50";
                    return (
                      <button
                        key={d.id}
                        onClick={() => handleSelectDebate(d.id)}
                        className={`px-2.5 py-1 rounded-md text-xs font-mono tabular-nums border transition-colors btn-tactile flex items-center gap-1.5 cursor-pointer ${
                          isSelected
                            ? "bg-white dark:bg-[#222733] text-slate-950 dark:text-white border-slate-900 dark:border-white/45 font-medium shadow-xs"
                            : "bg-transparent text-slate-500 dark:text-slate-400 border-transparent hover:bg-white/80 dark:hover:bg-white/[0.04] hover:text-slate-800 dark:hover:text-slate-200"
                        }`}
                      >
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${
                            isVeto
                              ? "bg-rose-500"
                              : isScaled
                                ? "bg-amber-500"
                                : "bg-emerald-500"
                          }`}
                        />
                        {d.ticker}
                      </button>
                    );
                  })}
                </div>

                <div className="flex items-center gap-2 text-[11px]">
                  <button
                    onClick={() => setPlaybackMode("instant")}
                    className={`px-1.5 py-0.5 rounded transition-colors cursor-pointer ${
                      playbackMode === "instant"
                        ? "text-slate-900 dark:text-white font-medium"
                        : "text-slate-400 hover:text-slate-700 dark:hover:text-slate-300"
                    }`}
                  >
                    Instant
                  </button>
                  <span className="text-slate-300 dark:text-slate-700">/</span>
                  <button
                    onClick={handleTriggerReplay}
                    className={`px-1.5 py-0.5 rounded flex items-center gap-1 transition-colors cursor-pointer ${
                      playbackMode === "replay"
                        ? "text-slate-900 dark:text-white font-medium"
                        : "text-slate-400 hover:text-slate-700 dark:hover:text-slate-300"
                    }`}
                  >
                    <Play className="w-2.5 h-2.5" />
                    Replay
                  </button>
                </div>
              </div>

              {/* Selected Trade Header + Vertical Timeline Rail */}
              <AnimatePresence mode="wait">
                <motion.div
                  key={activeDebate.id}
                  initial={{ opacity: 0, filter: "blur(2px)" }}
                  animate={{ opacity: 1, filter: "blur(0px)" }}
                  exit={{ opacity: 0, filter: "blur(2px)" }}
                  transition={{ duration: 0.16, ease: EASE_OUT }}
                  className="px-5 py-4 space-y-5"
                >
                  {/* Clean Ticket Header */}
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-semibold text-sm text-slate-950 dark:text-white">
                          {activeDebate.ticker}
                        </span>
                        <span className="text-xs text-slate-500 dark:text-slate-400">
                          {activeDebate.name}
                        </span>
                        <span
                          className={`text-[10px] font-mono font-medium ${
                            activeDebate.proposed_direction === "LONG"
                              ? "text-emerald-600 dark:text-emerald-400"
                              : "text-rose-600 dark:text-rose-400"
                          }`}
                        >
                          {activeDebate.proposed_direction}
                        </span>
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-400 dark:text-slate-500 font-mono tabular-nums">
                        <span>{activeDebate.sector}</span>
                        <span>
                          {activeDebate.proposed_shares} sh ($
                          {activeDebate.proposed_notional_usd.toLocaleString()})
                        </span>
                        <span>
                          Catalyst{" "}
                          {(activeDebate.catalyst_score * 100).toFixed(0)}/100
                        </span>
                        <span>{activeDebate.timestamp}</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {activeDebate.cro_agent.verdict === "VETOED" && (
                        <button
                          onClick={() => onToggleOverrideVeto(activeDebate.id)}
                          className={`px-2.5 py-1 rounded-md text-[11px] font-medium border shadow-xs btn-tactile transition-colors flex items-center gap-1 cursor-pointer ${
                            overriddenDebateIds.includes(activeDebate.id)
                              ? "bg-rose-50 text-rose-700 border-rose-300 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-500/35"
                              : "bg-white dark:bg-[#161920] text-slate-700 dark:text-slate-200 border-slate-200 dark:border-white/15 hover:border-slate-300 dark:hover:border-white/25"
                          }`}
                        >
                          <Eye className="w-3 h-3" />
                          {overriddenDebateIds.includes(activeDebate.id)
                            ? "Restore veto"
                            : "What-if override"}
                        </button>
                      )}

                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold uppercase tracking-wider ${
                          activeDebate.cro_agent.verdict === "VETOED"
                            ? overriddenDebateIds.includes(activeDebate.id)
                              ? "bg-rose-500/15 text-rose-700 dark:text-rose-300"
                              : "bg-rose-500/10 text-rose-700 dark:text-rose-400"
                            : activeDebate.cro_agent.verdict === "DOWNSIZED_50"
                              ? "bg-amber-500/12 text-amber-700 dark:text-amber-300"
                              : "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                        }`}
                      >
                        {overriddenDebateIds.includes(activeDebate.id)
                          ? "OVERRIDDEN"
                          : activeDebate.cro_agent.verdict === "DOWNSIZED_50"
                            ? "SCALED 0.75x"
                            : activeDebate.cro_agent.verdict}
                      </span>
                    </div>
                  </div>

                  {/* Continuous Vertical Decision Rail (Directly on White Space) */}
                  <div className="relative pl-6 space-y-5">
                    {/* Vertical 1px Rail */}
                    <div
                      aria-hidden="true"
                      className="absolute left-[7px] top-2 bottom-2 w-px bg-slate-200 dark:bg-white/10"
                    />

                    {/* Node 1: Bull Proposal */}
                    {replayStage >= 1 && (
                      <motion.div
                        initial={{ opacity: 0, y: 4 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.2, ease: EASE_OUT }}
                        className="relative"
                      >
                        <span className="absolute -left-6 top-1 w-3.5 h-3.5 rounded-full bg-white dark:bg-[#111317] border-2 border-emerald-600 dark:border-emerald-400" />
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <span className="text-xs font-medium text-slate-900 dark:text-slate-100">
                            {activeDebate.bull_agent.name}
                          </span>
                          <span className="text-[10px] font-mono text-slate-400 dark:text-slate-500">
                            Proposal
                          </span>
                        </div>
                        <p className="text-[12.5px] text-slate-600 dark:text-slate-300 leading-relaxed">
                          {activeDebate.bull_agent.pitch}
                        </p>
                        {activeDebate.bull_agent.mcp_signals.length > 0 && (
                          <div className="mt-1.5">
                            <button
                              onClick={() =>
                                toggleReceipts(`${activeDebate.id}-bull`)
                              }
                              className="inline-flex items-center gap-1 text-[11px] font-mono text-slate-400 hover:text-slate-700 dark:text-slate-500 dark:hover:text-slate-200 btn-tactile cursor-pointer"
                            >
                              <ChevronRight
                                className={`w-3 h-3 transition-transform duration-150 ${
                                  expandedReceipts[`${activeDebate.id}-bull`]
                                    ? "rotate-90"
                                    : ""
                                }`}
                              />
                              <Terminal className="w-3 h-3" />
                              <span>
                                {activeDebate.bull_agent.mcp_signals.length} MCP
                                receipts
                              </span>
                            </button>
                            {expandedReceipts[`${activeDebate.id}-bull`] && (
                              <div className="mt-1.5 pl-3 border-l border-slate-200 dark:border-white/10 space-y-1">
                                {activeDebate.bull_agent.mcp_signals.map(
                                  (sig, i) => (
                                    <div
                                      key={i}
                                      className="text-[11px] font-mono text-slate-500 dark:text-slate-400"
                                    >
                                      {sig}
                                    </div>
                                  )
                                )}
                              </div>
                            )}
                          </div>
                        )}
                      </motion.div>
                    )}

                    {/* Node 2: Bear Falsification */}
                    {replayStage >= 2 ? (
                      <motion.div
                        initial={{ opacity: 0, y: 4 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.2, ease: EASE_OUT }}
                        className="relative"
                      >
                        <span className="absolute -left-6 top-1 w-3.5 h-3.5 rounded-full bg-white dark:bg-[#111317] border-2 border-rose-600 dark:border-rose-400" />
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <span className="text-xs font-medium text-slate-900 dark:text-slate-100">
                            {activeDebate.prosecutor_agent.name}
                          </span>
                          <span className="text-[10px] font-mono text-slate-400 dark:text-slate-500">
                            Falsification
                          </span>
                        </div>
                        <p className="text-[12.5px] text-slate-600 dark:text-slate-300 leading-relaxed">
                          {activeDebate.prosecutor_agent.rebuttal}
                        </p>

                        {activeDebate.prosecutor_agent.risk_flags.length >
                          0 && (
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {activeDebate.prosecutor_agent.risk_flags.map(
                              (flag, i) => (
                                <span
                                  key={i}
                                  className="text-[10.5px] font-mono px-2 py-0.5 rounded bg-rose-500/[0.08] text-rose-700 dark:text-rose-300"
                                >
                                  {flag}
                                </span>
                              )
                            )}
                          </div>
                        )}

                        {activeDebate.prosecutor_agent.mcp_evidence.length >
                          0 && (
                          <div className="mt-1.5">
                            <button
                              onClick={() =>
                                toggleReceipts(`${activeDebate.id}-prosecutor`)
                              }
                              className="inline-flex items-center gap-1 text-[11px] font-mono text-slate-400 hover:text-slate-700 dark:text-slate-500 dark:hover:text-slate-200 btn-tactile cursor-pointer"
                            >
                              <ChevronRight
                                className={`w-3 h-3 transition-transform duration-150 ${
                                  expandedReceipts[
                                    `${activeDebate.id}-prosecutor`
                                  ]
                                    ? "rotate-90"
                                    : ""
                                }`}
                              />
                              <Terminal className="w-3 h-3" />
                              <span>
                                {
                                  activeDebate.prosecutor_agent.mcp_evidence
                                    .length
                                }{" "}
                                falsification receipts
                              </span>
                            </button>
                            {expandedReceipts[
                              `${activeDebate.id}-prosecutor`
                            ] && (
                              <div className="mt-1.5 pl-3 border-l border-slate-200 dark:border-white/10 space-y-1">
                                {activeDebate.prosecutor_agent.mcp_evidence.map(
                                  (ev, i) => (
                                    <div
                                      key={i}
                                      className="text-[11px] font-mono text-slate-500 dark:text-slate-400"
                                    >
                                      {ev}
                                    </div>
                                  )
                                )}
                              </div>
                            )}
                          </div>
                        )}
                      </motion.div>
                    ) : (
                      <div className="relative text-xs text-slate-400 dark:text-slate-500 font-mono flex items-center gap-2">
                        <span className="absolute -left-6 top-1 w-3.5 h-3.5 rounded-full bg-slate-200 dark:bg-white/20 animate-pulse" />
                        <Zap className="w-3.5 h-3.5 animate-pulse" />
                        Bear Prosecutor querying Moomoo MCP...
                      </div>
                    )}

                    {/* Node 3: CRO Binding Ruling */}
                    {replayStage >= 3 ? (
                      <motion.div
                        initial={{ opacity: 0, y: 4 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.2, ease: EASE_OUT }}
                        className="relative"
                      >
                        <span
                          className={`absolute -left-6 top-1 w-3.5 h-3.5 rounded-full border-2 bg-white dark:bg-[#111317] ${
                            activeDebate.cro_agent.verdict === "VETOED"
                              ? "border-rose-600 dark:border-rose-400"
                              : activeDebate.cro_agent.verdict ===
                                  "DOWNSIZED_50"
                                ? "border-amber-500 dark:border-amber-400"
                                : "border-emerald-600 dark:border-emerald-400"
                          }`}
                        />
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <span className="text-xs font-medium text-slate-900 dark:text-slate-100">
                            {activeDebate.cro_agent.name}
                          </span>
                          <span className="text-[11px] font-mono tabular-nums text-slate-500 dark:text-slate-400">
                            {activeDebate.cro_agent.sizing_adjustment}
                          </span>
                        </div>
                        <p className="text-[12.5px] text-slate-700 dark:text-slate-200 leading-relaxed">
                          {activeDebate.cro_agent.verdict_rationale}
                        </p>

                        <div className="mt-3 pt-2.5 border-t border-slate-100 dark:border-white/[0.06] flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono tabular-nums text-slate-400 dark:text-slate-500">
                          <span>
                            Sector exposure after:{" "}
                            <strong className="text-slate-800 dark:text-slate-200 font-medium">
                              {activeDebate.cro_agent.sector_exposure_after_pct.toFixed(
                                1
                              )}
                              %
                            </strong>
                          </span>

                          {activeDebate.shadow_tracking && (
                            <span
                              className={
                                overriddenDebateIds.includes(activeDebate.id)
                                  ? "text-rose-600 dark:text-rose-400 font-medium"
                                  : activeDebate.shadow_tracking
                                        .counterfactual_pnl_usd > 0
                                    ? "text-emerald-600 dark:text-emerald-400 font-medium"
                                    : "text-slate-500"
                              }
                            >
                              {activeDebate.shadow_tracking.outcome_label}
                            </span>
                          )}
                        </div>
                      </motion.div>
                    ) : (
                      replayStage === 2 && (
                        <div className="relative text-xs text-slate-400 dark:text-slate-500 font-mono">
                          <span className="absolute -left-6 top-1 w-3.5 h-3.5 rounded-full bg-slate-200 dark:bg-white/20 animate-pulse" />
                          CRO evaluating Kelly sizing &amp; caps...
                        </div>
                      )
                    )}
                  </div>
                </motion.div>
              </AnimatePresence>
            </motion.div>
          )}

          {/* TAB 2: VETO LEDGER (Clean Hairline Rows) */}
          {activeTab === "vetoes" && (
            <motion.div
              key="tab-vetoes"
              initial={{ opacity: 0, filter: "blur(2px)" }}
              animate={{ opacity: 1, filter: "blur(0px)" }}
              exit={{ opacity: 0, filter: "blur(2px)" }}
              transition={{ duration: 0.18, ease: EASE_OUT }}
              className="divide-y divide-slate-100 dark:divide-white/[0.06]"
            >
              {/* Clean Metric Header */}
              <div className="px-5 py-4 flex items-center justify-between bg-[#FAFAFB] dark:bg-[#0D0F13]">
                <div>
                  <div className="text-[11px] text-slate-400 dark:text-slate-500">
                    Counterfactual loss avoided
                  </div>
                  <div className="text-2xl font-medium tracking-tight tabular-nums text-emerald-600 dark:text-emerald-400 mt-0.5">
                    +${totalAvoidedUsd.toLocaleString()}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-[11px] text-slate-400 dark:text-slate-500">
                    Blocked setups
                  </div>
                  <div className="text-sm font-medium tabular-nums text-slate-900 dark:text-white mt-0.5">
                    {vetoedDebates.length} vetoed
                  </div>
                </div>
              </div>

              {/* Ledger Rows */}
              {vetoedDebates.map((d) => {
                const isOverridden = overriddenDebateIds.includes(d.id);
                const shadow = d.shadow_tracking;
                const avoided = shadow && shadow.counterfactual_pnl_usd > 0;
                return (
                  <div
                    key={d.id}
                    className={`px-5 py-3.5 transition-colors ${
                      isOverridden ? "bg-rose-500/[0.04]" : ""
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-medium text-xs text-slate-950 dark:text-white">
                            {d.ticker}
                          </span>
                          <span className="text-xs text-slate-500 dark:text-slate-400">
                            {d.name}
                          </span>
                          <span className="text-[11px] font-mono text-slate-400 dark:text-slate-500">
                            {d.proposed_shares} sh
                          </span>
                        </div>
                        <p className="text-xs text-slate-600 dark:text-slate-300 mt-1 leading-relaxed">
                          {d.cro_agent.verdict_rationale}
                        </p>
                      </div>

                      {shadow && (
                        <div className="text-right shrink-0 tabular-nums">
                          <div
                            className={`text-xs font-medium ${
                              isOverridden
                                ? "text-rose-600 dark:text-rose-400"
                                : avoided
                                  ? "text-emerald-600 dark:text-emerald-400"
                                  : "text-slate-500"
                            }`}
                          >
                            {isOverridden
                              ? `-$${Math.abs(shadow.counterfactual_pnl_usd).toLocaleString()}`
                              : avoided
                                ? `+$${shadow.counterfactual_pnl_usd.toLocaleString()}`
                                : `+$${shadow.counterfactual_pnl_usd.toLocaleString()}`}
                          </div>
                          <div className="text-[10px] font-mono text-slate-400 dark:text-slate-500">
                            -{shadow.counterfactual_pnl_pct.toFixed(2)}% move
                          </div>
                        </div>
                      )}
                    </div>

                    <div className="mt-2.5 flex items-center justify-between gap-2">
                      {shadow ? (
                        <span className="text-[11px] font-mono tabular-nums text-slate-400 dark:text-slate-500">
                          ${shadow.price_at_decision.toFixed(2)} → $
                          {shadow.price_now.toFixed(2)} (
                          {shadow.tracking_window_hrs}h)
                        </span>
                      ) : (
                        <span className="text-[11px] font-mono text-slate-400">
                          Shadow tracking active
                        </span>
                      )}

                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => {
                            setSelectedDebateId(d.id);
                            setActiveTab("debates");
                          }}
                          className="text-[11px] text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white inline-flex items-center gap-0.5 btn-tactile cursor-pointer"
                        >
                          Inspect
                          <ArrowUpRight className="w-3 h-3" />
                        </button>
                        <button
                          onClick={() => onToggleOverrideVeto(d.id)}
                          className={`px-2 py-0.5 rounded text-[11px] font-medium border btn-tactile transition-colors cursor-pointer ${
                            isOverridden
                              ? "bg-rose-50 text-rose-700 border-rose-300 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-500/35"
                              : "bg-white dark:bg-[#161920] text-slate-700 dark:text-slate-200 border-slate-200 dark:border-white/15 hover:border-slate-300"
                          }`}
                        >
                          {isOverridden ? "Restore veto" : "Override"}
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </motion.div>
          )}

          {/* TAB 3: RISK RULES & QODER SKILLS */}
          {activeTab === "risk_skills" && (
            <motion.div
              key="tab-risk-skills"
              initial={{ opacity: 0, filter: "blur(2px)" }}
              animate={{ opacity: 1, filter: "blur(0px)" }}
              exit={{ opacity: 0, filter: "blur(2px)" }}
              transition={{ duration: 0.18, ease: EASE_OUT }}
              className="divide-y divide-slate-100 dark:divide-white/[0.06]"
            >
              {/* Policy Sandbox Sliders */}
              <div className="px-5 py-4 space-y-3.5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <SlidersHorizontal className="w-3.5 h-3.5 text-slate-400" />
                    <span className="text-xs font-medium text-slate-900 dark:text-slate-100">
                      CRO policy sandbox
                    </span>
                  </div>
                  {isCustomDefaultSliders && (
                    <button
                      onClick={onResetRiskRules}
                      className="text-[11px] text-slate-400 hover:text-slate-900 dark:hover:text-white flex items-center gap-1 btn-tactile cursor-pointer"
                    >
                      <RotateCcw className="w-3 h-3" />
                      Reset
                    </button>
                  )}
                </div>

                <div className="space-y-3 text-xs">
                  <div>
                    <div className="flex justify-between tabular-nums mb-1">
                      <span className="text-slate-500 dark:text-slate-400">
                        Max sector cap
                      </span>
                      <span className="font-mono text-slate-900 dark:text-white">
                        {sectorCapOverridePct}%
                      </span>
                    </div>
                    <input
                      type="range"
                      min={10}
                      max={40}
                      step={1}
                      value={sectorCapOverridePct}
                      onChange={(e) =>
                        onChangeSectorCapPct(Number(e.target.value))
                      }
                      className="w-full accent-slate-900 dark:accent-white h-1 bg-slate-200 dark:bg-white/10 rounded cursor-pointer"
                    />
                  </div>

                  <div>
                    <div className="flex justify-between tabular-nums mb-1">
                      <span className="text-slate-500 dark:text-slate-400">
                        Daily drawdown kill limit
                      </span>
                      <span className="font-mono text-slate-900 dark:text-white">
                        -{dailyDdLimitPct.toFixed(1)}%
                      </span>
                    </div>
                    <input
                      type="range"
                      min={1.0}
                      max={5.0}
                      step={0.5}
                      value={dailyDdLimitPct}
                      onChange={(e) =>
                        onChangeDailyDdLimitPct(Number(e.target.value))
                      }
                      className="w-full accent-slate-900 dark:accent-white h-1 bg-slate-200 dark:bg-white/10 rounded cursor-pointer"
                    />
                  </div>

                  <div>
                    <div className="flex justify-between tabular-nums mb-1">
                      <span className="text-slate-500 dark:text-slate-400">
                        Regime sizing multiplier
                      </span>
                      <span className="font-mono text-slate-900 dark:text-white">
                        {regimeMultiplier.toFixed(2)}x
                      </span>
                    </div>
                    <input
                      type="range"
                      min={0.25}
                      max={1.25}
                      step={0.05}
                      value={regimeMultiplier}
                      onChange={(e) =>
                        onChangeRegimeMultiplier(Number(e.target.value))
                      }
                      className="w-full accent-slate-900 dark:accent-white h-1 bg-slate-200 dark:bg-white/10 rounded cursor-pointer"
                    />
                  </div>
                </div>

                <div className="pt-1 flex items-center justify-between text-[11px] font-mono tabular-nums text-slate-400">
                  <span>Replay impact</span>
                  <div className="flex items-center gap-3 font-medium">
                    <span className="text-emerald-600 dark:text-emerald-400">
                      {policySimulation.cleared} cleared
                    </span>
                    <span className="text-amber-600 dark:text-amber-300">
                      {policySimulation.scaled} scaled
                    </span>
                    <span className="text-rose-600 dark:text-rose-400">
                      {policySimulation.vetoed} vetoed
                    </span>
                  </div>
                </div>
              </div>

              {/* Qoder Skills Blueprint */}
              <div className="px-5 py-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-900 dark:text-slate-100">
                    Qoder agent skills
                  </span>
                  <span className="text-[11px] font-mono text-slate-400">
                    .qoder/skills/
                  </span>
                </div>

                <div className="divide-y divide-slate-100 dark:divide-white/[0.05]">
                  {skills.map((skill) => (
                    <div key={skill.id} className="py-2.5 first:pt-0 last:pb-0">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-medium text-slate-800 dark:text-slate-200">
                          {skill.title}
                        </span>
                        <span className="text-[10px] font-mono text-slate-400">
                          {skill.schedule_or_trigger}
                        </span>
                      </div>
                      <p className="text-[11.5px] text-slate-500 dark:text-slate-400 mt-1">
                        {skill.role}
                      </p>
                      <div className="mt-1.5 flex flex-wrap gap-x-2 gap-y-1 text-[10.5px] font-mono text-slate-400 dark:text-slate-500">
                        {skill.moomoo_mcp_tools.map((tool) => (
                          <span key={tool}>{tool}</span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Daily Post-Mortem */}
              <div className="px-5 py-4 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-slate-900 dark:text-slate-100">
                    Post-mortem · {postMortem.date}
                  </span>
                  <button
                    onClick={handleCopyPostMortemSlide}
                    className="px-2.5 py-1 rounded-md text-[11px] font-medium bg-white dark:bg-[#161920] hover:bg-slate-50 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-white/10 btn-tactile flex items-center gap-1.5 cursor-pointer"
                  >
                    {copiedSlide ? (
                      <>
                        <Check className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />
                        Copied
                      </>
                    ) : (
                      <>
                        <Copy className="w-3 h-3" />
                        Export slide
                      </>
                    )}
                  </button>
                </div>

                <div className="text-xs text-slate-700 dark:text-slate-300 font-medium">
                  {postMortem.headline}
                </div>

                <div className="space-y-1 text-[11.5px] text-slate-600 dark:text-slate-400">
                  {postMortem.what_worked.map((item, i) => (
                    <div key={i} className="flex items-start gap-1.5">
                      <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                      <span>{item}</span>
                    </div>
                  ))}
                  {postMortem.what_failed.map((item, i) => (
                    <div key={i} className="flex items-start gap-1.5">
                      <ShieldAlert className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
                      <span>{item}</span>
                    </div>
                  ))}
                </div>

                <div className="pt-1.5 text-[11.5px] text-slate-500 dark:text-slate-400">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400 mr-1.5">
                    Proposed rule:
                  </span>
                  {postMortem.rule_refinement_proposed}
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
