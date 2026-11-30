import { loadChallenge, type Challenge } from "@/lib/challenge";
import { AsOf, Chip, Empty, Kpi, Meter, Panel, ProvenanceLegend, num, pct, usd } from "@/components/ui";
import { Tip } from "@/components/tip";
import { HelpGate } from "@/components/help";
import { EquityChart } from "@/components/equity-chart";
import { ScenarioCurves } from "@/components/scenario-curves";
import { AppBar } from "@/components/header";
import { LiveRefresh } from "@/components/live-refresh";
import Link from "next/link";

export const dynamic = "force-dynamic";

const et = (ts: string | number) => new Date(ts).toLocaleString("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });

function Kpis({ c }: { c: Challenge }) {
  const g = c.guardrails;
  const comp = c.comp;
  const p = c.cockpit.policy;
  const lastTick = c.cloud.ticks[0] ?? null;
  const pnlTone = (v: number | null) => v == null ? "muted" as const : v >= 0 ? "good" as const : "bad" as const;
  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-[3px] border border-[var(--rule)] bg-[var(--rule)] sm:grid-cols-3 lg:grid-cols-6">
      <Kpi label="Equity" source="challenge" help="Total value of the REAL competition account (cash + positions) as reported by the Moomoo broker. The contest scoreboard. Refreshed from the cloud autopilot's own broker reads every ~5 min while it ticks." value={usd(comp?.equity ?? null, 0)} sub={comp ? `account ${comp.account_id} · ${comp.live ? "live feed" : "snapshot"}` : "no broker snapshot"} tone={comp?.equity == null ? "muted" : "neutral"} />
      <Kpi label="Day P&L" source="challenge" help="Change in competition equity since the first observed broker poll of today (New York date), as a % of that base. Real contest P&L — not the rehearsal book. With no trades yet it reads 0.000%." value={pct(c.dayPnl, 3)} sub={c.dayBase != null ? `vs ${usd(c.dayBase, 0)} first poll today` : "no poll today yet"} tone={pnlTone(c.dayPnl)} />
      <Kpi label="Unrealized P&L" source="challenge" help="Broker-reported unrealized profit/loss on open competition positions. — when flat or not reported by the broker." value={usd(comp?.unrealized ?? null)} sub={comp && comp.positions.length === 0 ? "flat — no open positions" : `${comp?.positions.length ?? 0} open positions`} tone={pnlTone(comp?.unrealized ?? null)} />
      <Kpi label="Orders left" source="challenge" help="Competition order cap from policy minus orders the competition account actually placed today (broker history). Real contest headroom." value={String(Math.max(0, g.orders_cap - g.orders_today))} sub={`${g.orders_today} of ${g.orders_cap} used today`} tone={g.orders_cap - g.orders_today <= 0 ? "bad" : g.orders_cap - g.orders_today < 20 ? "warn" : "neutral"} />
      <Kpi label="Largest position" source="challenge" help="Largest single competition position as a % of competition equity, vs the policy single-position limit. 0% while flat." value={pct(g.largest_pct, 2)} sub={`limit ${g.largest_limit_pct}%`} tone={g.largest_pct == null ? "muted" : g.largest_pct >= g.largest_limit_pct ? "bad" : "good"} />
      <Kpi label="Gate" source="config" help="The live cloud policy (config/policy.yaml): stage 2 auto-submits gate-clean orders to the competition account. ARMED means the cloud desk may trade; the sub-line shows the last autopilot tick. Tick status is not fill evidence; broker order history confirms actual execution." value={p?.trading_enabled ? "ARMED" : "OFF"} sub={lastTick ? `last tick ${lastTick.status ?? "?"} · ${lastTick.ts ? et(lastTick.ts).slice(-5) : "—"}` : "no tick history"} tone={p?.trading_enabled ? "bad" : "good"} />
    </div>
  );
}

