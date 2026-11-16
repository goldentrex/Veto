#!/usr/bin/env python3.11
"""VETO pre-registered backtest (docs/backtest-protocol.md, commit 734d4e3).

Runs sleeves A (5-min, 20 leaders), B (60-min, SPY/QQQ) and C (daily 2010+, regime-gated) on real
Yahoo bars frozen to 2026-11-16, splits each sleeve's sessions 70/30 (most recent 30% out-of-sample),
applies the fixed weight rule and writes backtest/protocol_results.json.

  python3.11 backtest/protocol_run.py --segment is     # smoke test, in-sample only
  python3.11 backtest/protocol_run.py --segment all    # the single evaluation
"""
from __future__ import annotations
import argparse
import json
import math
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backtest"))

import run as bt                                     # noqa: E402
import risk_gate                                     # noqa: E402
import cycle                                         # noqa: E402
from veto import indicators, sleeve_util as U       # noqa: E402
from veto import sleeve_orb, sleeve_index_momentum, sleeve_swing  # noqa: E402

END = pd.Timestamp("2026-11-16").date()
CACHE = ROOT / "data" / "cache" / "protocol"
OUT = ROOT / "backtest" / "protocol_results.json"
OOS_FRAC = 0.30
WINDOW = 504
LEADERS = U.stock_codes(bt.UNIVERSE)
SECTORS = bt.UNIVERSE["groups"]["spdr_sectors"]
DAILY_SYMS = list(dict.fromkeys(LEADERS + ["SPY", "QQQ", "VIX"] + SECTORS))
A_SYMS = LEADERS
B_SYMS = ["QQQ", "SPY"]
B_CHECKS = ["10:30", "11:30", "12:30", "13:30", "14:30", "15:30"]   # 10:30 cannot fire: live B needs 2 session bars
CAP = 3e12


# ---------------------------------------------------------------- data
def fetch(sym, interval, **kw):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{sym}_{interval}.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    import logging
    import yfinance as yf
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)
    raw = yf.Ticker(bt.data.yahoo_symbol(sym)).history(interval=interval, auto_adjust=True, prepost=False, **kw)
    if raw is None or len(raw) == 0:
        raise RuntimeError(f"no data {sym} {interval}")
    df = raw.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].astype(float)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    if interval == "1d":
        df.index = pd.DatetimeIndex(pd.to_datetime(df.index.date))
        df = df[df.index.date <= END]
    else:
        df.index = df.index.tz_convert("America/New_York")
        df = df[df.index.date <= END]
    path.write_bytes(pickle.dumps(df))
    return df


def load():
    manifest, missing = [], []
    daily, m5, h1 = {}, {}, {}
    for s in DAILY_SYMS:
        try:
            daily[s] = fetch(s, "1d", start="2008-01-01")
        except RuntimeError:
            missing.append(f"{s}:1d")
    for s in list(dict.fromkeys(A_SYMS + ["SPY", "QQQ"])):
        try:
            m5[s] = fetch(s, "5m", period="60d")
        except RuntimeError:
            missing.append(f"{s}:5m")
    for s in B_SYMS:
        try:
            h1[s] = fetch(s, "60m", period="730d")
        except RuntimeError:
            missing.append(f"{s}:60m")
    for iv, d in (("1d", daily), ("5m", m5), ("60m", h1)):
        for s, df in d.items():
            manifest.append({"symbol": s, "interval": iv, "rows": len(df),
                             "first": str(df.index[0].date()), "last": str(df.index[-1].date())})
    return daily, m5, h1, manifest, missing


def trailing(daily, date, inclusive):
    """Each symbol's trailing WINDOW daily bars ending before (or on) date."""
    out = {}
    ts = pd.Timestamp(date)
    for s, df in daily.items():
        i = df.index.searchsorted(ts, side="right" if inclusive else "left")
        if i > 0:
            out[s] = df.iloc[max(0, i - WINDOW):i]
    return out


