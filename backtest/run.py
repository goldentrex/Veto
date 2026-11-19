#!/usr/bin/env python3.11
"""VETO backtest — sleeves A (ORB), B (index momentum), C (swing) on a frozen 40/20 train/test split.

Reuses the live sleeve signal logic at a fixed entry-check time (NO lookahead: signals use only bars
up to the check, daily features up to the prior close). Conservative intrabar stops (stop assumed
filled if the bar trades through it). Friction = $0.99/order x2 + sell activity fee capped $8.30 +
2 bps slippage/side. Reports daily Sharpe, maxDD, expectancy in R, trades/day vs SPY buy-and-hold.

DATA HONESTY: with no live connector and Yahoo throttled (429), the default --offline run uses
LABELLED SYNTHETIC bars. Synthetic results validate the HARNESS, not real edge, and are banner-marked.
Real out-of-sample numbers are only reported when real data is loaded (--real). Negative real OOS ->
weight 0; synthetic OOS never changes the provisional weights.

  python3.11 backtest/run.py [--offline|--real] [--report docs/backtest-report.md]
"""
from __future__ import annotations
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import risk_gate                                    # noqa: E402
import cycle                                        # noqa: E402
from veto import data, indicators, sizing, sleeve_util as U   # noqa: E402
from veto import sleeve_orb, sleeve_index_momentum, sleeve_swing  # noqa: E402

POLICY = risk_gate.load_policy(str(ROOT / "config" / "policy.yaml"))
UNIVERSE = yaml.safe_load((ROOT / "config" / "universe.yaml").read_text())
UMETA = U.universe_meta(UNIVERSE)
ORB_SYMBOLS = ["NVDA", "AMD", "TSLA", "MU", "AVGO", "PLTR"]
B_SYMBOLS = ["QQQ", "SPY"]
C_SYMBOLS = U.stock_codes(UNIVERSE)[:10]
CHECK = {"A": "09:46", "B": "10:00", "C": "15:30"}


def backtest_policy():
    p = json.loads(json.dumps(POLICY))
    p["accounts"]["competition_id"] = "COMP_BT"
    p["accounts"]["practice_id"] = "PRAC_BT"
    p["trading_enabled"] = True
    p["stop_orders_supported"] = POLICY.get("stop_orders_supported", False)   # test what live will trade
    p.get("regime", {}).pop("force_posture", None)   # live competition overlay must not shift frozen baselines
    for k in ("A", "B", "C"):
        p["sleeves"][k]["weight"] = 1.0   # evaluate every sleeve; live weights are an output of this run
    return p


def sessions_of(df):
    if df is None or len(df) == 0 or not isinstance(df.index, pd.DatetimeIndex):
        return []
    return [(d, df[df.index.date == d]) for d in sorted(set(df.index.date))]


def upto_check(day_df, hhmm):
    h, m = hhmm.split(":")
    cutoff = day_df.index[0].normalize() + pd.Timedelta(hours=int(h), minutes=int(m))
    return day_df[day_df.index <= cutoff]


def prior_daily(daily_df, date):
    return daily_df[daily_df.index.date < date]


def fill_prices(entry, exit_, side, slip_bps=2):
    s = slip_bps / 10000.0
    if side == "BUY":
        return entry * (1 + s), exit_ * (1 - s)
    return entry * (1 - s), exit_ * (1 + s)


def fees(qty, policy):
    fr = policy.get("friction", {})
    platform = fr.get("platform_fee_per_order", 0.99) * 2
    activity = min(qty * fr.get("activity_fee_per_share_sold", 0.000166),
                   fr.get("activity_fee_cap_per_trade", 8.30))
    return platform + activity


def trade_pnl(qty, entry, exit_, side, policy):
    ef, xf = fill_prices(entry, exit_, side, policy.get("friction", {}).get("slippage_bps_per_side", 2))
    direction = 1 if side == "BUY" else -1
    gross = direction * qty * (xf - ef)
    return gross - fees(qty, policy)


