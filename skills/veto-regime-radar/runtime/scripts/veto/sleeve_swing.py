"""Sleeve C — Swing trend, 2-5 day holds, small (Minervini/Kell/O'Neil; Clenow ranking).

Only in FULL. Eligibility: Minervini trend template + sector RS in the top 5 SPDR sectors
(composite 0.3*R12 + 0.3*R6 + 0.2*R3 + 0.2*R1 vs SPY). Rank by Clenow annualised slope x R^2 (90d).
Setups: EMA Crossback / Base n' Break / VCP breakout. Entry 15:30 limit near close. Stop = tighter of
structural low or 1.5*ATR14; RR to the measured target >= 2. Sell half at +2R, stop to breakeven,
trail the rest on the 10 EMA. Risk 0.5% x regime, <=12% notional, max 4. All closed by 25 Nov 15:45.
"""
from __future__ import annotations

import pandas as pd

from . import indicators, regime, sizing, sleeve_util as U
from .proposals import build_proposal

SECTOR_ALIAS = {"semis": "technology", "tech": "technology", "broad": "technology",
                "small_cap": "industrials", "cons_staples": "cons_disc"}
RS_WINDOWS = {"R12": 252, "R6": 126, "R3": 63, "R1": 21}


def _rs_composite(close, spy_close, weights):
    if close is None or spy_close is None or len(close) < 252 or len(spy_close) < 252:
        return None
    c = pd.Series(close).astype(float)
    s = pd.Series(spy_close).astype(float)
    comp = 0.0
    for k, n in RS_WINDOWS.items():
        if len(c) <= n or len(s) <= n or c.iloc[-1 - n] <= 0 or s.iloc[-1 - n] <= 0:
            return None
        stock_ret = c.iloc[-1] / c.iloc[-1 - n]
        spy_ret = s.iloc[-1] / s.iloc[-1 - n]
        comp += weights.get(k, 0.0) * (stock_ret / spy_ret if spy_ret else 0.0)
    return comp


def minervini_template(close) -> bool:
    c = pd.Series(close).astype(float)
    if len(c) < 200:
        return False
    e50 = indicators.ema(c, 50).iloc[-1]
    e150 = indicators.ema(c, 150).iloc[-1]
    e200 = indicators.ema(c, 200)
    last = c.iloc[-1]
    rising = e200.iloc[-1] > e200.iloc[-21]
    return bool(last > e50 > e150 > e200.iloc[-1] and rising)


def detect_setups(df, atr14, atr14_prev):
    c = df["close"].astype(float)
    h = df["high"].astype(float)
    setups = []
    e10 = indicators.ema(c, 10)
    e20 = indicators.ema(c, 20)
    if len(c) >= 21 and c.iloc[-2] < e20.iloc[-2] and c.iloc[-1] > e20.iloc[-1] and e10.iloc[-1] > e20.iloc[-1]:
        setups.append("ema_crossback")
    if len(h) >= 21 and c.iloc[-1] > h.iloc[-21:-1].max():
        setups.append("base_n_break")
    if len(h) >= 11 and c.iloc[-1] > h.iloc[-11:-1].max() and atr14 and atr14_prev and atr14 < atr14_prev:
        setups.append("vcp_breakout")
    return setups


