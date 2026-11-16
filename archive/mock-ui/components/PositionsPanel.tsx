"use client";

import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ChevronDown,
  CheckCircle2,
  AlertTriangle,
  ShieldAlert,
  RotateCcw,
  ZapOff,
  Gauge,
} from "lucide-react";
import { ActiveThesis, PortfolioTelemetry } from "@/types/veto";

interface PositionsPanelProps {
  theses: ActiveThesis[];
  telemetry: PortfolioTelemetry;
  sectorCapOverridePct: number;
  onForceInvalidateThesis: (thesisId: string) => void;
  onRestoreThesis: (thesisId: string) => void;
}

const EASE_OUT = [0.22, 1, 0.36, 1] as const;

function getTickerMonogram(ticker: string): string {
  const sym = ticker.includes(".") ? ticker.split(".")[1] : ticker;
  return sym.slice(0, 2).toUpperCase();
}

export const PositionsPanel: React.FC<PositionsPanelProps> = ({
  theses,
  telemetry,
  sectorCapOverridePct,
  onForceInvalidateThesis,
  onRestoreThesis,
}) => {
  const [expandedId, setExpandedId] = useState<string | null>(
    theses[0]?.id ?? null
  );
  const [stressById, setStressById] = useState<Record<string, number>>({});

  const totalAllocatedPct = telemetry.sector_exposure.reduce(
    (sum, s) => sum + s.exposure_pct,
    0
  );
  const cashReservePct = Math.max(0, 100 - totalAllocatedPct);

  return (
    <section className="card-surface rounded-lg overflow-hidden">
      {/* Hairline Header */}
      <div className="px-6 py-3.5 border-b border-slate-100 dark:border-white/[0.06] flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <h2 className="text-[13px] font-medium text-slate-900 dark:text-slate-100">
            Open positions &amp; thesis guardrails
          </h2>
          <span className="text-xs text-slate-400 dark:text-slate-500 tabular-nums">
            {theses.filter((t) => t.thesis_status !== "LIQUIDATED").length} active
          </span>
        </div>

        <div className="text-xs text-slate-400 dark:text-slate-500 tabular-nums">
          Cash{" "}
          <span className="font-medium text-slate-700 dark:text-slate-300">
            {cashReservePct.toFixed(1)}%
          </span>
          <span className="mx-2 text-slate-300 dark:text-slate-700">·</span>
          Sector cap{" "}
          <span className="font-medium text-slate-700 dark:text-slate-300">
            {sectorCapOverridePct}%
          </span>
        </div>
      </div>

      {/* Ledger Rows */}
      <div className="divide-y divide-slate-100 dark:divide-white/[0.06]">
        {theses.map((thesis) => {
          const isExpanded = expandedId === thesis.id;
          const stress = stressById[thesis.id] ?? 0;
          const isBaseLiquidated = thesis.thesis_status === "LIQUIDATED";

          const stressedConditions = thesis.invalidation_conditions.map(
            (cond, idx) => {
              if (isBaseLiquidated) return cond;
              const penalty = idx === 1 ? stress * 1.15 : stress * 0.75;
              const effectiveHealth = Math.max(
                0,
                Math.round(cond.health_pct - penalty)
              );
              return {
                ...cond,
                health_pct: effectiveHealth,
                status:
                  effectiveHealth === 0
                    ? ("INVALIDATED" as const)
                    : effectiveHealth < 45
                    ? ("DEGRADED" as const)
                    : ("HEALTHY" as const),
              };
            }
          );

          const effectiveScore = isBaseLiquidated
            ? 0
            : Math.min(
                ...stressedConditions.map((c) => c.health_pct),
                Math.max(0, Math.round(thesis.integrity_score - stress * 0.9))
              );

          const isLiquidated =
            isBaseLiquidated ||
            stressedConditions.some((c) => c.health_pct === 0);
          const isDegraded =
            !isLiquidated &&
            (thesis.thesis_status === "DEGRADED" ||
              stressedConditions.some((c) => c.health_pct < 45));

          const curSymbol = thesis.currency === "SGD" ? "S$" : "$";
          const simulatedPrice = isBaseLiquidated
            ? thesis.current_price
            : Math.max(
                thesis.hard_stop_price * 0.96,
                thesis.current_price * (1 - stress * 0.0008)
              );

          const targetPrice = thesis.entry_price * 1.1;
          const rangeSpan = Math.max(0.01, targetPrice - thesis.hard_stop_price);
          const pricePosPct = Math.min(
            100,
            Math.max(
              0,
              ((simulatedPrice - thesis.hard_stop_price) / rangeSpan) * 100
            )
          );
          const entryPosPct = Math.min(
            100,
            Math.max(
              0,
              ((thesis.entry_price - thesis.hard_stop_price) / rangeSpan) * 100
            )
          );

          return (
            <div key={thesis.id}>
              {/* Clean Ledger Row */}
              <button
                onClick={() =>
                  setExpandedId(isExpanded ? null : thesis.id)
                }
                className="w-full px-6 py-3.5 text-left hover:bg-slate-50/70 dark:hover:bg-white/[0.02] flex flex-wrap items-center justify-between gap-4 cursor-pointer transition-colors"
              >
                {/* Asset Monogram + Ticker */}
                <div className="flex items-center gap-3 min-w-[185px]">
                  <div className="w-8 h-8 rounded-full bg-slate-100 dark:bg-white/[0.06] border border-slate-200/80 dark:border-white/[0.08] flex items-center justify-center font-mono text-[11px] font-medium text-slate-700 dark:text-slate-300 shrink-0">
                    {getTickerMonogram(thesis.ticker)}
                  </div>
                  <div>
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono font-medium text-[13px] text-slate-900 dark:text-white">
                        {thesis.ticker}
                      </span>
                      <span className="text-[10px] font-mono text-slate-400 dark:text-slate-500">
                        {thesis.market}
                      </span>
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400 tabular-nums">
                      {thesis.shares.toLocaleString()} sh · {thesis.name}
                    </div>
                  </div>
                </div>

                {/* Minimal Stop-Loss Range Track */}
                <div className="flex-1 min-w-[190px] max-w-[260px] space-y-1.5">
                  <div className="flex items-center justify-between text-[11px] font-mono tabular-nums text-slate-400 dark:text-slate-500">
                    <span className="text-rose-600/90 dark:text-rose-400/90">
                      Stop {curSymbol}
                      {thesis.hard_stop_price.toFixed(2)}
                    </span>
                    <span className="text-slate-800 dark:text-slate-200 font-medium">
                      {curSymbol}
                      {simulatedPrice.toFixed(2)}
                    </span>
                  </div>
                  <div className="relative h-[3px] bg-slate-200/90 dark:bg-white/10 rounded-full">
                    <div
                      className={`h-full rounded-full transition-all duration-200 ${
                        isLiquidated
                          ? "bg-rose-500"
                          : isDegraded
                          ? "bg-amber-500 dark:bg-amber-400"
                          : "bg-emerald-600 dark:bg-emerald-400"
                      }`}
                      style={{ width: `${pricePosPct}%` }}
                    />
                    <span
                      title={`Entry ${curSymbol}${thesis.entry_price.toFixed(2)}`}
                      className="absolute top-1/2 -translate-y-1/2 w-[1.5px] h-2.5 bg-slate-500 dark:bg-slate-300"
                      style={{ left: `${entryPosPct}%` }}
                    />
                  </div>
                </div>

                {/* PnL + Subtle Status Indicator + Chevron */}
                <div className="flex items-center gap-5 tabular-nums ml-auto">
                  <div className="text-right">
                    <div
                      className={`text-[13px] font-medium ${
                        thesis.unrealized_pnl_usd >= 0
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-rose-600 dark:text-rose-400"
                      }`}
                    >
                      {thesis.unrealized_pnl_usd >= 0 ? "+" : "-"}$
                      {Math.abs(thesis.unrealized_pnl_usd).toFixed(0)}
                    </div>
                    <div className="text-[11px] text-slate-400 dark:text-slate-500">
                      {thesis.unrealized_pnl_pct >= 0 ? "+" : ""}
                      {thesis.unrealized_pnl_pct.toFixed(2)}%
                    </div>
                  </div>

                  <span
                    className={`inline-flex items-center gap-1.5 text-xs font-medium min-w-[84px] justify-end ${
                      isLiquidated
                        ? "text-rose-600 dark:text-rose-400"
                        : isDegraded
                        ? "text-amber-600 dark:text-amber-300"
                        : "text-emerald-600 dark:text-emerald-400"
                    }`}
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${
                        isLiquidated
                          ? "bg-rose-500"
                          : isDegraded
                          ? "bg-amber-500"
                          : "bg-emerald-500"
                      }`}
                    />
                    {isLiquidated ? "Exited" : `${effectiveScore}%`}
                  </span>

                  <ChevronDown
                    className={`w-4 h-4 text-slate-400 transition-transform duration-150 ${
                      isExpanded ? "rotate-180" : ""
                    }`}
                  />
                </div>
              </button>

              {/* Flat Hairline Guardrail Drawer (Zero Nested Boxes) */}
              <AnimatePresence initial={false}>
                {isExpanded && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: "auto", opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.2, ease: EASE_OUT }}
                    className="overflow-hidden bg-[#F8F9FB] dark:bg-[#0E1014] border-t border-slate-100 dark:border-white/[0.05]"
                  >
                    <div className="px-6 py-4 space-y-4">
                      <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed max-w-[68ch]">
                        <span className="text-slate-900 dark:text-slate-100 font-medium mr-1.5">
                          Entry thesis:
                        </span>
                        {thesis.thesis_summary}
                      </p>

                      {/* 3 Moomoo MCP Guardrails as Hairline Columns */}
                      <div className="grid grid-cols-1 sm:grid-cols-3 border-y border-slate-200/80 dark:border-white/[0.06] divide-y sm:divide-y-0 sm:divide-x divide-slate-200/80 dark:divide-white/[0.06]">
                        {stressedConditions.map((cond, idx) => (
                          <div
                            key={cond.id}
                            className={`py-3 space-y-2 ${
                              idx === 0
                                ? "sm:pr-4"
                                : idx === 1
                                ? "sm:px-4"
                                : "sm:pl-4"
                            }`}
                          >
                            <div className="flex items-start justify-between gap-2 text-xs">
                              <span className="text-slate-800 dark:text-slate-200 font-medium flex items-start gap-1.5 leading-snug">
                                {cond.health_pct === 0 ? (
                                  <ShieldAlert className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
                                ) : cond.health_pct < 45 ? (
                                  <AlertTriangle className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
                                ) : (
                                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                                )}
                                <span className="break-words">{cond.metric}</span>
                              </span>
                              <span className="font-mono text-[11px] text-slate-600 dark:text-slate-300 tabular-nums shrink-0">
                                {cond.health_pct}%
                              </span>
                            </div>

                            <div className="w-full h-[3px] bg-slate-200 dark:bg-white/10 rounded-full overflow-hidden">
                              <div
                                className={`h-full transition-all duration-200 ${
                                  cond.health_pct === 0
                                    ? "bg-rose-500"
                                    : cond.health_pct < 45
                                    ? "bg-amber-500 dark:bg-amber-400"
                                    : "bg-emerald-600 dark:bg-emerald-400"
                                }`}
                                style={{
                                  width: `${Math.max(4, cond.health_pct)}%`,
                                }}
                              />
                            </div>

                            <div className="text-[11px] font-mono text-slate-400 dark:text-slate-500 break-words leading-snug">
                              {cond.mcp_tool}
                            </div>
                          </div>
                        ))}
                      </div>

                      {/* Stress Slider & Action */}
                      <div className="flex flex-wrap items-center justify-between gap-4">
                        {!isBaseLiquidated ? (
                          <div className="flex items-center gap-3 flex-1 min-w-[200px] max-w-sm">
                            <span className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1.5 shrink-0">
                              <Gauge className="w-3.5 h-3.5" />
                              Simulate shock
                            </span>
                            <input
                              type="range"
                              min={0}
                              max={100}
                              value={stress}
                              onChange={(e) =>
                                setStressById((prev) => ({
                                  ...prev,
                                  [thesis.id]: Number(e.target.value),
                                }))
                              }
                              className="w-full accent-slate-900 dark:accent-slate-200 h-1 bg-slate-200 dark:bg-white/10 rounded cursor-pointer"
                            />
                            <span className="font-mono text-xs text-slate-700 dark:text-slate-300 tabular-nums w-10 text-right">
                              -{stress}%
                            </span>
                          </div>
                        ) : (
                          <span className="text-xs font-mono text-rose-600 dark:text-rose-400">
                            Auto-exited via Moomoo MCP (`place_order` SELL)
                          </span>
                        )}

                        {isLiquidated ? (
                          <button
                            onClick={() => {
                              setStressById((prev) => ({
                                ...prev,
                                [thesis.id]: 0,
                              }));
                              onRestoreThesis(thesis.id);
                            }}
                            className="btn-tactile px-3 py-1.5 rounded-md text-xs font-medium bg-white dark:bg-white/10 hover:bg-slate-100 dark:hover:bg-white/15 text-slate-800 dark:text-white border border-slate-200 dark:border-white/15 shadow-xs flex items-center gap-1.5 cursor-pointer"
                          >
                            <RotateCcw className="w-3.5 h-3.5" />
                            Restore position
                          </button>
                        ) : (
                          <button
                            onClick={() => onForceInvalidateThesis(thesis.id)}
                            className="btn-tactile px-3 py-1.5 rounded-md text-xs font-medium bg-white dark:bg-[#181B22] hover:bg-rose-50 dark:hover:bg-rose-500/15 text-rose-600 dark:text-rose-300 border border-slate-200 dark:border-white/10 hover:border-rose-300 dark:hover:border-rose-500/35 shadow-xs flex items-center gap-1.5 cursor-pointer"
                          >
                            <ZapOff className="w-3.5 h-3.5" />
                            Trigger exit
                          </button>
                        )}
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          );
        })}
      </div>

      {/* Hairline Sector Allocation Strip */}
      <div className="px-6 py-3.5 border-t border-slate-100 dark:border-white/[0.06] grid grid-cols-2 sm:grid-cols-4 gap-4">
        {telemetry.sector_exposure.map((sec) => {
          const effectiveCap = Math.min(sec.cap_pct, sectorCapOverridePct);
          const isOver = sec.exposure_pct > effectiveCap;
          return (
            <div key={sec.sector} className="space-y-1.5 tabular-nums">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-slate-500 dark:text-slate-400 truncate pr-2">
                  {sec.sector}
                </span>
                <span
                  className={`font-medium ${
                    isOver
                      ? "text-rose-600 dark:text-rose-400"
                      : "text-slate-800 dark:text-slate-200"
                  }`}
                >
                  {sec.exposure_pct.toFixed(1)}%
                </span>
              </div>
              <div className="h-[2.5px] bg-slate-100 dark:bg-white/10 rounded-full overflow-hidden">
                <div
                  className={`h-full transition-all duration-200 ${
                    isOver ? "bg-rose-500" : "bg-slate-400 dark:bg-slate-500"
                  }`}
                  style={{
                    width: `${Math.min(
                      100,
                      (sec.exposure_pct / effectiveCap) * 100
                    )}%`,
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
};