# ---------------------------------------------------------------- stats
def r_stats(trades):
    rs = [t["pnl"] / t["risk_usd"] for t in trades if t.get("risk_usd")]
    n = len(rs)
    if n == 0:
        return {"n": 0, "expectancy_R": None, "t_stat": None, "win_rate": None, "sd_R": None, "net_pnl": 0.0}
    mean = float(np.mean(rs))
    sd = float(np.std(rs, ddof=1)) if n > 1 else None
    t = mean / (sd / math.sqrt(n)) if sd else None
    return {"n": n, "expectancy_R": round(mean, 4), "t_stat": round(t, 3) if t is not None else None,
            "sd_R": round(sd, 4) if sd is not None else None,
            "win_rate": round(sum(1 for x in rs if x > 0) / n, 3),
            "net_pnl": round(sum(t["pnl"] for t in trades), 2)}


def curve_stats(pnl_by_date, dates, equity0=100000.0):
    """Sharpe / maxDD / return over `dates` from a per-session P&L dict (continuous equity)."""
    if not dates:
        return {"sharpe": None, "max_dd_pct": None, "return_pct": None, "worst_day_pct": None}
    eq_prev = equity0 + sum(v for d, v in pnl_by_date.items() if d < dates[0])
    eq = []
    e = eq_prev
    for d in dates:
        e += pnl_by_date.get(d, 0.0)
        eq.append(e)
    s = pd.Series([eq_prev] + eq)
    rets = s.pct_change().dropna()
    sd = rets.std(ddof=1)
    dd = ((s - s.cummax()) / s.cummax()).min()
    return {"sharpe": round(float(rets.mean() / sd * math.sqrt(252)), 3) if sd and sd > 0 else 0.0,
            "max_dd_pct": round(float(dd) * 100, 3), "return_pct": round((s.iloc[-1] / s.iloc[0] - 1) * 100, 3),
            "worst_day_pct": round(float(rets.min()) * 100, 3)}


def weight_rule(st):
    e, t = st["expectancy_R"], st["t_stat"]
    if st["n"] == 0 or e is None or e <= 0:
        return 0.0
    return 1.0 if (t is not None and t >= 1.0) else 0.5


def split(sessions):
    n_oos = math.ceil(OOS_FRAC * len(sessions))
    return sessions[:len(sessions) - n_oos], sessions[len(sessions) - n_oos:]


def segment_report(trades, gated, pnl, gpnl, is_dates, oos_dates):
    out = {}
    for name, dates in (("is", is_dates), ("oos", oos_dates)):
        ds = set(dates)
        tr = [t for t in trades if t["date_obj"] in ds]
        gt = [t for t in gated if t["date_obj"] in ds]
        out[name] = {"sessions": len(dates), "first": str(dates[0]) if dates else None,
                     "last": str(dates[-1]) if dates else None,
                     "shadow": {**r_stats(tr), **curve_stats(pnl, dates),
                                "trades_per_day": round(len(tr) / max(1, len(dates)), 3)},
                     "gated": {**r_stats(gt), **curve_stats(gpnl, dates)}}
    return out


def mk_trade(sleeve, date, sym, side, qty, entry, exit_, stop, policy, gate, reason):
    pnl = bt.trade_pnl(qty, entry, exit_, side, policy)
    return {"sleeve": sleeve, "date": str(date), "date_obj": date, "symbol": sym, "side": side, "qty": int(qty),
            "entry": round(entry, 4), "exit": round(exit_, 4), "stop": round(stop, 4), "pnl": round(pnl, 2),
            "risk_usd": qty * abs(entry - stop), "gate": gate, "exit_reason": reason}


def base_state(equity, now_et, now_ts, regime_):
    return {"regime": regime_, "total_equity": equity, "session": "regular", "now_et": now_et, "now_ts": now_ts,
            "account_id": "COMP_BT", "positions": [], "distinct_tickers_today": [], "orders_today": 0,
            "daily_pnl_pct": 0.0, "peak_equity": equity, "losing_streak": 0, "winners_since_streak": 0,
            "stopped_out_today": []}


def safe_regime(daily, policy, state):
    try:
        return cycle.compute_regime(daily, bt.UMETA, policy, state)
    except Exception:
        return "CAUTIOUS"


