import { loadExceptions } from "@/lib/exceptions";
import { Chip, Empty, Panel } from "@/components/ui";

export async function ExceptionsPanel() {
  const ex = await loadExceptions();
  return (
    <Panel title="Exceptions (stage-2 oversight: vetoes · downsizes · reconcile)" stamp={ex.stamp} id="exceptions" source="local"
      help="Local stage-2 oversight records: gate vetoes, downsizes and reconciliation mismatches, with Telegram delivery status for HIGH-severity alerts. These are local log records, not cloud delivery monitoring; the list stays silent while trading is disabled. Not the broker account and not contest P&L.">
      <p className="mb-3 rounded border border-slate-300 bg-slate-100 p-2 text-xs text-slate-700">
        Telegram delivery is unverified until a HIGH alert has a confirmed delivery record.
        Cloud secrets VETO_TELEGRAM_BOT_TOKEN and VETO_TELEGRAM_CHAT_ID are required;
        a Telegram username cannot receive bot alerts. These are local records, not cloud delivery monitoring.
      </p>
      {ex.items.length === 0 ? (
        <Empty>No exceptions logged. Live VETO/DOWNSIZE/reconcile events appear here (silent while trading is disabled).</Empty>
      ) : (
        <div className="space-y-1.5">
          <div className="mb-2 flex gap-2 text-[12px] text-gray-500">
            <Chip tone="info">{ex.total} logged</Chip>
            <Chip tone={ex.high > 0 ? "bad" : "ok"}>{ex.high} high severity</Chip>
          </div>
          {ex.items.slice(0, 12).map((e, i) => (
            <div key={`${e.ts}-${i}`} className="flex flex-wrap items-baseline gap-x-2 border-b border-gray-100 pb-1 text-[12.5px]">
              <Chip tone={e.severity === "high" ? "bad" : "info"}>{e.kind}</Chip>
              <span className="font-medium text-gray-800">{e.symbol ?? e.proposal_id ?? e.phase ?? "portfolio"}</span>
              {e.rule_ids && e.rule_ids.length > 0 && <span className="text-gray-500">{e.rule_ids.join(",")}</span>}
              <span className="text-gray-600">{e.reason}</span>
              {e.severity === "high" && <span className="text-xs text-slate-600">
                Telegram: {e.delivery?.status ?? "unverified"}{e.delivery?.reason ? ` (${e.delivery.reason})` : ""}
              </span>}
              <span className="ml-auto text-[11px] text-gray-400">{e.ts ? e.ts.slice(11, 19) : ""} UTC</span>
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}