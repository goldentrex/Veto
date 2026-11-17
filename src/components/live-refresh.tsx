"use client";

import { useCallback, useEffect, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { RefreshCw } from "lucide-react";

const ET_TIME = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });

export function LiveRefresh({ intervalMs = 20000 }: { intervalMs?: number }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [last, setLast] = useState<Date | null>(null);

  const refresh = useCallback(() => startTransition(() => router.refresh()), [router]);

  useEffect(() => {
    const id = setInterval(() => { if (!document.hidden) refresh(); }, intervalMs);
    const onVisible = () => { if (!document.hidden) refresh(); };
    document.addEventListener("visibilitychange", onVisible);
    return () => { clearInterval(id); document.removeEventListener("visibilitychange", onVisible); };
  }, [refresh, intervalMs]);

  useEffect(() => { if (!pending) setLast(new Date()); }, [pending]);

  return (
    <div className="flex items-center gap-2 text-[11px] text-gray-500" title={`Auto-refreshes every ${intervalMs / 1000}s while this tab is visible`}>
      <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${pending ? "bg-sky-500" : "bg-emerald-500 animate-pulse"}`} />
      <span className="font-mono tabular-nums">
        {pending ? "refreshing…" : last ? `live · ${ET_TIME.format(last)} ET` : "live"}
      </span>
      <button onClick={refresh} disabled={pending} aria-label="Refresh now"
        className="btn-tactile rounded-[3px] border border-gray-300 bg-white p-1 text-gray-600 hover:border-gray-400 hover:text-gray-900 disabled:opacity-50">
        <RefreshCw size={12} className={pending ? "animate-spin" : ""} />
      </button>
    </div>
  );
}