function AccountPanel({ c }: { c: Challenge }) {
  const comp = c.comp;
  return (
    <Panel title="Competition account (broker)" stamp={c.stamps.competition} id="account" source="challenge"
      help="Everything here is the REAL competition account as reported by the Moomoo broker: funds, open positions and today's order history. 'live feed' = sha256-sealed bundle polled from the cloud autopilot's broker reads; 'snapshot' = last on-demand cloud fetch. No rehearsal or modelled numbers in this panel.">
      {!comp ? (
        <Empty>No broker snapshot yet. Refresh via a read-only cloud snapshot session.</Empty>
      ) : (
        <div className="space-y-3 text-xs">
          <div className="flex flex-wrap gap-2">
            <Chip tone="ok">{comp.account_id}</Chip>
            <Chip tone={comp.live ? "ok" : "info"}>{comp.live ? "live feed" : "snapshot"}</Chip>
            {comp.title && <Chip tone="info">{comp.title}</Chip>}
          </div>
          <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-[3px] border border-[var(--rule)] bg-[var(--rule)] sm:grid-cols-3">
            {([
              ["equity", usd(comp.equity), "Cash + market value of positions. The contest scoreboard."],
              ["cash", usd(comp.cash), "Uninvested cash in the competition account."],
              ["market value", usd(comp.market_value), "Current value of open positions. $0 = flat."],
              ["unrealized P&L", usd(comp.unrealized), "Broker unrealized profit/loss on open positions."],
              ["orders today", String(comp.orders_today ?? 0), "Orders placed today on the competition account (broker history, NY date)."],
              ["positions", String(comp.positions.length), "Number of open positions. 0 = flat."],
            ] as [string, string, string][]).map(([k, v, h]) => (
              <div key={k} className="bg-white px-3 py-2">
                <dt className="smallcaps text-gray-500"><Tip text={h}>{k}</Tip></dt>
                <dd className="mt-0.5 font-mono text-sm tabular-nums text-gray-900">{v}</dd>
              </div>
            ))}
          </dl>
          <div>
            <div className="smallcaps mb-1 text-gray-500"><Tip text="Open competition positions with quantity, average cost, market value and unrealized P&L as reported by the broker. Empty table = flat.">open positions</Tip></div>
            {c.positions.length === 0 ? <p className="text-gray-500">flat — no open positions</p> : (
              <table className="w-full font-mono text-xs tabular-nums">
                <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">sym</th><th className="pb-1 text-right font-medium">qty</th><th className="pb-1 text-right font-medium">cost</th><th className="pb-1 text-right font-medium">mkt val</th><th className="pb-1 text-right font-medium">unreal.</th></tr></thead>
                <tbody>{c.positions.map((p) => (
                  <tr key={p.symbol} className="border-t border-gray-100"><td className="py-0.5">{p.symbol}</td><td className="py-0.5 text-right">{num(p.qty, p.qty % 1 ? 3 : 0)}</td><td className="py-0.5 text-right">{num(p.cost)}</td><td className="py-0.5 text-right">{usd(p.mv)}</td><td className={`py-0.5 text-right ${p.unreal == null ? "" : p.unreal >= 0 ? "text-emerald-700" : "text-red-600"}`}>{usd(p.unreal)}</td></tr>))}</tbody>
              </table>
            )}
          </div>
          <div>
            <div className="smallcaps mb-1 text-gray-500"><Tip text="Every order the competition account placed today (New York date), from broker order history: side, quantity, filled quantity, limit price, average fill and status. Empty = no contest orders today.">today&apos;s orders (broker)</Tip></div>
            {c.ordersToday.length === 0 ? <p className="text-gray-500">no orders today</p> : (
              <div className="min-w-0 overflow-x-auto">
                <table className="w-full font-mono text-xs tabular-nums">
                  <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">time ET</th><th className="pb-1 font-medium">side</th><th className="pb-1 text-right font-medium">qty</th><th className="pb-1 text-right font-medium">filled</th><th className="pb-1 font-medium">sym</th><th className="pb-1 text-right font-medium">price</th><th className="pb-1 text-right font-medium">avg fill</th><th className="pb-1 font-medium">status</th></tr></thead>
                  <tbody>{c.ordersToday.map((o, i) => (
                    <tr key={i} className="border-t border-gray-100"><td className="whitespace-nowrap py-0.5">{et(o.ts * 1000).slice(-5)}</td><td className="py-0.5">{String(o.side ?? "—")}</td><td className="py-0.5 text-right">{num(o.qty, 0)}</td><td className="py-0.5 text-right">{num(o.filled, 0)}</td><td className="py-0.5">{o.code}</td><td className="py-0.5 text-right">{num(o.price)}</td><td className="py-0.5 text-right">{num(o.avg_fill)}</td><td className="py-0.5">{String(o.status ?? "—")}</td></tr>))}</tbody>
                </table>
              </div>
            )}
          </div>
          <p className="leading-relaxed text-gray-500">{comp.source ?? "broker snapshot"}{comp.live ? "" : " · on-demand refresh, not a live feed."}</p>
        </div>
      )}
    </Panel>
  );
}

