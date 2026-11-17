import Link from "next/link";
import { loadCockpit, type Attribution, type Book, type Cockpit, type CurvePoint } from "@/lib/cockpit";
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

const SERIES = [
  { key: "veto", name: "VETO book (real fills)", color: "#047857" },
  { key: "shadow", name: "Shadow book (unfiltered, modelled exits)", color: "#7c3aed" },
  { key: "baseline", name: "SPY buy-and-hold", color: "#6b7280" },
] as const;

// attribution.CAPITAL: every book starts at $100k, so % = pnl / 1000.
const START_CAPITAL = 100_000;
const toPct = (v: number) => (v / START_CAPITAL) * 100;

function CombinedChart({ pts }: { pts: CurvePoint[] }) {
  const W = 560, H = 120, P = 4;
  const xs = pts.map((_, i) => P + (i * (W - 2 * P)) / Math.max(1, pts.length - 1));
  const all = SERIES.flatMap((s) => pts.map((p) => p[s.key])).filter((v): v is number => v != null).map(toPct);
  if (all.length === 0) return <div className="flex h-[120px] items-center text-[11px] text-gray-400">no real marks</div>;
  const lo = Math.min(0, ...all), hi = Math.max(0, ...all), span = hi - lo || 1;
  const y = (v: number) => P + (H - 2 * P) * (1 - (v - lo) / span);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-[120px] w-full" preserveAspectRatio="none" role="img"
      aria-label="VETO, shadow and SPY in percent of starting capital">
      <line x1={0} x2={W} y1={y(0)} y2={y(0)} stroke="#d1d5db" strokeDasharray="3 3" strokeWidth={1} />
      {SERIES.map((s) => {
        const segs: string[] = [];
        let cur = "";
        pts.forEach((p, i) => {
          const v = p[s.key];
          if (v == null) { if (cur) segs.push(cur); cur = ""; return; }
          cur += `${cur ? "L" : "M"}${xs[i].toFixed(1)},${y(toPct(v)).toFixed(1)}`;
        });
        if (cur) segs.push(cur);
        return <path key={s.key} d={segs.join("")} fill="none" stroke={s.color} strokeWidth={1.5} vectorEffect="non-scaling-stroke" />;
      })}
      {SERIES.flatMap((s) => pts.map((p, i) => {
        const v = p[s.key];
        if (v == null) return null;
        return (
          <circle key={`${s.key}-${i}`} cx={xs[i]} cy={y(toPct(v))} r={4} fill="transparent">
            <title>{`${s.name} · ${p.as_of_et.slice(11)} ET · ${usd(v)} · ${pct(toPct(v), 3)}`}</title>
          </circle>
        );
      }))}
    </svg>
  );
}