# ---------------------------------------------------------------- sleeve A (5-min, all leaders, live top-4)
def run_a(m5, daily, dates, policy):
    sess = {s: {d: g for d, g in df.groupby(df.index.date)} for s, df in m5.items()}
    eq = geq = 100000.0
    trades, gated, pnl, gpnl = [], [], {}, {}
    for date in dates:
        intraday, quotes, after = {}, {}, {}
        now_ts = None
        for s in A_SYMS:
            day = sess.get(s, {}).get(date)
            if day is None or len(day) < 3:
                continue
            chk = bt.upto_check(day, "09:46")
            if len(chk) < 2:
                continue
            prior_days = [d for d in sess[s] if d < date][-15:]
            prior = pd.concat([sess[s][d] for d in prior_days]) if prior_days else chk.iloc[:0]
            intraday[s] = pd.concat([prior, chk])
            now_ts = float(chk.index[-1].timestamp())
            quotes[s] = {"price": float(chk["close"].iloc[-1]), "market_cap": CAP, "quote_ts": now_ts}
            after[s] = day[day.index > chk.index[-1]]
        if not intraday:
            continue
        dly = trailing(daily, date, inclusive=False)
        state = base_state(eq, "09:46", now_ts, "FULL")
        state["regime"] = safe_regime(dly, policy, state)
        market = {"state": state, "intraday": intraday, "daily": dly, "quotes": quotes, "universe": bt.UNIVERSE,
                  "universe_meta": bt.UMETA, "orb_candidates": list(intraday)}
        dp = gp = 0.0
        for p in sleeve_orb.generate(market, policy):
            s = risk_gate.split_symbol(p["symbol"])[1]
            v = risk_gate.evaluate(p, state, policy)
            entry, stop, side = p["price"], p["stop_price"], p["side"]
            exit_, why = float(after[s]["close"].iloc[-1]) if len(after[s]) else entry, "close"
            for bar in after[s].itertuples():
                if (side == "BUY" and bar.low <= stop) or (side == "SELL" and bar.high >= stop):
                    exit_, why = stop, "stop"
                    break
            t = mk_trade("A", date, s, side, p["qty"], entry, exit_, stop, policy, v["verdict"], why)
            trades.append(t)
            dp += t["pnl"]
            if v["verdict"] in ("APPROVE", "DOWNSIZE") and v["adjusted_qty"] >= 1:
                g = mk_trade("A", date, s, side, v["adjusted_qty"], entry, exit_, stop, policy, v["verdict"], why)
                gated.append(g)
                gp += g["pnl"]
        eq += dp
        geq += gp
        pnl[date], gpnl[date] = dp, gp
    return trades, gated, pnl, gpnl


# ---------------------------------------------------------------- sleeve B (60-min, close-indexed)
def close_indexed(df):
    idx = df.index + pd.Timedelta(minutes=60)
    cap = df.index.normalize() + pd.Timedelta(hours=16)
    out = df.copy()
    out.index = pd.DatetimeIndex([min(a, b) for a, b in zip(idx, cap)])
    return out


