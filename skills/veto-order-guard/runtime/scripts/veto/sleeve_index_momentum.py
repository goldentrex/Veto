"""Sleeve B — Index intraday momentum on QQQ/SPY (Zarattini/Aziz/Barbon 2024; Gao et al 2018).

Noise band at time t = today's open x (1 +/- mean absolute move from open to t over the last 14
sessions), the overnight gap already embedded in today's open. Checked at :00/:30. Long above the
upper band, short below the lower band, flat inside. Trailing exit = price back through
max(upper band, VWAP). Size targets 0.5% daily portfolio vol: notional = equity x 0.005 / QQQ 14d
daily vol, capped at 35%. Flat by 15:55 ET. B uses vol targeting (gate R7 skips fixed-fractional).
"""
from __future__ import annotations

from . import indicators, regime, sizing, sleeve_util as U
from .proposals import build_proposal


def generate(market: dict, policy: dict) -> list:
    cfg = policy.get("sleeves", {}).get("B", {})
    if not cfg.get("enabled", True) or float(cfg.get("weight", 1.0)) <= 0:
        return []
    state = market.get("state", {})
    posture = state.get("regime", "LOCKDOWN")
    long_ok, short_ok, frac = U.direction(posture, "B", policy)
    if not long_ok and not short_ok:
        return []
    mult = regime.risk_multiplier(posture, policy) * frac
    equity = state.get("total_equity")
    now_et = state.get("now_et", "15:30")
    intraday = market.get("intraday", {}) or {}
    daily = market.get("daily", {}) or {}
    lookback = cfg.get("noise_band_lookback_sessions", 14)
    target_vol = cfg.get("vol_target_daily_pct", 0.5)
    cap_pct = cfg.get("notional_cap_pct", 35.0)
    vol_days = cfg.get("vol_lookback_days", 14)

    out = []
    for code in cfg.get("symbols", ["QQQ", "SPY"]):
        df = intraday.get(code)
        t = U.today_session(df)
        if len(t) < 2:
            continue
        open0 = float(t["open"].iloc[0])
        q = U.get_quote(market, code)
        price = q["price"] if q["price"] is not None else float(t["close"].iloc[-1])
        moves = U.moves_at_time(df, now_et, lookback)
        m = indicators.mean_abs_move_from_open(moves)
        if m is None or open0 <= 0:
            continue
        upper, lower = open0 * (1 + m), open0 * (1 - m)
        vwap = indicators.session_vwap(t) or price
        ddf = daily.get(code)
        dvol = indicators.daily_vol(ddf["close"], vol_days) if ddf is not None and len(ddf) else None
        if dvol is None or dvol <= 0:
            continue
        qty = sizing.vol_target(equity, target_vol, dvol, price, cap_pct)
        if mult < 1.0:
            qty = int(qty * mult)
        qty = U.weighted_qty(qty, cfg)
        if qty < 1:
            continue
        q = U.get_quote(market, code)
        side = stop = None
        if long_ok and price > upper:
            trail = max(upper, vwap)
            if trail < price:
                side, stop = "BUY", trail
        elif short_ok and price < lower:
            trail = min(lower, vwap)
            if trail > price:
                side, stop = "SELL", trail
        if side is None:
            continue   # inside band -> flat (NO_ACTION)
        edge = U.provisional_edge(qty, 0.5 * dvol * price)
        out.append(build_proposal(
            symbol=code, side=side, qty=qty, price=price, stop_price=stop, sleeve="B",
            quote_ts=q["quote_ts"], market_cap=q["market_cap"], asset_class=q["asset_class"],
            expected_edge_usd=edge, account_id=state.get("account_id"),
            leveraged_inverse=q["leveraged_inverse"], session=state.get("session", "regular"),
            meta={"setup": "noise_band", "upper": round(upper, 4), "lower": round(lower, 4),
                  "vwap": round(vwap, 4), "mean_abs_move": round(m, 5), "daily_vol": round(dvol, 5),
                  "short_via": "direct" if side == "SELL" else None}))
    return out