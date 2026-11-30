import fs from "fs/promises";
import path from "path";
import { brokerOrderTimestamp, etParts, liveBroker, loadCockpit, qca, stamp, type Stamp } from "@/lib/cockpit";

const ROOT = process.cwd();
type Json = Record<string, any>;

async function readJson(rel: string): Promise<Json | null> {
  try {
    return JSON.parse(await fs.readFile(path.join(ROOT, rel), "utf-8"));
  } catch {
    return null;
  }
}

async function readJsonl(rel: string): Promise<Json[]> {
  try {
    const raw = await fs.readFile(path.join(ROOT, rel), "utf-8");
    return raw.split("\n").filter((l) => l.trim()).map((l) => JSON.parse(l));
  } catch {
    return [];
  }
}

const num = (v: unknown) => (v == null || v === "" ? null : Number(v));

function sessionsLeft(cal: Json | null): number | null {
  const win = cal?.competition_window;
  const start = win?.trading_start ?? win?.start;
  const end = win?.trading_end ?? win?.end;
  if (!start || !end) return null;
  const holidays = new Set<string>(cal?.holidays_closed ?? []);
  const today = etParts().date;
  let n = 0;
  const d = new Date(`${today}T12:00:00Z`);
  const stop = new Date(`${end}T12:00:00Z`);
  while (d <= stop) {
    const iso = d.toISOString().slice(0, 10);
    const wd = etParts(d).weekday;
    if (wd !== "Sat" && wd !== "Sun" && !holidays.has(iso)) n++;
    d.setUTCDate(d.getUTCDate() + 1);
  }
  return n;
}

export async function loadChallenge() {
  const c = await loadCockpit({ withFleet: true });
  const pin = c.policy?.accounts?.competition_id ?? null;
  const lb = await liveBroker(pin);
  const snap = c.competition && !c.competition.live ? c.competition : null;
  const comp: Json | null = lb ?? (snap ? { ...snap, positions_raw: snap.positions ?? [], orders_raw: [] } : null);

  const histRaw = await readJsonl("state/broker_live/history.jsonl");
  let history = histRaw
    .filter((p) => p.ts && Number.isFinite(Number(p.equity)))
    .map((p) => ({ ts: String(p.ts), equity: Number(p.equity) }))
    .sort((a, b) => a.ts.localeCompare(b.ts));
  if (comp && (!history.length || history.at(-1)!.ts !== comp.fetched_at)) {
    history = [...history, { ts: comp.fetched_at as string, equity: comp.equity as number }];
  }

  const today = etParts().date;
  const todayPts = history.filter((p) => etParts(new Date(p.ts)).date === today);
  const dayBase = todayPts[0]?.equity ?? null;
  const dayPnl = comp && dayBase ? ((comp.equity - dayBase) / dayBase) * 100 : null;

  const ordersToday = ((comp?.orders_raw ?? []) as Json[])
    .map((o) => ({ ...o, ts: brokerOrderTimestamp(o) }))
    .filter((o): o is Json & { ts: number } => o.ts != null && etParts(new Date(o.ts * 1000)).date === today)
    .map((o) => ({
      ts: o.ts,
      code: String(o.code ?? o.symbol ?? "").split(".").pop(),
      side: o.side ?? o.trd_side ?? null,
      qty: Number(o.qty ?? o.quantity ?? 0),
      filled: Number(o.filled_qty ?? o.cum_qty ?? 0),
      price: num(o.price ?? o.order_price),
      avg_fill: num(o.avg_fill_price),
      status: o.status ?? o.order_status ?? null,
    }))
    .sort((a, b) => b.ts - a.ts);

  const positions = ((comp?.positions_raw ?? []) as Json[]).map((p) => ({
    symbol: String(p.code ?? p.symbol ?? "").split(".").pop(),
    qty: Number(p.qty ?? p.quantity ?? 0),
    cost: num(p.cost_price ?? p.avg_price),
    mv: num(p.market_val ?? p.market_value),
    unreal: num(p.unrealized_profit ?? p.unrealized_pl),
  }));

  const equity: number | null = comp?.equity ?? null;
  const largest = positions.length === 0 ? 0
    : equity && positions.every((p) => p.mv != null)
      ? (Math.max(...positions.map((p) => p.mv as number)) / equity) * 100
      : null;

  const lim = c.policy?.limits ?? {};
  const guardrails = {
    orders_today: comp?.orders_today ?? 0,
    orders_cap: lim.orders_competition_cap ?? 0,
    largest_pct: largest,
    largest_limit_pct: lim.single_notional_absolute_pct ?? 0,
    largest_cap_pct: lim.single_notional_competition_cap_pct ?? 0,
    heat_pct: null as number | null,
    heat_max_pct: lim.portfolio_heat_max_pct ?? 0,
    daily_pnl_pct: dayPnl,
    daily_halt_pct: lim.daily_loss_halt_pct ?? 0,
    scope: pin ? `competition ${pin}` : "unknown",
  };

  const ids = await readJson("agents/qca-ids.json");
  const schedule = c.fleet?.schedules?.find((s: Json) => s.phase === "autopilot") ?? null;
  let ticks: Json[] = [];
  if (ids?.identity_id && schedule?.id) {
    const r = await qca(`/api/v1/forward/schedule_runs?identity_id=${ids.identity_id}&schedule_id=${schedule.id}&limit=10&order=desc`);
    ticks = ((r.body?.data ?? []) as Json[]).map((t) => {
      const e = t.error ?? t.failure_reason;
      return {
        ts: t.created_at ?? t.started_at ?? t.ts ?? null,
        status: t.status ?? null,
        error: typeof e === "string" ? e : e?.message ?? (e ? JSON.stringify(e) : null),
        session_id: t.session_id ?? null,
      };
    });
  }

  const cal = c.policy?.calendar ?? null;
  const window = {
    competition_window: cal?.competition_window ?? null,
    flatten_times_et: cal?.flatten_times_et ?? null,
    half_days: cal?.half_days ?? [],
    sessions_left: sessionsLeft(cal),
  };

  const stamps: Record<string, Stamp> = {
    competition: comp?.live
      ? stamp(comp.fetched_at, 15, comp.source ?? "state/broker_live (QCA event stream poll)")
      : stamp(comp?.fetched_at ?? null, 60 * 24, "state/account.json (cloud broker snapshot, sim_trade_cash_info)"),
    history: stamp(history.at(-1)?.ts ?? null, 15, "state/broker_live/history.jsonl (one observed equity point per poll)"),
    ticks: stamp(new Date().toISOString(), 10, "QCA GET /schedule_runs (live cloud autopilot tick history)"),
    policy: c.stamps.policy,
  };

  return {
    cockpit: c, comp, history, dayBase, dayPnl, ordersToday, positions, guardrails,
    cloud: { schedule, ticks, credits: c.fleet?.total_credits ?? null, api: c.fleet?.api ?? "no_pat" },
    window, stamps,
  };
}

export type Challenge = Awaited<ReturnType<typeof loadChallenge>>;