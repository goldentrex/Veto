"""Regime Officer (pure Python, WINNING_PLAN 3.2). Computed pre-open and at 12:00 ET.

Inputs: QQQ/SPY closes vs 10/20 EMA, VIX level + 1-day change, breadth (% of universe above
20 EMA), extension above 20 EMA in ATR, daily-loss-stop flag. Output posture + risk multiplier.
A boundary tie-break (Jev) may only move to the MORE defensive side, never less.
"""
from __future__ import annotations

POSTURE_ORDER = ["FULL", "CAUTIOUS", "DEFENSE", "LOCKDOWN"]   # least -> most defensive


def determine_posture(inp: dict, policy: dict) -> str:
    cfg = policy.get("regime", {})
    p = cfg.get("postures", {})
    qqq = inp.get("qqq_close")
    e10 = inp.get("qqq_ema10")
    e20 = inp.get("qqq_ema20")
    breadth = inp.get("breadth_pct")
    vix = inp.get("vix")
    vix_chg = inp.get("vix_day_change_pct", 0.0)
    loss_stop = bool(inp.get("daily_loss_stop_hit", False))
    ext_atr = inp.get("extended_above_ema20_atr", 0.0)

    lk = p.get("LOCKDOWN", {}).get("conditions", {}).get("any_of", {})
    if loss_stop:
        return "LOCKDOWN"
    if vix is not None and lk.get("vix_above") is not None and vix > lk["vix_above"]:
        return "LOCKDOWN"
    if vix_chg is not None and lk.get("vix_day_change_pct_min") is not None \
            and vix_chg >= lk["vix_day_change_pct_min"]:
        return "LOCKDOWN"

    if qqq is None or e20 is None:
        return "LOCKDOWN"   # missing evidence -> most defensive (fail-closed)
    force = cfg.get("force_posture")
    if force in ("FULL", "CAUTIOUS", "DEFENSE"):
        return force        # competition-window overlay; the circuit breakers above still apply
    if qqq < e20:
        return "DEFENSE"

    full = p.get("FULL", {}).get("conditions", {})
    breadth_min = full.get("breadth_min_pct", 55.0)
    vix_max = full.get("vix_max", 20.0)
    if (e10 is not None and e10 > e20
            and breadth is not None and breadth >= breadth_min
            and vix is not None and vix < vix_max):
        return "FULL"
    return "CAUTIOUS"


def risk_multiplier(posture: str, policy: dict) -> float:
    return float(policy.get("regime", {}).get("postures", {})
                 .get(posture, {}).get("risk_multiplier", 0.0))


def more_defensive(a: str, b: str) -> str:
    ia = POSTURE_ORDER.index(a) if a in POSTURE_ORDER else len(POSTURE_ORDER) - 1
    ib = POSTURE_ORDER.index(b) if b in POSTURE_ORDER else len(POSTURE_ORDER) - 1
    return POSTURE_ORDER[max(ia, ib)]


def allowed_sleeves(posture: str, policy: dict) -> dict:
    """Which sleeves/directions are permitted in this posture (3.2 'Allowed' column)."""
    if posture == "FULL":
        return {"A": "long", "B": "both", "C": "long", "D": "long", "core_beta": True}
    if posture == "CAUTIOUS":
        return {"A": "long_half", "B": "both_half", "C": "none", "D": "long_half", "core_beta": False}
    if posture == "DEFENSE":
        return {"A": "short_half", "B": "both", "C": "none", "D": "short_only", "core_beta": False}
    return {"A": "none", "B": "none", "C": "none", "D": "none", "core_beta": False}  # LOCKDOWN exits only