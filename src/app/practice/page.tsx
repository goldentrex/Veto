import { loadCockpit, type Attribution, type Book, type Cockpit } from "@/lib/cockpit";
import { AsOf, Chip, Empty, Kpi, Meter, Panel, ProvenanceLegend, num, pct, usd } from "@/components/ui";
import { Tip } from "@/components/tip";
import { HelpGate } from "@/components/help";
import { AppBar } from "@/components/header";
import { LiveRefresh } from "@/components/live-refresh";
import { ScenarioCurves } from "@/components/scenario-curves";
import { SERIES_HELP } from "@/lib/series";
import { DecisionLog } from "@/components/decision-log";
import { ExceptionsPanel } from "@/components/exceptions";
import Link from "next/link";

export const dynamic = "force-dynamic";

function BookCard({ b, help }: { b: Book | null; help?: string }) {
  if (!b) return <Empty>SPY benchmark needs a real VETO fill and a real SPY mark; none yet.</Empty>;
  return (
    <div className="card-inset rounded-[3px] p-3">
      <div className="flex items-baseline justify-between gap-2">
        {help ? <Tip text={help}><span className="text-xs font-semibold text-gray-800">{b.label}</span></Tip> : <span className="text-xs font-semibold text-gray-800">{b.label}</span>}
        <span className={`font-mono text-sm tabular-nums ${b.pnl == null ? "text-gray-400" : b.pnl >= 0 ? "text-emerald-700" : "text-red-600"}`}>{usd(b.pnl)}</span>
      </div>
      <div className="mt-1 text-[11px] leading-relaxed text-gray-500">
        notional {usd(b.notional)} · {pct(b.pct_on_notional, 3)} on notional · realised {usd(b.realized)} · unrealised {usd(b.unrealized)} · fees {usd(b.fees)}
      </div>
      {b.rows.length > 0 ? (
        <table className="mt-2 w-full font-mono text-xs tabular-nums">
          <thead className="text-gray-500"><tr><th className="pb-1 text-left font-medium">sym</th><th className="pb-1 text-right font-medium">qty</th><th className="pb-1 text-right font-medium">avg</th><th className="pb-1 text-right font-medium">mark</th><th className="pb-1 text-right font-medium">P&L</th></tr></thead>
          <tbody>{b.rows.map((r) => (
            <tr key={r.symbol} className="border-t border-gray-200/70"><td className="py-0.5">{r.symbol}</td><td className="py-0.5 text-right">{num(r.qty, r.qty % 1 ? 3 : 0)}</td><td className="py-0.5 text-right">{num(r.avg)}</td>
              <td className="py-0.5 text-right">{num(r.mark)}</td><td className="py-0.5 text-right">{usd(r.pnl)}</td></tr>))}</tbody>
        </table>
      ) : <p className="mt-2 text-[11px] text-gray-500">No real fills in this book.</p>}
      <p className="mt-2 text-[11px] leading-relaxed text-gray-500">{b.note}</p>
    </div>
  );
}

const GUARD_HELP: Record<string, string> = {
  "risk tier": "Current risk tier (e.g. DEFENSE / FULL) and the earn-step multiplier. The tier gates which sleeves may trade and at what size. Changing tier is user-only.",
  "risk / trade": "Max % of equity risked per trade for sleeve A and sleeve C (size × distance to stop). The per-trade risk budget from policy.",
  "session": "Which part of the trading day it is (pre / open / mid / close) and the current New York time. Strategies only arm in their allowed sessions.",
  "scope": "Which account the live gauges below are computed on. Currently the practice rehearsal account, because the contest account is still flat.",
  "flatten": "The New York time by which all intraday positions must be closed, and minutes remaining. Intraday sleeves never hold overnight.",
  "next phase": "The next scheduled strategy phase today (e.g. orb, midday, swing), or none.",
  "next event": "The next listed market / policy event the desk watches, or none.",
};

const BUCKET: Record<string, string> = {
  vetoed: "vetoed / held by gate", downsized: "downsized by gate",
  approved_not_sent: "approved, not sent (trading off)", sent: "sent below policy size",
};

function AttributionCard({ a }: { a: Attribution }) {
  const rows: [string, string][] = [
    ["VETO book", `${usd(a.veto.pnl)} · ${num(a.veto.r, 2)} R · n=${a.veto.n}`],
    ["Shadow book", `${usd(a.shadow.pnl)} · ${num(a.shadow.r, 2)} R · n=${a.shadow.n} (${a.shadow.duplicates_folded} repeats folded)`],
    ["SPY baseline", a.baseline.status === "AVAILABLE" ? `${usd(a.baseline.pnl)} from ${a.baseline.start_bar_et} open` : `UNAVAILABLE — ${a.baseline.reason ?? ""}`],
    ["VETO − shadow", usd(a.veto_minus_shadow)],
    ["attributed to vetoes", `${usd(a.attributed_usd)} · ${num(a.attributed_r, 2)} R · n=${a.attributed_n}`],
    ...Object.entries(a.buckets).map(([k, b]): [string, string] => [`  ${BUCKET[k] ?? k}`, `${usd(b.usd)} · ${num(b.r, 2)} R · n=${b.n}`]),
    ["residual (execution, exit timing)", usd(a.residual_usd)],
  ];
  return (
    <div className="card-inset rounded-[3px] p-3">
      <div className="mb-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
        <span className="font-semibold text-gray-800">{a.date} post-mortem</span>
        {a.label && <Chip tone="warn">{a.label}</Chip>}
        <Chip tone={a.status === "AVAILABLE" ? "ok" : "warn"}>{a.status}</Chip>
        <span className="text-gray-500">as of {a.as_of_et} ET</span>
      </div>
      <dl className="grid grid-cols-[11rem_1fr] gap-x-3 gap-y-1 text-xs">
        {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="whitespace-pre text-gray-500">{k}</dt><dd className="font-mono tabular-nums">{v}</dd></div>))}
      </dl>
      {a.reasons.length > 0 && <p className="mt-1.5 text-[11px] leading-relaxed text-sky-700">{a.reasons.join(" · ")}</p>}
      {a.note && <p className="mt-1 text-[11px] leading-relaxed text-gray-500">{a.note}</p>}
    </div>
  );
}

