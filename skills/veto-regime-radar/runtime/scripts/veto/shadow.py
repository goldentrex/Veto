"""Shadow book + SPY buy-and-hold baseline. The shadow book takes EVERY unfiltered proposal
(what the sleeves wanted before the gate) so we can measure what the risk gate actually saved.
No fabricated 'capital saved' numbers: veto_value is a signed difference of real marked equity.
"""
from __future__ import annotations
import json
from pathlib import Path

from . import ledger


def shadow_append(entry: dict, date=None, path=None):
    path = Path(path) if path else ledger.runs_dir(date) / "shadow.jsonl"
    return ledger.append(entry, path=path)


def read_shadow(date=None, path=None):
    path = Path(path) if path else ledger.runs_dir(date) / "shadow.jsonl"
    return ledger.read(path=path)


def position_pnl(entry, mark_price):
    """Signed P&L of one shadow position at mark_price (long side=BUY, short side=SELL)."""
    qty = float(entry.get("qty", 0))
    ep = float(entry.get("entry_price", 0))
    if qty <= 0 or ep <= 0 or mark_price is None:
        return 0.0
    direction = 1.0 if str(entry.get("side", "BUY")).upper() == "BUY" else -1.0
    return direction * qty * (float(mark_price) - ep)


def shadow_equity(entries, prices: dict, start=100000.0):
    """Mark every open shadow proposal to prices[symbol]; realized closed entries add their pnl."""
    total = start
    for e in entries:
        sym = e.get("symbol")
        if e.get("closed"):
            total += float(e.get("realized_pnl", 0.0))
        elif sym in prices:
            total += position_pnl(e, prices[sym])
    return total


def spy_baseline(marks, start=100000.0):
    """Buy-and-hold SPY from the first mark. marks = ordered list of SPY prices."""
    marks = [m for m in marks if m]
    if not marks:
        return start
    return start * (marks[-1] / marks[0])


def veto_value(real_equity, shadow_eq, spy_eq):
    """Honest, signed attribution. gate_vs_shadow>0 means the gate avoided shadow losses;
    <0 means the gate cost return. No absolute-value spin."""
    return {
        "real_equity": round(real_equity, 2),
        "shadow_equity": round(shadow_eq, 2),
        "spy_buy_hold_equity": round(spy_eq, 2),
        "gate_vs_shadow": round(real_equity - shadow_eq, 2),
        "real_vs_spy": round(real_equity - spy_eq, 2),
    }


def summary(date=None, prices=None, real_equity=100000.0, spy_marks=None):
    entries = read_shadow(date=date)
    prices = prices or {}
    reasons = []
    if any(not entry.get("closed") and entry.get("symbol") not in prices for entry in entries):
        reasons.append("missing shadow marks")
    if len(spy_marks or []) < 2:
        reasons.append("missing dated SPY baseline marks")
    if any(entry.get("synthetic_data") for entry in entries):
        reasons.append("synthetic shadow evidence")
    if reasons:
        return {"n_shadow_proposals": len(entries), "attribution_status": "UNAVAILABLE", "reasons": reasons}
    shadow_eq = shadow_equity(entries, prices)
    spy_eq = spy_baseline(spy_marks)
    return {"n_shadow_proposals": len(entries), "attribution_status": "AVAILABLE",
            **veto_value(real_equity, shadow_eq, spy_eq)}