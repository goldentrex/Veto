import fs from "fs/promises";
import path from "path";
import type { Stamp } from "@/lib/cockpit";

const ROOT = process.cwd();

export type ExceptionRow = {
  ts?: string;
  kind: string;
  severity?: string;
  phase?: string;
  symbol?: string;
  proposal_id?: string;
  rule_ids?: string[];
  reason?: string;
  delivery?: { status: string; reason?: string; message_id?: number };
};

export type Exceptions = {
  items: ExceptionRow[];
  high: number;
  total: number;
  stamp: Stamp;
};

export async function loadExceptions(): Promise<Exceptions> {
  const p = path.join(ROOT, "state", "notifications.json");
  try {
    const [raw, st] = await Promise.all([fs.readFile(p, "utf-8"), fs.stat(p)]);
    const items = (JSON.parse(raw) as ExceptionRow[]).slice(0, 50);
    const ageS = (Date.now() - st.mtimeMs) / 1000;
    return {
      items,
      high: items.filter((e) => e.severity === "high").length,
      total: items.length,
      stamp: { as_of: st.mtime.toISOString(), stale: ageS > 3600, source: "state/notifications.json (notify.py)" },
    };
  } catch {
    return { items: [], high: 0, total: 0, stamp: { as_of: null, stale: false, source: "state/notifications.json (none yet)" } };
  }
}