function Comparison({ c }: { c: Cockpit }) {
  const books = [c.books.veto, c.books.spy, c.books.shadow].filter((b): b is Book => !!b && b.pnl != null && b.notional > 0);
  const max = Math.max(1e-9, ...books.map((b) => Math.abs(b.pct_on_notional ?? 0)));
  return books.length === 0 ? <Empty>No book has real fills and marks yet.</Empty> : (
    <div className="space-y-2">
      {books.map((b) => {
        const v = b.pct_on_notional ?? 0;
        return (
          <div key={b.label} className="flex items-center gap-2 text-xs">
            <span className="w-56 truncate text-gray-600" title={b.label}>{b.label}</span>
            <div className="relative h-3 flex-1 bg-gray-200/80">
              <div className="absolute top-0 h-3 w-px bg-gray-400" style={{ left: "50%" }} />
              <div className={`absolute top-0 h-3 transition-all duration-300 ease-out ${v >= 0 ? "bg-emerald-500" : "bg-red-500"}`}
                style={{ left: v >= 0 ? "50%" : `${50 - (Math.abs(v) / max) * 50}%`, width: `${(Math.abs(v) / max) * 50}%` }} />
            </div>
            <span className="w-20 text-right font-mono tabular-nums">{pct(v, 3)}</span>
          </div>
        );
      })}
    </div>
  );
}

function Stats({ c }: { c: Cockpit }) {
  const closedDays = 0;
  const vetoes = c.decisions.filter((d) => d.verdict === "VETO" || d.action === "HOLD").length;
  const rows: [string, string][] = [
    ["decisions logged (real data)", String(c.decisions.length)],
    ["held / vetoed", String(vetoes)],
    ["real fills", String(c.friction.fills.length)],
    ["closed trading days", String(closedDays)],
    ["Sharpe (daily)", closedDays >= 2 ? "—" : `n/a — n=${closedDays} closed days, needs ≥ 2`],
    ["win rate", c.books.veto.rows.some((r) => r.qty === 0) ? "—" : "n/a — n=0 closed trades"],
  ];
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
      {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-gray-500">{k}</dt><dd className="text-right font-mono tabular-nums">{v}</dd></div>))}
    </dl>
  );
}

