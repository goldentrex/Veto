import React from "react";
import type { Stamp } from "@/lib/cockpit";

export const usd = (n: number | null | undefined, d = 2) =>
  n == null ? "—" : `${n < 0 ? "-" : ""}$${Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d })}`;
export const pct = (n: number | null | undefined, d = 2) => (n == null ? "—" : `${n.toFixed(d)}%`);
export const num = (n: number | null | undefined, d = 2) => (n == null ? "—" : n.toFixed(d));

export function AsOf({ s }: { s: Stamp }) {
  const when = s.as_of
    ? new Date(s.as_of).toLocaleString("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }) + " ET"
    : "no data";
  return (
    <span title={s.source} className={`inline-flex items-center gap-1.5 whitespace-nowrap font-mono text-[11px] tabular-nums ${s.stale ? "text-sky-700" : "text-gray-500"}`}>
      {s.stale && <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-sky-500" />}
      data as of {when}{s.stale ? " · STALE" : ""}
    </span>
  );
}

export function Panel({ title, stamp, children, id }: { title: string; stamp?: Stamp; children: React.ReactNode; id?: string }) {
  return (
    <section id={id} className={`card-surface panel-index scroll-mt-24 rounded-[3px] p-4 ${stamp?.stale ? "border-sky-400" : ""}`}>
      <header className="mb-3 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b border-gray-200 pb-2">
        <h2 className="font-display text-[17px] leading-snug text-gray-900">{title}</h2>
        {stamp && <AsOf s={stamp} />}
      </header>
      {children}
    </section>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="rounded-[3px] border border-dashed border-gray-300 p-3 text-xs leading-relaxed text-gray-500">{children}</p>;
}

export function Chip({ tone, children }: { tone: "ok" | "warn" | "bad" | "info"; children: React.ReactNode }) {
  const c = { ok: "bg-emerald-50 text-emerald-700 border-emerald-200", warn: "bg-sky-50 text-sky-800 border-sky-200",
    bad: "bg-red-50 text-red-700 border-red-200", info: "bg-white text-gray-600 border-gray-300" }[tone];
  return <span className={`inline-flex items-center rounded-[3px] border px-2 py-0.5 text-[11px] font-medium tabular-nums ${c}`}>{children}</span>;
}

export function Meter({ label, value, limit, unit = "%", invert = false, note }:
  { label: string; value: number | null; limit: number; unit?: string; invert?: boolean; note?: string }) {
  const ratio = value == null ? 0 : invert ? Math.min(1, Math.max(0, value / limit)) : Math.min(1, Math.abs(value) / Math.abs(limit));
  const tone = value == null ? "bg-gray-300" : ratio >= 1 ? "bg-red-500" : ratio >= 0.7 ? "bg-sky-500" : "bg-emerald-500";
  return (
    <div className="min-w-[150px] flex-1">
      <div className="flex justify-between gap-2">
        <span className="smallcaps text-gray-500">{label}</span>
        <span className="font-mono text-xs tabular-nums text-gray-900">{value == null ? "—" : `${value.toFixed(unit === "%" ? 3 : 0)}${unit}`} / {limit}{unit}</span>
      </div>
      <div className="mt-1.5 h-1.5 bg-gray-200/80">
        <div className={`h-full ${tone} transition-[width] duration-300 ease-out`} style={{ width: `${ratio * 100}%` }} />
      </div>
      {note && <div className="mt-1 text-[11px] text-gray-500">{note}</div>}
    </div>
  );
}

export function Kpi({ label, value, sub, tone = "neutral" }:
  { label: string; value: string; sub?: string; tone?: "neutral" | "good" | "bad" | "warn" | "muted" }) {
  const color = { neutral: "text-gray-900", good: "text-emerald-700", bad: "text-red-600", warn: "text-sky-700", muted: "text-gray-400" }[tone];
  return (
    <div className="bg-white px-3 py-2.5">
      <div className="smallcaps text-gray-500">{label}</div>
      <div className={`mt-1 truncate font-mono text-[22px] font-semibold leading-none tabular-nums ${color}`} title={value}>{value}</div>
      {sub && <div className="mt-1 truncate text-[11px] text-gray-500" title={sub}>{sub}</div>}
    </div>
  );
}

export function PaperBadge() {
  return (
    <div className="sticky top-0 z-50 flex h-6 w-full items-center justify-center bg-slate-900 text-center text-[11px] font-bold tracking-widest text-slate-100">
      PAPER TRADING · SIMULATED FUNDS · NOT INVESTMENT ADVICE
    </div>
  );
}