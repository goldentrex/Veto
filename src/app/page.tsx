import Link from "next/link";
import { loadCockpit, type Book, type Cockpit } from "@/lib/cockpit";
import { AsOf, Chip, Empty, Meter, Nav, PaperBadge, Panel, num, pct, usd } from "@/components/ui";

export const dynamic = "force-dynamic";

function BookCard({ b }: { b: Book | null }) {
  if (!b) return <Empty>SPY benchmark needs a real VETO fill and a real SPY mark; none yet.</Empty>;
  return (
    <div className="rounded-lg border border-gray-200 p-3">
      <div className="flex items-baseline justify-between">
        <span className="text-xs font-semibold text-gray-800">{b.label}</span>
        <span className={`font-mono text-sm ${b.pnl == null ? "text-gray-400" : b.pnl >= 0 ? "text-emerald-700" : "text-red-600"}`}>{usd(b.pnl)}</span>
      </div>
      <div className="mt-1 text-[11px] text-gray-500">
        notional {usd(b.notional)} · {pct(b.pct_on_notional, 3)} on notional · realised {usd(b.realized)} · unrealised {usd(b.unrealized)} · fees {usd(b.fees)}
      </div>
      {b.rows.length > 0 ? (
        <table className="mt-2 w-full text-[11px] font-mono">
          <thead className="text-gray-400"><tr><th className="text-left">sym</th><th className="text-right">qty</th><th className="text-right">avg</th><th className="text-right">mark</th><th className="text-right">P&L</th></tr></thead>
          <tbody>{b.rows.map((r) => (
            <tr key={r.symbol}><td>{r.symbol}</td><td className="text-right">{num(r.qty, r.qty % 1 ? 3 : 0)}</td><td className="text-right">{num(r.avg)}</td>
              <td className="text-right">{num(r.mark)}</td><td className="text-right">{usd(r.pnl)}</td></tr>))}</tbody>
        </table>
      ) : <p className="mt-2 text-[11px] text-gray-400">No real fills in this book.</p>}
      <p className="mt-2 text-[10px] text-gray-400">{b.note}</p>
    </div>
  );
}

