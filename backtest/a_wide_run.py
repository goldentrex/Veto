#!/usr/bin/env python3.11
"""K2 pre-registered run (docs/protocol-addendum-K2-sleeve-A-wide.md): Sleeve A on the S&P 100
plus TSM vs the 20 leaders, same frozen sessions, gap-adjusted fills primary, day-clustered t.

  python3.11 backtest/a_wide_run.py --segment all   # the single evaluation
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
from veto import sleeve_orb                           # noqa: E402

SP100 = """AAPL ABBV ABT ACN ADBE AMAT AMD AMGN AMT AMZN ANET AVGO AXP BA BAC BKNG BLK BMY BNY BRK.B
C CAT CMCSA COF COP COST CRM CSCO CVS CVX DE DELL DHR DIS DUK EMR FDX GD GE GEV GILD GM
GOOGL GS HD IBM INTC INTU ISRG JNJ JPM KO LIN LLY LMT LOW LRCX MA MCD MDLZ MDT META MMM MO MRK
MS MSFT MU NEE NFLX NOW NVDA ORCL PANW PEP PFE PG PLTR PM QCOM RTX SBUX SCHW SNDK SO T TMO
TMUS TSLA TXN UBER UNH UNP UPS USB V VZ WFC WMT XOM""".split()
WIDE = list(dict.fromkeys(SP100 + ["TSM"]))
MCAPS_PATH = pr.CACHE / "wide_mcaps.json"
OUT = ROOT / "backtest" / "a_wide_results.json"


def load_wide():
    daily, m5, _, manifest, missing = pr.load()          # frozen cache incl. DAILY_SYMS + leaders 5m
    extra = [s for s in WIDE if s not in m5]
    for s in extra:
        try:
            m5[s] = pr.fetch(s, "5m", period="60d")
        except Exception as e:
            missing.append(f"{s}:5m:{type(e).__name__}")
        try:
            if s not in daily:
                daily[s] = pr.fetch(s, "1d", start="2024-01-01")
        except Exception as e:
            missing.append(f"{s}:1d:{type(e).__name__}")
    caps = json.loads(MCAPS_PATH.read_text()) if MCAPS_PATH.exists() else {}
    import yfinance as yf
    for s in WIDE:
        if s in caps:
            continue
        try:
            t = yf.Ticker(bt.data.yahoo_symbol(s))
            v = None
            try:
                v = t.fast_info.get("market_cap")
            except Exception:
                v = None
            src = "fast_info"
            if not v:
                v, src = (t.info or {}).get("marketCap"), "info"
            caps[s] = {"market_cap": float(v) if v else None, "source": src if v else "missing"}
        except Exception as e:
            caps[s] = {"market_cap": None, "source": f"error:{type(e).__name__}"}
        MCAPS_PATH.write_text(json.dumps(caps, indent=1))
    for s in WIDE:
        if s in m5:
            df = m5[s]
            manifest.append({"symbol": s, "interval": "5m", "rows": len(df),
                             "first": str(df.index[0].date()), "last": str(df.index[-1].date())})
    return daily, m5, caps, manifest, missing


def eligible(sym, date, daily, caps):
    df = daily.get(sym)
    if df is None:
        return False, "no_daily"
    prior = df[df.index.date < date]
    if len(prior) == 0 or float(prior["close"].iloc[-1]) < 10.0:
        return False, "price_floor"
    mc = (caps.get(sym) or {}).get("market_cap")
    if not mc or mc < 5e9:
        return False, "mktcap_floor"
    return True, None


def run_a(syms, m5, daily, caps, dates, policy, gap=True):
    """Frozen run_a with a candidate universe, eligibility floors and gap-adjusted stop fills."""
    sess = {s: {d: g for d, g in df.groupby(df.index.date)} for s, df in m5.items() if s in syms}
    eq = geq = 100000.0
    trades, gated, pnl, gpnl = [], [], {}, {}
    excluded = {}
    for date in dates:
        intraday, quotes, after = {}, {}, {}
        now_ts = None
        for s in syms:
            ok, why = eligible(s, date, daily, caps)
            if not ok:
                excluded[why] = excluded.get(why, 0) + 1
                continue
            day = sess.get(s, {}).get(date)
            if day is None or len(day) < 3:
                continue
            chk = bt.upto_check(day, "09:46")     # bars starting <= 09:45: matches the 09:51 live run
            if len(chk) < 2:
                continue
            prior_days = [d for d in sess[s] if d < date][-15:]
            prior = pd.concat([sess[s][d] for d in prior_days]) if prior_days else chk.iloc[:0]
            intraday[s] = pd.concat([prior, chk])
            now_ts = float(chk.index[-1].timestamp())
            quotes[s] = {"price": float(chk["close"].iloc[-1]),
                         "market_cap": (caps.get(s) or {}).get("market_cap") or pr.CAP, "quote_ts": now_ts}
            after[s] = day[day.index > chk.index[-1]]
        if not intraday:
            continue
        dly = pr.trailing({s: daily[s] for s in pr.DAILY_SYMS if s in daily}, date, inclusive=False)
        state = pr.base_state(eq, "09:51", now_ts, "FULL")
        state["regime"] = pr.safe_regime(dly, policy, state)
        market = {"state": state, "intraday": intraday, "daily": dly, "quotes": quotes,
                  "universe": bt.UNIVERSE, "universe_meta": bt.UMETA, "orb_candidates": list(intraday)}
        dp = gp = 0.0
        for p in sleeve_orb.generate(market, policy):
            s = risk_gate.split_symbol(p["symbol"])[1]
            v = risk_gate.evaluate(p, state, policy)
            entry, stop, side = p["price"], p["stop_price"], p["side"]
            exit_, why = float(after[s]["close"].iloc[-1]) if len(after[s]) else entry, "close"
            for bar in after[s].itertuples():
                hit = (side == "BUY" and bar.low <= stop) or (side == "SELL" and bar.high >= stop)
                if hit:
                    if gap and ((side == "BUY" and bar.open < stop) or (side == "SELL" and bar.open > stop)):
                        exit_, why = float(bar.open), "stop_gap"
                    else:
                        exit_, why = stop, "stop"
                    break
            t = pr.mk_trade("A", date, s, side, p["qty"], entry, exit_, stop, policy, v["verdict"], why)
            trades.append(t)
            dp += t["pnl"]
            if v["verdict"] in ("APPROVE", "DOWNSIZE") and v["adjusted_qty"] >= 1:
                g = pr.mk_trade("A", date, s, side, v["adjusted_qty"], entry, exit_, stop, policy, v["verdict"], why)
                gated.append(g)
                gp += g["pnl"]
        eq += dp
        geq += gp
        pnl[date], gpnl[date] = dp, gp
    return trades, gated, pnl, gpnl, excluded


def day_clustered(trades, dates):
    """One observation per trading day: the day's summed trade R."""
    by_day = {}
    for t in trades:
        if t.get("risk_usd"):
            by_day[t["date_obj"]] = by_day.get(t["date_obj"], 0.0) + t["pnl"] / t["risk_usd"]
    rs = list(by_day.values())
    n = len(rs)
    if n == 0:
        return {"n_days": 0, "mean_day_R": None, "t_stat": None}
    mean = float(np.mean(rs))
    sd = float(np.std(rs, ddof=1)) if n > 1 else None
    t = mean / (sd / math.sqrt(n)) if sd else None
    return {"n_days": n, "mean_day_R": round(mean, 4),
            "t_stat": round(t, 3) if t is not None else None}