function Curves({ c }: { c: Cockpit }) {
  if (c.curves.length === 0) return <Empty>No marks yet: the first cycle of a session writes runs/&lt;date&gt;/marks.jsonl.</Empty>;
  return (
    <div className="space-y-4">
      {[...c.curves].reverse().map((cv) => {
        const last = cv.points.at(-1)!;
        return (
          <div key={cv.date}>
            <div className="mb-1 flex items-center gap-2 text-[11px]">
              <span className="font-semibold text-gray-800">{cv.date}</span>
              {cv.label && <Chip tone="warn">{cv.label}</Chip>}
              <span className="text-gray-400">{cv.points.length} marks · {cv.points[0].as_of_et.slice(11)}–{last.as_of_et.slice(11)} ET · one axis: % of each book&apos;s $100k start · dashed = 0% · hover for dollars</span>
            </div>
            <CombinedChart pts={cv.points} />
            <table className="mt-1 w-full text-[11px]">
              <tbody>
                {SERIES.map((s) => (
                  <tr key={s.key}>
                    <td className="text-gray-600"><span className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: s.color }} />{s.name}</td>
                    <td className="text-right font-mono">{usd(last[s.key])}</td>
                    <td className="w-20 text-right font-mono text-gray-500">{last[s.key] == null ? "—" : pct(toPct(last[s.key]!), 3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      })}
    </div>
  );
}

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
    <div className="rounded-lg border border-gray-200 p-3">
      <div className="mb-1 flex items-center gap-2 text-[11px]">
        <span className="font-semibold text-gray-800">{a.date} post-mortem</span>
        {a.label && <Chip tone="warn">{a.label}</Chip>}
        <Chip tone={a.status === "AVAILABLE" ? "ok" : "warn"}>{a.status}</Chip>
        <span className="text-gray-400">as of {a.as_of_et} ET</span>
      </div>
      <dl className="grid grid-cols-[12rem_1fr] gap-x-3 gap-y-0.5 text-[11px]">
        {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="whitespace-pre text-gray-500">{k}</dt><dd className="font-mono">{v}</dd></div>))}
      </dl>
      {a.reasons.length > 0 && <p className="mt-1 text-[10px] text-amber-700">{a.reasons.join(" · ")}</p>}
      {a.note && <p className="mt-1 text-[10px] text-gray-400">{a.note}</p>}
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

function Scorecards({ c }: { c: Cockpit }) {
  const s = c.scorecards;
  if (!s) return <Empty>No scorecards yet: rebuilt at postmortem by scripts/veto/scorecard.py from the ledger, shadow book and fills.</Empty>;
  const minN = s.min_n ?? 10;
  const flag = (n: number) => n < minN
    ? <span className="text-amber-700">insufficient data (n={n})</span>
    : <span className="text-gray-500">n={n}</span>;
  return (
    <div className="space-y-3 text-[11px]">
      <div className="flex flex-wrap gap-2 text-[10px] text-gray-400">
        <span>rebuilt {s.generated_at}</span>
        <span>shadow positions {s.shadow_positions} ({s.shadow_marked} marked, {s.shadow_unmarked} unmarked)</span>
        <span>every metric shows n; n&lt;{minN} is never a finding</span>
      </div>
      {Object.entries(s.analysts ?? {}).map(([role, a]: [string, any]) => (
        <div key={role} className="rounded-lg border border-gray-200 p-2">
          <div className="mb-1 flex items-center gap-2"><span className="font-semibold text-gray-800">{role}</span>{flag(a.n_scored)}</div>
          <table className="w-full font-mono text-[10px]">
            <thead className="text-gray-400"><tr><th className="text-left">score</th><th className="text-right">n</th><th className="text-right">mean R</th><th className="text-right">win rate</th></tr></thead>
            <tbody>{Object.entries(a.by_score ?? {}).map(([sc, b]: [string, any]) => (
              <tr key={sc}><td>{sc}</td><td className="text-right">{b.n}</td><td className="text-right">{num(b.mean_r, 2)}</td><td className="text-right">{b.win_rate == null ? "—" : pct(b.win_rate * 100, 0)}</td></tr>))}</tbody>
          </table>
          <div className="mt-1 text-gray-500">rank corr score↔R: <span className="font-mono">{num(a.rank_corr, 2)}</span> (n={a.rank_corr_n}) · Brier confidence: <span className="font-mono">{num(a.brier, 3)}</span> (n={a.brier_n})</div>
        </div>
      ))}
      <div className="rounded-lg border border-gray-200 p-2">
        <div className="mb-1 flex items-center gap-2"><span className="font-semibold text-gray-800">red team: killed vs kept (shadow P&L)</span>{flag(s.red_team?.n ?? 0)}</div>
        {["killed", "kept"].map((k) => (
          <div key={k} className="flex justify-between font-mono text-[10px]"><span className="text-gray-500">{k}</span>
            <span>{usd(s.red_team?.[k]?.pnl)} · {num(s.red_team?.[k]?.mean_r, 2)} R · n={s.red_team?.[k]?.n ?? 0}</span></div>))}
      </div>
      <div className="rounded-lg border border-gray-200 p-2">
        <div className="mb-1 font-semibold text-gray-800">gate by rule (flags · shadow outcome)</div>
        <table className="w-full font-mono text-[10px]">
          <thead className="text-gray-400"><tr><th className="text-left">rule</th><th className="text-right">flagged</th><th className="text-right">shadow n</th><th className="text-right">mean R</th><th className="text-right">REPLAY</th><th className="text-right">REHEARSAL</th></tr></thead>
          <tbody>{Object.entries(s.gate?.by_rule ?? {}).sort().map(([rid, l]: [string, any]) => (
            <tr key={rid}><td>{rid}</td><td className="text-right">{l.live?.flagged ?? 0}</td><td className="text-right">{l.live?.shadow_n ?? 0}</td>
              <td className="text-right">{num(l.live?.shadow_mean_r, 2)}</td><td className="text-right">{l.REPLAY?.flagged ?? 0}</td><td className="text-right">{l.REHEARSAL?.flagged ?? 0}</td></tr>))}</tbody>
        </table>
        <div className="mt-1 text-[10px] text-gray-400">backfill flags: REPLAY {s.gate?.backfill_n?.REPLAY ?? 0} · REHEARSAL {s.gate?.backfill_n?.REHEARSAL ?? 0} (labelled, kept separate from live)</div>
      </div>
      <div className="rounded-lg border border-gray-200 p-2">
        <div className="mb-1 font-semibold text-gray-800">guard: execution quality</div>
        {Object.entries(s.guard ?? {}).map(([label, g]: [string, any]) => (
          <div key={label} className="mb-1">
            <div className="flex items-center gap-2"><span className="text-gray-600">{label}</span>{flag(g.n)}</div>
            <div className="font-mono text-[10px] text-gray-500">slippage mean {num(g.mean_slippage_bps, 1)} bps · worst {num(g.worst_slippage_bps, 1)} bps · time to fill {num(g.mean_time_to_fill_s, 0)} s (n={g.time_to_fill_n}) · rejects {g.rejects}</div>
          </div>))}
      </div>
      <p className="text-[10px] text-gray-400">{s.note}</p>
    </div>
  );
}

function SessionRunner({ c }: { c: Cockpit }) {
  const s = c.session as Record<string, any> | null;
  if (!s) return <Empty>No local runner heartbeat yet. Start: python3.11 scripts/run_session.py --mode shadow</Empty>;
  const live = s.status === "RUNNING" && !c.stamps.session.stale;
  const tone = live ? "ok" : s.status === "RUNNING" ? "warn" : "info";
  return (
    <div className="flex flex-wrap gap-2">
      <Chip tone={tone}>local runner: {s.status}{live ? "" : s.status === "RUNNING" ? " (heartbeat stale)" : ""} · pid {s.pid}</Chip>
      <Chip tone="info">mode: {s.mode}{s.dry_clock ? " (dry-clock replay)" : ""} · {s.label}</Chip>
      {s.mode === "practice" && (
        <Chip tone={s.practice_size === "competition" ? "warn" : "info"}>
          practice size: {s.practice_size ?? "one-share"}{s.practice_size === "competition" ? " · notional $100k · conservative 0.5×" : " · 1 share SPY/QQQ"}
        </Chip>
      )}
      <Chip tone="info">cycles {s.cycles} · errors {s.errors} · credits {s.credits}</Chip>
      <Chip tone="info">last: {s.last_tick ? `${s.last_tick.phase} ${s.last_tick.et} ET -> ${s.last_action}` : "none"}</Chip>
      <Chip tone="info">next: {s.next_tick ? `${s.next_tick.phase} ${s.next_tick.et} ET` : "postmortem done / idle cadence"}</Chip>
      <Chip tone="info">heartbeat {c.stamps.session.as_of ? new Date(c.stamps.session.as_of).toLocaleTimeString("en-US", { timeZone: "America/New_York", hour12: false }) + " ET" : "never"}</Chip>
    </div>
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

        <Panel title="Local session runner (shadow / practice, zero credits)" stamp={c.stamps.session} id="session">
          <SessionRunner c={c} />
        </Panel>

        <Panel title="Guardrails" stamp={c.stamps.practice} id="guardrails">
          <div className="mb-3 flex flex-wrap gap-2">
            <Chip tone={g.trading_enabled ? "bad" : "ok"}>trading_enabled: {String(g.trading_enabled)}</Chip>
            <Chip tone="info">risk tier: {g.risk_tier} · earn step {g.earn_step != null ? `${g.earn_step}×` : "?"}{g.risk_per_trade_pct ? ` · risk/trade A ${g.risk_per_trade_pct.A}% C ${g.risk_per_trade_pct.C}%` : ""} (tier is user-only)</Chip>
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
            <Panel title="P&L curves: VETO vs shadow book vs SPY baseline" stamp={c.stamps.curves} id="curves">
              <Curves c={c} />
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                {c.attribution_live && !c.attributions.some((a) => a.date === c.attribution_live!.date && a.as_of_et === c.attribution_live!.as_of_et)
                  && <AttributionCard a={{ ...c.attribution_live, label: c.attribution_live.label ?? "LIVE (intraday)" }} />}
                {[...c.attributions].reverse().map((a) => <AttributionCard key={a.date} a={a} />)}
              </div>
            </Panel>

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

            <Panel title="Scorecards (judges vs realised outcomes)" stamp={c.stamps.scorecards} id="scorecards">
              <Scorecards c={c} />
            </Panel>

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