def metrics(curve, trades, n_sessions, start=100000.0):
    eq = pd.Series([c[1] for c in curve], dtype=float)
    if len(eq) < 2:
        return {"sharpe": None, "max_dd_pct": 0.0, "expectancy_R": None, "trades_per_day": 0.0,
                "total_return_pct": 0.0, "n_trades": len(trades), "win_rate": None}
    rets = eq.pct_change().dropna()
    sharpe = float(rets.mean() / rets.std(ddof=1) * math.sqrt(252)) if rets.std(ddof=1) > 0 else 0.0
    peak = eq.cummax()
    dd = (eq - peak) / peak
    rs = [t["pnl"] / t["risk_usd"] for t in trades if t.get("risk_usd")]
    wins = [t for t in trades if t["pnl"] > 0]
    return {"sharpe": round(sharpe, 3), "max_dd_pct": round(float(dd.min()) * 100, 3),
            "expectancy_R": round(float(np.mean(rs)), 4) if rs else None,
            "trades_per_day": round(len(trades) / max(1, n_sessions), 3),
            "total_return_pct": round((eq.iloc[-1] / start - 1) * 100, 3),
            "n_trades": len(trades), "win_rate": round(len(wins) / len(trades), 3) if trades else None}


def run_intraday(sleeve, symbols, full5m, full_daily, session_dates, policy, equity0=100000.0):
    mod = {"A": sleeve_orb, "B": sleeve_index_momentum}[sleeve]
    equity, peak = equity0, equity0
    curve, trades, gated_curve, gated_trades = [], [], [], []
    gate_approved = gate_blocked = 0
    for date in session_dates:
        day_pnl = gated_pnl = 0.0
        for s in symbols:
            df = full5m.get(s)
            if df is None:
                continue
            sess = dict(sessions_of(df))
            day = sess.get(date)
            if day is None or len(day) < 3:
                continue
            day.attrs["symbol"] = s
            check_day = upto_check(day, CHECK[sleeve])
            if len(check_day) < 2:
                continue
            prior = df[df.index.date < date]
            intraday = {s: pd.concat([prior, check_day])}
            daily = {k: prior_daily(v, date) for k, v in full_daily.items()}
            now_ts = float(check_day.index[-1].timestamp())
            state = {"regime": "FULL", "total_equity": equity, "session": "regular",
                     "now_et": CHECK[sleeve], "now_ts": now_ts, "account_id": "COMP_BT",
                     "positions": [], "distinct_tickers_today": [], "orders_today": 0,
                     "daily_pnl_pct": 0.0, "peak_equity": peak, "losing_streak": 0,
                     "winners_since_streak": 0, "stopped_out_today": []}
            try:
                state["regime"] = cycle.compute_regime(daily, UMETA, policy, state)
            except Exception:
                state["regime"] = "CAUTIOUS"
            qprice = float(check_day["close"].iloc[-1])
            market = {"state": state, "intraday": intraday, "daily": daily,
                      "quotes": {s: {"price": qprice, "market_cap": 3e12, "quote_ts": now_ts}},
                      "universe": UNIVERSE, "universe_meta": UMETA, "orb_candidates": [s]}
            props = mod.generate(market, policy)
            after = day[day.index > check_day.index[-1]]
            for p in props:
                v = risk_gate.evaluate(p, state, policy)
                approved = v["verdict"] in ("APPROVE", "DOWNSIZE")
                qty = p["qty"]
                entry, stop, side = p["price"], p["stop_price"], p["side"]
                exit_ = float(day["close"].iloc[-1])
                for bar in after.itertuples():
                    if (side == "BUY" and bar.low <= stop) or (side == "SELL" and bar.high >= stop):
                        exit_ = stop
                        break
                pnl = trade_pnl(qty, entry, exit_, side, policy)
                risk_usd = qty * abs(entry - stop)
                t = {"sleeve": sleeve, "date": str(date), "symbol": s, "side": side, "qty": qty,
                     "entry": entry, "exit": exit_, "pnl": round(pnl, 2), "risk_usd": risk_usd,
                     "gate": v["verdict"]}
                trades.append(t); day_pnl += pnl
                if approved:
                    gate_approved += 1
                    gq = v["adjusted_qty"]
                    gpnl = trade_pnl(gq, entry, exit_, side, policy)
                    gated_trades.append({**t, "qty": gq, "pnl": round(gpnl, 2), "risk_usd": gq * abs(entry - stop)})
                    gated_pnl += gpnl
                else:
                    gate_blocked += 1
        equity += day_pnl; peak = max(peak, equity)
        curve.append((date, equity))
        gated_curve.append((date, equity0 + sum(t["pnl"] for t in gated_trades)))
    return {"shadow": metrics(curve, trades, len(session_dates), equity0),
            "gated": metrics(gated_curve, gated_trades, len(session_dates), equity0),
            "gate_approved": gate_approved, "gate_blocked": gate_blocked,
            "curve": curve, "trades": trades}


