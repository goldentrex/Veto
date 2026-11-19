"""Sleeve A — Opening-range breakout on high-RVOL stocks "in play" (Zarattini/Barbon/Aziz 2024).

09:35/09:51 ET: RVOL = first-5-min volume / 14-day avg first-5-min volume; keep top 4 with
RVOL >= rvol_min (policy v1.5: 1.2) and an opening candle in the trade direction. Long on a break of the opening-range
high; shorts mirror, ONLY in DEFENSE. Stop = 10% of ATR14 floored at the OR-midpoint distance.
No profit target (let winners run to the 15:50 flat). Resting stops unsupported -> 15-min range
fallback + marketable limits + 5-min soft-stop polling. Risk 0.25% x regime, <=15% notional/name.
"""
from __future__ import annotations
import math

from . import indicators, regime, sizing, sleeve_util as U
from .proposals import build_proposal


def generate(market: dict, policy: dict) -> list:
    cfg = policy.get("sleeves", {}).get("A", {})
    if not cfg.get("enabled", True) or float(cfg.get("weight", 1.0)) <= 0:
        return []
    state = market.get("state", {})
    posture = state.get("regime", "LOCKDOWN")
    long_ok, short_ok, frac = U.direction(posture, "A", policy)
    if not long_ok and not short_ok:
        return []
    mult = regime.risk_multiplier(posture, policy) * frac
    equity = state.get("total_equity")
    intraday = market.get("intraday", {}) or {}
    daily = market.get("daily", {}) or {}
    candidates = market.get("orb_candidates") or U.stock_codes(market.get("universe", {}))
    or_min = (cfg.get("fallback_when_no_stops", {}).get("opening_range_minutes", 15)
              if not policy.get("stop_orders_supported", False)
              else cfg.get("opening_range_minutes", 5))
    rvol_min = cfg.get("rvol_min", 1.2)
    top_n = cfg.get("top_n", 4)
    atr_period = cfg.get("atr_period", 14)
    stop_frac = cfg.get("stop_atr_fraction", 0.10)
    risk_pct = cfg.get("risk_per_trade_pct", 0.25)
    notional_cap = cfg.get("notional_per_name_max_pct", 15.0)

    scored = []
    for code in candidates:
        if not U.probation_eligible(code, market, cfg.get("rvol_baseline_days", 14)):
            continue
        df = intraday.get(code)
        t = U.today_session(df)
        if len(t) < 2:
            continue
        first = t.iloc[0]
        first5_vol = float(first["volume"])
        avg14 = U.avg_first5_volume(df, cfg.get("rvol_baseline_days", 14))
        rv = indicators.rvol(first5_vol, avg14)
        if rv is None or rv < rvol_min:
            continue
        ddf = daily.get(code)
        atr14 = indicators.atr(ddf, atr_period) if ddf is not None and len(ddf) >= 2 else indicators.atr(t, atr_period)
        orc = indicators.opening_range(t, or_min)
        if orc is None:
            continue
        q = U.get_quote(market, code)
        price = q["price"] if q["price"] is not None else float(t["close"].iloc[-1])
        if not price or price <= 0:
            continue
        bull_open = float(first["close"]) >= float(first["open"])
        bear_open = float(first["close"]) < float(first["open"])
        mid_dist = abs(price - orc["mid"])
        atr_dist = (stop_frac * atr14) if atr14 else 0.0
        dist = max(atr_dist, mid_dist)
        if dist <= 0:
            continue
        side = None
        if long_ok and bull_open and price > orc["high"]:
            side, stop = "BUY", price - dist
        elif short_ok and bear_open and price < orc["low"]:
            side, stop = "SELL", price + dist
        if side is None:
            continue
        qty = sizing.fixed_fractional(equity, risk_pct, mult, price, stop)
        qty = U.cap_qty_notional(qty, equity, price, notional_cap)
        qty = U.weighted_qty(qty, cfg)
        if qty < 1:
            continue
        edge = U.provisional_edge(qty, 0.5 * atr14 if atr14 else dist)
        scored.append((rv, build_proposal(
            symbol=code, side=side, qty=qty, price=price, stop_price=stop, sleeve="A",
            quote_ts=q["quote_ts"], market_cap=q["market_cap"], asset_class=q["asset_class"],
            expected_edge_usd=edge, account_id=state.get("account_id"),
            leveraged_inverse=q["leveraged_inverse"], session=state.get("session", "regular"),
            meta={"setup": "orb_breakout", "rvol": round(rv, 3), "or_high": orc["high"],
                  "or_low": orc["low"], "or_minutes": or_min, "atr14": atr14,
                  "soft_stop": not policy.get("stop_orders_supported", False)})))

    scored.sort(key=lambda x: x[0], reverse=True)
    existing_a = sum(1 for p in state.get("positions", []) or [] if p.get("sleeve") == "A")
    room = max(0, cfg.get("max_concurrent", 4) - existing_a)
    return [p for _, p in scored[:min(top_n, room)]]