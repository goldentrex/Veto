"use client";

import { useEffect, useRef, useState } from "react";

const H = 170, L = 64, R = 86, T = 14, B = 24;

export type EquityPoint = { ts: string; equity: number };

const usd = (n: number, d = 0) => `${n < 0 ? "-" : ""}$${Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d })}`;
const et = (ts: string) => new Date(ts).toLocaleString("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });

export function EquityChart({ points }: { points: EquityPoint[] }) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(560);
  const [hover, setHover] = useState<number | null>(null);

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

  if (points.length === 0) {
    return <div ref={ref} className="flex h-[170px] items-center text-xs text-gray-500">No observed equity points yet — the curve builds from each broker poll.</div>;
  }

  const vals = points.map((p) => p.equity);
  const pad = (Math.max(...vals) - Math.min(...vals)) * 0.15 || Math.max(1, vals[0] * 0.002);
  const lo = Math.min(...vals) - pad, hi = Math.max(...vals) + pad;
  const plotW = w - L - R;
  const x = (i: number) => L + (points.length === 1 ? plotW / 2 : (i * plotW) / (points.length - 1));
  const y = (v: number) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  const ticks = [lo + pad, (lo + hi) / 2, hi - pad];
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.equity).toFixed(1)}`).join("");
  const area = `${line}L${x(points.length - 1).toFixed(1)},${H - B}L${x(0).toFixed(1)},${H - B}Z`;
  const last = points.at(-1)!;
  const first = points[0];
  const delta = last.equity - first.equity;

  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - rect.left;
    const idx = points.length === 1 ? 0 : Math.round(((px - L) / plotW) * (points.length - 1));
    setHover(Math.max(0, Math.min(points.length - 1, idx)));
  };
  const hp = hover != null ? points[hover] : null;
  const tipLeft = hover != null ? Math.max(4, Math.min(x(hover) + 12, w - 190)) : 0;

  return (
    <div ref={ref} className="relative w-full" style={{ touchAction: "pan-y" }}>
      <svg width={w} height={H} role="img" aria-label="Competition account equity over time, observed broker polls"
        onPointerMove={onMove} onPointerLeave={() => setHover(null)} className="block select-none">
        <defs>
          <linearGradient id="eq-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#047857" stopOpacity="0.18" />
            <stop offset="100%" stopColor="#047857" stopOpacity="0.02" />
          </linearGradient>
        </defs>
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={L} x2={w - R} y1={y(t)} y2={y(t)} stroke="var(--chart-grid)" strokeWidth={1} />
            <text x={L - 6} y={y(t) + 3} textAnchor="end" fontSize={10} fill="var(--chart-axis-text)" className="font-mono tabular-nums">{usd(t)}</text>
          </g>
        ))}
        <line x1={L} x2={w - R} y1={y(first.equity)} y2={y(first.equity)} stroke="var(--chart-baseline)" strokeWidth={1} strokeDasharray="3 3" />
        {[0, points.length - 1].filter((i, k, a) => a.indexOf(i) === k).map((i) => (
          <text key={i} x={x(i)} y={H - 8} fontSize={10} fill="var(--chart-axis-text)" className="font-mono tabular-nums" textAnchor={i === 0 ? "start" : "end"}>
            {et(points[i].ts).slice(-5)}
          </text>
        ))}
        {points.length > 1 && <path d={area} fill="url(#eq-fill)" stroke="none" />}
        <path d={line} fill="none" stroke="#047857" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
        {points.map((p, i) => (
          <circle key={i} cx={x(i)} cy={y(p.equity)} r={points.length === 1 ? 4 : 2.5} fill="#047857" stroke="#fff" strokeWidth={1} />
        ))}
        <text x={w - R + 8} y={y(last.equity) + 3} fontSize={10} fontWeight={600} fill="#047857" className="font-mono tabular-nums">
          {usd(last.equity)}
        </text>
        <text x={w - R + 8} y={y(last.equity) + 15} fontSize={9} fill={delta >= 0 ? "#047857" : "#dc2626"} className="font-mono tabular-nums">
          {delta >= 0 ? "+" : ""}{usd(delta)} obs.
        </text>
        {hover != null && (
          <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} stroke="var(--chart-crosshair)" strokeWidth={1} strokeDasharray="2 2" />
        )}
      </svg>
      {hp && (
        <div className="card-surface pointer-events-none absolute top-2 z-10 w-[186px] rounded-[3px] p-2 shadow-md" style={{ left: tipLeft }}>
          <div className="mb-1 font-mono text-[11px] font-semibold tabular-nums text-gray-900">{et(hp.ts)} ET</div>
          <div className="flex justify-between text-[11px] leading-5"><span className="text-gray-600">equity</span><span className="font-mono tabular-nums text-gray-900">{usd(hp.equity, 2)}</span></div>
          <div className="flex justify-between text-[11px] leading-5"><span className="text-gray-600">vs first obs.</span><span className={`font-mono tabular-nums ${hp.equity - first.equity >= 0 ? "text-emerald-700" : "text-red-600"}`}>{hp.equity - first.equity >= 0 ? "+" : ""}{usd(hp.equity - first.equity, 2)}</span></div>
        </div>
      )}
    </div>
  );
}