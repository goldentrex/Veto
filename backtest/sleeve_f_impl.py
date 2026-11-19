"""Sleeve F — intraday VWAP mean reversion (pre-registered K4). BACKTEST-ONLY research artifact.

The single pre-registered evaluation (sleeve_f_run.py --segment all) returned day-clustered OOS
weight 0.0 (zero OOS trades; in-sample expectancy also negative), so F was NOT armed live. This
module is kept only to reproduce that result; it is not imported by the live cycle and is not
bundled into any skill. F posture rules are inlined here (FULL long, CAUTIOUS long_half, else none)
so the live regime map stays unchanged.

Long-only dip-buying in uptrends. At the hourly checks (10:00..14:00 ET) a name qualifies when its
prior daily close is above EMA20 with EMA10 > EMA20 (no lookahead) and the last closed 5m bar sits
at least entry_stretch_atr ATR14 below the session VWAP. Entry at the quote, stop entry -
stop_atr_mult x ATR14, fixed target the entry-time session VWAP. Ranked by stretch, top_n per check.
"""
from __future__ import annotations

import pandas as pd

from veto import indicators, regime, sizing, sleeve_util as U
from veto.proposals import build_proposal

_F_ALLOWED = {"FULL": (True, 1.0), "CAUTIOUS": (True, 0.5), "DEFENSE": (False, 0.0), "LOCKDOWN": (False, 0.0)}


def _closed_session(df: pd.DataFrame, now_ts) -> pd.DataFrame:
    t = U.today_session(df)
    if now_ts is None or len(t) == 0:
        return t
    cutoff = pd.Timestamp(float(now_ts), unit="s", tz=t.index.tz)
    return t[t.index + pd.Timedelta(minutes=5) <= cutoff]


def generate(market: dict, policy: dict) -> list:
    cfg = policy.get("sleeves", {}).get("F", {})
    if not cfg.get("enabled", False) or float(cfg.get("weight", 0)) <= 0:
        return []
    state = market.get("state", {})
    posture = state.get("regime", "LOCKDOWN")
    long_ok, frac = _F_ALLOWED.get(posture, (False, 0.0))
    if not long_ok:
        return []
    mult = regime.risk_multiplier(posture, policy) * frac
    equity = state.get("total_equity")
    now_et = state.get("now_et", "12:00")
    now_ts = state.get("now_ts")
    checks = cfg.get("check_times_et", ["10:00", "11:00", "12:00", "13:00", "14:00"])
    if now_et not in checks:
        return []
    intraday = market.get("intraday", {}) or {}
    daily = market.get("daily", {}) or {}
    entry_stretch = cfg.get("entry_stretch_atr", 0.75)
    stop_mult = cfg.get("stop_atr_mult", 0.75)
    atr_days = cfg.get("atr_days", 14)
    ema_fast = cfg.get("ema_fast", 10)
    ema_slow = cfg.get("ema_slow", 20)
    risk_pct = cfg.get("risk_per_trade_pct", 0.25)
    cap_pct = cfg.get("notional_cap_pct", 15.0)
    top_n = cfg.get("top_n", 4)
    min_bars = cfg.get("min_session_bars", 12)

    cands = market.get("f_candidates") or market.get("orb_candidates") \
        or market.get("universe", {}).get("orb_wide", [])
    found = []
    for code in cands:
        df = intraday.get(code)
        if df is None:
            continue
        t = _closed_session(df, now_ts)
        if len(t) < min_bars:
            continue
        ddf = daily.get(code)
        if ddf is None or len(ddf) < ema_slow + 1:
            continue
        closes = ddf["close"]
        e_fast = float(indicators.ema(closes, ema_fast).iloc[-1])
        e_slow = float(indicators.ema(closes, ema_slow).iloc[-1])
        last_close = float(closes.iloc[-1])
        if not (last_close > e_slow and e_fast > e_slow):
            continue
        atr14 = indicators.atr(ddf, atr_days)
        if atr14 is None or atr14 <= 0:
            continue
        vwap = indicators.session_vwap(t)
        if vwap is None:
            continue
        q = U.get_quote(market, code)
        price = q["price"] if q["price"] is not None else float(t["close"].iloc[-1])
        if price <= 0:
            continue
        stretch = (vwap - price) / atr14
        if stretch < entry_stretch:
            continue
        stop = price - stop_mult * atr14
        if stop <= 0 or stop >= price:
            continue
        qty = sizing.fixed_fractional(equity, risk_pct, mult, price, stop)
        qty = U.cap_qty_notional(qty, equity, price, cap_pct)
        qty = U.weighted_qty(qty, cfg)
        if qty < 1:
            continue
        found.append((stretch, code, price, stop, vwap, atr14, q, qty))

    found.sort(key=lambda r: r[0], reverse=True)
    out = []
    for stretch, code, price, stop, vwap, atr14, q, qty in found[:top_n]:
        edge = U.provisional_edge(qty, vwap - price)
        out.append(build_proposal(
            symbol=code, side="BUY", qty=qty, price=price, stop_price=stop, sleeve="F",
            quote_ts=q["quote_ts"], market_cap=q["market_cap"], asset_class=q["asset_class"],
            expected_edge_usd=edge, account_id=state.get("account_id"),
            leveraged_inverse=q["leveraged_inverse"], session=state.get("session", "regular"),
            meta={"setup": "vwap_mean_reversion", "vwap": round(vwap, 4),
                  "target": round(vwap, 4), "atr14": round(atr14, 4),
                  "stretch_atr": round(stretch, 4)}))
    return out