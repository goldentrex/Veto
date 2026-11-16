"use client";

import { useState } from "react";
import { Chip, Nav, PaperBadge, Panel } from "@/components/ui";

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

export default function Sandbox() {
  const [proposal, setProposal] = useState(JSON.stringify(PROPOSAL, null, 2));
  const [state, setState] = useState(JSON.stringify(STATE, null, 2));
  const [asIf, setAsIf] = useState(true);
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const chaos = (c: Chaos) => {
    try {
      const p = JSON.parse(proposal), s = JSON.parse(state);
      c.apply(p, s);
      setProposal(JSON.stringify(p, null, 2));
      setState(JSON.stringify(s, null, 2));
    } catch { setRes({ error: "fix the JSON first" }); }
  };
  const [pitch, setPitch] = useState({ ticker: "SPY", side: "BUY", qty: "10", price: "500", stop: "495" });
  const applyPitch = () => {
    try {
      const p = JSON.parse(proposal);
      Object.assign(p, { symbol: `US.${pitch.ticker.trim().toUpperCase()}`, side: pitch.side, qty: Number(pitch.qty),
        price: Number(pitch.price), stop_price: Number(pitch.stop) });
      setProposal(JSON.stringify(p, null, 2));
    } catch { setRes({ error: "fix the JSON first" }); }
  };
  const reset = () => { setProposal(JSON.stringify(PROPOSAL, null, 2)); setState(JSON.stringify(STATE, null, 2)); setRes(null); };
  const run = async () => {
    setBusy(true);
    try {
      const r = await fetch("/api/sandbox/gate", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ proposal: JSON.parse(proposal), state: JSON.parse(state), as_if_enabled: asIf }) });
      setRes(await r.json());
    } catch (e) { setRes({ error: String(e) }); } finally { setBusy(false); }
  };
  const v = res?.verdict;

  return (
    <main className="min-h-screen bg-[#F6F7F9] text-gray-900">
      <PaperBadge />
      <div className="mx-auto max-w-7xl space-y-4 p-4">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-lg font-bold">Sandbox — what-if against the real risk gate</h1>
            <p className="text-xs text-gray-500">Hypothetical inputs only. Nothing here is sent to a broker, written to the ledger or shown on the cockpit.</p>
          </div>
          <Nav />
        </header>
        <div className="grid gap-4 lg:grid-cols-2">
          <Panel title="Inputs (hypothetical)">
            <div className="mb-2 flex flex-wrap items-end gap-1.5 text-[11px]">
              <span className="text-gray-500">pitch a trade:</span>
              {(["ticker", "qty", "price", "stop"] as const).map((k) => (
                <input key={k} aria-label={k} placeholder={k} value={pitch[k]} onChange={(e) => setPitch({ ...pitch, [k]: e.target.value })}
                  className="w-16 rounded border border-gray-300 px-1 py-0.5 font-mono" />
              ))}
              <select aria-label="side" value={pitch.side} onChange={(e) => setPitch({ ...pitch, side: e.target.value })} className="rounded border border-gray-300 px-1 py-0.5">
                <option>BUY</option><option>SELL</option>
              </select>
              <button onClick={applyPitch} className="rounded border border-gray-800 px-2 py-0.5">apply to proposal</button>
            </div>
            <div className="mb-2 flex flex-wrap gap-1.5">
              <span className="text-[11px] text-gray-500">chaos injector:</span>
              {CHAOS.map((c) => (
                <button key={c.label} onClick={() => chaos(c)} className="rounded border border-gray-300 px-2 py-0.5 text-[11px] hover:bg-gray-100">{c.label}</button>
              ))}
              <button onClick={reset} className="rounded border border-gray-800 px-2 py-0.5 text-[11px]">reset</button>
            </div>
            <label className="text-[11px] text-gray-500">proposal</label>
            <textarea value={proposal} onChange={(e) => setProposal(e.target.value)} className="h-56 w-full rounded border border-gray-300 p-2 font-mono text-[11px]" />
            <label className="text-[11px] text-gray-500">account state</label>
            <textarea value={state} onChange={(e) => setState(e.target.value)} className="h-56 w-full rounded border border-gray-300 p-2 font-mono text-[11px]" />
            <div className="mt-2 flex items-center gap-3">
              <label className="flex items-center gap-1.5 text-[11px]">
                <input type="checkbox" checked={asIf} onChange={(e) => setAsIf(e.target.checked)} />
                evaluate as if trading were enabled and the account pinned (sandbox copy of the policy only)
              </label>
              <button onClick={run} disabled={busy} className="ml-auto rounded bg-gray-900 px-3 py-1 text-xs text-white disabled:opacity-50">{busy ? "running…" : "run gate"}</button>
            </div>
          </Panel>
          <Panel title="Verdict (scripts/risk_gate.py)">
            {!res ? <p className="text-xs text-gray-500">Run the gate to see every rule R1–R20.</p> : res.error ? <p className="text-xs text-red-600">{res.error}</p> : (
              <div className="space-y-2 text-[11px]">
                <div className="flex flex-wrap gap-1.5">
                  <Chip tone="warn">SANDBOX</Chip>
                  <Chip tone={v.may_send ? "ok" : "bad"}>may_send: {String(v.may_send)}</Chip>
                  <Chip tone="info">{v.verdict} · {v.dominant_action}</Chip>
                  <Chip tone="info">qty {v.original_qty} → {v.adjusted_qty}</Chip>
                  <Chip tone="info">policy {res.policy_version}{res.as_if_enabled ? " (as-if enabled)" : ""}</Chip>
                </div>
                {v.no_send_reason && <p className="text-gray-600">{v.no_send_reason}</p>}
                <table className="w-full">
                  <thead className="text-left text-gray-400"><tr><th>rule</th><th>result</th><th>action</th><th>reason</th></tr></thead>
                  <tbody>{(v.rules as Rule[]).map((r) => (
                    <tr key={r.rule} className={`border-t border-gray-100 ${r.passed ? "" : "bg-red-50"}`}>
                      <td className="font-mono">{r.rule}</td><td>{r.passed ? "pass" : "FAIL"}</td><td className="font-mono">{r.action}</td><td className="text-gray-600">{r.reason}</td>
                    </tr>))}</tbody>
                </table>
              </div>
            )}
          </Panel>
        </div>
      </div>
    </main>
  );
}
