#!/usr/bin/env python3.11
"""Sleeve F pre-registered run (docs/protocol-addendum-K4-sleeve-F-vwap-mr.md): intraday VWAP
mean reversion on the K2 wide universe, frozen sessions <= END, gap-adjusted fills primary,
day-clustered OOS t. Single evaluation, no tuning after results.

  python3.11 backtest/sleeve_f_run.py --segment all
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backtest"))

import protocol_run as pr                            # noqa: E402
import run as bt                                     # noqa: E402
import risk_gate                                     # noqa: E402
import a_wide_run as aw                              # noqa: E402
import sleeve_f_impl                                 # noqa: E402

OUT = ROOT / "backtest" / "sleeve_f_results.json"
CHECKS = ["10:00", "11:00", "12:00", "13:00", "14:00"]
F_CFG = {
    "enabled": True, "weight": 1.0,
    "entry_stretch_atr": 0.75, "stop_atr_mult": 0.75, "atr_days": 14,
    "ema_fast": 10, "ema_slow": 20, "risk_per_trade_pct": 0.25,
    "notional_cap_pct": 15.0, "top_n": 4, "max_concurrent": 4,
    "min_session_bars": 12, "check_times_et": CHECKS,
}


def f_policy():
    policy = bt.backtest_policy()
    policy["sleeves"]["F"] = dict(F_CFG)
    return policy


def _ts(day, hhmm):
    return pd.Timestamp(f"{day.index[0].date()} {hhmm}", tz=day.index.tz)


def run_f(syms, m5, daily, caps, dates, policy):
    sess = {s: {d: g for d, g in df.groupby(df.index.date)} for s, df in m5.items() if s in syms}
    eq = geq = 100000.0
    trades, gated, pnl, gpnl, excluded = [], [], {}, {}, {}
    for date in dates:
        dly_all = pr.trailing({s: daily[s] for s in syms if s in daily}, date, inclusive=False)
        dly_reg = pr.trailing({s: daily[s] for s in pr.DAILY_SYMS if s in daily}, date, inclusive=False)
        elig = []
        for s in syms:
            ok, why = aw.eligible(s, date, daily, caps)
            if not ok:
                excluded[why] = excluded.get(why, 0) + 1
                continue
            if s in sess and date in sess[s] and len(sess[s][date]) >= 3:
                elig.append(s)
        if not elig:
            continue
        base = pr.base_state(eq, "10:00", float(pd.Timestamp(date).timestamp()), "FULL")
        posture = pr.safe_regime(dly_reg, policy, base)
        dp = gp = 0.0
        entered = set()
        day_open = []          # {symbol, exit_ts} still open across checks
        for chk_time in CHECKS:
            day_open = [p for p in day_open if p["exit_ts"] > _ts(sess[elig[0]][date], chk_time).timestamp()]
            slots = F_CFG["max_concurrent"] - len(day_open)
            if slots <= 0:
                continue
            intraday, quotes, after = {}, {}, {}
            now_ts = None
            for s in elig:
                day = sess[s][date]
                cut = _ts(day, chk_time) - pd.Timedelta(minutes=5)
                chk = day[day.index <= cut]
                if len(chk) < F_CFG["min_session_bars"]:
                    continue
                prior_days = [d for d in sess[s] if d < date][-15:]
                prior = pd.concat([sess[s][d] for d in prior_days]) if prior_days else chk.iloc[:0]
                intraday[s] = pd.concat([prior, chk])
                now_ts = float(_ts(day, chk_time).timestamp())
                quotes[s] = {"price": float(chk["close"].iloc[-1]),
                             "market_cap": (caps.get(s) or {}).get("market_cap") or pr.CAP,
                             "quote_ts": float(chk.index[-1].timestamp())}
                after[s] = day[day.index > chk.index[-1]]
            if not intraday:
                continue
            state = pr.base_state(eq, chk_time, now_ts, "FULL")
            state["regime"] = posture
            state["positions"] = [{"symbol": f"US.{p['symbol']}", "qty": 1, "cost_price": 0.0,
                                   "stop_price": 0.0, "sleeve": "F"} for p in day_open]
            market = {"state": state, "intraday": intraday, "daily": dly_all, "quotes": quotes,
                      "universe": bt.UNIVERSE, "universe_meta": bt.UMETA, "f_candidates": list(intraday)}
            taken = 0
            for p in sleeve_f_impl.generate(market, policy):
                s = risk_gate.split_symbol(p["symbol"])[1]
                if s in entered or taken >= slots:
                    continue
                v = risk_gate.evaluate(p, state, policy)
                entry, stop, target = p["price"], p["stop_price"], p["meta"]["target"]
                exit_, why, exit_ts = float(after[s]["close"].iloc[-1]) if len(after[s]) else entry, "close", now_ts
                flat_cut = _ts(sess[s][date], "15:45")
                for bar in after[s].itertuples():
                    bts = float(bar.Index.timestamp())
                    if bar.low <= stop:
                        if bar.open < stop:
                            exit_, why, exit_ts = float(bar.open), "stop_gap", bts
                        else:
                            exit_, why, exit_ts = stop, "stop", bts + 300
                        break
                    if bar.high >= target:
                        if bar.open > target:
                            exit_, why, exit_ts = float(bar.open), "target_gap", bts
                        else:
                            exit_, why, exit_ts = target, "target", bts + 300
                        break
                    if bar.Index <= flat_cut:
                        exit_, why, exit_ts = float(bar.close), "time", bts + 300
                t = pr.mk_trade("F", date, s, "BUY", p["qty"], entry, exit_, stop, policy, v["verdict"], why)
                trades.append(t)
                dp += t["pnl"]
                if v["verdict"] in ("APPROVE", "DOWNSIZE") and v["adjusted_qty"] >= 1:
                    g = pr.mk_trade("F", date, s, "BUY", v["adjusted_qty"], entry, exit_, stop, policy, v["verdict"], why)
                    gated.append(g)
                    gp += g["pnl"]
                entered.add(s)
                day_open.append({"symbol": s, "exit_ts": exit_ts})
                taken += 1
        eq += dp
        geq += gp
        pnl[date], gpnl[date] = dp, gp
    return trades, gated, pnl, gpnl, excluded


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--segment", choices=["is", "all"], required=True)
    args = ap.parse_args(argv)
    policy = f_policy()
    daily, m5, caps, manifest, missing = aw.load_wide()
    dates = [d for d, g in m5["QQQ"].groupby(m5["QQQ"].index.date) if len(g) >= 70]
    is_dates, oos_dates = pr.split(dates)
    use = is_dates if args.segment == "is" else dates
    tr, ga, pnl, gp, excl = run_f(aw.WIDE, m5, daily, caps, use, policy)
    oos = [t for t in tr if t["date_obj"] in set(oos_dates)]
    isc = [t for t in tr if t["date_obj"] in set(is_dates)]
    res = {
        "segments": pr.segment_report(tr, ga, pnl, gp, is_dates, oos_dates if args.segment == "all" else []),
        "day_clustered": {"is": aw.day_clustered(isc, is_dates),
                          "oos": aw.day_clustered(oos, oos_dates) if args.segment == "all" else {"n_days": 0}},
        "side_split_oos": aw.side_split(oos),
        "excluded_symbol_days": excl,
        "symbols_traded": sorted({t["symbol"] for t in tr}),
        "exit_reasons": {w: sum(1 for t in tr if t.get("exit_reason") == w)
                         for w in sorted({t.get("exit_reason") for t in tr})},
    }
    res["weight_day_clustered_oos"] = aw.day_weight(res["day_clustered"]["oos"]) if args.segment == "all" else None
    out = {"protocol": "docs/protocol-addendum-K4-sleeve-F-vwap-mr.md", "end_date": str(pr.END),
           "sessions": len(use), "missing": missing, "f_config": F_CFG,
           "results": res, "trades": pr.strip(tr),
           "decision": {"arm_f": bool(args.segment == "all" and res["weight_day_clustered_oos"] > 0),
                        "f_weight_v16": res["weight_day_clustered_oos"]}}
    OUT.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({"decision": out["decision"], "missing": missing,
                      "oos_shadow": res["segments"]["oos"]["shadow"] if args.segment == "all" else None,
                      "oos_gate": res["segments"]["oos"]["gated"] if args.segment == "all" else None,
                      "day_oos": res["day_clustered"]["oos"],
                      "exit_reasons": res["exit_reasons"]}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())