function DeskPanel({ c }: { c: Challenge }) {
  const s = c.cloud.schedule;
  const failed = c.cloud.ticks.filter((t) => t.status && t.status !== "completed" && t.status !== "running");
  return (
    <Panel title="Cloud desk (autopilot ticks)" stamp={c.stamps.ticks} id="desk" source="cloud"
      help="The cloud autopilot is what actually trades the competition account. This panel shows its schedule and the last 10 tick outcomes straight from the QCA API. A timeout can mark a tick failed while background execution continues. Broker order history, not tick status, confirms actual trades. Credits are measured cloud spend.">
      {!s && c.cloud.api !== "ok" ? (
        <Empty>QCA API {c.cloud.api === "no_pat" ? "not configured on this server" : "unreachable"} — tick history unavailable.</Empty>
      ) : (
        <div className="space-y-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <Chip tone={s?.trigger === "cron" ? "warn" : "ok"}>{s?.trigger ?? "?"}</Chip>
            <Chip tone="info">{s?.phase ?? "autopilot"}</Chip>
            <span className="text-gray-500">cloud credits spent: <span className="font-mono tabular-nums text-gray-800">{num(c.cloud.credits)}</span></span>
          </div>
          {c.cloud.ticks.length === 0 ? <p className="text-gray-500">no tick history returned</p> : (
            <table className="w-full font-mono text-xs tabular-nums">
              <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">tick (ET)</th><th className="pb-1 font-medium">status</th><th className="pb-1 font-medium">error</th></tr></thead>
              <tbody>{c.cloud.ticks.map((t, i) => (
                <tr key={i} className="border-t border-gray-100 align-top">
                  <td className="whitespace-nowrap py-0.5">{t.ts ? et(t.ts) : "—"}</td>
                  <td className="py-0.5"><Chip tone={t.status === "completed" ? "ok" : t.status === "running" ? "info" : "bad"}>{t.status ?? "?"}</Chip></td>
                  <td className="py-0.5 text-gray-500">{t.error ? String(t.error).slice(0, 90) : ""}</td>
                </tr>))}</tbody>
            </table>
          )}
          {failed.length > 0 && (
            <p className="rounded border border-slate-300 bg-slate-100 p-2 leading-relaxed text-slate-700">
              {failed.length} of the last {c.cloud.ticks.length} ticks did not complete. A failed tick does not prove that no orders were placed: background execution may continue. Broker history confirms actual fills. Busy-session CAS errors mean the previous tick was still running when the next one fired.
            </p>
          )}
        </div>
      )}
    </Panel>
  );
}

