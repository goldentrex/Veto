"use client";

import { useEffect, useRef, useState } from "react";
import type { CurvePoint } from "@/lib/cockpit";
import { SERIES, toPct } from "@/lib/series";
import { pct, usd } from "@/components/ui";

const H = 180, L = 46, R = 102, T = 12, B = 24;

function niceTicks(lo: number, hi: number): number[] {
  const span = hi - lo || 1;
  const raw = span / 3;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => span / s <= 4) ?? mag * 10;
  const ticks: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) ticks.push(Number(v.toFixed(6)));
  return ticks;
}

export function PnlChart({ pts, hidden = [] }: { pts: CurvePoint[]; hidden?: string[] }) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(560);
  const [hover, setHover] = useState<number | null>(null);
  const series = SERIES.filter((s) => !hidden.includes(s.key));

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => setW(Math.max(280, Math.floor(el.clientWidth)));
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    window.addEventListener("resize", measure);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, []);

  const vals = series.flatMap((s) => pts.map((p) => p[s.key])).filter((v): v is number => v != null).map(toPct);
  if (vals.length === 0) {
    return <div ref={ref} className="flex h-[180px] items-center text-xs text-gray-500">no real marks</div>;
  }

  const pad = (Math.max(...vals) - Math.min(...vals)) * 0.08 || 0.1;
  const lo = Math.min(0, ...vals) - pad, hi = Math.max(0, ...vals) + pad;
  const plotW = w - L - R;
  const x = (i: number) => L + (pts.length === 1 ? plotW / 2 : (i * plotW) / (pts.length - 1));
  const y = (v: number) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  const ticks = niceTicks(lo, hi);

  const endLabels = series.map((s) => {
    let i = pts.length - 1;
    while (i >= 0 && pts[i][s.key] == null) i--;
    if (i < 0) return null;
    return { s, i, y: y(toPct(pts[i][s.key]!)), v: pts[i][s.key]! };
  }).filter((l): l is NonNullable<typeof l> => l != null).sort((a, b) => a.y - b.y);
  for (let i = 1; i < endLabels.length; i++) {
    if (endLabels[i].y - endLabels[i - 1].y < 12) endLabels[i].y = endLabels[i - 1].y + 12;
  }

  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - rect.left;
    const idx = pts.length === 1 ? 0 : Math.round(((px - L) / plotW) * (pts.length - 1));
    setHover(Math.max(0, Math.min(pts.length - 1, idx)));
  };

  const hp = hover != null ? pts[hover] : null;
  const tooltipLeft = hover != null ? Math.max(4, Math.min(x(hover) + 12, w - 220)) : 0;

  return (
    <div ref={ref} className="relative w-full" style={{ touchAction: "pan-y" }}>
      <svg width={w} height={H} role="img" aria-label="VETO, hypothetical agent-vetoed ORB opportunities, unfiltered shadow and SPY in percent of starting capital"
        onPointerMove={onMove} onPointerLeave={() => setHover(null)} className="block select-none">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={L} x2={w - R} y1={y(t)} y2={y(t)} stroke="var(--chart-grid)" strokeWidth={1} />
            <text x={L - 6} y={y(t) + 3} textAnchor="end" fontSize={10} fill="var(--chart-axis-text)" className="font-mono tabular-nums">
              {t.toFixed(2)}%
            </text>
          </g>
        ))}
        <line x1={L} x2={w - R} y1={y(0)} y2={y(0)} stroke="var(--chart-baseline)" strokeWidth={1} strokeDasharray="3 3" />
        {[0, Math.floor((pts.length - 1) / 2), pts.length - 1].filter((i, k, a) => a.indexOf(i) === k).map((i) => (
          <text key={i} x={x(i)} y={H - 8} fontSize={10} fill="var(--chart-axis-text)" className="font-mono tabular-nums"
            textAnchor={i === 0 ? "start" : i === pts.length - 1 ? "end" : "middle"}>
            {pts[i].as_of_et.slice(11, 16)}
          </text>
        ))}
        {series.map((s) => {
          const segs: string[] = [];
          let cur = "";
          pts.forEach((p, i) => {
            const v = p[s.key];
            if (v == null) { if (cur) segs.push(cur); cur = ""; return; }
            cur += `${cur ? "L" : "M"}${x(i).toFixed(1)},${y(toPct(v)).toFixed(1)}`;
          });
          if (cur) segs.push(cur);
          return <path key={s.key} data-series={s.key} d={segs.join("")} fill="none" stroke={s.color} strokeWidth={s.key === "agent_veto" ? 2 : 1.5} strokeDasharray={s.key === "agent_veto" ? "5 3" : undefined} strokeLinejoin="round" strokeLinecap="round" />;
        })}
        {series.flatMap((s) => pts.map((p, i) => p[s.key] != null &&
          (i === 0 || pts[i - 1][s.key] == null) && (i === pts.length - 1 || pts[i + 1][s.key] == null) && (
            <circle key={`${s.key}-${i}`} data-point={s.key} cx={x(i)} cy={y(toPct(p[s.key]!))} r={3} fill={s.color} />
          )))}
        {endLabels.map(({ s, y: ly, v }) => (
          <text key={s.key} x={w - R + 8} y={ly + 3} fontSize={10} fontWeight={600} fill={s.color} className="font-mono tabular-nums">
            {s.short} {pct(toPct(v), 2)}
          </text>
        ))}
        {hover != null && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} stroke="var(--chart-crosshair)" strokeWidth={1} strokeDasharray="2 2" />
            {series.map((s) => hp![s.key] != null && (
              <circle key={s.key} cx={x(hover)} cy={y(toPct(hp![s.key]!))} r={3.5} fill={s.color} stroke="#fff" strokeWidth={1.5} />
            ))}
          </g>
        )}
      </svg>
      {hp && (
        <div className="card-surface pointer-events-none absolute top-2 z-10 w-[216px] rounded-[3px] p-2 shadow-md" style={{ left: tooltipLeft }}>
          <div className="mb-1 font-mono text-[11px] font-semibold tabular-nums text-gray-900">{hp.as_of_et.slice(11)} ET</div>
          {series.map((s) => (
            <div key={s.key} className="flex items-center gap-1.5 text-[11px] leading-5">
              <span aria-hidden className="h-2 w-2 shrink-0 rounded-full" style={{ background: s.color }} />
              <span className="shrink-0 whitespace-nowrap text-gray-600">{s.short}</span>
              <span className="ml-auto font-mono tabular-nums text-gray-900">{usd(hp[s.key])}</span>
              <span className="w-14 text-right font-mono tabular-nums text-gray-500">{hp[s.key] == null ? "—" : pct(toPct(hp[s.key]!), 2)}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}