def day_weight(dc):
    if dc["n_days"] == 0 or dc["mean_day_R"] is None or dc["mean_day_R"] <= 0:
        return 0.0
    return 1.0 if (dc["t_stat"] is not None and dc["t_stat"] >= 1.0) else 0.5


def side_split(trades):
    out = {}
    for side in ("BUY", "SELL"):
        tr = [t for t in trades if t["side"] == side]
        out["long" if side == "BUY" else "short"] = pr.r_stats(tr)
    return out


def report(trades, gated, pnl, gpnl, is_dates, oos_dates, excluded):
    out = {"segments": pr.segment_report(trades, gated, pnl, gpnl, is_dates, oos_dates)}
    oos = [t for t in trades if t["date_obj"] in set(oos_dates)]
    isc = [t for t in trades if t["date_obj"] in set(is_dates)]
    out["day_clustered"] = {"is": day_clustered(isc, is_dates), "oos": day_clustered(oos, oos_dates)}
    out["side_split_oos"] = side_split(oos)
    out["side_split_all"] = side_split(trades)
    out["excluded_symbol_days"] = excluded
    out["symbols_traded"] = sorted({t["symbol"] for t in trades})
    out["weight_day_clustered_oos"] = day_weight(out["day_clustered"]["oos"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--segment", choices=["is", "all"], required=True)
    args = ap.parse_args(argv)
    policy = bt.backtest_policy()
    daily, m5, caps, manifest, missing = load_wide()
    dates = [d for d, g in m5["QQQ"].groupby(m5["QQQ"].index.date) if len(g) >= 70]
    is_dates, oos_dates = pr.split(dates)
    use = is_dates if args.segment == "is" else dates
    res = {}
    for name, syms in (("wide", WIDE), ("leaders", pr.LEADERS)):
        tr, ga, pnl, gp, excl = run_a(syms, m5, daily, caps, use, policy, gap=True)
        res[name] = report(tr, ga, pnl, gp, is_dates, oos_dates if args.segment == "all" else [], excl)
        res[name]["trades"] = pr.strip(tr)
        res[name]["pnl"] = {str(d): v for d, v in pnl.items()}
        res[name]["oos_dates"] = [str(d) for d in oos_dates] if args.segment == "all" else []
    tr20, _, _, _, _ = run_a(pr.LEADERS, m5, daily, caps, use, policy, gap=False)
    res["leaders_stopfill_context"] = {"oos": pr.r_stats([t for t in tr20 if t["date_obj"] in set(oos_dates)])}
    adopt = res["wide"]["weight_day_clustered_oos"] > 0
    out = {"protocol": "docs/protocol-addendum-K2-sleeve-A-wide.md", "end_date": str(pr.END),
           "sessions": len(use), "missing": missing, "manifest": manifest,
           "market_caps": caps, "universe_wide": WIDE,
           "results": {k: v for k, v in res.items()},
           "decision": {"adopt_wide": bool(adopt),
                        "a_weight_v13": res["wide"]["weight_day_clustered_oos"] if adopt
                        else res["leaders"]["weight_day_clustered_oos"]}}
    OUT.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({"decision": out["decision"], "missing": missing,
                      "wide_oos": res["wide"]["segments"]["oos"]["shadow"] if args.segment == "all" else None,
                      "wide_day_oos": res["wide"]["day_clustered"]["oos"],
                      "leaders_day_oos": res["leaders"]["day_clustered"]["oos"]}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