function SpendPanel({ c }: { c: Challenge }) {
  const u = c.cockpit.usage;
  return (
    <Panel title="Cloud spend: credits · tokens · activity" stamp={c.cockpit.stamps.fleet} id="spend" source="cloud"
      help="What running the cloud desk costs, measured after each run from the QCA usage API (runs/cloud/ledger.jsonl). Credits split into model credits (LLM inference) and sandbox runtime credits (the cloud machine). Tokens: the QCA API does not expose raw token counts — verified at session.usage and span.model_request_end — so events and tool calls per run are shown as honest activity proxies instead. Never a guessed number.">
      <div className="space-y-3 text-xs">
        <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-[3px] border border-[var(--rule)] bg-[var(--rule)] sm:grid-cols-4">
          {([
            ["total credits", num(u.totals.credits), "All measured cloud spend: model + sandbox runtime credits, summed over every cloud run in the ledger."],
            ["model credits", num(u.totals.model_credits), "Credits billed for LLM inference (the agents' model calls)."],
            ["sandbox credits", num(u.totals.sandbox_credits), "Credits billed for cloud sandbox runtime (the machine the agents run on)."],
            ["cloud runs", String(u.totals.runs), "Number of cloud runs in the ledger. The local runner costs 0 credits — no LLM in its loop."],
          ] as [string, string, string][]).map(([k, v, h]) => (
            <div key={k} className="bg-white px-3 py-2">
              <dt className="smallcaps text-gray-500"><Tip text={h}>{k}</Tip></dt>
              <dd className="mt-0.5 font-mono text-sm tabular-nums text-gray-900">{v}</dd>
            </div>
          ))}
        </dl>
        <p className="rounded border border-slate-300 bg-slate-100 p-2 leading-relaxed text-slate-700">
          <b className="text-slate-800">Tokens: not exposed by the QCA API.</b> {u.tokens_note}
        </p>
        <div className="min-w-0 overflow-x-auto">
          <table className="w-full">
            <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">model</th><th className="pb-1 font-medium">agents</th><th className="pb-1 text-right font-medium">runs</th><th className="pb-1 text-right font-medium">credits</th><th className="pb-1 text-right font-medium">model / sandbox</th></tr></thead>
            <tbody>{u.by_model.map((m) => (
              <tr key={m.model} className="border-t border-gray-100 align-top transition-colors hover:bg-gray-50">
                <td className="py-1 font-mono">{m.model}</td>
                <td className="py-1 text-gray-500">{m.agents.map((a) => a.replace(/^veto-/, "")).join(", ")}</td>
                <td className="py-1 text-right tabular-nums">{m.runs}</td>
                <td className="py-1 text-right font-mono tabular-nums">{num(m.credits)}</td>
                <td className="py-1 text-right font-mono tabular-nums text-gray-500">{num(m.model_credits)} / {num(m.sandbox_credits)}</td>
              </tr>))}</tbody>
          </table>
        </div>
        <div>
          <div className="smallcaps mb-1 text-gray-500"><Tip text="The most recent cloud runs with measured credits and activity proxies: events = agent event-stream entries, tools = tool calls the agent made. Both come from the run record; — means the run did not report them (e.g. a failed cron tick).">recent runs · credits &amp; activity</Tip></div>
          <div className="min-w-0 overflow-x-auto">
            <table className="w-full font-mono text-xs tabular-nums">
              <thead className="text-left text-gray-500"><tr><th className="pb-1 font-medium">time (ET)</th><th className="pb-1 font-medium">label</th><th className="pb-1 font-medium"><Tip text="completed / idle = the run finished normally (idle means the session is parked for reuse). failed = the run errored and placed no orders.">status</Tip></th><th className="pb-1 text-right font-medium">credits</th><th className="pb-1 text-right font-medium"><Tip text="Agent event-stream entries for this run — an activity proxy, not tokens.">events</Tip></th><th className="pb-1 text-right font-medium"><Tip text="Tool calls the agent made in this run — an activity proxy, not tokens.">tools</Tip></th></tr></thead>
              <tbody>{u.recent.map((r, i) => (
                <tr key={i} className="border-t border-gray-100 transition-colors hover:bg-gray-50">
                  <td className="whitespace-nowrap py-0.5">{et(r.ts)}</td><td className="py-0.5">{r.label ?? "—"}</td>
                  <td className="py-0.5"><Chip tone={r.status === "completed" || r.status === "idle" ? "ok" : r.status === "running" ? "info" : r.status === "failed" ? "bad" : "warn"}>{r.status ?? "?"}</Chip></td>
                  <td className="py-0.5 text-right">{num(r.credits)}</td>
                  <td className="py-0.5 text-right text-gray-500">{r.events == null ? "—" : num(r.events, 0)}</td>
                  <td className="py-0.5 text-right text-gray-500">{r.tools == null ? "—" : num(r.tools, 0)}</td>
                </tr>))}</tbody>
            </table>
          </div>
        </div>
        <p className="text-[11px] leading-relaxed text-gray-500">Source: runs/cloud/ledger.jsonl (usage read from GET /sessions/{"{id}"} after each run); models from agents/payloads. Failed ticks report no usage — their credits show —, never estimated.</p>
      </div>
    </Panel>
  );
}

const SECTIONS = [
  ["#account", "Account"], ["#equity", "Equity curve"], ["#scenarios", "Scenarios"], ["#guardrails", "Guardrails"],
  ["#desk", "Cloud desk"], ["#spend", "Cloud spend"], ["#policy", "Policy"],
] as const;

