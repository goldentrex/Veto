"use client";

import React, { useState, useMemo } from "react";
import { PortfolioTelemetry } from "@/types/veto";

interface PortfolioChartPanelProps {
  telemetry: PortfolioTelemetry;
  effectiveEquity: number;
  effectiveSaved: number;
  effectiveDailyPnlPct: number;
  overrideLossUsd: number;
  dailyDdLimitPct: number;
  regimeMultiplier: number;
}

interface CurvePoint {
  label: string;
  sublabel: string;
  veto: number;
  unfiltered: number;
  eventNote?: string;
}

const KEY_MILESTONES: CurvePoint[] = [
  { label: "Nov 11", sublabel: "09:30", veto: 100000, unfiltered: 100000, eventNote: "Paper sandbox opened ($100k)" },
  { label: "Nov 11", sublabel: "12:00", veto: 100180, unfiltered: 100180 },
  { label: "Nov 11", sublabel: "15:00", veto: 100040, unfiltered: 100040 },
  { label: "Nov 11", sublabel: "16:00", veto: 100310, unfiltered: 100310 },
  { label: "Nov 12", sublabel: "09:30", veto: 100620, unfiltered: 100620 },
  { label: "Nov 12", sublabel: "11:30", veto: 100890, unfiltered: 100890 },
  { label: "Nov 12", sublabel: "14:00", veto: 101120, unfiltered: 101120, eventNote: "Entered US.NVDA (75 sh @ $141.80)" },
  { label: "Nov 12", sublabel: "16:00", veto: 101010, unfiltered: 101010 },
  { label: "Nov 13", sublabel: "09:30", veto: 101240, unfiltered: 100980 },
  { label: "Nov 13", sublabel: "11:30", veto: 101480, unfiltered: 100640, eventNote: "Vetoed SG.C6L · avoided -$541" },
  { label: "Nov 13", sublabel: "14:00", veto: 101390, unfiltered: 100420 },
  { label: "Nov 13", sublabel: "16:00", veto: 101720, unfiltered: 100690 },
  { label: "Nov 14", sublabel: "09:30", veto: 101960, unfiltered: 100810 },
  { label: "Nov 14", sublabel: "12:00", veto: 102490, unfiltered: 101280, eventNote: "Entered SG.D05 (scaled 0.75x)" },
  { label: "Nov 14", sublabel: "14:30", veto: 102310, unfiltered: 100920 },
  { label: "Nov 14", sublabel: "16:00", veto: 102680, unfiltered: 100510 },
  { label: "Nov 15", sublabel: "09:30", veto: 102940, unfiltered: 99760, eventNote: "Vetoed US.SMCI · avoided -$1,520" },
  { label: "Nov 15", sublabel: "11:30", veto: 102820, unfiltered: 99490 },
  { label: "Nov 15", sublabel: "13:30", veto: 103190, unfiltered: 99610 },
  { label: "Nov 15", sublabel: "15:00", veto: 103460, unfiltered: 99340 },
  { label: "Now", sublabel: "Live", veto: 103840.5, unfiltered: 99020, eventNote: "Vetoed US.TSLA · avoided -$1,422" },
];

// Catmull-Rom to smooth SVG cubic Bezier path
function buildSmoothPath(points: { x: number; y: number }[]): string {
  if (points.length === 0) return "";
  if (points.length === 1) return `M ${points[0].x.toFixed(1)} ${points[0].y.toFixed(1)}`;
  let d = `M ${points[0].x.toFixed(1)} ${points[0].y.toFixed(1)}`;
  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[Math.max(0, i - 1)];
    const p1 = points[i];
    const p2 = points[i + 1];
    const p3 = points[Math.min(points.length - 1, i + 2)];
    const tension = 0.18;
    const cp1x = p1.x + (p2.x - p0.x) * tension;
    const cp1y = p1.y + (p2.y - p0.y) * tension;
    const cp2x = p2.x - (p3.x - p1.x) * tension;
    const cp2y = p2.y - (p3.y - p1.y) * tension;
    d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
  }
  return d;
}

