import fs from "fs/promises";
import path from "path";

const ROOT = process.cwd();
const QCA_BASE = "https://api.qoder.com";

type Json = Record<string, any>;

export type Stamp = { as_of: string | null; stale: boolean; source: string };

export type Decision = {
  date: string;
  ts: string;
  phase: string;
  action: string;
  rule_ids: string[];
  reason: string;
  regime: string | null;
  session: string | null;
  proposal_id?: string;
  symbol?: string;
  side?: string;
  qty?: number;
  verdict?: string;
};

export type BookRow = { symbol: string; qty: number; avg: number; mark: number | null; pnl: number | null };
export type Book = {
  label: string;
  rows: BookRow[];
  realized: number;
  unrealized: number | null;
  fees: number;
  notional: number;
  pnl: number | null;
  pct_on_notional: number | null;
  note: string;
};

export type CurvePoint = { as_of_et: string; veto: number | null; shadow: number | null; agent_veto: number | null; baseline: number | null; label: string | null; phase: string };
export type Curve = { date: string; label: string | null; points: CurvePoint[] };
export type Bucket = { usd: number; r: number; n: number };
export type Attribution = {
  date: string; label: string | null; as_of_et: string; status: string; reasons: string[];
  veto: { pnl: number | null; r: number | null; n: number }; shadow: { pnl: number | null; r: number | null; n: number; duplicates_folded: number };
  baseline: { status: string; pnl?: number; start_bar_et?: string; open?: number; mark?: number; reason?: string };
  veto_minus_shadow: number | null; buckets: Record<string, Bucket>;
  attributed_usd: number | null; attributed_r: number | null; attributed_n: number; residual_usd: number | null;
  shadow_rows: Record<string, number>; note: string | null;
};

function toAttribution(date: string, a: Json): Attribution {
  return {
    date, label: a.label ?? null, as_of_et: a.as_of_et, status: a.attribution_status, reasons: a.reasons ?? [],
    veto: { pnl: a.veto_book?.pnl ?? null, r: a.veto_book?.r ?? null, n: a.veto_book?.n ?? 0 },
    shadow: { pnl: a.shadow_book?.pnl ?? null, r: a.shadow_book?.r ?? null, n: a.shadow_book?.n ?? 0, duplicates_folded: a.shadow_book?.duplicates_folded ?? 0 },
    baseline: a.baseline ?? { status: "UNAVAILABLE" }, veto_minus_shadow: a.veto_minus_shadow ?? null,
    buckets: a.attribution ?? {}, attributed_usd: a.attributed_to_vetoes_usd ?? null,
    attributed_r: a.attributed_to_vetoes_r ?? null, attributed_n: a.attributed_to_vetoes_n ?? 0,
    residual_usd: a.residual_execution_usd ?? null, shadow_rows: a.shadow_rows ?? {}, note: a.note ?? null,
  };
}

async function readJson<T = Json>(rel: string): Promise<{ data: T | null; mtime: string | null }> {
  const p = path.join(ROOT, rel);
  try {
    const [raw, st] = await Promise.all([fs.readFile(p, "utf-8"), fs.stat(p)]);
    return { data: JSON.parse(raw) as T, mtime: st.mtime.toISOString() };
  } catch {
    return { data: null, mtime: null };
  }
}

export function brokerOrderTimestamp(order: Json): number | null {
  const raw = order.created_at ?? order.create_time ?? order.order_time;
  if (raw == null || (typeof raw !== "number" && typeof raw !== "string") || (typeof raw === "string" && !raw.trim())) return null;
  const numeric = Number(raw);
  const seconds = Number.isFinite(numeric)
    ? numeric / (Math.abs(numeric) >= 1e14 ? 1e6 : Math.abs(numeric) >= 1e11 ? 1e3 : 1)
    : Date.parse(String(raw)) / 1000;
  return Number.isFinite(new Date(seconds * 1000).getTime()) ? seconds : null;
}