function Scorecards({ c }: { c: Cockpit }) {
  const s = c.scorecards;
  if (!s) return <Empty>No scorecards yet: rebuilt at postmortem by scripts/veto/scorecard.py from the ledger, shadow book and fills.</Empty>;
  const minN = s.min_n ?? 10;
  const flag = (n: number) => n < minN
    ? <span className="text-sky-700">insufficient data (n={n})</span>
    : <span className="text-gray-500">n={n}</span>;
  return (
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-gray-500">
        <span>rebuilt {s.generated_at}</span>
        <span>shadow positions {s.shadow_positions} ({s.shadow_marked} marked, {s.shadow_unmarked} unmarked)</span>
        <span>every metric shows n; n&lt;{minN} is never a finding</span>
      </div>
      {Object.entries(s.analysts ?? {}).map(([role, a]: [string, any]) => (
        <div key={role} className="card-inset rounded-[3px] p-2.5">
          <div className="mb-1 flex flex-wrap items-center gap-2"><span className="font-semibold text-gray-800">{role}</span>{flag(a.n_scored)}</div>
          <div className="overflow-x-auto">
            <table className="w-full font-mono text-[11px] tabular-nums">
              <thead className="text-gray-500"><tr><th className="pb-1 text-left font-medium">score</th><th className="pb-1 text-right font-medium">n</th><th className="pb-1 text-right font-medium">mean R</th><th className="pb-1 text-right font-medium">win rate</th></tr></thead>
              <tbody>{Object.entries(a.by_score ?? {}).map(([sc, b]: [string, any]) => (
                <tr key={sc} className="border-t border-gray-200/70"><td className="py-0.5">{sc}</td><td className="py-0.5 text-right">{b.n}</td><td className="py-0.5 text-right">{num(b.mean_r, 2)}</td><td className="py-0.5 text-right">{b.win_rate == null ? "—" : pct(b.win_rate * 100, 0)}</td></tr>))}</tbody>
            </table>
          </div>
          <div className="mt-1 text-gray-500">rank corr score↔R: <span className="font-mono tabular-nums">{num(a.rank_corr, 2)}</span> (n={a.rank_corr_n}) · Brier confidence: <span className="font-mono tabular-nums">{num(a.brier, 3)}</span> (n={a.brier_n})</div>
        </div>
      ))}
      <div className="card-inset rounded-[3px] p-2.5">
        <div className="mb-1 flex flex-wrap items-center gap-2"><span className="font-semibold text-gray-800">red team: killed vs kept (shadow P&L)</span>{flag(s.red_team?.n ?? 0)}</div>
        {["killed", "kept"].map((k) => (
          <div key={k} className="flex justify-between font-mono text-[11px] tabular-nums leading-5"><span className="text-gray-500">{k}</span>
            <span>{usd(s.red_team?.[k]?.pnl)} · {num(s.red_team?.[k]?.mean_r, 2)} R · n={s.red_team?.[k]?.n ?? 0}</span></div>))}
      </div>
      <div className="card-inset rounded-[3px] p-2.5">
        <div className="mb-1 font-semibold text-gray-800">gate by rule (flags · shadow outcome)</div>
        <div className="overflow-x-auto">
          <table className="w-full font-mono text-[11px] tabular-nums">
            <thead className="text-gray-500"><tr><th className="pb-1 text-left font-medium">rule</th><th className="pb-1 text-right font-medium">flagged</th><th className="pb-1 text-right font-medium">shadow n</th><th className="pb-1 text-right font-medium">mean R</th><th className="pb-1 text-right font-medium">REPLAY</th><th className="pb-1 text-right font-medium">REHEARSAL</th></tr></thead>
            <tbody>{Object.entries(s.gate?.by_rule ?? {}).sort().map(([rid, l]: [string, any]) => (
              <tr key={rid} className="border-t border-gray-200/70"><td className="py-0.5">{rid}</td><td className="py-0.5 text-right">{l.live?.flagged ?? 0}</td><td className="py-0.5 text-right">{l.live?.shadow_n ?? 0}</td>
                <td className="py-0.5 text-right">{num(l.live?.shadow_mean_r, 2)}</td><td className="py-0.5 text-right">{l.REPLAY?.flagged ?? 0}</td><td className="py-0.5 text-right">{l.REHEARSAL?.flagged ?? 0}</td></tr>))}</tbody>
          </table>
        </div>
        <div className="mt-1 text-[11px] text-gray-500">backfill flags: REPLAY {s.gate?.backfill_n?.REPLAY ?? 0} · REHEARSAL {s.gate?.backfill_n?.REHEARSAL ?? 0} (labelled, kept separate from live)</div>
      </div>
      <div className="card-inset rounded-[3px] p-2.5">
        <div className="mb-1 font-semibold text-gray-800">guard: execution quality</div>
        {Object.entries(s.guard ?? {}).map(([label, g]: [string, any]) => (
          <div key={label} className="mb-1.5">
            <div className="flex flex-wrap items-center gap-2"><span className="text-gray-600">{label}</span>{flag(g.n)}</div>
            <div className="font-mono text-[11px] tabular-nums text-gray-500">slippage mean {num(g.mean_slippage_bps, 1)} bps · worst {num(g.worst_slippage_bps, 1)} bps · time to fill {num(g.mean_time_to_fill_s, 0)} s (n={g.time_to_fill_n}) · rejects {g.rejects}</div>
          </div>))}
      </div>
      <p className="text-[11px] leading-relaxed text-gray-500">{s.note}</p>
    </div>
  );
}

function SessionRunner({ c }: { c: Cockpit }) {
  const s = c.session as Record<string, any> | null;
  if (!s) return <Empty>No local runner heartbeat yet. Start: python3.11 scripts/run_session.py --mode shadow</Empty>;
  const live = s.status === "RUNNING" && !c.stamps.session.stale;
  const dot = live ? "bg-emerald-500" : s.status === "RUNNING" ? "bg-sky-500" : "bg-gray-400";
  const parts = [
    `runner ${s.status}${live ? "" : s.status === "RUNNING" ? " (heartbeat stale)" : ""}`,
    `pid ${s.pid}`,
    `mode ${s.mode}${s.dry_clock ? " (dry-clock replay)" : ""} · ${s.label}`,
    `cycles ${s.cycles} · errors ${s.errors} · credits ${s.credits}`,
    `last: ${s.last_tick ? `${s.last_tick.phase} ${s.last_tick.et} ET -> ${s.last_action}` : "none"}`,
    `next: ${s.next_tick ? `${s.next_tick.phase} ${s.next_tick.et} ET` : "postmortem done / idle cadence"}`,
    `heartbeat ${c.stamps.session.as_of ? new Date(c.stamps.session.as_of).toLocaleTimeString("en-US", { timeZone: "America/New_York", hour12: false }) + " ET" : "never"}`,
  ];
  return (
    <div className="space-y-2">
      <p className="font-mono text-xs leading-6 tabular-nums text-gray-700">
        <span aria-hidden className={`mr-2 inline-block h-2 w-2 rounded-full align-middle ${dot}`} />
        {parts.join("  ·  ")}
      </p>
      {s.mode === "practice" && (
        <Chip tone={s.practice_size === "competition" ? "warn" : "info"}>
          practice size: {s.practice_size ?? "one-share"}{s.practice_size === "competition" ? " · notional $100k · conservative 0.5×" : " · 1 share SPY/QQQ"}
        </Chip>
      )}
    </div>
  );
}

