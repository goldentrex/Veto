import React from "react";
import type { Stamp } from "@/lib/cockpit";
import { Tip } from "@/components/tip";

export const usd = (n: number | null | undefined, d = 2) =>
  n == null ? "—" : `${n < 0 ? "-" : ""}$${Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d })}`;
export const pct = (n: number | null | undefined, d = 2) => (n == null ? "—" : `${n.toFixed(d)}%`);
export const num = (n: number | null | undefined, d = 2) => (n == null ? "—" : n.toFixed(d));

export type SourceKey = "challenge" | "practice" | "modelled" | "cloud" | "config" | "local";

export const SOURCES: Record<SourceKey, { label: string; dot: string; cls: string; help: string }> = {
  challenge: {
    label: "challenge", dot: "bg-emerald-500", cls: "bg-emerald-50 text-emerald-700 border-emerald-200",
    help: "Reads the REAL competition account 5830147 (Moomoo x Qoder AI Paper Trading Agent Challenge) straight from the Moomoo broker. This is the money that counts for the contest.",
  },
  practice: {
    label: "practice", dot: "bg-sky-500", cls: "bg-sky-50 text-sky-800 border-sky-200",
    help: "Rehearsal account 5297175 — a separate Moomoo paper account used to test the strategy with 1-share orders. Real broker fills, but NOT the competition money.",
  },
  modelled: {
    label: "modelled", dot: "bg-violet-500", cls: "bg-violet-50 text-violet-700 border-violet-200",
    help: "Computed / hypothetical: simulated P&L, fees, stops or benchmarks built from real price bars. No broker order sits behind these numbers.",
  },
  cloud: {
    label: "cloud ops", dot: "bg-indigo-500", cls: "bg-indigo-50 text-indigo-700 border-indigo-200",
    help: "Qoder Cloud Agents operational metadata: credits spent, models, schedules and run status. Tells you what the cloud desk runs and costs — not trading P&L.",
  },
  config: {
    label: "config", dot: "bg-slate-400", cls: "bg-slate-100 text-slate-700 border-slate-300",
    help: "Read-only policy / risk configuration (snapshot of config/policy.yaml). The rules the desk must obey — not a performance number. Stage and risk-tier changes are user-only.",
  },
  local: {
    label: "local", dot: "bg-gray-400", cls: "bg-white text-gray-600 border-gray-300",
    help: "Produced on this machine by the local runner or local log files, with zero cloud credits. Not a live cloud stream and not a broker feed.",
  },
};

export function SourceBadge({ k }: { k: SourceKey }) {
  const m = SOURCES[k];
  return (
    <Tip text={m.help}>
      <span className={`inline-flex items-center gap-1 rounded-[3px] border px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${m.cls}`}>
        <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${m.dot}`} />{m.label}
      </span>
    </Tip>
  );
}

export function AsOf({ s }: { s: Stamp }) {
  const when = s.as_of
    ? new Date(s.as_of).toLocaleString("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }) + " ET"
    : "no data";
  const help = `${s.source}. ${s.stale
    ? "STALE: older than this panel's freshness window, so treat it as last-known, not current."
    : "Within this panel's freshness window."} Hover any panel title or number for what it measures.`;
  return (
    <Tip text={help}>
      <span className={`inline-flex items-center gap-1.5 whitespace-nowrap font-mono text-[11px] tabular-nums ${s.stale ? "text-sky-700" : "text-gray-500"}`}>
        {s.stale && <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-sky-500" />}
        data as of {when}{s.stale ? " · STALE" : ""}
      </span>
    </Tip>
  );
}

export function Panel({ title, stamp, children, id, source, help }:
  { title: string; stamp?: Stamp; children: React.ReactNode; id?: string; source?: SourceKey; help?: string }) {
  return (
    <section id={id} className={`card-surface panel-index scroll-mt-24 rounded-[3px] p-4 ${stamp?.stale ? "border-sky-400" : ""}`}>
      <header className="mb-3 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b border-gray-200 pb-2">
        <h2 className="font-display text-[17px] leading-snug text-gray-900">{help ? <Tip text={help}>{title}</Tip> : title}</h2>
        <span className="flex flex-wrap items-center gap-2">
          {source && <SourceBadge k={source} />}
          {stamp && <AsOf s={stamp} />}
        </span>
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

export function Meter({ label, value, limit, unit = "%", invert = false, note, help }:
  { label: string; value: number | null; limit: number; unit?: string; invert?: boolean; note?: string; help?: string }) {
  const ratio = value == null ? 0 : invert ? Math.min(1, Math.max(0, value / limit)) : Math.min(1, Math.abs(value) / Math.abs(limit));
  const tone = value == null ? "bg-gray-300" : ratio >= 1 ? "bg-red-500" : ratio >= 0.7 ? "bg-sky-500" : "bg-emerald-500";
  return (
    <div className="min-w-[150px] flex-1">
      <div className="flex justify-between gap-2">
        {help ? <Tip text={help}><span className="smallcaps text-gray-500">{label}</span></Tip> : <span className="smallcaps text-gray-500">{label}</span>}
        <span className="font-mono text-xs tabular-nums text-gray-900">{value == null ? "—" : `${value.toFixed(unit === "%" ? 3 : 0)}${unit}`} / {limit}{unit}</span>
      </div>
      <div className="mt-1.5 h-1.5 bg-gray-200/80">
        <div className={`h-full ${tone} transition-[width] duration-300 ease-out`} style={{ width: `${ratio * 100}%` }} />
      </div>
      {note && <div className="mt-1 text-[11px] text-gray-500">{note}</div>}
    </div>
  );
}

export function Kpi({ label, value, sub, tone = "neutral", source, help }:
  { label: string; value: string; sub?: string; tone?: "neutral" | "good" | "bad" | "warn" | "muted"; source?: SourceKey; help?: string }) {
  const color = { neutral: "text-gray-900", good: "text-emerald-700", bad: "text-red-600", warn: "text-sky-700", muted: "text-gray-400" }[tone];
  const body = (
    <>
      <div className="smallcaps flex items-center gap-1.5 text-gray-500">
        {source && <span aria-hidden className={`h-1.5 w-1.5 shrink-0 rounded-full ${SOURCES[source].dot}`} />}
        <span className="truncate">{label}</span>
      </div>
      <div className={`mt-1 truncate font-mono text-[22px] font-semibold leading-none tabular-nums ${color}`}>{value}</div>
      {sub && <div className="mt-1 truncate text-[11px] text-gray-500">{sub}</div>}
    </>
  );
  return (
    <div className="bg-white px-3 py-2.5">
      {help ? <Tip text={help} className="block">{body}</Tip> : body}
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

const LEGEND_ORDER: SourceKey[] = ["challenge", "practice", "modelled", "cloud", "config", "local"];

export function ProvenanceLegend({ note }: { note: string }) {
  return (
    <section className="card-surface rounded-[3px] p-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <span className="smallcaps text-gray-500">what am I looking at?</span>
        {LEGEND_ORDER.map((k) => <SourceBadge key={k} k={k} />)}
      </div>
      <p className="mt-2 text-xs leading-relaxed text-gray-600">{note}</p>
      <p className="mt-1.5 flex items-start gap-1.5 text-[11px] leading-relaxed text-gray-500">
        <span aria-hidden className="mt-0.5 inline-block h-2.5 w-2.5 shrink-0 rounded-[2px] border-2 border-sky-400" />
        <span>A sky-blue panel border with a STALE tag means that panel&apos;s data is older than its freshness window — last-known, not current. It clears by itself when a fresh poll lands (e.g. after the next autopilot tick).</span>
      </p>
    </section>
  );
}