export async function liveBroker(pin: string | null): Promise<Json | null> {
  if (!pin) return null;
  const meta = (await readJson("state/broker_live/snapshot.json")).data;
  if (!meta || String(meta.account_id) !== String(pin)) return null;
  const crypto = await import("crypto");
  const names = ["funds", "positions", "orders"] as const;
  const blobs: Record<string, Buffer> = {};
  for (const n of names) {
    try {
      blobs[n] = await fs.readFile(path.join(ROOT, "state/broker_live", `${n}.json`));
    } catch {
      return null;
    }
    if (crypto.createHash("sha256").update(blobs[n]).digest("hex") !== meta.sha256?.[n]) return null;
  }
  const funds = JSON.parse(blobs.funds.toString("utf-8"))?.data;
  const positions = JSON.parse(blobs.positions.toString("utf-8"))?.data?.positions;
  const orders = JSON.parse(blobs.orders.toString("utf-8"))?.data?.orders;
  const equity = Number(funds?.total_asset);
  if (!Number.isFinite(equity) || equity <= 0 || !Array.isArray(positions) || !Array.isArray(orders)) return null;
  const num = (v: unknown) => (v == null || v === "" ? null : Number(v));
  return {
    account_id: String(meta.account_id),
    title: null,
    equity,
    cash: num(funds.balance),
    market_value: num(funds.mv),
    unrealized: num(funds.unrealized_profit),
    positions: positions.map((p: Json) => ({ symbol: String(p.code ?? p.symbol ?? "").split(".").pop(), qty: p.qty ?? p.quantity ?? 0 })),
    positions_raw: positions,
    orders_raw: orders,
    orders_today: orders.filter((o: Json) => {
      const ts = brokerOrderTimestamp(o);
      return ts != null && etParts(new Date(ts * 1000)).date === etParts().date;
    }).length,
    fetched_at: new Date(Number(meta.observed_at) * 1000).toISOString(),
    source: "cloud autopilot tick broker reads → QCA event stream → local poll (5 min)",
    live: true,
  };
}

async function readJsonl(rel: string): Promise<Json[]> {
  try {
    const raw = await fs.readFile(path.join(ROOT, rel), "utf-8");
    return raw.split("\n").filter((l) => l.trim()).map((l) => JSON.parse(l));
  } catch {
    return [];
  }
}

export function stamp(asOf: string | null, maxAgeMin: number, source: string): Stamp {
  if (!asOf) return { as_of: null, stale: true, source };
  const age = (Date.now() - new Date(asOf).getTime()) / 60000;
  return { as_of: asOf, stale: age > maxAgeMin, source };
}

export function etParts(d = new Date()) {
  const f = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hour12: false, weekday: "short",
  });
  const p = Object.fromEntries(f.formatToParts(d).map((x) => [x.type, x.value]));
  const hh = p.hour === "24" ? "00" : p.hour;
  return { date: `${p.year}-${p.month}-${p.day}`, hm: `${hh}:${p.minute}`, weekday: p.weekday as string };
}

function etOffset(etLocal: string) {
  const probe = new Date(`${etLocal.replace(" ", "T")}:00Z`);
  const tz = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", timeZoneName: "shortOffset" })
    .formatToParts(probe).find((p) => p.type === "timeZoneName")?.value ?? "GMT-5";
  const m = /GMT([+-]\d+)/.exec(tz);
  const h = m ? Number(m[1]) : -5;
  return `${h < 0 ? "-" : "+"}${String(Math.abs(h)).padStart(2, "0")}:00`;
}

const toMin = (hm: string) => {
  const [h, m] = hm.split(":").map(Number);
  return h * 60 + m;
};

function sessionOf(policy: Json | null, now = new Date()) {
  const { date, hm, weekday } = etParts(now);
  const cal = policy?.calendar ?? {};
  const half = (cal.half_days ?? []).find((h: Json) => h.date === date);
  const close = half ? half.regular_close_et : "16:00";
  const flat = half ? half.flat_by_et : "15:50";
  if (weekday === "Sat" || weekday === "Sun" || (cal.holidays_closed ?? []).includes(date))
    return { session: "CLOSED", date, hm, close, flat };
  const t = toMin(hm);
  const session = t < toMin("04:00") ? "CLOSED" : t < toMin("09:30") ? "PRE" : t < toMin(close) ? "RTH"
    : t < toMin("20:00") ? "POST" : "CLOSED";
  return { session, date, hm, close, flat };
}

