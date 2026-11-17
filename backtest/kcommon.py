"""Shared helpers for the K1/K2/K3 runs: sleeve C with gap-adjusted stop fills as the PRIMARY
model (Prompt 04 decision: no resting stops, a gap through the soft stop fills at the open)."""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backtest"))

import protocol_run as pr                            # noqa: E402
import run as bt                                     # noqa: E402
import risk_gate                                     # noqa: E402
from veto import indicators, sleeve_swing             # noqa: E402


def run_c_gap(daily, dates, policy, postures=None):
    """pr.run_c with the gap-adjusted fill model: a bar opening through the stop fills at the open.
    Returns (trades, pnl); the pnl series is gap-adjusted throughout."""
    eq = 100000.0
    open_pos, trades, pnl, mtm_prev = [], [], {}, 0.0
    for date in dates:
        dly = pr.trailing(daily, date, inclusive=True)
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
                if float(bar["open"]) < p["stop"]:
                    exit_, why = float(bar["open"]), "stop_gap"
                else:
                    exit_, why = p["stop"], "stop"
            elif float(bar["close"]) < ema10 and p["days"] >= 2:
                exit_, why = float(bar["close"]), "ema10"
            elif p["days"] >= 5:
                exit_, why = float(bar["close"]), "max_hold"
            if exit_ is not None:
                t = pr.mk_trade("C", p["date"], p["symbol"], "BUY", p["qty"], p["entry"], exit_, p["stop"],
                                policy, p["gate"], why)
                t["exit_date"] = str(date)
                trades.append(t)
                realized += t["pnl"]
            else:
                still.append(p)
        open_pos = still
        eq += realized
        state = pr.base_state(eq, "15:30", now_ts, "FULL")
        state["positions"] = [{"symbol": f"US.{p['symbol']}", "qty": p["qty"], "cost_price": p["entry"],
                               "stop_price": p["stop"], "sleeve": "C"} for p in open_pos]
        state["regime"] = postures[date] if postures is not None else pr.safe_regime(dly, policy, state)
        if state["regime"] == "FULL" and len(open_pos) < 4:
            quotes = {s: {"price": float(df["close"].iloc[-1]), "market_cap": pr.CAP, "quote_ts": now_ts}
                      for s, df in dly.items()}
            market = {"state": state, "daily": dly, "intraday": {}, "quotes": quotes,
                      "universe": bt.UNIVERSE, "universe_meta": bt.UMETA}
            for p in sleeve_swing.generate(market, policy):
                code = risk_gate.split_symbol(p["symbol"])[1]
                if any(o["symbol"] == code for o in open_pos):
                    continue
                v = risk_gate.evaluate(p, state, policy)
                open_pos.append({"symbol": code, "qty": p["qty"], "entry": p["price"], "stop": p["stop_price"],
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
        t = pr.mk_trade("C", p["date"], p["symbol"], "BUY", p["qty"], p["entry"], float(df["close"].iloc[-1]),
                        p["stop"], policy, p["gate"], "end_of_data")
        t["exit_date"] = str(last)
        trades.append(t)
        pnl[last] = pnl.get(last, 0.0) + (t["pnl"] - p["qty"] * (float(df["close"].iloc[-1]) - p["entry"]))
    return trades, pnl
