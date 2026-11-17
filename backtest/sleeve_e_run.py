#!/usr/bin/env python3.11
"""K1 pre-registered run (docs/protocol-addendum-K1-sleeve-E.md): Sleeve E, the ETF
relative-strength core, on each fund's full history to 2026-11-16. One evaluation.

  python3.11 backtest/sleeve_e_run.py --segment all
"""
from __future__ import annotations
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backtest"))

import protocol_run as pr                            # noqa: E402
import run as bt                                     # noqa: E402
import risk_gate                                     # noqa: E402
from veto import sleeve_etf_rs as E                   # noqa: E402

E_CACHE = ROOT / "data" / "cache" / "sleeve_e"
OUT = ROOT / "backtest" / "sleeve_e_results.json"
SERIES = ROOT / "backtest" / "sleeve_e_series.json"
CFG = {"symbols": E.SYMBOLS}


def fetch_e(sym):
    old = pr.CACHE
    pr.CACHE = E_CACHE
    try:
        df = pr.fetch(sym, "1d", start="1990-01-01")
    finally:
        pr.CACHE = old
    first_year = df.index[0].year
    inception = df.index[0].date()
    # first full calendar year after inception: drop a partial first year
    if inception.month > 1 or inception.day > 5:
        first_year += 1
    return df[df.index.year >= first_year]


def load_e():
    daily, manifest, missing = {}, [], []
    for s in E.SYMBOLS:
        try:
            df = fetch_e(s)
            daily[s] = df
            manifest.append({"symbol": s, "rows": len(df), "first": str(df.index[0].date()),
                             "last": str(df.index[-1].date())})
        except Exception as e:
            missing.append(f"{s}:{type(e).__name__}")
    return daily, manifest, missing


def order_cost(shares, price, sell):
    cost = 0.99 + abs(shares) * price * 0.0002
    if sell:
        cost += min(abs(shares) * 0.000166, 8.30)
    return cost