function feeFor(side: string, qty: number, fr: Json | null) {
  const platform = fr?.platform_fee_per_order ?? 0.99;
  const perShare = fr?.activity_fee_per_share_sold ?? 0.000166;
  const cap = fr?.activity_fee_cap_per_trade ?? 8.3;
  return platform + (side === "SELL" ? Math.min(qty * perShare, cap) : 0);
}

function buildBook(label: string, fills: { symbol: string; side: string; qty: number; price: number }[],
  marks: Json, fr: Json | null, withFees: boolean, note: string): Book {
  const pos: Record<string, { qty: number; avg: number }> = {};
  let realized = 0;
  let fees = 0;
  let notional = 0;
  for (const f of fills) {
    const signed = f.side === "BUY" ? f.qty : -f.qty;
    const p = (pos[f.symbol] ??= { qty: 0, avg: 0 });
    if (withFees) fees += feeFor(f.side, f.qty, fr);
    if (p.qty === 0 || Math.sign(p.qty) === Math.sign(signed)) {
      const q = p.qty + signed;
      p.avg = (p.avg * Math.abs(p.qty) + f.price * Math.abs(signed)) / Math.abs(q);
      p.qty = q;
      notional += f.qty * f.price;
    } else {
      const closed = Math.min(Math.abs(signed), Math.abs(p.qty));
      realized += closed * (f.price - p.avg) * Math.sign(p.qty);
      p.qty += signed;
      if (p.qty === 0) p.avg = 0;
    }
  }
  let unreal: number | null = 0;
  const rows: BookRow[] = Object.entries(pos).map(([symbol, p]) => {
    const mark = marks?.[symbol]?.price ?? null;
    const pnl = p.qty === 0 ? 0 : mark == null ? null : (mark - p.avg) * p.qty;
    if (pnl == null) unreal = null;
    else if (unreal != null) unreal += pnl;
    return { symbol, qty: p.qty, avg: p.avg, mark, pnl };
  });
  const pnl = unreal == null ? null : realized + unreal - fees;
  return {
    label, rows, realized, unrealized: unreal, fees, notional, pnl,
    pct_on_notional: pnl != null && notional ? (pnl / notional) * 100 : null, note,
  };
}