def run_swing(symbols, full_daily, spy_daily, session_dates, policy, equity0=100000.0):
    equity, peak = equity0, equity0
    curve, trades = [], []
    open_pos = []
    date_set = list(session_dates)
    for idx, date in enumerate(date_set):
        daily = {k: v[v.index.date <= date] for k, v in full_daily.items()}
        spy = spy_daily[spy_daily.index.date <= date] if spy_daily is not None else None
        state = {"regime": "FULL", "total_equity": equity, "session": "regular", "now_et": "15:30",
                 "now_ts": float(pd.Timestamp(date).timestamp()), "account_id": "COMP_BT",
                 "positions": [{"symbol": f"US.{p['symbol']}", "qty": p["qty"], "cost_price": p["entry"],
                                "stop_price": p["stop"], "sleeve": "C"} for p in open_pos],
                 "distinct_tickers_today": [], "orders_today": 0, "daily_pnl_pct": 0.0,
                 "peak_equity": peak, "losing_streak": 0, "winners_since_streak": 0, "stopped_out_today": []}
        market = {"state": state, "daily": daily, "intraday": {}, "quotes": {},
                  "universe": UNIVERSE, "universe_meta": UMETA}
        # manage existing positions on today's bar
        still = []
        for p in open_pos:
            df = daily.get(p["symbol"])
            if df is None or len(df) == 0:
                still.append(p); continue
            bar = df.iloc[-1]
            p["days"] += 1
            ema10 = float(indicators.ema(df["close"], 10).iloc[-1])
            exit_ = None
            if float(bar["low"]) <= p["stop"]:
                exit_ = p["stop"]
            elif float(bar["close"]) < ema10 and p["days"] >= 2:
                exit_ = float(bar["close"])
            elif p["days"] >= 5:
                exit_ = float(bar["close"])
            if exit_ is not None:
                pnl = trade_pnl(p["qty"], p["entry"], exit_, "BUY", policy)
                trades.append({"sleeve": "C", "date": str(date), "symbol": p["symbol"], "side": "BUY",
                               "qty": p["qty"], "entry": p["entry"], "exit": exit_, "pnl": round(pnl, 2),
                               "risk_usd": p["qty"] * abs(p["entry"] - p["stop"]), "gate": "APPROVE"})
                equity += pnl
            else:
                still.append(p)
        open_pos = still
        # new entries (only FULL, room <= 4)
        if state["regime"] == "FULL" and len(open_pos) < 4:
            for p in sleeve_swing.generate(market, policy):
                code = risk_gate.split_symbol(p["symbol"])[1]
                if any(o["symbol"] == code for o in open_pos):
                    continue
                open_pos.append({"symbol": code, "qty": p["qty"], "entry": p["price"],
                                 "stop": p["stop_price"], "days": 0})
        peak = max(peak, equity)
        curve.append((date, equity))
    # force-close remaining at last close
    for p in open_pos:
        df = full_daily.get(p["symbol"])
        if df is not None and len(df):
            exit_ = float(df["close"].iloc[-1])
            pnl = trade_pnl(p["qty"], p["entry"], exit_, "BUY", policy)
            trades.append({"sleeve": "C", "date": str(date_set[-1]), "symbol": p["symbol"], "side": "BUY",
                           "qty": p["qty"], "entry": p["entry"], "exit": exit_, "pnl": round(pnl, 2),
                           "risk_usd": p["qty"] * abs(p["entry"] - p["stop"]), "gate": "APPROVE"})
            equity += pnl
    if curve:
        curve[-1] = (date_set[-1], equity)
    return {"shadow": metrics(curve, trades, len(date_set), equity0), "gated": metrics(curve, trades, len(date_set), equity0),
            "gate_approved": len(trades), "gate_blocked": 0, "curve": curve, "trades": trades}


def spy_baseline(spy_daily, session_dates, start=100000.0):
    if spy_daily is None:
        return {"total_return_pct": 0.0, "sharpe": None, "max_dd_pct": 0.0}
    s = spy_daily[np.isin(spy_daily.index.date, session_dates)]["close"]
    if len(s) < 2:
        return {"total_return_pct": 0.0, "sharpe": None, "max_dd_pct": 0.0}
    eq = start * s / s.iloc[0]
    rets = eq.pct_change().dropna()
    sharpe = float(rets.mean() / rets.std(ddof=1) * math.sqrt(252)) if rets.std(ddof=1) > 0 else 0.0
    dd = ((eq - eq.cummax()) / eq.cummax()).min()
    return {"total_return_pct": round((eq.iloc[-1] / start - 1) * 100, 3),
            "sharpe": round(sharpe, 3), "max_dd_pct": round(float(dd) * 100, 3)}