function CloudUsage({ c }: { c: Cockpit }) {
  const u = c.usage;
  const et = (ts: string) => new Date(ts).toLocaleString("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
  return (
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <span className="font-mono text-xs tabular-nums text-gray-700">
          total <b className="text-gray-900">{num(u.totals.credits)}</b> cr · model {num(u.totals.model_credits)} · sandbox {num(u.totals.sandbox_credits)} · {u.totals.runs} runs · fan-out {u.fanout.runs} runs / {num(u.fanout.credits)} cr
        </span>
        <Chip tone="ok">local runner: 0 credits (no LLM in the loop)</Chip>
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        <div className="min-w-0 overflow-x-auto">
        <table className="w-full">
          <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">model</th><th className="pb-1 font-medium">agents</th><th className="pb-1 text-right font-medium">runs</th><th className="pb-1 text-right font-medium">credits</th></tr></thead>
          <tbody>{u.by_model.map((m) => (
            <tr key={m.model} className="border-t border-gray-100 align-top transition-colors hover:bg-gray-50">
              <td className="py-1 font-mono">{m.model}</td>
              <td className="py-1 text-gray-500">{m.agents.map((a) => a.replace(/^veto-/, "")).join(", ")}</td>
              <td className="py-1 text-right tabular-nums">{m.runs}</td>
              <td className="py-1 text-right font-mono tabular-nums" title={`model ${num(m.model_credits)} + sandbox ${num(m.sandbox_credits)}`}>{num(m.credits)}</td>
            </tr>))}</tbody>
        </table>
        </div>
        <div className="min-w-0 overflow-x-auto">
        <table className="w-full">
          <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">latest phase run</th><th className="pb-1 font-medium">model</th><th className="pb-1 font-medium">status</th><th className="pb-1 text-right font-medium">credits</th><th className="pb-1 text-right font-medium">secs</th></tr></thead>
          <tbody>{u.latest_phase_runs.map((r) => (
            <tr key={r.phase} className="border-t border-gray-100 transition-colors hover:bg-gray-50">
              <td className="py-1">{r.phase}</td><td className="py-1 font-mono">{r.model ?? "—"}</td>
              <td className="py-1"><Chip tone={r.status === "completed" ? "ok" : r.status ? "warn" : "info"}>{r.status ?? "?"}</Chip></td>
              <td className="py-1 text-right font-mono tabular-nums">{num(r.credits)}</td><td className="py-1 text-right font-mono tabular-nums">{num(r.duration_s, 0)}</td>
            </tr>))}</tbody>
        </table>
        </div>
      </div>
      <details>
        <summary className="min-h-6 cursor-pointer text-gray-600 transition-colors hover:text-gray-900">recent cloud runs ({u.recent.length})</summary>
        <div className="min-w-0 overflow-x-auto">
        <table className="mt-1 w-full">
          <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">time (ET)</th><th className="pb-1 font-medium">label</th><th className="pb-1 font-medium">model</th><th className="pb-1 font-medium">status</th><th className="pb-1 text-right font-medium">credits</th><th className="pb-1 text-right font-medium">model / sandbox</th><th className="pb-1 text-right font-medium"><Tip text="Agent event-stream entries for this run — an activity proxy, not tokens (the QCA API does not expose token counts).">events</Tip></th><th className="pb-1 text-right font-medium"><Tip text="Tool calls the agent made in this run — an activity proxy, not tokens.">tools</Tip></th></tr></thead>
          <tbody>{u.recent.map((r, i) => (
            <tr key={i} className="border-t border-gray-100 transition-colors hover:bg-gray-50">
              <td className="whitespace-nowrap py-1 font-mono tabular-nums">{et(r.ts)}</td><td className="py-1">{r.label}</td><td className="py-1 font-mono">{r.model ?? "—"}</td>
              <td className="py-1">{r.status}</td><td className="py-1 text-right font-mono tabular-nums">{num(r.credits)}</td>
              <td className="py-1 text-right font-mono tabular-nums text-gray-500">{num(r.model_credits)} / {num(r.sandbox_credits)}</td>
              <td className="py-1 text-right font-mono tabular-nums text-gray-500">{r.events == null ? "—" : num(r.events, 0)}</td>
              <td className="py-1 text-right font-mono tabular-nums text-gray-500">{r.tools == null ? "—" : num(r.tools, 0)}</td>
            </tr>))}</tbody>
        </table>
        </div>
      </details>
      <p className="text-[11px] leading-relaxed text-gray-500">{u.tokens_note} Source: runs/cloud/ledger.jsonl (usage read from GET /sessions/{"{id}"} after each run); models from agents/payloads.</p>
    </div>
  );
}

function Kpis({ c }: { c: Cockpit }) {
  const g = c.guardrails;
  const practice = c.reconciliation.practice_snapshot;
  const day = g.daily_pnl_pct;
  const heat = g.heat_pct;
  const ordersLeft = g.orders_cap - g.orders_today;
  const runner = c.session as Record<string, any> | null;
  const runnerLive = runner?.status === "RUNNING" && !c.stamps.session.stale;
  const pnlTone = (v: number | null) => v == null ? "muted" as const : v >= 0 ? "good" as const : "bad" as const;
  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-[3px] border border-[var(--rule)] bg-[var(--rule)] sm:grid-cols-3 lg:grid-cols-6">
      <Kpi label="Practice equity" source="practice" help="Real broker equity of the PRACTICE rehearsal account 5297175 — the sandbox the strategy is tested in with 1-share orders. NOT the competition money; the contest scoreboard lives on the Challenge tab." value={usd(practice?.total_asset ?? null, 0)} sub={practice ? `account ${practice.account_id ?? "5297175"} · broker snapshot` : "no practice snapshot"} tone={practice?.total_asset == null ? "muted" : "neutral"} />
      <Kpi label="Day P&L" source="practice" help="Today's profit/loss of the PRACTICE rehearsal book as a % of practice equity, shown against the daily-loss halt limit. NOT the competition account's P&L — the contest account is still flat, so this gauge tracks the rehearsal, not contest money." value={pct(day, 3)} sub={`halt at ${g.daily_halt_pct}%`} tone={pnlTone(day)} />
      <Kpi label="VETO book P&L" source="practice" help="Profit/loss of the VETO strategy book built from REAL 1-share fills on the PRACTICE account 5297175, marked to market with modelled fees. Rehearsal performance, not contest money." value={usd(c.books.veto.pnl)} sub={`${pct(c.books.veto.pct_on_notional, 3)} on notional`} tone={pnlTone(c.books.veto.pnl)} />
      <Kpi label="Portfolio heat" source="practice" help="Sum of open risk (size × distance to stop) across practice positions as a % of practice equity, vs the policy heat cap. A risk gauge on the rehearsal book — how much you could lose if every stop hit at once. Not the contest account." value={pct(heat, 2)} sub={`limit ${g.heat_max_pct}%`} tone={heat == null ? "muted" : heat >= g.heat_max_pct ? "bad" : heat >= 0.7 * g.heat_max_pct ? "warn" : "good"} />
      <Kpi label="Orders left" source="practice" help="Competition order cap (from policy) minus orders counted today on the PRACTICE rehearsal account. Headroom under the contest's order limit; the contest account itself has placed 0 orders so far." value={String(ordersLeft)} sub={`${g.orders_today} of ${g.orders_cap} used`} tone={ordersLeft <= 0 ? "bad" : ordersLeft < 20 ? "warn" : "neutral"} />
      <Kpi label="Gate" source="config" help="Whether automated trading is armed (policy trading_enabled) and whether the local runner heartbeat is fresh. OFF = no orders can be sent. A safety/config state, not a P&L number. ARMED shows red because live order flow is the risky state." value={g.trading_enabled ? "ARMED" : "OFF"} sub={runner ? `runner ${runner.status}${runnerLive ? "" : " · stale"}` : "no runner heartbeat"} tone={g.trading_enabled ? "bad" : "good"} />
    </div>
  );
}