def generate(market: dict, policy: dict) -> list:
    cfg = policy.get("sleeves", {}).get("C", {})
    if not cfg.get("enabled", True) or float(cfg.get("weight", 1.0)) <= 0:
        return []
    state = market.get("state", {})
    posture = state.get("regime", "LOCKDOWN")
    if posture != cfg.get("only_in_posture", "FULL"):
        return []
    mult = regime.risk_multiplier(posture, policy)
    equity = state.get("total_equity")
    daily = market.get("daily", {}) or {}
    universe = market.get("universe", {})
    meta = market.get("universe_meta", {}) or U.universe_meta(universe)
    weights = cfg.get("sector_rs_weights", {"R12": 0.3, "R6": 0.3, "R3": 0.2, "R1": 0.2})
    spy = daily.get("SPY")
    spy_close = spy["close"] if spy is not None and len(spy) else None
    atr_period = cfg.get("atr_period", 14)
    atr_mult = cfg.get("atr_stop_mult", 1.5)
    min_rr = cfg.get("min_reward_risk", 2.0)
    risk_pct = cfg.get("risk_per_trade_pct", 0.5)
    notional_cap = cfg.get("notional_each_max_pct", 12.0)
    slope_window = cfg.get("slope_window_days", 90)

    top_sectors = market.get("sector_rs_top")
    if top_sectors is None and spy_close is not None:
        scored_sectors = []
        for etf in universe.get("groups", {}).get("spdr_sectors", []):
            d = daily.get(etf)
            if d is None or len(d) < 252:
                continue
            rs = _rs_composite(d["close"], spy_close, weights)
            sec = meta.get(etf, {}).get("sector")
            if rs is not None and sec:
                scored_sectors.append((rs, sec))
        scored_sectors.sort(reverse=True)
        top_sectors = {s for _, s in scored_sectors[:cfg.get("sector_rs_top_n", 5)]}

    ranked = []
    for code in U.stock_codes(universe):
        df = daily.get(code)
        if df is None or len(df) < 200:
            continue
        close = df["close"]
        if not minervini_template(close):
            continue
        rs = _rs_composite(close, spy_close, weights) if spy_close is not None else None
        if rs is None or rs < 1.0:
            continue
        if top_sectors:
            sec = SECTOR_ALIAS.get(meta.get(code, {}).get("sector"), meta.get(code, {}).get("sector"))
            if sec not in top_sectors:
                continue
        clenow = indicators.regression_slope_r2(close, slope_window)
        if clenow is None or clenow["score"] <= 0:
            continue
        atr14 = indicators.atr(df, atr_period)
        atr14_prev = indicators.atr(df.iloc[:-1], atr_period)
        setups = detect_setups(df, atr14, atr14_prev)
        if not setups:
            continue
        price = float(close.iloc[-1])
        structural_low = float(df["low"].astype(float).iloc[-10:].min())
        recent_high = float(df["high"].astype(float).iloc[-20:].max())
        dist_struct = price - structural_low
        dist_atr = (atr_mult * atr14) if atr14 else None
        candidates = [d for d in (dist_struct, dist_atr) if d and d > 0]
        if not candidates:
            continue
        stop_dist = min(candidates)
        stop = price - stop_dist
        base_height = max(0.0, recent_high - structural_low)
        target = price + base_height
        rr = sizing.reward_risk(price, stop, target)
        if rr is None or rr < min_rr:
            continue
        qty = sizing.fixed_fractional(equity, risk_pct, mult, price, stop)
        qty = U.cap_qty_notional(qty, equity, price, notional_cap)
        qty = U.weighted_qty(qty, cfg)
        if qty < 1:
            continue
        q = U.get_quote(market, code)
        edge = U.provisional_edge(qty, base_height * 0.4)
        ranked.append((clenow["score"], build_proposal(
            symbol=code, side="BUY", qty=qty, price=price, stop_price=stop, sleeve="C",
            quote_ts=q["quote_ts"], market_cap=q["market_cap"], asset_class=q["asset_class"],
            expected_edge_usd=edge, account_id=state.get("account_id"), hold_overnight=True,
            session=state.get("session", "regular"),
            meta={"setup": setups[0], "setups": setups, "clenow_score": round(clenow["score"], 4),
                  "rs_composite": round(rs, 4), "rr": round(rr, 3), "target": round(target, 4),
                  "trail_ema": cfg.get("trail_ema", 10), "partial_take_at_r": cfg.get("partial_take_at_r", 2.0)})))

    ranked.sort(key=lambda x: x[0], reverse=True)
    existing_c = sum(1 for p in state.get("positions", []) or [] if p.get("sleeve") == "C")
    room = max(0, cfg.get("max_positions", 4) - existing_c)
    return [p for _, p in ranked[:room]]