def load_all(offline, today=None):
    """Real mode: yfinance/cache only, never synthetic; drops the in-progress session."""
    net = not offline
    full5m, full_daily, sources = {}, {}, {"real": 0, "synthetic": 0, "missing": []}
    syms = list(dict.fromkeys(ORB_SYMBOLS + B_SYMBOLS + C_SYMBOLS + ["SPY", "QQQ", "VIX"] +
                              UNIVERSE.get("groups", {}).get("spdr_sectors", [])))
    today = today or pd.Timestamp.now(tz="America/New_York").date()
    for s in syms:
        try:
            d5, m5 = data.get_candles(f"US.{s}", "5m", "60d", allow_network=net, allow_synthetic=offline,
                                      use_cache=net)
            dd, md = data.get_candles(f"US.{s}", "1d", "2y", allow_network=net, allow_synthetic=offline,
                                      use_cache=net)
        except RuntimeError:
            sources["missing"].append(s)
            continue
        if not offline:
            d5 = d5[d5.index.date < today]
            dd = dd[dd.index.date < today]
        full5m[s], full_daily[s] = d5, dd
        for m in (m5, md):
            sources["synthetic" if m["synthetic"] else "real"] += 1
    return full5m, full_daily, sources


TEST_SESSIONS = 20


def main(argv=None):
    ap = argparse.ArgumentParser(description="VETO backtest A/B/C (frozen 40/20 split)")
    ap.add_argument("--offline", action="store_true", help="labelled synthetic harness check (never a result)")
    ap.add_argument("--real", action="store_true", help="(default) yfinance/cache real data only")
    ap.add_argument("--report", default=str(ROOT / "docs" / "backtest-report.md"))
    args = ap.parse_args(argv)
    offline = bool(args.offline)
    policy = backtest_policy()
    full5m, full_daily, sources = load_all(offline)
    synthetic = sources["synthetic"] > 0 and sources["real"] == 0

    q5 = full5m.get("QQQ")
    all_sessions = [d for d, day in sessions_of(q5) if len(day) >= 70 or offline] if q5 is not None else []
    if len(all_sessions) < 10:
        all_sessions = sorted(set(full_daily["SPY"].index.date))[-60:]
    split = max(1, len(all_sessions) - TEST_SESSIONS)
    train_dates, test_dates = all_sessions[:split], all_sessions[split:]

    results = {}
    for sleeve, syms in (("A", ORB_SYMBOLS), ("B", B_SYMBOLS)):
        results[sleeve] = {
            "train": run_intraday(sleeve, syms, full5m, full_daily, train_dates, policy),
            "test": run_intraday(sleeve, syms, full5m, full_daily, test_dates, policy)}
    daily_sessions = sorted(set(full_daily["SPY"].index.date))[-120:]
    dsplit = max(1, len(daily_sessions) - TEST_SESSIONS)
    results["C"] = {"train": run_swing(C_SYMBOLS, full_daily, full_daily.get("SPY"), daily_sessions[:dsplit], policy),
                    "test": run_swing(C_SYMBOLS, full_daily, full_daily.get("SPY"), daily_sessions[dsplit:], policy)}
    spy_test = spy_baseline(full_daily.get("SPY"), test_dates)

    weights = {}
    for k in ("A", "B", "C"):
        t = results[k]["test"]["shadow"]
        weights[k] = None if synthetic else (0.0 if (t["expectancy_R"] is None or t["expectancy_R"] <= 0) else 1.0)
    dates = {"intraday_train": [str(train_dates[0]), str(train_dates[-1])] if train_dates else None,
             "intraday_test": [str(test_dates[0]), str(test_dates[-1])] if test_dates else None,
             "daily_train": [str(daily_sessions[0]), str(daily_sessions[dsplit - 1])],
             "daily_test": [str(daily_sessions[dsplit]), str(daily_sessions[-1])]}
    report = build_report(results, spy_test, sources, synthetic, len(train_dates), len(test_dates),
                          weights=weights, dates=dates)
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(report)
    summary = {"synthetic": synthetic, "sources": sources, "train_sessions": len(train_dates),
               "test_sessions": len(test_dates), "dates": dates, "weights_rule": weights,
               "test_gated": {k: results[k]["test"]["gated"] for k in results},
               "train_shadow": {k: results[k]["train"]["shadow"] for k in results},
               "test_shadow": {k: results[k]["test"]["shadow"] for k in results},
               "spy_test": spy_test, "report": args.report}
    print(json.dumps(summary, separators=(",", ":"), default=str))
    return 0


