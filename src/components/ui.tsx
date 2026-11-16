import React from "react";
import Link from "next/link";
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
    <span title={s.source} className={`text-[11px] font-mono ${s.stale ? "text-amber-600" : "text-gray-500"}`}>
      data as of {when}{s.stale ? " · STALE" : ""}
    </span>
  );
}

export function Panel({ title, stamp, children, id }: { title: string; stamp?: Stamp; children: React.ReactNode; id?: string }) {
  return (
    <section id={id} className={`rounded-xl border bg-white p-4 shadow-sm ${stamp?.stale ? "border-amber-400" : "border-gray-200"}`}>
      <header className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="text-sm font-semibold tracking-tight text-gray-900">{title}</h2>
        {stamp && <AsOf s={stamp} />}
      </header>
      {children}
    </section>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="rounded-lg border border-dashed border-gray-300 p-3 text-xs text-gray-500">{children}</p>;
}

export function Chip({ tone, children }: { tone: "ok" | "warn" | "bad" | "info"; children: React.ReactNode }) {
  const c = { ok: "bg-emerald-50 text-emerald-700 border-emerald-200", warn: "bg-amber-50 text-amber-800 border-amber-200",
    bad: "bg-red-50 text-red-700 border-red-200", info: "bg-gray-50 text-gray-700 border-gray-200" }[tone];
  return <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium ${c}`}>{children}</span>;
}

export function Meter({ label, value, limit, unit = "%", invert = false, note }:
  { label: string; value: number | null; limit: number; unit?: string; invert?: boolean; note?: string }) {
  const ratio = value == null ? 0 : invert ? Math.min(1, Math.max(0, value / limit)) : Math.min(1, Math.abs(value) / Math.abs(limit));
  const tone = value == null ? "bg-gray-300" : ratio >= 1 ? "bg-red-500" : ratio >= 0.7 ? "bg-amber-500" : "bg-emerald-500";
  return (
    <div className="min-w-[140px] flex-1">
      <div className="flex justify-between text-[11px] text-gray-500"><span>{label}</span>
        <span className="font-mono text-gray-800">{value == null ? "—" : `${value.toFixed(unit === "%" ? 3 : 0)}${unit}`} / {limit}{unit}</span></div>
      <div className="mt-1 h-1.5 rounded bg-gray-100"><div className={`h-1.5 rounded ${tone}`} style={{ width: `${ratio * 100}%` }} /></div>
      {note && <div className="mt-0.5 text-[10px] text-gray-400">{note}</div>}
    </div>
  );
}

export function PaperBadge() {
  return (
    <div className="sticky top-0 z-50 w-full bg-amber-400 py-1 text-center text-[11px] font-bold tracking-widest text-amber-950">
      PAPER TRADING · SIMULATED FUNDS · NOT INVESTMENT ADVICE
    </div>
  );
}

export function Nav() {
  return (
    <nav className="flex gap-4 text-xs text-gray-600">
      <Link className="hover:text-gray-900" href="/">Cockpit</Link>
      <Link className="hover:text-gray-900" href="/playbook">Playbook</Link>
      <Link className="hover:text-gray-900" href="/sandbox">Sandbox (what-if)</Link>
      <a className="hover:text-gray-900" href="/one-pager.html">One-pager</a>
    </nav>
  );
}
