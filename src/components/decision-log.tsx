"use client";

import { useMemo, useState } from "react";
import type { Decision } from "@/lib/cockpit";
import { Chip, Empty } from "@/components/ui";

const ET_TIME = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });

export function DecisionLog({ decisions, excludedSynthetic, initialRule = null }:
  { decisions: Decision[]; excludedSynthetic: number; initialRule?: string | null }) {
  const [rule, setRule] = useState<string | null>(initialRule);
  const rules = useMemo(() => Array.from(new Set(decisions.flatMap((d) => d.rule_ids))).sort(), [decisions]);
  const shown = rule ? decisions.filter((d) => d.rule_ids.includes(rule)) : decisions;

  return (
    <>
      <div className="mb-2 flex flex-wrap items-center gap-1.5 text-xs">
        <span className="text-gray-500">filter by rule:</span>
        <button onClick={() => setRule(null)} aria-pressed={rule == null}
          className={`btn-tactile min-h-6 rounded-[3px] border px-2 py-0.5 ${rule == null ? "border-gray-900 bg-gray-900 text-white" : "border-gray-300 bg-white text-gray-700 hover:border-gray-400"}`}>
          all
        </button>
        {rules.map((r) => (
          <button key={r} onClick={() => setRule(rule === r ? null : r)} aria-pressed={rule === r}
            className={`btn-tactile min-h-6 rounded-[3px] border px-2 py-0.5 font-mono ${rule === r ? "border-gray-900 bg-gray-900 text-white" : "border-gray-300 bg-white text-gray-700 hover:border-gray-400"}`}>
            {r}
          </button>
        ))}
        <span className="ml-auto tabular-nums text-gray-500">{shown.length} shown</span>
        {excludedSynthetic > 0 && <span className="text-gray-500">· {excludedSynthetic} synthetic-data records hidden</span>}
      </div>
      {shown.length === 0 ? <Empty>No real-data decisions{rule ? ` citing ${rule}` : ""} yet.</Empty> : (
        <div className="max-h-[420px] overflow-auto rounded-[3px] border border-gray-200">
          <table className="w-full text-xs">
            <thead className="sticky top-0 z-10 bg-white text-left text-gray-500 shadow-[0_1px_0_0_#e5e7eb]">
              <tr><th className="px-2 py-1.5 font-medium">time (ET)</th><th className="px-2 py-1.5 font-medium">phase</th><th className="px-2 py-1.5 font-medium">action</th><th className="px-2 py-1.5 font-medium">proposal</th><th className="px-2 py-1.5 font-medium">rules</th><th className="px-2 py-1.5 font-medium">reason</th></tr>
            </thead>
            <tbody>{shown.slice(0, 200).map((d, i) => (
              <tr key={`${d.ts}-${d.proposal_id ?? i}`} className="border-t border-gray-100 align-top transition-colors hover:bg-gray-50">
                <td className="whitespace-nowrap px-2 py-1.5 font-mono tabular-nums">{d.date} {ET_TIME.format(new Date(d.ts))}</td>
                <td className="px-2 py-1.5">{d.phase}</td>
                <td className="px-2 py-1.5"><Chip tone={d.action === "NO_ACTION" ? "info" : d.action === "HOLD" || d.verdict === "VETO" ? "warn" : "ok"}>{d.action}</Chip></td>
                <td className="whitespace-nowrap px-2 py-1.5 font-mono">{d.symbol ? `${d.side} ${d.qty} ${d.symbol}${d.verdict ? ` → ${d.verdict}` : ""}` : "—"}</td>
                <td className="px-2 py-1.5 font-mono">{d.rule_ids.join(" ") || "—"}</td>
                <td className="min-w-[16rem] px-2 py-1.5 text-gray-600"><span className="line-clamp-2 cursor-help" title={d.reason}>{d.reason}</span></td>
              </tr>))}</tbody>
          </table>
        </div>
      )}
    </>
  );
}