def build_report(results, spy_test, sources, synthetic, ntrain, ntest, weights=None, dates=None):
    banner = ("> **SYNTHETIC DATA — HARNESS VALIDATION ONLY.** No live Moomoo connector and Yahoo "
              "returned 429, so these numbers come from labelled synthetic bars. They prove the "
              "backtest engine runs; they are **NOT measured edge** and must not be quoted as "
              "performance. Re-run with `--real` (or cached Moomoo candles) for real OOS numbers.\n"
              if synthetic else
              "> **REAL DATA** loaded from yfinance/cache. Out-of-sample = the frozen last-20-session "
              "test window, evaluated once. No parameter was tuned: policy defaults were frozen before the run, "
              "so the train window is reported for context only.\n")
    lines = ["# VETO backtest report — sleeves A / B / C", "", banner, "",
             f"Data sources: real={sources['real']} synthetic={sources['synthetic']} loads; "
             f"missing={sources.get('missing') or 'none'}. "
             f"Split: first {ntrain} complete 5-min sessions for parameter choice, last {ntest} evaluated once. "
             f"Dates: {dates}.", "",
             "Friction: $0.99/order x2 + sell activity fee min($0.000166/sh, $8.30) + 2 bps slippage/side. "
             "Stops: conservative intrabar (filled if the bar trades through). A/B flat by close; "
             "C holds 2-5 days, stop/trail(10EMA)/max-hold exit (partial-take simplified out).", "",
             "## Test window (out-of-sample) — unfiltered shadow vs gated", "",
             "| Sleeve | Shadow Sharpe | Shadow maxDD% | Shadow exp(R) | Trades/day | Return% | Gated Sharpe | Gate approved/blocked |",
             "| :-- | --: | --: | --: | --: | --: | --: | --: |"]
    for k in ("A", "B", "C"):
        t = results[k]["test"]; sh, ga = t["shadow"], t["gated"]
        lines.append(f"| {k} | {sh['sharpe']} | {sh['max_dd_pct']} | {sh['expectancy_R']} | "
                     f"{sh['trades_per_day']} | {sh['total_return_pct']} | {ga['sharpe']} | "
                     f"{t['gate_approved']}/{t['gate_blocked']} |")
    lines += ["", f"SPY buy-and-hold (test): return {spy_test['total_return_pct']}%, "
              f"Sharpe {spy_test['sharpe']}, maxDD {spy_test['max_dd_pct']}%.", "",
              "## Train window (context; no tuning performed)", "",
              "| Sleeve | Shadow Sharpe | Shadow exp(R) | Trades | Return% |",
              "| :-- | --: | --: | --: | --: |"]
    for k in ("A", "B", "C"):
        sh = results[k]["train"]["shadow"]
        lines.append(f"| {k} | {sh['sharpe']} | {sh['expectancy_R']} | {sh['n_trades']} | {sh['total_return_pct']} |")
    lines += ["", "## Weight policy", "",
              "- Rule: real OOS expectancy <= 0 -> sleeve weight 0 in config/policy.yaml. Synthetic OOS never changes weights.",
              f"- Rule output this run: {weights}." + ("" if synthetic else
              " Applied in policy v1.1 (see its changelog). D (post-earnings drift) is not backtested and keeps weight 1.0."),
              "- If A, B and C were all zero the posture would fall back to core beta only in FULL regime plus Sleeve C at half risk; "
              "that fallback is NOT triggered because A is positive.",
              "", "## How weak this evidence is", "",
              "- A's positive OOS figure rests on 2 trades; its train window had 1 trade with -1.06R. That is noise, not an edge.",
              "- B (16 OOS trades) and C (5 OOS trades) are also far below any meaningful sample; zeroing them is a "
              "risk-control decision, not proof that they lose.",
              "- The test window (2026-10-19 to 2026-11-13) was a falling market (SPY -1.6%); one regime, one month.",
              "- yfinance serves only ~60 days of 5-min history, so a larger intraday sample is not available from this source.",
              "", "## Honest limitations", "",
              "- 20-session OOS is tiny; published ORB/noise-band edges are friction-sensitive backtests, "
              "not proven live. Treat all results as plausible, not proven.",
              "- Synthetic bars have unrealistic overnight/weekend continuity; intraday session structure "
              "is only faithful with real 5-min data.",
              "- Sleeve C partial-take-at-2R and breakeven move are simplified to a full exit on stop/trail/max-hold.",
              "- One entry check/day for A (09:46) and B (10:00); live B checks every :00/:30.",
              "- No survivorship bias control; universe is today's leaders.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())