export default async function Page() {
  const c = await loadChallenge();
  const g = c.guardrails;
  const p = c.cockpit.policy;
  const cg = c.cockpit.guardrails;
  const w = c.window;

  return (
    <main className="min-h-screen text-gray-900">
      <AppBar right={<LiveRefresh />} />
      <div className="mx-auto max-w-7xl space-y-4 p-4">
        <header className="flex flex-wrap items-end justify-between gap-3 border-b border-gray-300 pb-3">
          <div>
            <h1 className="font-display text-[30px] leading-none tracking-tight text-gray-900">VETO cockpit</h1>
            <p className="smallcaps mt-2 text-gray-500">Challenge account {p?.accounts?.competition_id ?? "—"} · real broker numbers · Moomoo MCP · paper · policy {p?.version ?? "unknown"}</p>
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
          <ProvenanceLegend note="This cockpit reads the real challenge: competition account 5830147 broker numbers, the live cloud desk that trades it, and the policy it obeys. The scenario curves are labelled modelled counterfactuals — never contest P&L. Rehearsal fills and local-runner logs live on the Practice tab. Hover any title, badge, timestamp or number for what it measures." />
        </HelpGate>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="min-w-0 space-y-4 lg:col-span-2">
            <AccountPanel c={c} />

            <Panel title="Equity curve (observed broker polls)" stamp={c.stamps.history} id="equity" source="challenge"
              help="The competition account's equity over time, one observed point per broker poll (~5 min while the autopilot ticks). Dashed line = first observed equity; the end label shows the change since then. History begins 2026-11-19 — earlier equity was never recorded, so nothing is backfilled or modelled.">
              <EquityChart points={c.history} />
              <p className="mt-2 text-[11px] leading-relaxed text-gray-500">
                {c.history.length} observed point{c.history.length === 1 ? "" : "s"} · first {c.history[0] ? et(c.history[0].ts) : "—"} ET · latest {c.history.at(-1) ? et(c.history.at(-1)!.ts) : "—"} ET. One point per poll; gaps mean no completed tick, not a modelled flat line.
              </p>
            </Panel>

            <Panel title="Scenario equity curves (what each path would have made)" stamp={c.cockpit.stamps.curves} id="scenarios" source="modelled"
              help="Counterfactual equity curves for every scenario the desk tracks, per trading day, as % of each book's $100k start: VETO (real rehearsal fills), agent-vetoed ORB opportunities (what you would have made without the AI gate), the unfiltered shadow book, and SPY buy-and-hold. Built from LOCAL run logs on real price bars — modelled, not contest P&L. Toggle any scenario on/off with its chip, or all at once with All.">
              <ScenarioCurves curves={c.cockpit.curves} />
            </Panel>

            <Panel title="Guardrails (competition)" stamp={c.stamps.competition} id="guardrails" source="challenge"
              help="The risk cage applied to the COMPETITION account: order cap, single-position limit, heat cap and daily-loss halt from policy, with live gauges computed on real competition equity, positions and orders. Heat shows — because resting stops are managed by the cloud desk and are not reported in the local broker bundle.">
              <div className="mb-3 flex flex-wrap items-center gap-2">
                <Chip tone={p?.trading_enabled ? "bad" : "ok"}>trading_enabled: {String(p?.trading_enabled)}</Chip>
                <Chip tone="ok">scope: {g.scope}</Chip>
                <span className="text-[11px] text-gray-500">risk tier is user-only</span>
              </div>
              <dl className="mb-4 grid grid-cols-1 gap-px overflow-hidden rounded-[3px] border border-[var(--rule)] bg-[var(--rule)] sm:grid-cols-2 xl:grid-cols-3">
                {([
                  ["risk tier", `${p?.risk_tier ?? "—"} · earn step ${p?.earn_step != null ? `${p.earn_step}×` : "?"}`, "Active risk tier and earn-step multiplier from the live policy. Gates sleeve size; user-only to change."],
                  ["session", `${cg.session} · ${cg.now_et} ET`, "Part of the trading day and current New York time. Sleeves only arm in their allowed sessions."],
                  ["flatten", `${cg.flatten_at} ET${cg.minutes_to_flatten != null ? ` · in ${cg.minutes_to_flatten} min` : ""}`, "New York time by which intraday positions must be closed."],
                  ["next phase", cg.next_phase ?? "none today", "Next scheduled strategy phase today."],
                ] as [string, string, string][]).map(([k, v, h]) => (
                  <div key={k} className="bg-white px-3 py-2">
                    <dt className="smallcaps text-gray-500"><Tip text={h}>{k}</Tip></dt>
                    <dd className="mt-0.5 font-mono text-xs tabular-nums text-gray-900">{v}</dd>
                  </div>
                ))}
              </dl>
              <div className="flex flex-wrap gap-4">
                <Meter label="orders today" value={g.orders_today} limit={g.orders_cap} unit="" invert help="Orders the competition account placed today vs the policy competition cap. Real broker order history." />
                <Meter label="largest position (% equity)" value={g.largest_pct} limit={g.largest_limit_pct} note={`competition cap ${g.largest_cap_pct}%`} help="Largest competition position as a % of competition equity vs the single-position limit." />
                <Meter label="portfolio heat" value={g.heat_pct} limit={g.heat_max_pct} note="stops cloud-managed; not in local bundle" help="Open risk across competition positions vs the heat cap. Shows — because stop levels are held by the cloud desk and are not part of the local broker bundle; nothing is guessed." />
                <Meter label="day P&L vs halt" value={g.daily_pnl_pct} limit={g.daily_halt_pct} help="Competition equity change since today's first observed poll vs the daily-loss halt threshold. Crossing it halts new entries." />
              </div>
            </Panel>

            <DeskPanel c={c} />

            <SpendPanel c={c} />
          </div>

          <div className="min-w-0 space-y-4">
            <Panel title="Competition window" stamp={c.stamps.policy} source="config"
              help="The contest calendar from config/calendar.yaml: trading window, remaining sessions (weekends and holidays excluded, half days counted), and the intraday flatten times the desk must obey. Config, not performance.">
              {!w.competition_window ? <Empty>calendar missing from policy snapshot.</Empty> : (
                <div className="space-y-1 text-xs">
                  <div className="flex justify-between"><Tip text="First and last trading date of the competition (inclusive), from config/calendar.yaml."><span className="text-gray-500">window</span></Tip><span className="font-mono tabular-nums">{w.competition_window.trading_start} → {w.competition_window.trading_end}</span></div>
                  <div className="flex justify-between"><Tip text="Trading sessions from today through the last trading date, excluding weekends and listed holidays; half days count as sessions."><span className="text-gray-500">sessions left</span></Tip><span className="font-mono tabular-nums">{w.sessions_left ?? "—"}</span></div>
                  <div className="flex justify-between"><Tip text="Contest submission deadline in Singapore time (UTC+8). The number you submit is the competition equity at window close."><span className="text-gray-500">submission</span></Tip><span className="font-mono tabular-nums">{String(w.competition_window.submission_deadline_sgt ?? "—").slice(0, 16).replace("T", " ")}</span></div>
                  <div className="pt-1">
                    <div className="smallcaps mb-1 text-gray-500"><Tip text="New York flatten deadlines per sleeve / group from the calendar. Intraday sleeves must be flat by these times; swing sleeves force-flat earlier on the listed date.">flatten deadlines ET</Tip></div>
                    <ul className="space-y-0.5 font-mono text-[11px] tabular-nums text-gray-700">
                      {Object.entries(w.flatten_times_et ?? {}).map(([k, v]) => (
                        <li key={k} className="flex justify-between gap-2"><span className="text-gray-500">{k}</span><span>{String(v).slice(0, 16).replace("T", " ")}</span></li>
                      ))}
                    </ul>
                  </div>
                  <div className="pt-1">
                    <div className="smallcaps mb-1 text-gray-500"><Tip text="Listed half-day sessions: early close, no new entries after the listed time, flat by the listed time.">half days</Tip></div>
                    {(w.half_days ?? []).length === 0 ? <p className="text-gray-500">none</p> : (
                      <ul className="space-y-0.5 font-mono text-[11px] tabular-nums text-gray-700">
                        {(w.half_days ?? []).map((d: any) => (
                          <li key={d.date} className="flex justify-between gap-2"><span className="text-gray-500">{d.date}</span><span>close {d.regular_close_et} · flat {d.flat_by_et}</span></li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}
            </Panel>

            <Panel title={`Policy ${p?.version ?? ""} (read-only)`} stamp={c.stamps.policy} id="policy" source="config"
              help="Read-only snapshot of the live config/policy.yaml the cloud gate obeys: autonomy stage, paper-only flag, stop-order support, sleeve weights, hard limits and recent changelog. Stage and risk-tier changes are user-only. Config, not performance.">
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

            <Panel title="Where the rehearsal lives" source="practice"
              help="Pointer, not data: the practice rehearsal account 5297175, its 1-share fills, modelled counterfactual books, scorecards and local-runner logs are all on the Practice tab, kept separate so contest numbers are never mixed with rehearsal numbers.">
              <p className="text-xs leading-relaxed text-gray-600">
                Practice fills, shadow / SPY counterfactuals, friction, scorecards and the local runner are on the{" "}
                <Link href="/practice" className="font-medium text-blue-700 underline decoration-blue-300 underline-offset-2 hover:text-blue-900">Practice tab</Link>.
                Nothing on this page mixes rehearsal fills into contest P&amp;L; the scenario curves are labelled modelled counterfactuals.
              </p>
            </Panel>
          </div>
        </div>
      </div>
    </main>
  );
}