def run_e(daily, dates, rank_days, fill="open", gate=False, policy=None):
    """Primary model: rank at the week's last close, fill at the next session open.
    fill='close' is the declared context variant (live 15:30 timing)."""
    eq = 100000.0
    pos = {}                       # sym -> {shares, entry, entry_date}
    pending = {}                   # sym -> delta shares
    trades, orders = [], []
    pnl, equity, gross_series, held_series = {}, {}, {}, {}
    weekly_eq = {}
    gate_events = []
    rank_set = set(rank_days)
    orders_by_week = {}
    cur_week = None

    def do_order(sym, delta, price, date):
        nonlocal eq
        if delta < 0:
            held = pos.get(sym, {}).get("shares", 0)
            delta = -min(-delta, held)     # the SMA exit may have closed it since the rank day
        if delta == 0:
            return
        sell = delta < 0
        cost = order_cost(delta, price, sell)
        eq -= delta * price + cost      # buys pay notional; sells (delta<0) receive proceeds
        orders.append({"date": str(date), "symbol": sym, "shares": int(delta),
                       "price": round(float(price), 4), "cost": round(cost, 2)})
        orders_by_week[cur_week] = orders_by_week.get(cur_week, 0) + 1
        if not sell:
            p = pos.get(sym)
            if p is None:
                pos[sym] = {"shares": delta, "entry": float(price), "entry_date": date, "costs": cost}
            else:
                tot = p["shares"] + delta
                p["entry"] = (p["entry"] * p["shares"] + float(price) * delta) / tot
                p["shares"] = tot
                p["costs"] += cost
        else:
            p = pos[sym]
            n = min(-delta, p["shares"])
            t = {"sleeve": "E", "date": str(p["entry_date"]), "date_obj": p["entry_date"], "symbol": sym,
                 "side": "BUY", "qty": n, "entry": round(p["entry"], 4), "exit": round(float(price), 4),
                 "pnl": round(n * (float(price) - p["entry"]) - cost - p["costs"] * n / p["shares"], 2),
                 "exit_date": str(date)}
            trades.append(t)
            p["shares"] -= n
            p["costs"] *= (1 - n / (p["shares"] + n))
            if p["shares"] == 0:
                del pos[sym]

    for i, date in enumerate(dates):
        bars = {s: df.loc[pd.Timestamp(date)] for s, df in daily.items() if pd.Timestamp(date) in df.index}
        # 1. fills
        if fill == "open" and pending:
            for sym, delta in list(pending.items()):
                if sym in bars:
                    do_order(sym, delta, float(bars[sym]["open"]), date)
            pending = {}
        # 2. close-only SMA100 exit
        for sym in list(pos):
            df = daily[sym]
            sub = df[df.index <= pd.Timestamp(date)]
            if len(sub) < 100 or pd.Timestamp(date) not in df.index:
                continue
            close = float(sub["close"].iloc[-1])
            sma = float(sub["close"].iloc[-100:].mean())
            if close < sma:
                do_order(sym, -pos[sym]["shares"], close, date)
        # 3. close-fill variant executes here
        if fill == "close" and pending:
            for sym, delta in list(pending.items()):
                if sym not in bars:
                    continue
                if delta > 0:
                    sub = daily[sym][daily[sym].index <= pd.Timestamp(date)]
                    if len(sub) >= 100 and float(sub["close"].iloc[-1]) < float(sub["close"].iloc[-100:].mean()):
                        continue          # would exit at the same close: skip the round trip
                do_order(sym, delta, float(bars[sym]["close"]), date)
            pending = {}
        # 4. mark to market
        mtm = sum(p["shares"] * float(bars[s]["close"]) for s, p in pos.items() if s in bars)
        prev_eq = eq
        # equity includes mtm; do_order touched cash only
        equity[date] = eq + mtm
        pnl[date] = equity[date] - (equity[dates[i - 1]] if i else 100000.0)
        gross_series[date] = mtm / equity[date] if equity[date] else 0.0
        held_series[date] = len(pos)
        # 5. rank at the week's last session
        if date in rank_set:
            cur_week = str(date)
            panel = {s: df[df.index <= pd.Timestamp(date)] for s, df in daily.items()}
            res = E.targets(panel, pd.Timestamp(date), equity[date], CFG)
            weekly_eq[date] = equity[date]
            if res is not None:
                nxt = {}
                state = None
                if gate:
                    now_ts = float(pd.Timestamp(date).timestamp())
                    state = pr.base_state(equity[date], "15:30", now_ts, "FULL")
                    state["positions"] = [{"symbol": f"US.{s}", "qty": p["shares"], "cost_price": p["entry"],
                                           "stop_price": float(panel[s]["close"].iloc[-100:].mean()),
                                           "market_val": p["shares"] * float(bars[s]["close"]), "sleeve": "E"}
                                          for s, p in pos.items() if s in bars]
                for sym in res["top"]:
                    r = res["rows"][sym]
                    cur = pos.get(sym, {}).get("shares", 0)
                    delta = r["shares"] - cur
                    if delta == 0 or (cur > 0 and r["shares"] > 0
                                      and abs(delta) * r["close"] < 0.01 * equity[date]):
                        continue
                    if gate and delta > 0:
                        from veto.proposals import build_proposal
                        p = build_proposal(symbol=sym, side="BUY", qty=delta, price=r["close"],
                                           stop_price=r["sma100"], sleeve="E", quote_ts=now_ts,
                                           market_cap=1e11, asset_class="etf",
                                           expected_edge_usd=delta * r["close"] * r["sigma"] / math.sqrt(52),
                                           account_id="COMP_BT", hold_overnight=True, session="regular",
                                           meta={"stop_mode": "close_only"})
                        v = risk_gate.evaluate(p, state, policy)
                        if v["verdict"] not in ("APPROVE", "DOWNSIZE"):
                            gate_events.append({"date": str(date), "symbol": sym, "verdict": v["verdict"],
                                                "dominant": v["dominant_action"]})
                            continue
                        if v["adjusted_qty"] < delta:
                            gate_events.append({"date": str(date), "symbol": sym, "verdict": "DOWNSIZE",
                                                "from": delta, "to": v["adjusted_qty"]})
                        delta = v["adjusted_qty"]
                        if delta < 1:
                            continue
                    nxt[sym] = nxt.get(sym, 0) + delta
                for sym, p in pos.items():
                    if sym not in res["top"]:
                        nxt[sym] = -p["shares"]      # dropped from the top 3: full exit at rebalance
                pending = nxt
    # close out at the last close
    last = dates[-1]
    for sym in list(pos):
        px = float(daily[sym][daily[sym].index <= pd.Timestamp(last)]["close"].iloc[-1])
        do_order(sym, -pos[sym]["shares"], px, last)
    equity[last] = eq
    pnl[last] = equity[last] - (equity[dates[-2]] if len(dates) > 1 else 100000.0)
    return {"trades": trades, "orders": orders, "pnl": pnl, "equity": equity,
            "weekly_eq": weekly_eq, "gross": gross_series, "held": held_series,
            "orders_by_week": orders_by_week, "gate_events": gate_events}