def run_b(h1, daily, dates, policy):
    ci = {s: close_indexed(df) for s, df in h1.items()}
    sess = {s: {d: g for d, g in df.groupby(df.index.date)} for s, df in ci.items()}
    eq = geq = 100000.0
    trades, gated, pnl, gpnl = [], [], {}, {}
    for date in dates:
        dly = trailing(daily, date, inclusive=False)
        st0 = base_state(eq, "10:30", None, "FULL")
        regime_ = safe_regime(dly, policy, st0)
        done = set()
        dp = gp = 0.0
        for chk in B_CHECKS:
            h, m = map(int, chk.split(":"))
            intraday, quotes, rest = {}, {}, {}
            now_ts = None
            for s in B_SYMS:
                if s in done:
                    continue
                day = sess.get(s, {}).get(date)
                if day is None or len(day) == 0:
                    continue
                cutoff = day.index[0].normalize() + pd.Timedelta(hours=h, minutes=m)
                today = day[day.index <= cutoff]
                if len(today) < 1 or today.index[-1] != cutoff:
                    continue
                prior_days = [d for d in sess[s] if d < date][-15:]
                prior = pd.concat([sess[s][d] for d in prior_days]) if prior_days else today.iloc[:0]
                intraday[s] = pd.concat([prior, today])
                now_ts = float(cutoff.timestamp())
                quotes[s] = {"price": float(today["close"].iloc[-1]), "market_cap": CAP, "quote_ts": now_ts}
                rest[s] = day[day.index > cutoff]
            if not intraday:
                continue
            state = base_state(eq, chk, now_ts, regime_)
            market = {"state": state, "intraday": intraday, "daily": dly, "quotes": quotes,
                      "universe": bt.UNIVERSE, "universe_meta": bt.UMETA}
            for p in sleeve_index_momentum.generate(market, policy):
                s = risk_gate.split_symbol(p["symbol"])[1]
                if s in done:
                    continue
                done.add(s)
                v = risk_gate.evaluate(p, state, policy)
                entry, stop, side = p["price"], p["stop_price"], p["side"]
                exit_, why = (float(rest[s]["close"].iloc[-1]) if len(rest[s]) else entry), "close"
                for bar in rest[s].itertuples():
                    if (side == "BUY" and bar.low <= stop) or (side == "SELL" and bar.high >= stop):
                        exit_, why = stop, "stop"
                        break
                t = mk_trade("B", date, s, side, p["qty"], entry, exit_, stop, policy, v["verdict"], why)
                t["check"] = chk
                trades.append(t)
                dp += t["pnl"]
                if v["verdict"] in ("APPROVE", "DOWNSIZE") and v["adjusted_qty"] >= 1:
                    g = mk_trade("B", date, s, side, v["adjusted_qty"], entry, exit_, stop, policy, v["verdict"], why)
                    gated.append(g)
                    gp += g["pnl"]
        eq += dp
        geq += gp
        pnl[date], gpnl[date] = dp, gp
    return trades, gated, pnl, gpnl