function Comparison({ c }: { c: Cockpit }) {
  const books = [c.books.veto, c.books.spy, c.books.shadow].filter((b): b is Book => !!b && b.pnl != null && b.notional > 0);
  const max = Math.max(1e-9, ...books.map((b) => Math.abs(b.pct_on_notional ?? 0)));
  return books.length === 0 ? <Empty>No book has real fills and marks yet.</Empty> : (
    <div className="space-y-1.5">
      {books.map((b) => {
        const v = b.pct_on_notional ?? 0;
        return (
          <div key={b.label} className="flex items-center gap-2 text-[11px]">
            <span className="w-56 truncate text-gray-600">{b.label}</span>
            <div className="relative h-3 flex-1 rounded bg-gray-100">
              <div className="absolute top-0 h-3 w-px bg-gray-400" style={{ left: "50%" }} />
              <div className={`absolute top-0 h-3 rounded ${v >= 0 ? "bg-emerald-500" : "bg-red-500"}`}
                style={{ left: v >= 0 ? "50%" : `${50 - (Math.abs(v) / max) * 50}%`, width: `${(Math.abs(v) / max) * 50}%` }} />
            </div>
            <span className="w-20 text-right font-mono">{pct(v, 3)}</span>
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
    <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-[11px]">
      {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-gray-500">{k}</dt><dd className="text-right font-mono">{v}</dd></div>))}
    </dl>
  );
}

export default async function Page({ searchParams }: { searchParams: Promise<{ rule?: string }> }) {
  const { rule } = await searchParams;
  const c = await loadCockpit();
  const g = c.guardrails;
  const p = c.policy;
  const allRules = Array.from(new Set(c.decisions.flatMap((d) => d.rule_ids))).sort();
  const shown = rule ? c.decisions.filter((d) => d.rule_ids.includes(rule)) : c.decisions;

  return (
    <main className="min-h-screen bg-[#F6F7F9] text-gray-900">
      <PaperBadge />
      <div className="mx-auto max-w-7xl space-y-4 p-4">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-lg font-bold tracking-tight">VETO cockpit</h1>
            <p className="text-xs text-gray-500">Qoder AI Trading Agent Challenge · trading Nov 17–27, 2026 · Moomoo MCP · paper · policy {p?.version ?? "unknown"}</p>
          </div>
          <div className="flex flex-col items-end gap-1">
            <Nav />
            <span className="text-[11px] text-gray-400">page rendered {new Date(c.generated_at).toLocaleTimeString("en-US", { timeZone: "America/New_York", hour12: false })} ET</span>
          </div>
        </header>

        <Panel title="Guardrails" stamp={c.stamps.practice} id="guardrails">
          <div className="mb-3 flex flex-wrap gap-2">
            <Chip tone={g.trading_enabled ? "bad" : "ok"}>trading_enabled: {String(g.trading_enabled)}</Chip>
            <Chip tone="info">session {g.session} · {g.now_et} ET</Chip>
            <Chip tone="info">scope: {g.account_scope}</Chip>
            <Chip tone={g.competition_account === "PENDING_DISCOVERY" ? "warn" : "ok"}>competition account: {g.competition_account}</Chip>
            <Chip tone="info">flatten {g.flatten_at} ET{g.minutes_to_flatten != null ? ` · in ${g.minutes_to_flatten} min` : ""}</Chip>
            <Chip tone="info">next phase: {g.next_phase ?? "none today"}</Chip>
            <Chip tone="info">next event: {g.next_event ?? "none listed"}</Chip>
          </div>
          <div className="flex flex-wrap gap-4">
            <Meter label="orders today" value={g.orders_today} limit={g.orders_cap} unit="" invert />
            <Meter label="largest position (% equity)" value={g.largest_pct} limit={g.largest_limit_pct} note={`competition cap ${g.largest_cap_pct}%`} />
            <Meter label="portfolio heat" value={g.heat_pct} limit={g.heat_max_pct} />
            <Meter label="day P&L vs halt" value={g.daily_pnl_pct} limit={g.daily_halt_pct} />
          </div>
        </Panel>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <Panel title="Equity: VETO vs SPY vs shadow book (P&L % on notional)" stamp={c.stamps.marks}>
              <Comparison c={c} />
              <div className="mt-3 grid gap-3 md:grid-cols-3">
                <BookCard b={c.books.veto} />
                <BookCard b={c.books.spy} />
                <BookCard b={c.books.shadow} />
              </div>
            </Panel>

            <Panel title="Decision log" stamp={c.stamps.decisions} id="decisions">
              <div className="mb-2 flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className="text-gray-500">filter by rule:</span>
                <Link href="/#decisions" className={`rounded border px-1.5 ${!rule ? "border-gray-800 bg-gray-800 text-white" : "border-gray-300"}`}>all</Link>
                {allRules.map((r) => (
                  <Link key={r} href={`/?rule=${r}#decisions`} className={`rounded border px-1.5 font-mono ${rule === r ? "border-gray-800 bg-gray-800 text-white" : "border-gray-300"}`}>{r}</Link>
                ))}
                {c.decisions_excluded_synthetic > 0 && <span className="ml-auto text-gray-400">{c.decisions_excluded_synthetic} synthetic-data records hidden</span>}
              </div>
              {shown.length === 0 ? <Empty>No real-data decisions{rule ? ` citing ${rule}` : ""} yet.</Empty> : (
                <div className="max-h-96 overflow-auto">
                  <table className="w-full text-[11px]">
                    <thead className="sticky top-0 bg-white text-left text-gray-400"><tr><th>time (ET)</th><th>phase</th><th>action</th><th>proposal</th><th>rules</th><th>reason</th></tr></thead>
                    <tbody>{shown.slice(0, 200).map((d, i) => (
                      <tr key={i} className="border-t border-gray-100 align-top">
                        <td className="whitespace-nowrap font-mono">{d.date} {new Date(d.ts).toLocaleTimeString("en-US", { timeZone: "America/New_York", hour12: false })}</td>
                        <td>{d.phase}</td>
                        <td><Chip tone={d.action === "NO_ACTION" ? "info" : d.action === "HOLD" || d.verdict === "VETO" ? "warn" : "ok"}>{d.action}</Chip></td>
                        <td className="font-mono">{d.symbol ? `${d.side} ${d.qty} ${d.symbol}${d.verdict ? ` → ${d.verdict}` : ""}` : "—"}</td>
                        <td className="font-mono">{d.rule_ids.join(" ") || "—"}</td>
                        <td className="text-gray-600">{d.reason}</td>
                      </tr>))}</tbody>
                  </table>
                </div>
              )}
            </Panel>

            <Panel title="Fleet (Qoder Cloud Agents)" stamp={c.stamps.fleet}>
              {!c.fleet || c.fleet.api !== "ok" ? (
                <Empty>QCA API {c.fleet?.api === "no_pat" ? "not configured on this server (no PAT in the server environment)" : "unreachable"}; showing the local cloud-run ledger only.</Empty>
              ) : null}
              {c.fleet && (
                <div className="mt-2 grid gap-3 md:grid-cols-2">
                  <table className="w-full text-[11px]">
                    <thead className="text-left text-gray-400"><tr><th>template</th><th>model</th><th className="text-right">runs</th><th className="text-right">credits</th></tr></thead>
                    <tbody>{c.fleet.templates.map((t) => (
                      <tr key={t.id} className="border-t border-gray-100"><td>{t.name}</td><td className="font-mono">{String(t.model ?? "—")}</td>
                        <td className="text-right">{t.test_sessions}</td><td className="text-right font-mono">{num(t.credits)}</td></tr>))}</tbody>
                  </table>
                  <table className="w-full text-[11px]">
                    <thead className="text-left text-gray-400"><tr><th>schedule</th><th>trigger</th><th>last run</th><th className="text-right">credits</th></tr></thead>
                    <tbody>{c.fleet.schedules.map((s) => (
                      <tr key={s.id} className="border-t border-gray-100"><td>{s.phase}</td>
                        <td><Chip tone={s.trigger === "manual" ? "ok" : s.trigger ? "bad" : "info"}>{s.trigger ?? "?"}</Chip></td>
                        <td>{s.last_run ? `${s.last_run.status}` : "never"}</td><td className="text-right font-mono">{num(s.last_run?.credits)}</td></tr>))}</tbody>
                  </table>
                </div>
              )}
              <p className="mt-2 text-[11px] text-gray-500">Cloud credits spent (measured, usage.total_credits): <span className="font-mono">{num(c.cloud_runs.reduce((a, r) => a + (r.total_credits ?? 0), 0))}</span> across {c.cloud_runs.length} runs. Local runs: not measurable.</p>
            </Panel>
          </div>

          <div className="space-y-4">
            <Panel title="Reconciliation (broker vs ledger)" stamp={c.stamps.reconcile}>
              <div className="mb-2 flex flex-wrap gap-2">
                <Chip tone={c.reconciliation.status === "CLEAN" ? "ok" : c.reconciliation.status === "NO_DATA" ? "info" : "bad"}>{c.reconciliation.status}</Chip>
                {c.reconciliation.hold_new_entries && <Chip tone="bad">new entries held</Chip>}
                <Chip tone="info">account {c.reconciliation.account_id ?? "—"}</Chip>
              </div>
              <table className="w-full text-[11px] font-mono">
                <thead className="text-left text-gray-400"><tr><th>sym</th><th className="text-right">broker</th><th className="text-right">ledger</th></tr></thead>
                <tbody>{Array.from(new Set([...Object.keys(c.reconciliation.broker), ...Object.keys(c.reconciliation.ledger)])).map((s) => (
                  <tr key={s}><td>{s}</td><td className="text-right">{String((c.reconciliation.broker as Record<string, number>)[s] ?? 0)}</td>
                    <td className="text-right">{String((c.reconciliation.ledger as Record<string, number>)[s] ?? 0)}</td></tr>))}</tbody>
              </table>
              <div className="mt-2 space-y-1 text-[11px] text-gray-600">
                <div>open orders: {c.reconciliation.open_orders.length === 0 ? "none" : c.reconciliation.open_orders.map((o) => `${o.side} ${o.qty} ${o.code} (${o.status})`).join(", ")}</div>
                <div>stops: {c.reconciliation.stops.length === 0 ? "none" : c.reconciliation.stops.map((s) => `${s.symbol} @ ${num(s.stop)} — ${s.kind}`).join(", ")}</div>
                <div>last verified fill: {c.reconciliation.last_verified_fill ? `${c.reconciliation.last_verified_fill.code} ${c.reconciliation.last_verified_fill.qty} @ ${num(c.reconciliation.last_verified_fill.price)} (${c.reconciliation.last_verified_fill.key})` : "none"}</div>
                {c.reconciliation.mismatches.length > 0 && <div className="text-red-600">mismatches: {JSON.stringify(c.reconciliation.mismatches)}</div>}
              </div>
              {c.reconciliation.practice_snapshot && (
                <div className="mt-2 border-t border-gray-100 pt-2 text-[11px]">
                  <div className="flex justify-between"><span className="text-gray-500">practice equity (broker)</span><span className="font-mono">{usd(c.reconciliation.practice_snapshot.total_asset)}</span></div>
                  <div className="flex justify-between"><span className="text-gray-500">cash</span><span className="font-mono">{usd(c.reconciliation.practice_snapshot.cash_balance)}</span></div>
                  <div className="mt-1"><AsOf s={c.stamps.practice} /></div>
                </div>
              )}
            </Panel>

            <Panel title="Friction" stamp={c.stamps.orders}>
              {c.friction.fills.length === 0 ? <Empty>No real fills yet.</Empty> : (
                <table className="w-full text-[11px] font-mono">
                  <thead className="text-left text-gray-400"><tr><th>fill</th><th className="text-right">decision</th><th className="text-right">fill</th><th className="text-right">slip bps</th></tr></thead>
                  <tbody>{c.friction.fills.map((f) => (
                    <tr key={f.key}><td>{f.side} {f.filled}/{f.qty} {f.code}{f.partial ? " (partial)" : ""}</td><td className="text-right">{num(f.decision_price)}</td>
                      <td className="text-right">{num(f.fill)}</td><td className="text-right">{num(f.slippage_bps, 1)}</td></tr>))}</tbody>
                </table>
              )}
              <p className="mt-2 text-[11px] text-gray-500">modelled fees {usd(c.friction.fees_paid_model)} · rejected/failed orders {c.friction.rejected} · positive slippage = worse than decision price</p>
            </Panel>

            <Panel title="Statistics" stamp={c.stamps.decisions}><Stats c={c} /></Panel>

            <Panel title={`Policy ${p?.version ?? ""} (read-only)`} stamp={c.stamps.policy}>
              {!p ? <Empty>state/policy_snapshot.json missing — run scripts/marks.py.</Empty> : (
                <div className="space-y-2 text-[11px]">
                  <div className="flex flex-wrap gap-1.5">
                    <Chip tone="info">autonomy stage {p.autonomy_stage}</Chip>
                    <Chip tone={p.paper_only ? "ok" : "bad"}>paper_only {String(p.paper_only)}</Chip>
                    <Chip tone="warn">stop orders: {p.stop_orders_supported ? "resting" : "not supported → polled"}</Chip>
                  </div>
                  <table className="w-full">
                    <thead className="text-left text-gray-400"><tr><th>sleeve</th><th className="text-right">weight</th></tr></thead>
                    <tbody>{Object.entries(p.sleeves ?? {}).map(([k, s]: [string, any]) => (
                      <tr key={k}><td>{k} · {s.name}</td><td className="text-right font-mono">{num(s.weight, 1)}</td></tr>))}</tbody>
                  </table>
                  <div className="text-gray-500">limits: single ≤ {p.limits?.single_notional_absolute_pct}% · heat ≤ {p.limits?.portfolio_heat_max_pct}% · halt {p.limits?.daily_loss_halt_pct}% · flatten {p.limits?.daily_loss_flatten_pct}% · orders ≤ {p.limits?.orders_competition_cap}</div>
                  {(p.changelog ?? []).slice(-2).map((ch: any) => (<p key={ch.version} className="text-gray-500"><b>{ch.version}</b> ({ch.date}): {ch.change}</p>))}
                  <Link href="/playbook" className="text-gray-700 underline">full policy and setups →</Link>
                </div>
              )}
            </Panel>
          </div>
        </div>
      </div>
    </main>
  );
}
