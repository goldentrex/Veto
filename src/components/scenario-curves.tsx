"use client";

import { useState } from "react";
import { PnlChart } from "@/components/chart";
import { Tip } from "@/components/tip";
import { Chip, Empty, pct, usd } from "@/components/ui";
import { SERIES, SERIES_HELP, toPct } from "@/lib/series";
import type { Curve } from "@/lib/cockpit";

export function ScenarioCurves({ curves }: { curves: Curve[] }) {
  const [hidden, setHidden] = useState<string[]>([]);
  const visible = SERIES.filter((s) => !hidden.includes(s.key));
  const allOn = hidden.length === 0;
  const toggle = (key: string) =>
    setHidden((h) => (h.includes(key) ? h.filter((k) => k !== key) : [...h, key]));

  if (curves.length === 0) return <Empty>No marks yet: the first cycle of a session writes runs/&lt;date&gt;/marks.jsonl.</Empty>;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Scenario series toggles">
        <button
          type="button"
          aria-pressed={allOn}
          onClick={() => setHidden(allOn ? SERIES.map((s) => s.key) : [])}
          className={`btn-tactile rounded-[3px] border px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.08em] ${allOn ? "border-slate-900 bg-slate-900 text-white" : "border-gray-300 bg-white text-gray-500 hover:border-gray-400"}`}
        >
          All {allOn ? "on" : "off"}
        </button>
        {SERIES.map((s) => {
          const on = !hidden.includes(s.key);
          return (
            <Tip key={s.key} text={SERIES_HELP[s.key]}>
              <button
                type="button"
                aria-pressed={on}
                onClick={() => toggle(s.key)}
                className={`btn-tactile inline-flex items-center gap-1.5 rounded-[3px] border px-2.5 py-1 text-[11px] font-medium ${on ? "border-gray-400 bg-white text-gray-900" : "border-gray-200 bg-gray-50 text-gray-400"}`}
                style={on ? { borderColor: s.color } : undefined}
              >
                <span aria-hidden className="inline-block h-2 w-2 rounded-full" style={{ background: s.color, opacity: on ? 1 : 0.25 }} />
                {s.short}
                <span className="font-mono text-[10px] uppercase">{on ? "on" : "off"}</span>
              </button>
            </Tip>
          );
        })}
      </div>
      {visible.length === 0 ? (
        <Empty>All scenarios are toggled off. Use “All on” or a series chip to show equity curves again.</Empty>
      ) : (
        <>
          <p className="rounded border border-slate-300 bg-slate-100 p-3 text-xs leading-relaxed text-slate-700">
            Counterfactual equity per scenario on real price bars from local run logs. Dashed blue:
            gross P&amp;L of agent-vetoed ORB opportunities that passed the original risk gates at the
            observed trigger — independent hypothetical opportunities, not an executable portfolio;
            later capital, heat and overlapping trades are not replayed. Stops and exits are modelled,
            fees and slippage excluded on the hypothetical books. Missing evidence stays unavailable;
            older vetoes are not backfilled. Rehearsal fills, not contest P&amp;L.
          </p>
          {[...curves].reverse().map((cv) => {
            const last = cv.points.at(-1)!;
            return (
              <div key={cv.date}>
                <div className="mb-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
                  <span className="font-semibold text-gray-800">{cv.date}</span>
                  {cv.label && <Chip tone="warn">{cv.label}</Chip>}
                  <span className="text-gray-500">{cv.points.length} marks · {cv.points[0].as_of_et.slice(11, 16)}–{last.as_of_et.slice(11, 16)} ET · % of each book&apos;s $100k start · grey dashed = 0%</span>
                </div>
                <PnlChart pts={cv.points} hidden={hidden} />
                <table className="mt-1 w-full text-xs">
                  <tbody>
                    {visible.map((s) => (
                      <tr key={s.key} className="border-t border-gray-100">
                        <td className="py-1 text-gray-600"><span aria-hidden className="mr-1.5 inline-block h-2 w-2 rounded-full" style={{ background: s.color }} /><Tip text={SERIES_HELP[s.key]}>{s.name}</Tip></td>
                        <td className="py-1 text-right font-mono tabular-nums">{usd(last[s.key])}</td>
                        <td className="w-20 py-1 text-right font-mono tabular-nums text-gray-500">{last[s.key] == null ? "—" : pct(toPct(last[s.key]!), 3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          })}
        </>
      )}
    </div>
  );
}