# ---------------------------------------------------------------- sleeve C (daily, regime-gated)
def run_c(daily, dates, policy, regime_gate=True, use_gate=False, postures=None):
    eq = 100000.0
    open_pos, trades, pnl, mtm_prev = [], [], {}, 0.0
    gap_trades = []
    for date in dates:
        dly = trailing(daily, date, inclusive=True)
        dly = {s: df for s, df in dly.items() if df.index[-1].date() == date or s == "VIX"}
        now_ts = float(pd.Timestamp(date).timestamp())
        realized = 0.0
        still = []
        for p in open_pos:
            df = dly.get(p["symbol"])
            if df is None or len(df) == 0:
                still.append(p)
                continue
            bar = df.iloc[-1]
            p["days"] += 1
            ema10 = float(indicators.ema(df["close"], 10).iloc[-1])
            exit_ = why = None
            if float(bar["low"]) <= p["stop"]:
                exit_, why = p["stop"], "stop"
            elif float(bar["close"]) < ema10 and p["days"] >= 2:
                exit_, why = float(bar["close"]), "ema10"
            elif p["days"] >= 5:
                exit_, why = float(bar["close"]), "max_hold"
            if exit_ is not None:
                t = mk_trade("C", p["date"], p["symbol"], "BUY", p["qty"], p["entry"], exit_, p["stop"], policy,
                             p["gate"], why)
                t["exit_date"] = str(date)
                trades.append(t)
                realized += t["pnl"]
                if why == "stop" and float(bar["open"]) < p["stop"]:
                    gx = float(bar["open"])
                else:
                    gx = exit_
                gap_trades.append(mk_trade("C", p["date"], p["symbol"], "BUY", p["qty"], p["entry"], gx, p["stop"],
                                           policy, p["gate"], why))
            else:
                still.append(p)
        open_pos = still
        eq += realized
        state = base_state(eq, "15:30", now_ts, "FULL")
        state["positions"] = [{"symbol": f"US.{p['symbol']}", "qty": p["qty"], "cost_price": p["entry"],
                               "stop_price": p["stop"], "sleeve": "C"} for p in open_pos]
        if regime_gate:
            state["regime"] = postures[date] if postures is not None else safe_regime(dly, policy, state)
        if state["regime"] == "FULL" and len(open_pos) < 4:
            quotes = {s: {"price": float(df["close"].iloc[-1]), "market_cap": CAP, "quote_ts": now_ts}
                      for s, df in dly.items()}
            market = {"state": state, "daily": dly, "intraday": {}, "quotes": quotes, "universe": bt.UNIVERSE,
                      "universe_meta": bt.UMETA}
            for p in sleeve_swing.generate(market, policy):
                code = risk_gate.split_symbol(p["symbol"])[1]
                if any(o["symbol"] == code for o in open_pos):
                    continue
                v = risk_gate.evaluate(p, state, policy)
                ok = v["verdict"] in ("APPROVE", "DOWNSIZE") and v["adjusted_qty"] >= 1
                if use_gate and not ok:
                    continue
                qty = v["adjusted_qty"] if use_gate else p["qty"]
                open_pos.append({"symbol": code, "qty": qty, "entry": p["price"], "stop": p["stop_price"],
                                 "days": 0, "date": date, "gate": v["verdict"]})
        mtm = 0.0
        for p in open_pos:
            df = dly.get(p["symbol"])
            if df is not None and len(df):
                mtm += p["qty"] * (float(df["close"].iloc[-1]) - p["entry"])
        pnl[date] = realized + mtm - mtm_prev
        mtm_prev = mtm
    last = dates[-1]
    for p in open_pos:
        df = daily[p["symbol"]]
        df = df[df.index.date <= last]
        t = mk_trade("C", p["date"], p["symbol"], "BUY", p["qty"], p["entry"], float(df["close"].iloc[-1]),
                     p["stop"], policy, p["gate"], "end_of_data")
        t["exit_date"] = str(last)
        trades.append(t)
        gap_trades.append(t)
        pnl[last] = pnl.get(last, 0.0) + (t["pnl"] - p["qty"] * (float(df["close"].iloc[-1]) - p["entry"]))
    return trades, pnl, gap_trades


def daily_postures(daily, dates, policy):
    out = {}
    for d in dates:
        dly = trailing(daily, d, inclusive=True)
        dly = {s: df for s, df in dly.items() if df.index[-1].date() == d or s == "VIX"}
        out[d] = safe_regime(dly, policy, base_state(100000.0, "15:30", None, "FULL"))
    return out


def regime_filter_report(daily, postures, dates):
    spy = daily["SPY"]["close"]
    spy = spy[[d.date() in set(dates) for d in spy.index]]
    days = [d.date() for d in spy.index]
    nxt = spy.pct_change().shift(-1)
    rows = {}
    for post in ("FULL", "CAUTIOUS", "DEFENSE", "LOCKDOWN"):
        r = [float(nxt.iloc[i]) for i, d in enumerate(days) if postures.get(d) == post and pd.notna(nxt.iloc[i])]
        rows[post] = {"n": len(r), "mean_next_day_pct": round(float(np.mean(r)) * 100, 4) if r else None,
                      "ann_vol_pct": round(float(np.std(r, ddof=1)) * math.sqrt(252) * 100, 2) if len(r) > 1 else None}

    def strat(mask_days):
        rets = []
        for i, d in enumerate(days[:-1]):
            rets.append(float(nxt.iloc[i]) if (mask_days is None or postures.get(d) == "FULL") else 0.0)
        s = pd.Series(rets)
        eq = (1 + s).cumprod()
        sd = s.std(ddof=1)
        return {"return_pct": round((eq.iloc[-1] - 1) * 100, 2),
                "sharpe": round(float(s.mean() / sd * math.sqrt(252)), 3) if sd > 0 else 0.0,
                "max_dd_pct": round(float(((eq - eq.cummax()) / eq.cummax()).min()) * 100, 2),
                "days_invested": int(sum(1 for d in days[:-1] if mask_days is None or postures.get(d) == "FULL"))}

    by_year = {}
    for y in sorted({d.year for d in days}):
        yd = [d for d in days if d.year == y]
        cnt = {p: sum(1 for d in yd if postures.get(d) == p) for p in ("FULL", "CAUTIOUS", "DEFENSE", "LOCKDOWN")}
        idx = [i for i, d in enumerate(days[:-1]) if d.year == y]
        bh = [float(nxt.iloc[i]) for i in idx]
        fl = [float(nxt.iloc[i]) if postures.get(days[i]) == "FULL" else 0.0 for i in idx]
        by_year[y] = {"postures": cnt, "spy_bh_pct": round((np.prod([1 + x for x in bh]) - 1) * 100, 2) if bh else None,
                      "spy_full_only_pct": round((np.prod([1 + x for x in fl]) - 1) * 100, 2) if fl else None}
    return {"conditional_next_day": rows, "spy_buy_hold": strat(None), "spy_full_only": strat("FULL"),
            "by_year": by_year}