export const PortfolioChartPanel: React.FC<PortfolioChartPanelProps> = ({
  telemetry,
  effectiveEquity,
  effectiveSaved,
  effectiveDailyPnlPct,
  overrideLossUsd,
  dailyDdLimitPct,
  regimeMultiplier,
}) => {
  const [hoveredIdx, setHoveredIdx] = useState<number>(KEY_MILESTONES.length - 1);

  const series = useMemo(
    () =>
      KEY_MILESTONES.map((pt, idx) =>
        idx === KEY_MILESTONES.length - 1
          ? {
              ...pt,
              veto: effectiveEquity,
              eventNote:
                overrideLossUsd > 0
                  ? `Manual veto override active (-$${overrideLossUsd.toLocaleString()})`
                  : pt.eventNote,
            }
          : pt
      ),
    [effectiveEquity, overrideLossUsd]
  );

  const width = 680;
  const height = 220;
  const padLeft = 44;
  const padRight = 14;
  const padTop = 18;
  const padBottom = 26;

  const allVals = series.flatMap((s) => [s.veto, s.unfiltered]);
  const minVal = Math.min(...allVals, 98200) - 450;
  const maxVal = Math.max(...allVals, 104400) + 450;

  const yTicks = [98000, 100000, 102000, 104000].filter(
    (v) => v >= minVal && v <= maxVal
  );

  const getX = (i: number) =>
    padLeft + (i / (series.length - 1)) * (width - padLeft - padRight);
  const getY = (val: number) =>
    height -
    padBottom -
    ((val - minVal) / (maxVal - minVal)) * (height - padTop - padBottom);

  const vetoCoords = series.map((pt, i) => ({ x: getX(i), y: getY(pt.veto) }));
  const unfilteredCoords = series.map((pt, i) => ({
    x: getX(i),
    y: getY(pt.unfiltered),
  }));

  const vetoPath = buildSmoothPath(vetoCoords);
  const unfilteredPath = buildSmoothPath(unfilteredCoords);

  // Shaded wedge strictly between VETO curve and Unfiltered curve
  const spreadPolygon = [
    ...vetoCoords.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`),
    ...[...unfilteredCoords].reverse().map((p) => `L ${p.x.toFixed(1)} ${p.y.toFixed(1)}`),
    "Z",
  ].join(" ");

  const activePt = series[hoveredIdx] ?? series[series.length - 1];
  const totalReturnUsd = effectiveEquity - telemetry.initial_equity_usd;
  const totalReturnPct = (totalReturnUsd / telemetry.initial_equity_usd) * 100;
  const spreadUsd = activePt.veto - activePt.unfiltered;
  const isVetoBetter = spreadUsd >= 0;

  // X-axis tick indices (1 per trading day + Now)
  const xTickIndices = [0, 4, 8, 12, 16, 20];

  return (
    <section className="card-surface rounded-lg overflow-hidden">
      {/* Top Editorial Equity Header */}
      <div className="px-6 pt-5 pb-4 flex flex-wrap items-end justify-between gap-6">
        <div>
          <div className="text-[11px] font-medium tracking-wide uppercase text-slate-400 dark:text-slate-500">
            Net Liquidation Value
          </div>

          <div className="mt-1 flex items-baseline gap-3 flex-wrap tabular-nums">
            <span className="text-[32px] leading-none font-medium tracking-[-0.025em] text-slate-950 dark:text-white">
              $
              {effectiveEquity.toLocaleString("en-US", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2,
              })}
            </span>
            <span
              className={`text-sm font-medium ${
                totalReturnUsd >= 0
                  ? "text-emerald-600 dark:text-emerald-400"
                  : "text-rose-600 dark:text-rose-400"
              }`}
            >
              {totalReturnUsd >= 0 ? "+" : "-"}$
              {Math.abs(totalReturnUsd).toLocaleString("en-US", {
                maximumFractionDigits: 0,
              })}{" "}
              ({totalReturnPct >= 0 ? "+" : ""}
              {totalReturnPct.toFixed(2)}%)
            </span>
            {overrideLossUsd > 0 && (
              <span className="text-[11px] font-mono text-rose-600 dark:text-rose-400">
                · -${overrideLossUsd.toLocaleString()} override impact
              </span>
            )}
          </div>
        </div>

        {/* Clean Unboxed Key Metrics Row */}
        <div className="flex flex-wrap items-center gap-6 text-xs tabular-nums">
          <div>
            <div className="text-[11px] text-slate-400 dark:text-slate-500">
              Saved by vetoes
            </div>
            <div className="text-sm font-medium text-emerald-600 dark:text-emerald-400 mt-0.5">
              +${effectiveSaved.toLocaleString("en-US", { maximumFractionDigits: 0 })}
            </div>
          </div>

          <div>
            <div className="text-[11px] text-slate-400 dark:text-slate-500">
              Today
            </div>
            <div
              className={`text-sm font-medium mt-0.5 ${
                effectiveDailyPnlPct >= 0
                  ? "text-emerald-600 dark:text-emerald-400"
                  : "text-rose-600 dark:text-rose-400"
              }`}
            >
              {effectiveDailyPnlPct >= 0 ? "+" : ""}
              {effectiveDailyPnlPct.toFixed(2)}%
            </div>
          </div>

          <div>
            <div className="text-[11px] text-slate-400 dark:text-slate-500">
              Sharpe
            </div>
            <div className="text-sm font-medium text-slate-900 dark:text-slate-100 mt-0.5">
              {telemetry.sharpe_estimate.toFixed(2)}
            </div>
          </div>

          <div>
            <div className="text-[11px] text-slate-400 dark:text-slate-500">
              Drawdown
            </div>
            <div className="text-sm font-medium text-slate-800 dark:text-slate-200 mt-0.5">
              -{telemetry.daily_drawdown_pct.toFixed(2)}%
              <span className="text-slate-400 dark:text-slate-500 font-normal">
                {" "}
                / -{dailyDdLimitPct.toFixed(1)}%
              </span>
            </div>
          </div>

          <div>
            <div className="text-[11px] text-slate-400 dark:text-slate-500">
              Regime size
            </div>
            <div className="text-sm font-medium text-slate-900 dark:text-slate-100 mt-0.5">
              {telemetry.circuit_breaker_status === "ENGAGED"
                ? "0.00x"
                : `${regimeMultiplier.toFixed(2)}x`}
            </div>
          </div>
        </div>
      </div>

      {/* Hairline Legend + Interactive Scrub Readout */}
      <div className="px-6 py-2.5 border-y border-slate-100 dark:border-white/[0.05] flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-5">
          <span className="flex items-center gap-2 text-slate-700 dark:text-slate-200 font-medium">
            <span className="w-3 h-[2px] bg-emerald-600 dark:bg-emerald-400 inline-block rounded-full" />
            VETO risk-filtered
          </span>
          <span className="flex items-center gap-2 text-slate-500 dark:text-slate-400">
            <span className="w-3 h-[2px] border-b-[1.5px] border-dashed border-rose-500 inline-block" />
            Unfiltered bull bot
          </span>
        </div>

        <div className="flex items-center gap-2 text-xs tabular-nums">
          <span className="font-mono text-[11px] text-slate-400 dark:text-slate-500">
            {activePt.label} {activePt.sublabel}
          </span>
          {activePt.eventNote && (
            <span className="text-slate-600 dark:text-slate-300">
              · {activePt.eventNote}
            </span>
          )}
          <span
            className={`font-medium ${
              isVetoBetter
                ? "text-emerald-600 dark:text-emerald-400"
                : "text-rose-600 dark:text-rose-400"
            }`}
          >
            {isVetoBetter ? "+" : "-"}$
            {Math.abs(spreadUsd).toLocaleString("en-US", {
              maximumFractionDigits: 0,
            })}{" "}
            spread
          </span>
        </div>
      </div>

      {/* Direct-on-Paper Smooth Shaded SVG Chart (Zero Inset Box) */}
      <div className="px-5 pt-3 pb-4">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-52 overflow-visible select-none"
        >
          <defs>
            <linearGradient id="spreadWedgeGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#059669" stopOpacity="0.14" />
              <stop offset="100%" stopColor="#059669" stopOpacity="0.03" />
            </linearGradient>
          </defs>

          {/* Subtle Y-axis horizontal hairline grid + ticks */}
          {yTicks.map((tick) => {
            const y = getY(tick);
            const isBaseline = tick === 100000;
            return (
              <g key={tick}>
                <line
                  x1={padLeft}
                  y1={y}
                  x2={width - padRight}
                  y2={y}
                  stroke="var(--chart-baseline)"
                  strokeOpacity={isBaseline ? 0.9 : 0.45}
                  strokeDasharray={isBaseline ? "3 3" : undefined}
                  strokeWidth="1"
                />
                <text
                  x={padLeft - 8}
                  y={y + 3}
                  textAnchor="end"
                  fill="var(--chart-baseline-text)"
                  fontSize="10"
                  fontFamily="monospace"
                >
                  ${(tick / 1000).toFixed(0)}k
                </text>
              </g>
            );
          })}

          {/* Baseline annotation tucked on far right */}
          <text
            x={width - padRight}
            y={getY(100000) - 6}
            textAnchor="end"
            fill="var(--chart-baseline-text)"
            fontSize="10"
            fontFamily="monospace"
          >
            $100k start
          </text>

          {/* Counterfactual Spread Wedge Fill between VETO & Unfiltered */}
          <path d={spreadPolygon} fill="url(#spreadWedgeGrad)" />

          {/* Vertical Hover Crosshair */}
          <line
            x1={getX(hoveredIdx)}
            y1={padTop}
            x2={getX(hoveredIdx)}
            y2={height - padBottom}
            stroke="var(--chart-crosshair)"
            strokeWidth="1"
          />

          {/* Unfiltered dashed curve */}
          <path
            d={unfilteredPath}
            fill="none"
            stroke="#E11D48"
            strokeOpacity="0.72"
            strokeWidth="1.5"
            strokeDasharray="3.5 3.5"
          />

          {/* VETO smooth primary curve */}
          <path
            d={vetoPath}
            fill="none"
            stroke="#059669"
            strokeWidth="2.1"
          />

          {/* Event milestone markers + invisible scrub hit targets */}
          {series.map((pt, i) => {
            const cx = getX(i);
            const isSelected = i === hoveredIdx;
            const hasEvent = Boolean(pt.eventNote);
            return (
              <g
                key={`${pt.label}-${pt.sublabel}-${i}`}
                onMouseEnter={() => setHoveredIdx(i)}
                className="cursor-crosshair"
              >
                <rect
                  x={cx - 16}
                  y={0}
                  width={32}
                  height={height}
                  fill="transparent"
                />
                {(isSelected || hasEvent) && (
                  <>
                    {isSelected && (
                      <circle
                        cx={cx}
                        cy={getY(pt.unfiltered)}
                        r={3.5}
                        fill="#E11D48"
                        stroke="var(--chart-point-ring)"
                        strokeWidth="1.5"
                      />
                    )}
                    <circle
                      cx={cx}
                      cy={getY(pt.veto)}
                      r={isSelected ? 4.5 : 2.5}
                      fill="#059669"
                      stroke="var(--chart-point-ring)"
                      strokeWidth="1.75"
                    />
                  </>
                )}
              </g>
            );
          })}

          {/* Clean X-Axis Date Ticks */}
          {xTickIndices.map((idx) => {
            const pt = series[idx];
            if (!pt) return null;
            const cx = getX(idx);
            const isNearHover = Math.abs(hoveredIdx - idx) <= 1;
            return (
              <text
                key={`${pt.label}-${idx}`}
                x={cx}
                y={height - 6}
                textAnchor={idx === 0 ? "start" : idx === series.length - 1 ? "end" : "middle"}
                className={
                  isNearHover
                    ? "fill-slate-800 dark:fill-slate-200 font-medium"
                    : "fill-slate-400 dark:fill-slate-500"
                }
                fontSize="10"
                fontFamily="monospace"
              >
                {pt.label}
              </text>
            );
          })}
        </svg>
      </div>
    </section>
  );
};
