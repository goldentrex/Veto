"""Position sizing (deterministic). Fixed-fractional risk + volatility targeting.

Kelly is only an upper bound (no calibrated win probabilities in 8 days). Judgment may only
shrink size; the gate re-checks every limit. Whole shares.
"""
from __future__ import annotations
import math


def fixed_fractional(equity, risk_pct, regime_mult, price, stop, round_to=1):
    """qty = floor(equity * risk_pct/100 * mult / |price - stop|). 0 if inputs invalid."""
    try:
        equity = float(equity); price = float(price); stop = float(stop)
        risk_pct = float(risk_pct); regime_mult = float(regime_mult)
    except (TypeError, ValueError):
        return 0
    dist = abs(price - stop)
    if equity <= 0 or dist <= 0 or price <= 0 or regime_mult <= 0 or risk_pct <= 0:
        return 0
    risk_usd = equity * (risk_pct / 100.0) * regime_mult
    qty = math.floor(risk_usd / dist)
    if round_to and round_to > 1:
        qty = (qty // round_to) * round_to
    return max(0, int(qty))


def vol_target(equity, target_daily_vol_pct, daily_vol, price, cap_pct, round_to=1):
    """Sleeve B: notional = equity * (target/100) / daily_vol, capped at cap_pct of equity."""
    try:
        equity = float(equity); daily_vol = float(daily_vol); price = float(price)
        target = float(target_daily_vol_pct); cap_pct = float(cap_pct)
    except (TypeError, ValueError):
        return 0
    if equity <= 0 or daily_vol <= 0 or price <= 0 or target <= 0:
        return 0
    notional = equity * (target / 100.0) / daily_vol
    cap = equity * cap_pct / 100.0
    notional = min(notional, cap)
    qty = math.floor(notional / price)
    if round_to and round_to > 1:
        qty = (qty // round_to) * round_to
    return max(0, int(qty))


def apply_halving(qty, drawdown_pct, losing_streak, winners_since_streak, policy):
    """R11 (-3% halve) and R12 (3 losers halve until 2 winners). Returns adjusted qty."""
    q = int(qty)
    rc = policy.get("risk", {})
    dd = float(drawdown_pct or 0.0)
    if dd <= rc.get("R11", {}).get("drawdown_halve_pct", -3.0):
        q = math.floor(q * 0.5)
    streak = int(losing_streak or 0)
    winners = int(winners_since_streak or 0)
    r12 = rc.get("R12", {})
    if streak >= r12.get("losing_streak_trigger", 3) and winners < r12.get("halve_size_until_winners", 2):
        q = math.floor(q * 0.5)
    return max(0, q)


def reward_risk(entry, stop, target):
    try:
        entry = float(entry); stop = float(stop); target = float(target)
    except (TypeError, ValueError):
        return None
    risk = abs(entry - stop)
    if risk <= 0:
        return None
    return abs(target - entry) / risk


def min_stop_distance_ok(price, stop, spread_floor):
    """Stop must not be inside the spread / opening-range midpoint floor."""
    if price is None or stop is None:
        return False
    return abs(price - stop) >= (spread_floor or 0.0)