def by_year(trades, pnl, dates):
    out = {}
    for y in sorted({d.year for d in dates}):
        yd = [d for d in dates if d.year == y]
        tr = [t for t in trades if t["date_obj"].year == y]
        out[y] = {**r_stats(tr), **curve_stats(pnl, yd)}
    return out


def spy_bh(daily, dates):
    """$100k SPY bought at the close before dates[0]; per-session P&L."""
    spy = daily["SPY"]["close"]
    sh = last = None
    pnl = {}
    for d in dates:
        i = spy.index.searchsorted(pd.Timestamp(d), side="right") - 1
        px = float(spy.iloc[i])
        if sh is None:
            last = float(spy.iloc[max(0, i - 1)])
            sh = 100000.0 / last
        pnl[d] = sh * (px - last)
        last = px
    return pnl


def combined(results, weights, daily, spans):
    active = [k for k in ("A", "B", "C") if weights.get(k, 0) > 0]
    if not active:
        return {"active": [], "note": "every backtested sleeve has weight 0"}
    common = sorted(set.intersection(*[set(spans[k]) for k in active]))
    oos_all = set.intersection(*[set(results[k]["oos_dates"]) for k in active])
    out = {"active": active, "weights": {k: weights[k] for k in active}}
    for name, dates in (("full_span", common), ("oos_part", [d for d in common if d in oos_all])):
        if not dates:
            out[name] = None
            continue
        ds = set(dates)
        pnl = {d: sum(weights[k] * results[k]["pnl"].get(d, 0.0) for k in active) for d in dates}
        tr = [t for k in active for t in results[k]["trades"] if t["date_obj"] in ds]
        weeks = {}
        for t in tr:
            weeks.setdefault(tuple(pd.Timestamp(t["date_obj"]).isocalendar()[:2]), set()).add(t["symbol"])
        all_weeks = sorted({tuple(pd.Timestamp(d).isocalendar()[:2]) for d in dates})
        dist = [len(weeks.get(w, set())) for w in all_weeks]
        out[name] = {"sessions": len(dates), "first": str(dates[0]), "last": str(dates[-1]),
                     **curve_stats(pnl, dates), "trades": len(tr),
                     "trades_per_day": round(len(tr) / len(dates), 3),
                     "distinct_tickers_per_week_mean": round(float(np.mean(dist)), 2),
                     "distinct_tickers_per_week_min": int(min(dist)),
                     "weeks_with_3plus_tickers": int(sum(1 for x in dist if x >= 3)),
                     "weeks": len(dist), "spy_buy_hold": curve_stats(spy_bh(daily, dates), dates)}
    return out


