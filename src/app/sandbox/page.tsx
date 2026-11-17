"use client";

import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Check, Loader2, ShieldAlert, ShieldCheck, ShieldX, X } from "lucide-react";
import { Chip, Panel } from "@/components/ui";
import { AppBar } from "@/components/header";

const PROPOSAL = {
  proposal_id: "whatif-1", account_id: "SANDBOX", symbol: "US.SPY", side: "BUY", qty: 10, price: 500.0,
  order_type: "limit", stop_price: 495.0, sleeve: "A", asset_class: "etf", market_cap: 4e11, quote_ts: 1000.0,
  expected_edge_usd: 100.0, is_entry: true, fill_verification: "history", submitted_is_filled: false,
  hold_overnight: false, leveraged_inverse: false,
};
const STATE = {
  account_id: "SANDBOX", total_equity: 100000.0, cash: 100000.0, positions: [], open_orders: [], orders_today: 0,
  distinct_tickers_today: ["SPY", "QQQ", "NVDA"], daily_pnl_pct: 0.0, peak_equity: 100000.0, current_drawdown_pct: 0.0,
  losing_streak: 0, winners_since_streak: 0, stopped_out_today: [], regime: "FULL", session: "regular",
  now_ts: 1010.0, now_et: "10:00", rth_open_et: "09:30", rth_close_et: "16:00", is_holiday: false,
  outside_window: false, in_event_blackout: false, after_no_entry_et: false, after_flat_by_et: false, is_day1_end: false,
};

type Chaos = { label: string; apply: (p: any, s: any) => void };
const CHAOS: Chaos[] = [
  { label: "quote 4 min stale", apply: (p, s) => { s.now_ts = p.quote_ts + 240; } },
  { label: "day P&L −1.2 %", apply: (_p, s) => { s.daily_pnl_pct = -1.2; } },
  { label: "199 orders today", apply: (_p, s) => { s.orders_today = 199; } },
  { label: "SQQQ held overnight", apply: (p) => { p.symbol = "US.SQQQ"; p.leveraged_inverse = true; p.hold_overnight = true; } },
  { label: "no stop", apply: (p) => { delete p.stop_price; } },
  { label: "oversized (90 sh)", apply: (p) => { p.qty = 90; } },
  { label: "after 15:45", apply: (_p, s) => { s.now_et = "15:47"; s.after_no_entry_et = true; } },
  { label: "event blackout (FOMC)", apply: (_p, s) => { s.in_event_blackout = true; } },
];

type Rule = { rule: string; passed: boolean; value: unknown; limit: unknown; action: string; reason: string };

const jsonError = (src: string) => { try { JSON.parse(src); return null; } catch (e) { return String(e).replace(/^SyntaxError:\s*/, ""); } };