def weekly_returns(weekly_eq):
    ds = sorted(weekly_eq)
    out = {}
    prev = 100000.0
    for d in ds:
        out[d] = weekly_eq[d] / prev - 1.0
        prev = weekly_eq[d]
    return out


def w_stats(rets):
    n = len(rets)
    if n == 0:
        return {"n": 0, "mean": None, "t_stat": None}
    mean = float(np.mean(rets))
    sd = float(np.std(rets, ddof=1)) if n > 1 else None
    t = mean / (sd / math.sqrt(n)) if sd else None
    return {"n": n, "mean": round(mean, 5), "sd": round(sd, 5) if sd is not None else None,
            "t_stat": round(t, 3) if t is not None else None,
            "worst_week_pct": round(min(rets) * 100, 3)}


def weight_from_weeks(st):
    if st["n"] == 0 or st["mean"] is None or st["mean"] <= 0:
        return 0.0
    return 1.0 if (st["t_stat"] is not None and st["t_stat"] >= 1.0) else 0.5


def corr(x, y):
    ds = sorted(set(x) & set(y))
    if len(ds) < 3:
        return None
    a = pd.Series([x[d] for d in ds])
    b = pd.Series([y[d] for d in ds])
    c = a.corr(b)
    return round(float(c), 3) if pd.notna(c) else None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--segment", choices=["is", "all"], required=True)
    args = ap.parse_args(argv)
    policy = bt.backtest_policy()
    daily, manifest, missing = load_e()
    spy_dates = [d.date() for d in daily["SPY"].index]
    # rank days: last session of each ISO week with >= 3 eligible ETFs
    weeks = {}
    for d in spy_dates:
        weeks.setdefault(pd.Timestamp(d).isocalendar()[:2], []).append(d)
    rank_days = []
    for wk in sorted(weeks):
        d = weeks[wk][-1]
        if d >= pr.END:
            continue
        if E.targets({s: df[df.index <= pd.Timestamp(d)] for s, df in daily.items()},
                     pd.Timestamp(d), 100000.0, CFG) is not None:
            rank_days.append(d)
    if not rank_days:
        raise RuntimeError("no eligible rank day")
    start = rank_days[0]
    dates = [d for d in spy_dates if d >= start]
    rank_days = [d for d in rank_days if d >= start]
    is_weeks, oos_weeks = pr.split(rank_days)
    if args.segment == "is":
        dates = [d for d in dates if d <= (is_weeks[-1] if is_weeks else dates[-1])]
        rank_days = is_weeks
    run = run_e(daily, dates, rank_days, fill="open")
    wr = weekly_returns(run["weekly_eq"])
    oos_set = set(oos_weeks) if args.segment == "all" else set()
    is_st = w_stats([v for d, v in wr.items() if d not in oos_set])
    oos_st = w_stats([v for d, v in wr.items() if d in oos_set])
    weight = weight_from_weeks(oos_st) if args.segment == "all" else None

    years = sorted({d.year for d in dates})
    per_year = {}
    for y in years:
        yd = [d for d in dates if d.year == y]
        turnover = sum(abs(o["shares"]) * o["price"] for o in run["orders"]
                       if pd.Timestamp(o["date"]).year == y)
        mean_eq = float(np.mean([run["equity"][d] for d in yd]))
        per_year[y] = {**pr.curve_stats(run["pnl"], yd),
                       "turnover_x_equity": round(turnover / mean_eq, 2) if mean_eq else None}
    ow = list(run["orders_by_week"].values())
    daily_rets = {d: v / 100000.0 for d, v in run["pnl"].items()}

    # correlations with A (frozen leaders run) and C (gap-adjusted, long window)
    ctx_daily, ctx_m5, _, _, _ = pr.load()
    a_dates = [d for d, g in ctx_m5["QQQ"].groupby(ctx_m5["QQQ"].index.date) if len(g) >= 70]
    a_tr, _, a_pnl, _ = pr.run_a(ctx_m5, ctx_daily, a_dates, policy)
    c_dates = [d.date() for d in ctx_daily["SPY"].index if pd.Timestamp("2010-01-04").date() <= d.date() <= pr.END]
    from kcommon import run_c_gap
    post = pr.daily_postures(ctx_daily, c_dates, policy)
    c_tr, c_pnl = run_c_gap(ctx_daily, c_dates, policy, postures=post)

    close_run = run_e(daily, dates, rank_days, fill="close")
    gate_run = run_e(daily, dates, rank_days, fill="open", gate=True, policy=policy)
    gate_counts = {}
    for g in gate_run["gate_events"]:
        k = g["verdict"]
        gate_counts[k] = gate_counts.get(k, 0) + 1

    held_counts = {n: sum(1 for v in run["held"].values() if v == n) for n in range(4)}
    out = {"protocol": "docs/protocol-addendum-K1-sleeve-E.md", "end_date": str(pr.END),
           "manifest": manifest, "missing": missing,
           "first_rank_day": str(start), "sessions": len(dates), "weeks": len(rank_days),
           "is_weeks": len(is_weeks), "oos_weeks": len(oos_weeks) if args.segment == "all" else 0,
           "weekly_stats": {"is": is_st, "oos": oos_st},
           "weight": weight, "pass": (weight or 0) > 0,
           "curve": pr.curve_stats(run["pnl"], dates),
           "per_year": per_year,
           "stress_years": {y: per_year.get(y) for y in (2008, 2020, 2022)},
           "orders_per_week": {"mean": round(float(np.mean(ow)), 2) if ow else 0, "max": max(ow) if ow else 0},
           "avg_gross_pct": round(float(np.mean(list(run["gross"].values()))) * 100, 2),
           "held_days_distribution": held_counts,
           "correlations_daily": {"A": corr(daily_rets, a_pnl), "C_gap": corr(daily_rets, c_pnl)},
           "context_close_fill": {"curve": pr.curve_stats(close_run["pnl"], dates),
                                  "weekly_oos": w_stats([v for d, v in weekly_returns(close_run["weekly_eq"]).items()
                                                         if d in oos_set])},
           "context_gate": {"events": gate_counts, "n_events": len(gate_run["gate_events"]),
                            "sample": gate_run["gate_events"][:20]},
           "trades": pr.strip(run["trades"])}
    OUT.write_text(json.dumps(out, indent=1, default=str))
    SERIES.write_text(json.dumps({"pnl": {str(d): v for d, v in run["pnl"].items()},
                                  "trades": pr.strip(run["trades"]),
                                  "c_gap_pnl": {str(d): v for d, v in c_pnl.items()},
                                  "c_gap_trades": pr.strip(c_tr),
                                  "c_dates": [str(d) for d in c_dates],
                                  "a_pnl": {str(d): v for d, v in a_pnl.items()},
                                  "a_trades": pr.strip(a_tr),
                                  "a_dates": [str(d) for d in a_dates]}, default=str))
    print(json.dumps({"weight": weight, "pass": out["pass"], "weekly_stats": out["weekly_stats"],
                      "curve": out["curve"], "stress_years": out["stress_years"],
                      "correlations": out["correlations_daily"], "missing": missing}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