def strip(trades):
    return [{k: v for k, v in t.items() if k != "date_obj"} for t in trades]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--segment", choices=["is", "all"], required=True)
    args = ap.parse_args(argv)
    policy = bt.backtest_policy()
    daily, m5, h1, manifest, missing = load()

    a_dates = [d for d, g in m5["QQQ"].groupby(m5["QQQ"].index.date) if len(g) >= 70]
    b_dates = sorted({d for d in h1["QQQ"].index.date})
    c_dates = [d.date() for d in daily["SPY"].index if pd.Timestamp("2010-01-04").date() <= d.date() <= END]
    spans = {"A": a_dates, "B": b_dates, "C": c_dates}
    splits = {k: split(v) for k, v in spans.items()}
    if args.segment == "is":
        res = {}
        for k in ("A", "B"):
            fn = run_a if k == "A" else run_b
            src = m5 if k == "A" else h1
            tr, ga, pnl, gp = fn(src, daily, splits[k][0], policy)
            res[k] = {"sessions": len(splits[k][0]), **r_stats(tr), "gated": r_stats(ga)}
        cis = splits["C"][0]
        post = daily_postures(daily, cis, policy)
        tr, pnl, _ = run_c(daily, cis, policy, regime_gate=True, postures=post)
        res["C"] = {"sessions": len(cis), **r_stats(tr),
                    "postures": {p: sum(1 for v in post.values() if v == p) for p in ("FULL", "CAUTIOUS", "DEFENSE", "LOCKDOWN")}}
        print(json.dumps({"segment": "in-sample smoke only", "missing": missing, "results": res}, default=str))
        return 0

    results = {}
    for k in ("A", "B"):
        fn = run_a if k == "A" else run_b
        src = m5 if k == "A" else h1
        tr, ga, pnl, gp = fn(src, daily, spans[k], policy)
        results[k] = {"trades": tr, "gated": ga, "pnl": pnl, "gpnl": gp, "oos_dates": splits[k][1],
                      "segments": segment_report(tr, ga, pnl, gp, *splits[k])}
    post = daily_postures(daily, c_dates, policy)
    tr, pnl, gap = run_c(daily, c_dates, policy, regime_gate=True, postures=post)
    trg, pnlg, _ = run_c(daily, c_dates, policy, regime_gate=True, use_gate=True, postures=post)
    tr_full, pnl_full, _ = run_c(daily, c_dates, policy, regime_gate=False)
    results["C"] = {"trades": tr, "gated": trg, "pnl": pnl, "gpnl": pnlg, "oos_dates": splits["C"][1],
                    "segments": segment_report(tr, trg, pnl, pnlg, *splits["C"])}
    cis, coos = splits["C"]
    c_context = {"always_full": {"is": r_stats([t for t in tr_full if t["date_obj"] in set(cis)]),
                                 "oos": r_stats([t for t in tr_full if t["date_obj"] in set(coos)])},
                 "gap_adjusted_stop_fills": {"oos": r_stats([t for t in gap if t["date_obj"] in set(coos)])},
                 "by_year": by_year(tr, pnl, c_dates),
                 "by_year_always_full": by_year(tr_full, pnl_full, c_dates)}
    weights = {k: weight_rule(results[k]["segments"]["oos"]["shadow"]) for k in ("A", "B", "C")}
    comb = combined(results, weights, daily, spans)
    regime_rep = regime_filter_report(daily, post, c_dates)
    out = {"protocol": "docs/backtest-protocol.md @ 734d4e3", "end_date": str(END), "missing": missing,
           "manifest": manifest,
           "sleeves": {k: {"segments": results[k]["segments"],
                           "oos_trades": strip([t for t in results[k]["trades"] if t["date_obj"] in set(results[k]["oos_dates"])]) if k != "C" else None}
                       for k in results},
           "c_context": c_context, "regime_filter": regime_rep, "weights": weights, "combined": comb,
           "a_symbols_traded": sorted({t["symbol"] for t in results["A"]["trades"]}),
           "b_checks": B_CHECKS}
    OUT.write_text(json.dumps(out, indent=1, default=str))
    trades_dir = ROOT / "backtest" / "protocol_trades.json"
    trades_dir.write_text(json.dumps({k: strip(results[k]["trades"]) for k in results}, default=str))
    print(json.dumps({"weights": weights,
                      "oos": {k: results[k]["segments"]["oos"]["shadow"] for k in results},
                      "combined": comb}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
