"""Sleeve D — Post-earnings drift (Bernard & Thomas 1989). Trade the day AFTER the print, never it.

If a name gaps >= 1 ATR and holds its 5-minute opening range, treat it as a Sleeve-A trade with the
gap-day low as a hard stop; allow carry into Sleeve C if it closes in the top quartile of the day's
range. Gap DOWN >= 1 ATR: no longs in semis that day; shorts only if regime is DEFENSE. Applies to
any universe name reporting during the window (primary: NVDA). Consumes market['event_candidates'].
"""
from __future__ import annotations

from . import regime, sizing, sleeve_util as U
from .proposals import build_proposal


def generate(market: dict, policy: dict) -> list:
    cfg = policy.get("sleeves", {}).get("D", {})
    if not cfg.get("enabled", True) or float(cfg.get("weight", 1.0)) <= 0:
        return []
    state = market.get("state", {})
    posture = state.get("regime", "LOCKDOWN")
    long_ok, short_ok, frac = U.direction(posture, "D", policy)
    mult = regime.risk_multiplier(posture, policy) * frac
    equity = state.get("total_equity")
    gap_min = cfg.get("gap_atr_min", 1.0)
    risk_pct = policy.get("sleeves", {}).get("A", {}).get("risk_per_trade_pct", 0.25)
    top_q = cfg.get("carry_into_c_if_close_top_quartile", 0.25)
    semis = set(market.get("universe", {}).get("groups", {}).get("semis", []))

    out = []
    for ev in market.get("event_candidates", []) or []:
        if not ev.get("printed_yesterday", False):
            continue   # never trade the print itself
        code = str(ev.get("code", "")).upper()
        gap_atr = ev.get("gap_atr")
        if gap_atr is None or abs(gap_atr) < gap_min:
            continue
        price = ev.get("last_price")
        atr14 = ev.get("atr14")
        if not price or price <= 0:
            continue
        up = gap_atr > 0
        if up:
            if not long_ok:
                continue
            if cfg.get("require_holds_5min_or", True) and not ev.get("holds_5min_or", False):
                continue
            stop = ev.get("gap_day_low")
            if stop is None or stop >= price:
                continue
            side = "BUY"
        else:
            # gap down: no longs (esp. semis); shorts only in DEFENSE
            if not short_ok or posture != "DEFENSE":
                continue
            stop = ev.get("gap_day_high")
            if stop is None or stop <= price:
                continue
            side = "SELL"
        qty = sizing.fixed_fractional(equity, risk_pct, mult, price, stop)
        qty = U.weighted_qty(qty, cfg)
        if qty < 1:
            continue
        edge = U.provisional_edge(qty, 0.5 * atr14 if atr14 else abs(price - stop))
        carry = bool(up and ev.get("close_top_quartile", False))
        out.append(build_proposal(
            symbol=code, side=side, qty=qty, price=price, stop_price=stop, sleeve="D",
            quote_ts=ev.get("quote_ts", state.get("now_ts")), market_cap=ev.get("market_cap"),
            asset_class=ev.get("asset_class", "stock"), expected_edge_usd=edge,
            account_id=state.get("account_id"), hold_overnight=carry,
            session=state.get("session", "regular"),
            meta={"setup": "pead_gap", "gap_atr": round(gap_atr, 3), "carry_into_c": carry,
                  "carry_threshold": top_q, "semi": code in semis,
                  "hard_stop": "gap_day_low" if up else "gap_day_high"}))
    return out