const SECTIONS = [
  ["#guardrails", "Guardrails"], ["#curves", "P&L curves"], ["#decisions", "Decisions"],
  ["#usage", "Cloud usage"], ["#scorecards", "Scorecards"],
] as const;

export default async function Page({ searchParams }: { searchParams: Promise<{ rule?: string }> }) {
  const { rule } = await searchParams;
  const c = await loadCockpit();
  const g = c.guardrails;
  const p = c.policy;

  return (
    <main className="min-h-screen text-gray-900">
      <AppBar right={<LiveRefresh />} />
      <div className="mx-auto max-w-7xl space-y-4 p-4">
        <header className="flex flex-wrap items-end justify-between gap-3 border-b border-gray-300 pb-3">
          <div>
            <h1 className="font-display text-[30px] leading-none tracking-tight text-gray-900">Practice rehearsal</h1>
            <p className="smallcaps mt-2 text-gray-500">Rehearsal account 5297175 · 1-share fills · modelled counterfactuals · not contest money · policy {p?.version ?? "unknown"}</p>
          </div>
          <nav aria-label="Sections" className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-gray-500">
            {SECTIONS.map(([href, label], i) => (
              <a key={href} href={href} className="btn-tactile rounded-[3px] underline-offset-4 hover:text-gray-900 hover:underline">
                <span className="text-gray-400">{String(i + 1).padStart(2, "0")}</span> {label}
              </a>
            ))}
          </nav>
        </header>

        <Kpis c={c} />

        <HelpGate>
          <ProvenanceLegend note="This is the REHEARSAL view: practice account 5297175 fills, modelled counterfactual books, local-runner logs and cloud-ops metadata. None of it is contest money — the real challenge numbers live on the Challenge tab. Hover any title, badge, timestamp or number for what it measures." />
        </HelpGate>

        <Panel title="Local session runner (shadow / practice, zero credits)" stamp={c.stamps.session} id="session" source="local"
          help="Heartbeat of the LOCAL runner (scripts/run_session.py) in shadow or practice mode. It loops the strategy on this machine with zero cloud credits; shadow mode places no broker orders at all. Shows pid, mode, cycles, errors and last/next tick. This is NOT the cloud autopilot and NOT the contest account.">
          <SessionRunner c={c} />
        </Panel>

        <Panel title="Guardrails" stamp={c.stamps.practice} id="guardrails" source="config"
          help="The risk cage the desk trades inside: risk tier, per-trade risk, session window, flatten time, and order / position / heat / daily-loss limits. Limits come from policy (config); the live gauges (orders, largest position, heat, day P&L) are computed on the PRACTICE rehearsal equity because the contest account is still flat. 'scope' names which account the gauges use.">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <Chip tone={g.trading_enabled ? "bad" : "ok"}>trading_enabled: {String(g.trading_enabled)}</Chip>
            <Chip tone={g.competition_account === "PENDING_DISCOVERY" ? "warn" : "ok"}>competition account: {g.competition_account}</Chip>
            <span className="text-[11px] text-gray-500">risk tier is user-only</span>
          </div>
          <dl className="mb-4 grid grid-cols-1 gap-px overflow-hidden rounded-[3px] border border-[var(--rule)] bg-[var(--rule)] sm:grid-cols-2 xl:grid-cols-3">
            {([
              ["risk tier", `${g.risk_tier} · earn step ${g.earn_step != null ? `${g.earn_step}×` : "?"}`],
              ["risk / trade", g.risk_per_trade_pct ? `A ${g.risk_per_trade_pct.A}% · C ${g.risk_per_trade_pct.C}%` : "—"],
              ["session", `${g.session} · ${g.now_et} ET`],
              ["scope", g.account_scope],
              ["flatten", `${g.flatten_at} ET${g.minutes_to_flatten != null ? ` · in ${g.minutes_to_flatten} min` : ""}`],
              ["next phase", g.next_phase ?? "none today"],
              ["next event", g.next_event ?? "none listed"],
            ] as [string, string][]).map(([k, v]) => (
              <div key={k} className="bg-white px-3 py-2">
                <dt className="smallcaps text-gray-500">{GUARD_HELP[k] ? <Tip text={GUARD_HELP[k]}>{k}</Tip> : k}</dt>
                <dd className="mt-0.5 font-mono text-xs tabular-nums text-gray-900">{v}</dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-wrap gap-4">
            <Meter label="orders today" value={g.orders_today} limit={g.orders_cap} unit="" invert help="Orders counted today on the PRACTICE rehearsal account vs the competition order cap from policy. The contest account itself has placed 0 orders." />
            <Meter label="largest position (% equity)" value={g.largest_pct} limit={g.largest_limit_pct} note={`competition cap ${g.largest_cap_pct}%`} help="Largest single practice position as a % of practice equity, vs the policy single-position limit (contest cap noted). A concentration guard on the rehearsal book." />
            <Meter label="portfolio heat" value={g.heat_pct} limit={g.heat_max_pct} help="Total open risk across practice positions as a % of practice equity vs the heat cap — how much you would lose if every stop hit at once." />
            <Meter label="day P&L vs halt" value={g.daily_pnl_pct} limit={g.daily_halt_pct} help="Today's practice-book P&L as a % of equity vs the daily-loss halt threshold. Crossing it halts new entries for the day." />
          </div>
        </Panel>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="min-w-0 space-y-4 lg:col-span-2">
            <Panel title="P&L curves: VETO, agent-veto opportunities, shadow & SPY" stamp={c.stamps.curves} id="curves" source="modelled"
              help="Equity curves per trading day as % of each book's $100k start, built from LOCAL run logs (runs/<date>/marks.jsonl) on real price bars. VETO = practice rehearsal fills; agent-veto (dashed blue) = hypothetical ORB trades the AI gate vetoed; shadow = unfiltered proposals; SPY = buy-and-hold benchmark. Stops/exits modelled and fees excluded on the hypothetical books. Not a live cloud stream and not contest P&L.">
              <ScenarioCurves curves={c.curves} />
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                {c.attribution_live && !c.attributions.some((a) => a.date === c.attribution_live!.date && a.as_of_et === c.attribution_live!.as_of_et)
                  && <AttributionCard a={{ ...c.attribution_live, label: c.attribution_live.label ?? "LIVE (intraday)" }} />}
                {[...c.attributions].reverse().map((a) => <AttributionCard key={a.date} a={a} />)}
              </div>
            </Panel>

            <Panel title="Equity: VETO vs SPY vs shadow book (P&L % on notional)" stamp={c.stamps.marks} source="practice"
              help="Side-by-side P&L % on notional for three books: VETO (real 1-share fills on the PRACTICE account), SPY (modelled buy-and-hold of the same notional) and shadow (modelled unfiltered proposals). Only VETO has real broker fills, and those are rehearsal fills — not contest money. Bars centre on 0%; green right = gain, red left = loss.">
              <Comparison c={c} />
              <div className="mt-3 grid gap-3 md:grid-cols-3">
                <BookCard b={c.books.veto} help={SERIES_HELP.veto} />
                <BookCard b={c.books.spy} help={SERIES_HELP.baseline} />
                <BookCard b={c.books.shadow} help={SERIES_HELP.shadow} />
              </div>
            </Panel>

            <Panel title="Decision log" stamp={c.stamps.decisions} id="decisions" source="practice"
              help="Every gate decision logged from real-data runs: verdict (approve / veto / downsize), rule flags, size and prices. Synthetic / replay rows are excluded and counted separately. These are rehearsal / practice decisions on real market data — the contest account has not traded. Filter by rule via the chips or ?rule= in the URL.">
              <DecisionLog decisions={c.decisions} excludedSynthetic={c.decisions_excluded_synthetic} initialRule={rule ?? null} />
            </Panel>

            <ExceptionsPanel />

            <Panel title="Fleet (Qoder Cloud Agents)" stamp={c.stamps.fleet} source="cloud"
              help="The Qoder Cloud Agents fleet: agent templates, their models, run counts and credits, plus each schedule's trigger (manual vs cron) and last run status. Operational metadata about what the cloud desk runs and costs — not trading performance and not the broker account.">
              {!c.fleet || c.fleet.api !== "ok" ? (
                <Empty>QCA API {c.fleet?.api === "no_pat" ? "not configured on this server (no PAT in the server environment)" : "unreachable"}; showing the local cloud-run ledger only.</Empty>
              ) : null}
              {c.fleet && (
                <div className="mt-2 grid gap-3 md:grid-cols-2">
                  <div className="min-w-0 overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">template</th><th className="pb-1 font-medium">model</th><th className="pb-1 text-right font-medium">runs</th><th className="pb-1 text-right font-medium">credits</th></tr></thead>
                    <tbody>{c.fleet.templates.map((t) => (
                      <tr key={t.id} className="border-t border-gray-100 transition-colors hover:bg-gray-50"><td className="py-1">{t.name}</td><td className="py-1 font-mono">{String(t.model ?? "—")}</td>
                        <td className="py-1 text-right tabular-nums">{t.test_sessions}</td><td className="py-1 text-right font-mono tabular-nums">{num(t.credits)}</td></tr>))}</tbody>
                  </table>
                  </div>
                  <div className="min-w-0 overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">schedule</th><th className="pb-1 font-medium">trigger</th><th className="pb-1 font-medium">last run</th><th className="pb-1 text-right font-medium">credits</th></tr></thead>
                    <tbody>{c.fleet.schedules.map((s) => (
                      <tr key={s.id} className="border-t border-gray-100 transition-colors hover:bg-gray-50"><td className="py-1">{s.phase}</td>
                        <td className="py-1"><Chip tone={s.trigger === "manual" ? "ok" : s.trigger ? "bad" : "info"}>{s.trigger ?? "?"}</Chip></td>
                        <td className="py-1">{s.last_run ? `${s.last_run.status}` : "never"}</td><td className="py-1 text-right font-mono tabular-nums">{num(s.last_run?.credits)}</td></tr>))}</tbody>
                  </table>
                  </div>
                </div>
              )}
              <p className="mt-2 text-xs text-gray-500">Cloud credits spent (measured, usage.total_credits): <span className="font-mono tabular-nums text-gray-800">{num(c.cloud_runs.reduce((a, r) => a + (r.total_credits ?? 0), 0))}</span> across {c.cloud_runs.length} runs. Local runs: not measurable.</p>
            </Panel>

            <Panel title="Cloud usage: credits · models · phases" id="usage" source="cloud"
              help="Measured cloud spend: credits by model and by phase, the latest run per phase, and recent runs. Read from the QCA usage API after each run into runs/cloud/ledger.jsonl; models come from agents/payloads. The local runner costs 0 credits (no LLM in the loop). Cloud-ops metadata, not P&L.">
              <CloudUsage c={c} />
            </Panel>
          </div>

          <div className="min-w-0 space-y-4">
            <Panel title="Reconciliation (broker vs ledger)" stamp={c.stamps.reconcile} source="practice"
              help="Cross-check of broker positions vs the local order ledger on the PRACTICE account 5297175: per-symbol quantities, open orders, resting/polled stops, last verified fill, and any mismatch (a mismatch holds new entries). The practice equity/cash block at the bottom is the real practice broker snapshot. NOT the contest account.">
              <div className="mb-2 flex flex-wrap gap-2">
                <Tip text="CLEAN = broker and ledger agree. NO_DATA = nothing to compare yet. Any other status = mismatch; new entries are held until resolved."><Chip tone={c.reconciliation.status === "CLEAN" ? "ok" : c.reconciliation.status === "NO_DATA" ? "info" : "bad"}>{c.reconciliation.status}</Chip></Tip>
                {c.reconciliation.hold_new_entries && <Chip tone="bad">new entries held</Chip>}
                <Chip tone="info">account {c.reconciliation.account_id ?? "—"}</Chip>
              </div>
              <table className="w-full font-mono text-xs tabular-nums">
                <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">sym</th><th className="pb-1 text-right font-medium">broker</th><th className="pb-1 text-right font-medium">ledger</th></tr></thead>
                <tbody>{Array.from(new Set([...Object.keys(c.reconciliation.broker), ...Object.keys(c.reconciliation.ledger)])).map((s) => (
                  <tr key={s} className="border-t border-gray-100"><td className="py-0.5">{s}</td><td className="py-0.5 text-right">{String((c.reconciliation.broker as Record<string, number>)[s] ?? 0)}</td>
                    <td className="py-0.5 text-right">{String((c.reconciliation.ledger as Record<string, number>)[s] ?? 0)}</td></tr>))}</tbody>
              </table>
              <div className="mt-2 space-y-1 text-xs leading-relaxed text-gray-600">
                <div>open orders: {c.reconciliation.open_orders.length === 0 ? "none" : c.reconciliation.open_orders.map((o) => `${o.side} ${o.qty} ${o.code} (${o.status})`).join(", ")}</div>
                <div>stops: {c.reconciliation.stops.length === 0 ? "none" : c.reconciliation.stops.map((s) => `${s.symbol} @ ${num(s.stop)} — ${s.kind}`).join(", ")}</div>
                <div>last verified fill: {c.reconciliation.last_verified_fill ? `${c.reconciliation.last_verified_fill.code} ${c.reconciliation.last_verified_fill.qty} @ ${num(c.reconciliation.last_verified_fill.price)} (${c.reconciliation.last_verified_fill.key})` : "none"}</div>
                {c.reconciliation.mismatches.length > 0 && (
                  <div>
                    <span className="font-medium text-red-600">mismatches:</span>
                    <ul className="mt-1 space-y-1">
                      {c.reconciliation.mismatches.map((m: Record<string, unknown>, i: number) => (
                        <li key={i} className="rounded-md bg-red-50 px-2 py-1 text-red-700">
                          {Object.entries(m).map(([k, v]) => `${k}: ${typeof v === "object" && v !== null ? JSON.stringify(v) : String(v)}`).join(" · ")}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
              {c.reconciliation.practice_snapshot && (
                <div className="mt-2 border-t border-gray-100 pt-2 text-xs">
                  <div className="flex justify-between"><Tip text="Real broker equity of the PRACTICE rehearsal account 5297175 (not the contest). Used as the equity base for the guardrail gauges."><span className="text-gray-500">practice equity (broker)</span></Tip><span className="font-mono tabular-nums">{usd(c.reconciliation.practice_snapshot.total_asset)}</span></div>
                  <div className="flex justify-between"><Tip text="Uninvested cash in the practice rehearsal account."><span className="text-gray-500">cash</span></Tip><span className="font-mono tabular-nums">{usd(c.reconciliation.practice_snapshot.cash_balance)}</span></div>
                  <div className="mt-1"><AsOf s={c.stamps.practice} /></div>
                </div>
              )}
            </Panel>

            <Panel title="Friction" stamp={c.stamps.orders} source="practice"
              help="Execution quality of REAL practice fills: the price the decision intended vs the price actually filled, slippage in basis points (positive = worse than decision), partial fills, plus modelled fees and the count of rejected/failed orders. Rehearsal execution on account 5297175 — not contest fills.">
              {c.friction.fills.length === 0 ? <Empty>No real fills yet.</Empty> : (
                <table className="w-full font-mono text-xs tabular-nums">
                  <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">fill</th><th className="pb-1 text-right font-medium">decision</th><th className="pb-1 text-right font-medium">fill</th><th className="pb-1 text-right font-medium"><Tip text="Slippage in basis points (1 bp = 0.01%). Positive = filled worse than the decision price; negative = filled better. Measures execution cost.">slip bps</Tip></th></tr></thead>
                  <tbody>{c.friction.fills.map((f) => (
                    <tr key={f.key} className="border-t border-gray-100"><td className="py-0.5">{f.side} {f.filled}/{f.qty} {f.code}{f.partial ? " (partial)" : ""}</td><td className="py-0.5 text-right">{num(f.decision_price)}</td>
                      <td className="py-0.5 text-right">{num(f.fill)}</td><td className="py-0.5 text-right">{num(f.slippage_bps, 1)}</td></tr>))}</tbody>
                </table>
              )}
              <p className="mt-2 text-xs leading-relaxed text-gray-500">modelled fees {usd(c.friction.fees_paid_model)} · rejected/failed orders {c.friction.rejected} · positive slippage = worse than decision price</p>
            </Panel>

            <Panel title="Statistics" stamp={c.stamps.decisions} source="practice"
              help="Counts over real-data decision logs and practice fills: decisions logged, vetoes/holds, real fills, closed trading days. Sharpe and win rate stay n/a until enough closed trades exist (Sharpe needs ≥2 closed days; win rate needs closed trades). Rehearsal statistics, not contest results."><Stats c={c} /></Panel>

            <Panel title="Scorecards (judges vs realised outcomes)" stamp={c.stamps.scorecards} id="scorecards" source="modelled"
              help="Post-mortem rebuild (scripts/veto/scorecard.py) comparing each judge's score/confidence against realised outcomes: mean R and win rate by score, rank correlation, Brier confidence, red-team killed-vs-kept shadow P&L, gate rule flags and execution quality. Every metric shows n; n below the minimum is never treated as a finding. Modelled / rehearsal analytics, not contest P&L.">
              <Scorecards c={c} />
            </Panel>

            <Panel title={`Policy ${p?.version ?? ""} (read-only)`} stamp={c.stamps.policy} source="config"
              help="Read-only snapshot of config/policy.yaml: autonomy stage, paper-only flag, stop-order support, sleeve weights, hard limits and the recent changelog. The rulebook the desk obeys. Stage and risk-tier changes are user-only. Config, not performance.">
              {!p ? <Empty>state/policy_snapshot.json missing — run scripts/marks.py.</Empty> : (
                <div className="space-y-2 text-xs">
                  <div className="flex flex-wrap gap-1.5">
                    <Chip tone="info">autonomy stage {p.autonomy_stage}</Chip>
                    <Chip tone={p.paper_only ? "ok" : "bad"}>paper_only {String(p.paper_only)}</Chip>
                    <Chip tone="warn">stop orders: {p.stop_orders_supported ? "resting" : "not supported → polled"}</Chip>
                  </div>
                  <table className="w-full">
                    <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">sleeve</th><th className="pb-1 text-right font-medium">weight</th></tr></thead>
                    <tbody>{Object.entries(p.sleeves ?? {}).map(([k, s]: [string, any]) => (
                      <tr key={k} className="border-t border-gray-100"><td className="py-0.5">{k} · {s.name}</td><td className="py-0.5 text-right font-mono tabular-nums">{num(s.weight, 1)}</td></tr>))}</tbody>
                  </table>
                  <div className="leading-relaxed text-gray-500">limits: single ≤ {p.limits?.single_notional_absolute_pct}% · heat ≤ {p.limits?.portfolio_heat_max_pct}% · halt {p.limits?.daily_loss_halt_pct}% · flatten {p.limits?.daily_loss_flatten_pct}% · orders ≤ {p.limits?.orders_competition_cap}</div>
                  {(p.changelog ?? []).slice(-2).map((ch: any) => (<p key={ch.version} className="leading-relaxed text-gray-500"><b className="text-gray-700">{ch.version}</b> ({ch.date}): {ch.change}</p>))}
                  <Link href="/playbook" className="inline-block font-medium text-blue-700 underline decoration-blue-300 underline-offset-2 transition-colors hover:text-blue-900">full policy and setups →</Link>
                </div>
              )}
            </Panel>
          </div>
        </div>
      </div>
    </main>
  );
}