export async function qca(pathname: string): Promise<{ status: number; body: Json | null }> {
  const pat = process.env.QODER_PAT;
  if (!pat) return { status: 0, body: null };
  try {
    const r = await fetch(QCA_BASE + pathname, {
      headers: { Authorization: `Bearer ${pat}`, Accept: "application/json" },
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    return { status: r.status, body: r.ok ? await r.json() : null };
  } catch {
    return { status: -1, body: null };
  }
}

async function fleet(ids: Json | null, cloud: Json[]) {
  const templates = Object.entries((ids?.templates ?? {}) as Record<string, string>);
  const schedules = Object.entries((ids?.schedules ?? {}) as Record<string, string>);
  const fetchedAt = new Date().toISOString();
  const [tpl, sch] = await Promise.all([
    Promise.all(templates.map(([, id]) => qca(`/api/v1/forward/templates/${id}`))),
    Promise.all(schedules.map(([, id]) => qca(`/api/v1/forward/schedules/${id}`))),
  ]);
  const runsBy = (label: string) => cloud.filter((r) => r.label === `run-${label}`);
  const sessionsBy = (name: string) => cloud.filter((r) => r.template === name);
  return {
    api: process.env.QODER_PAT ? (tpl.some((t) => t.status === 200) ? "ok" : "unreachable") : "no_pat",
    fetched_at: fetchedAt,
    templates: templates.map(([name, id], i) => {
      const b = tpl[i].body;
      const s = sessionsBy(name);
      return {
        name, id, http: tpl[i].status,
        model: b?.model?.id ?? b?.model ?? null,
        archived: b ? Boolean(b.archived_at) : null,
        test_sessions: s.length,
        credits: s.reduce((a, r) => a + (r.total_credits ?? 0), 0),
        last: s.at(-1)?.ts ?? null,
      };
    }),
    schedules: schedules.map(([phase, id], i) => {
      const b = sch[i].body;
      const r = runsBy(phase).at(-1);
      return {
        phase, id, http: sch[i].status,
        status: b?.status ?? null,
        trigger: b?.trigger_policy?.type ?? null,
        last_run: r ? { ts: r.ts, status: r.status, credits: r.total_credits, duration_ms: r.duration_ms, error: r.error } : null,
      };
    }),
    total_credits: cloud.reduce((a, r) => a + (r.total_credits ?? 0), 0),
  };
}

async function usage(ids: Json | null, cloud: Json[]) {
  const models: Record<string, { id: string; effort?: string }> = {};
  try {
    const dir = path.join(ROOT, "agents/payloads");
    for (const f of (await fs.readdir(dir)).filter((f) => f.endsWith(".template.json"))) {
      const t = JSON.parse(await fs.readFile(path.join(dir, f), "utf-8"));
      if (t?.name && t?.model?.id) models[t.name] = t.model;
    }
  } catch { /* payloads not generated yet */ }
  const idToName = Object.fromEntries(Object.entries((ids?.templates ?? {}) as Record<string, string>).map(([n, i]) => [i, n]));
  const nameOf = (r: Json) => idToName[r.template] ?? r.template ?? "unknown";
  const modelOf = (r: Json) => models[nameOf(r)]?.id ?? null;
  const sum = (rs: Json[], k: string) => rs.reduce((a, r) => a + (r[k] ?? 0), 0);

  const byModel: Record<string, { model: string; agents: string[]; runs: number; credits: number; model_credits: number; sandbox_credits: number }> = {};
  for (const r of cloud) {
    const m = modelOf(r) ?? "unknown";
    const b = (byModel[m] ??= { model: m, agents: [], runs: 0, credits: 0, model_credits: 0, sandbox_credits: 0 });
    b.runs++; b.credits += r.total_credits ?? 0; b.model_credits += r.model_credits ?? 0; b.sandbox_credits += r.sandbox_credits ?? 0;
    const n = nameOf(r);
    if (!b.agents.includes(n)) b.agents.push(n);
  }

  const phaseOrder = Object.keys((ids?.schedules ?? {}) as Record<string, string>);
  const phases: Record<string, Json> = {};
  for (const r of cloud) if (typeof r.label === "string" && r.label.startsWith("run-") && phaseOrder.includes(r.label.slice(4))) phases[r.label.slice(4)] = r;
  const fanout = cloud.filter((r) => typeof r.label === "string" && r.label.includes("fanout"));

  return {
    totals: { runs: cloud.length, credits: sum(cloud, "total_credits"), model_credits: sum(cloud, "model_credits"), sandbox_credits: sum(cloud, "sandbox_credits") },
    by_model: Object.values(byModel).sort((a, b) => b.credits - a.credits),
    latest_phase_runs: phaseOrder.filter((p) => phases[p]).map((phase) => {
      const r = phases[phase];
      return {
        phase, ts: r.ts, status: r.status, credits: r.total_credits ?? null,
        model_credits: r.model_credits ?? null, sandbox_credits: r.sandbox_credits ?? null,
        duration_s: r.duration_s ?? null, model: modelOf(r),
      };
    }),
    fanout: { runs: fanout.length, credits: sum(fanout, "total_credits") },
    recent: cloud.slice(-12).reverse().map((r) => ({
      ts: r.ts, label: r.label, agent: nameOf(r), model: modelOf(r), status: r.status,
      credits: r.total_credits ?? null, model_credits: r.model_credits ?? null, sandbox_credits: r.sandbox_credits ?? null,
      duration_s: r.duration_s ?? null, events: r.n_events ?? null, tools: Array.isArray(r.tool_calls) ? r.tool_calls.length : null,
    })),
    tokens_note: "The QCA API reports credits only (model + sandbox runtime); it does not expose raw token counts — verified at session.usage and span.model_request_end (model_usage carries credits only). Activity proxies shown instead: events and tool calls per run.",
  };
}

export async function loadCockpit(opts: { withFleet?: boolean } = {}) {
  const [policyF, marksF, ordersF, reconF, practiceF, idsF, accountF, scorecardsF, sessionF] = await Promise.all([
    readJson("state/policy_snapshot.json"), readJson("state/marks.json"), readJson("state/orders.json"),
    readJson("state/reconcile.json"), readJson("state/practice_account.json"), readJson("agents/qca-ids.json"),
    readJson("state/account.json"), readJson("state/scorecards.json"), readJson("state/session_heartbeat.json"),
  ]);
  const policy = policyF.data;
  const marks = marksF.data?.synthetic === false ? marksF.data.marks ?? {} : {};
  const fr = policy?.friction ?? null;
  const sess = sessionOf(policy);

  let dates: string[] = [];
  try {
    dates = (await fs.readdir(path.join(ROOT, "runs"))).filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d)).sort();
  } catch { /* no runs yet */ }

  const decisions: Decision[] = [];
  const curves: Curve[] = [];
  const attributions: Attribution[] = [];
  let excludedSynthetic = 0;
  const shadowFills: { symbol: string; side: string; qty: number; price: number }[] = [];
  for (const d of dates) {
    const pts = (await readJsonl(`runs/${d}/marks.jsonl`)).filter((p) => !p.synthetic_data).map((p) => ({
      ...p, agent_veto: !p.label && Number.isFinite(p.agent_veto) ? p.agent_veto : null,
    })) as CurvePoint[];
    if (pts.length) curves.push({ date: d, label: pts[0].label ?? null, points: pts });
    const att = (await readJson(`runs/${d}/attribution.json`)).data;
    if (att) attributions.push(toAttribution(d, att));
    for (const r of await readJsonl(`runs/${d}/decisions.jsonl`)) {
      if (r.synthetic_data) { excludedSynthetic++; continue; }
      decisions.push({
        date: d, ts: r.ts, phase: r.phase, action: r.action, rule_ids: r.rule_ids ?? [],
        reason: r.reason ?? "", regime: r.regime ?? null, session: r.session ?? null,
        proposal_id: r.proposal_id, symbol: r.symbol, side: r.side, qty: r.qty, verdict: r.verdict,
      });
    }
    for (const s of await readJsonl(`runs/${d}/shadow.jsonl`)) {
      if (s.synthetic_data) continue;
      shadowFills.push({ symbol: String(s.symbol).split(".").pop()!, side: s.side, qty: s.qty, price: s.entry_price });
    }
  }
  decisions.sort((a, b) => (a.ts < b.ts ? 1 : -1));

  const intents = Object.values((ordersF.data?.intents ?? {}) as Record<string, Json>);
  const filled = intents
    .filter((i) => i.filled_qty > 0 && i.avg_fill_price)
    .sort((a, b) => a.created_ts - b.created_ts);
  const vetoBook = buildBook("VETO (executed, practice acct)",
    filled.map((i) => ({ symbol: i.code, side: i.side, qty: i.filled_qty, price: i.avg_fill_price })),
    marks, fr, true, "Real fills on practice account 5297175 (1-share rehearsal). Fees modelled from policy friction.");
  const shadowBook = buildBook("Shadow book (unfiltered proposals)", shadowFills, marks, fr, true,
    "Every real-data proposal at its policy size, no Red Team, no gate, entry at decision price; exits not modelled.");

  let spyBook: Book | null = null;
  const spy = marks.SPY;
  if (spy && vetoBook.notional > 0) {
    const qty = vetoBook.notional / spy.session_open;
    const pnl = (spy.price - spy.session_open) * qty - (fr?.platform_fee_per_order ?? 0.99);
    spyBook = {
      label: "SPY buy-and-hold (same notional)", rows: [{ symbol: "SPY", qty, avg: spy.session_open, mark: spy.price, pnl }],
      realized: 0, unrealized: pnl, fees: fr?.platform_fee_per_order ?? 0.99, notional: vetoBook.notional, pnl,
      pct_on_notional: (pnl / vetoBook.notional) * 100,
      note: `Bought at the ${spy.session_date} regular-session open, marked at the latest real bar.`,
    };
  }

  const practice = practiceF.data;
  const equity = practice?.total_asset ?? null;
  const openRows = vetoBook.rows.filter((r) => r.qty !== 0);
  const openIntents = intents.filter((i) => ["INTENT", "SUBMITTED", "WORKING", "PARTIAL"].includes(i.status));
  const stopsBySym: Record<string, number> = {};
  for (const i of filled) if (i.purpose === "ENTRY" && i.stop_price) stopsBySym[i.code] = i.stop_price;
  const largest = openRows.reduce((m, r) => Math.max(m, Math.abs(r.qty * (r.mark ?? r.avg))), 0);
  const heat = openRows.reduce((m, r) => m + (stopsBySym[r.symbol] && r.mark ? Math.abs(r.qty) * Math.abs(r.mark - stopsBySym[r.symbol]) : 0), 0);
  const today = sess.date;
  const ordersToday = intents.filter((i) => i.broker_order_id && etParts(new Date(i.created_ts * 1000)).date === today).length;
  const lim = policy?.limits ?? {};
  const nextPhase = (policy?.calendar?.phases ?? []).find((p: Json) => /^\d\d:\d\d$/.test(p.et) && toMin(p.et) > toMin(sess.hm));
  const nextEvent = (policy?.calendar?.events ?? []).find((e: Json) => e.date > today || (e.date === today && e.time_et && toMin(e.time_et) > toMin(sess.hm)));

  const guardrails = {
    session: sess.session, now_et: sess.hm, date_et: today,
    account_scope: "practice 5297175 (rehearsal)",
    competition_account: policy?.accounts?.competition_id ?? "unknown",
    orders_today: ordersToday, orders_cap: lim.orders_competition_cap ?? 200,
    largest_pct: equity ? (largest / equity) * 100 : null,
    largest_limit_pct: lim.single_notional_absolute_pct ?? 38, largest_cap_pct: lim.single_notional_competition_cap_pct ?? 40,
    heat_pct: equity ? (heat / equity) * 100 : null, heat_max_pct: lim.portfolio_heat_max_pct ?? 3,
    daily_pnl_pct: equity && vetoBook.pnl != null ? (vetoBook.pnl / equity) * 100 : null,
    daily_halt_pct: lim.daily_loss_halt_pct ?? -1,
    flatten_at: sess.flat,
    minutes_to_flatten: sess.session === "RTH" ? toMin(sess.flat) - toMin(sess.hm) : null,
    next_phase: nextPhase ? `${nextPhase.phase} ${nextPhase.et} ET` : null,
    next_event: nextEvent ? `${nextEvent.date} ${nextEvent.time_et ?? ""} ${nextEvent.name}`.replace(/\s+/g, " ") : null,
    trading_enabled: policy?.trading_enabled ?? null,
    risk_tier: policy?.risk_tier ?? "unknown",
    earn_step: policy?.earn_step ?? null,
    risk_per_trade_pct: policy?.risk_per_trade_pct ?? null,
  };

  const lastFill = filled.flatMap((i) => (i.history ?? []).filter((h: Json) => h.to === "FILLED")
    .map((h: Json) => ({ ...h, key: i.key, code: i.code, cum_qty: h.cum_qty ?? i.filled_qty, avg_fill_price: h.avg_fill_price ?? i.avg_fill_price })))
    .sort((a, b) => b.ts - a.ts)[0] ?? null;
  const recon = reconF.data;
  const reconciliation = {
    status: recon?.status ?? "NO_DATA",
    hold_new_entries: recon?.hold_new_entries ?? null,
    broker: recon?.broker ?? {}, ledger: recon?.ledger ?? {}, mismatches: recon?.mismatches ?? [],
    account_id: recon?.account_id ?? null,
    as_of: recon?.ts ? new Date(recon.ts * 1000).toISOString() : null,
    open_orders: openIntents.map((i) => ({ key: i.key, code: i.code, side: i.side, qty: i.qty, status: i.status })),
    stops: Object.entries(stopsBySym).filter(([s]) => openRows.some((r) => r.symbol === s))
      .map(([s, px]) => ({ symbol: s, stop: px, kind: policy?.stop_orders_supported ? "resting" : "polled (soft, every 5 min)" })),
    last_verified_fill: lastFill ? { key: lastFill.key, code: lastFill.code, price: lastFill.avg_fill_price, qty: lastFill.cum_qty, at: new Date(lastFill.ts * 1000).toISOString() } : null,
    practice_snapshot: practice,
  };

  const friction = {
    fees_paid_model: vetoBook.fees,
    fills: filled.map((i) => ({
      key: i.key, code: i.code, side: i.side, qty: i.qty, filled: i.filled_qty, decision_price: i.price,
      fill: i.avg_fill_price,
      slippage_bps: i.price ? ((i.side === "BUY" ? i.avg_fill_price - i.price : i.price - i.avg_fill_price) / i.price) * 1e4 : null,
      partial: i.filled_qty < i.qty,
    })),
    rejected: intents.filter((i) => ["REJECTED", "FAILED"].includes(i.status)).length,
  };

  const cloud = await readJsonl("runs/cloud/ledger.jsonl");
  const fleetData = opts.withFleet === false ? null : await fleet(idsF.data, cloud);

  const lastDecision = decisions[0]?.ts ?? null;
  const liveAtt = (await readJson("state/attribution.json")).data;
  const lastCurve = curves.at(-1)?.points.at(-1) ?? null;
  const live = await liveBroker(policy?.accounts?.competition_id ?? null);
  const acctSnapshot = accountF.data && !String(accountF.data._note ?? "").startsWith("Placeholder") ? {
    account_id: accountF.data.account_id,
    title: accountF.data.account_title ?? null,
    equity: accountF.data.total_equity ?? null,
    cash: accountF.data.cash ?? null,
    market_value: accountF.data.market_value ?? null,
    unrealized: null as number | null,
    positions: (accountF.data.positions ?? []) as Json[],
    orders_today: accountF.data.orders_today ?? null,
    fetched_at: accountF.data.fetched_at ?? null,
    source: accountF.data.source ?? null,
    live: false,
  } : null;
  const competition = live && (!acctSnapshot || new Date(live.fetched_at) > new Date(acctSnapshot.fetched_at ?? 0))
    ? live : acctSnapshot;
  return {
    generated_at: new Date().toISOString(),
    policy,
    guardrails,
    decisions,
    decisions_excluded_synthetic: excludedSynthetic,
    books: { veto: vetoBook, shadow: shadowBook, spy: spyBook },
    curves,
    attributions,
    attribution_live: liveAtt ? toAttribution(liveAtt.et_date, liveAtt) : null,
    friction,
    reconciliation,
    scorecards: scorecardsF.data,
    session: sessionF.data,
    fleet: fleetData,
    usage: await usage(idsF.data, cloud),
    cloud_runs: cloud.map(({ tool_calls, final_message, ...r }) => r),
    competition_account: accountF.data ? { id: accountF.data.account_id, placeholder: String(accountF.data._note ?? "").startsWith("Placeholder") } : null,
    competition,
    stamps: {
      marks: stamp(marksF.data?.marks?.SPY?.as_of ?? null, 15, "state/marks.json (Yahoo 5m bar close)"),
      decisions: stamp(lastDecision, 30, "runs/*/decisions.jsonl"),
      orders: stamp(ordersF.mtime, 60, "state/orders.json"),
      reconcile: stamp(reconciliation.as_of, 60, "state/reconcile.json"),
      practice: stamp(practice?.fetched_at ?? null, 60, "state/practice_account.json (MCP sim_trade_cash_info)"),
      competition: competition?.live
        ? stamp(competition.fetched_at, 15, competition.source ?? "state/broker_live (QCA event stream poll)")
        : stamp(accountF.data?.fetched_at ?? null, 60 * 24, "state/account.json (cloud broker snapshot, sim_trade_cash_info)"),
      policy: stamp(policyF.mtime, 60 * 24 * 7, "state/policy_snapshot.json (config/policy.yaml)"),
      fleet: stamp(fleetData?.fetched_at ?? null, 5, "QCA Forward API (server-side)"),
      scorecards: stamp(scorecardsF.data?.generated_at ?? null, 60 * 24, "state/scorecards.json (postmortem rebuild)"),
      session: stamp(sessionF.data?.updated_ts ? new Date(sessionF.data.updated_ts * 1000).toISOString() : null,
        2, "state/session_heartbeat.json (local runner)"),
      curves: stamp(lastCurve ? new Date(`${lastCurve.as_of_et.replace(" ", "T")}:00${etOffset(lastCurve.as_of_et)}`).toISOString() : null,
        30, "runs/<et_date>/marks.jsonl (cycle marks, cached 5-min bars)"),
    },
  };
}

export type Cockpit = Awaited<ReturnType<typeof loadCockpit>>;