export default function Sandbox() {
  const [proposal, setProposal] = useState(JSON.stringify(PROPOSAL, null, 2));
  const [state, setState] = useState(JSON.stringify(STATE, null, 2));
  const [asIf, setAsIf] = useState(true);
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [runId, setRunId] = useState(0);
  const [flash, setFlash] = useState(false);
  const [pitch, setPitch] = useState({ ticker: "SPY", side: "BUY", qty: "10", price: "500", stop: "495" });

  const pErr = useMemo(() => jsonError(proposal), [proposal]);
  const sErr = useMemo(() => jsonError(state), [state]);

  useEffect(() => {
    if (!flash) return;
    const t = setTimeout(() => setFlash(false), 650);
    return () => clearTimeout(t);
  }, [flash]);

  const chaos = (c: Chaos) => {
    try {
      const p = JSON.parse(proposal), s = JSON.parse(state);
      c.apply(p, s);
      setProposal(JSON.stringify(p, null, 2));
      setState(JSON.stringify(s, null, 2));
      setFlash(true);
    } catch { setRes({ error: "fix the JSON first" }); }
  };
  const applyPitch = () => {
    try {
      const p = JSON.parse(proposal);
      Object.assign(p, { symbol: `US.${pitch.ticker.trim().toUpperCase()}`, side: pitch.side, qty: Number(pitch.qty),
        price: Number(pitch.price), stop_price: Number(pitch.stop) });
      setProposal(JSON.stringify(p, null, 2));
      setFlash(true);
    } catch { setRes({ error: "fix the JSON first" }); }
  };
  const reset = () => { setProposal(JSON.stringify(PROPOSAL, null, 2)); setState(JSON.stringify(STATE, null, 2)); setRes(null); };
  const run = async () => {
    if (busy || pErr || sErr) return;
    setBusy(true);
    try {
      const r = await fetch("/api/sandbox/gate", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ proposal: JSON.parse(proposal), state: JSON.parse(state), as_if_enabled: asIf }) });
      setRes(await r.json());
      setRunId((n) => n + 1);
    } catch (e) { setRes({ error: String(e) }); } finally { setBusy(false); }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); run(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const v = res?.verdict;
  const banner = v ? (!v.may_send
    ? { title: "BLOCKED", Icon: ShieldX, cls: "text-red-600" }
    : v.adjusted_qty < v.original_qty
      ? { title: "DOWNSIZED", Icon: ShieldAlert, cls: "text-sky-700" }
      : { title: "APPROVED", Icon: ShieldCheck, cls: "text-emerald-700" }) : null;

  const inputCls = (err: string | null) =>
    `h-56 w-full rounded-[3px] border p-2 font-mono text-xs leading-relaxed transition-colors ${err ? "border-red-300 bg-red-50/40" : "border-gray-300 bg-white"} ${flash ? "flash-ring" : ""}`;

  return (
    <main className="min-h-screen text-gray-900">
      <AppBar />
      <div className="mx-auto max-w-7xl space-y-4 p-4">
        <header className="border-b border-gray-300 pb-3">
          <h1 className="font-display text-[30px] leading-none tracking-tight text-gray-900">Sandbox — what-if against the real risk gate</h1>
          <p className="smallcaps mt-2 text-gray-500">Hypothetical inputs only · nothing reaches a broker, the ledger, or the cockpit</p>
        </header>
        <div className="grid gap-4 lg:grid-cols-2">
          <Panel title="Inputs (hypothetical)">
            <div className="mb-3 flex flex-wrap items-end gap-2">
              <span className="pb-1 text-xs text-gray-500">pitch a trade:</span>
              {(["ticker", "qty", "price", "stop"] as const).map((k) => (
                <label key={k} className="flex flex-col gap-0.5 text-[11px] text-gray-500">
                  {k}
                  <input aria-label={k} placeholder={k} value={pitch[k]} onChange={(e) => setPitch({ ...pitch, [k]: e.target.value })}
                    className={`${k === "ticker" ? "w-20" : k === "qty" ? "w-16" : "w-24"} rounded-[3px] border border-gray-300 bg-white px-2 py-1 font-mono text-xs`} />
                </label>
              ))}
              <label className="flex flex-col gap-0.5 text-[11px] text-gray-500">
                side
                <select aria-label="side" value={pitch.side} onChange={(e) => setPitch({ ...pitch, side: e.target.value })}
                  className="rounded-[3px] border border-gray-300 bg-white px-2 py-1 text-xs">
                  <option>BUY</option><option>SELL</option>
                </select>
              </label>
              <button onClick={applyPitch} className="btn-tactile min-h-7 rounded-[3px] border border-gray-800 bg-white px-2.5 py-1 text-xs font-medium hover:bg-gray-100">apply to proposal</button>
            </div>
            <div className="mb-3 flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-gray-500">chaos injector:</span>
              {CHAOS.map((c) => (
                <button key={c.label} onClick={() => chaos(c)}
                  className="btn-tactile min-h-6 rounded-[3px] border border-gray-300 bg-white px-2 py-0.5 text-xs text-gray-700 hover:border-sky-400 hover:bg-sky-50 hover:text-sky-800">
                  {c.label}
                </button>
              ))}
              <button onClick={reset} className="btn-tactile min-h-6 rounded-[3px] border border-gray-800 bg-white px-2 py-0.5 text-xs font-medium hover:bg-gray-100">reset</button>
            </div>
            <label htmlFor="proposal" className="text-xs font-medium text-gray-600">proposal</label>
            <textarea id="proposal" value={proposal} onChange={(e) => setProposal(e.target.value)} spellCheck={false} className={inputCls(pErr)} />
            {pErr && <p className="mt-0.5 text-[11px] text-red-600">proposal JSON: {pErr}</p>}
            <label htmlFor="state" className="mt-2 block text-xs font-medium text-gray-600">account state</label>
            <textarea id="state" value={state} onChange={(e) => setState(e.target.value)} spellCheck={false} className={inputCls(sErr)} />
            {sErr && <p className="mt-0.5 text-[11px] text-red-600">state JSON: {sErr}</p>}
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-1.5 text-xs text-gray-600">
                <input type="checkbox" checked={asIf} onChange={(e) => setAsIf(e.target.checked)} className="h-4 w-4 accent-gray-900" />
                evaluate as if trading were enabled and the account pinned (sandbox copy of the policy only)
              </label>
              <div className="ml-auto flex items-center gap-2">
                <kbd className="hidden rounded border border-gray-300 bg-gray-50 px-1.5 py-0.5 font-mono text-[10px] text-gray-500 sm:inline">⌘↵</kbd>
                <button onClick={run} disabled={busy || !!pErr || !!sErr}
                  className="btn-tactile inline-flex min-h-8 items-center gap-1.5 rounded-[3px] bg-gray-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-gray-700 disabled:opacity-50">
                  {busy && <Loader2 size={12} className="animate-spin" />}
                  {busy ? "running…" : "run gate"}
                </button>
              </div>
            </div>
          </Panel>
          <Panel title="Verdict (scripts/risk_gate.py)">
            {!res ? <p className="text-xs leading-relaxed text-gray-500">Run the gate to see every rule R1–R20. Pitch a trade or inject chaos on the left, then press <kbd className="rounded border border-gray-300 bg-gray-50 px-1 font-mono text-[10px]">⌘↵</kbd>.</p>
              : res.error ? <p className="rounded-[3px] bg-red-50 px-2 py-1.5 text-xs text-red-600">{res.error}</p> : (
              <div className="space-y-3 text-xs">
                {banner && (
                  <motion.div key={runId} initial={{ opacity: 0, scale: 1.06 }} animate={{ opacity: 1, scale: 1 }}
                    transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                    className="flex flex-wrap items-center gap-4 border-b border-gray-200 pb-3">
                    <div aria-label={`verdict: ${banner.title}`}
                      className={`shrink-0 border-[3px] border-double border-current px-4 py-1.5 font-mono text-lg font-bold uppercase tracking-[0.22em] ${banner.cls}`}
                      style={{ transform: "rotate(-2deg)" }}>
                      {banner.title}
                    </div>
                    <div className="flex items-center gap-2 text-xs text-gray-600">
                      <banner.Icon size={16} aria-hidden className={banner.cls} />
                      <span className="font-mono tabular-nums">{v.verdict} · {v.dominant_action} · qty {v.original_qty} → {v.adjusted_qty}</span>
                    </div>
                  </motion.div>
                )}
                <div className="flex flex-wrap gap-1.5">
                  <Chip tone="warn">SANDBOX</Chip>
                  <Chip tone={v.may_send ? "ok" : "bad"}>may_send: {String(v.may_send)}</Chip>
                  <Chip tone="info">policy {res.policy_version}{res.as_if_enabled ? " (as-if enabled)" : ""}</Chip>
                </div>
                {v.no_send_reason && <p className="leading-relaxed text-gray-600">{v.no_send_reason}</p>}
                <div className="overflow-x-auto rounded-[3px] border border-gray-100">
                  <table className="w-full">
                    <thead className="bg-gray-50 text-left text-gray-500"><tr><th className="px-2 py-1.5 font-medium">rule</th><th className="px-2 py-1.5 font-medium">result</th><th className="px-2 py-1.5 font-medium">action</th><th className="px-2 py-1.5 font-medium">reason</th></tr></thead>
                    <tbody>{(v.rules as Rule[]).map((r) => (
                      <tr key={r.rule} className={`border-t border-gray-100 align-top ${r.passed ? "transition-colors hover:bg-gray-50" : "bg-red-50/60"}`}>
                        <td className="px-2 py-1.5 font-mono">{r.rule}</td>
                        <td className="px-2 py-1.5">
                          <span className={`inline-flex items-center gap-1 font-medium ${r.passed ? "text-emerald-700" : "text-red-600"}`}>
                            {r.passed ? <Check size={12} aria-hidden /> : <X size={12} aria-hidden />}{r.passed ? "pass" : "FAIL"}
                          </span>
                        </td>
                        <td className="px-2 py-1.5 font-mono">{r.action}</td><td className="px-2 py-1.5 leading-relaxed text-gray-600">{r.reason}</td>
                      </tr>))}</tbody>
                  </table>
                </div>
              </div>
            )}
          </Panel>
        </div>
      </div>
    </main>
  );
}