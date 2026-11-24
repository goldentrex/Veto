"""Shared proposal factory so every sleeve emits the exact shape risk_gate.evaluate() expects.

A proposal is a *request*, never an order. The gate has the final word; only the Guard holds
order tools. Defaults are fail-closed: submitted_is_filled=False, fill_verification via history.
"""
from __future__ import annotations
import itertools

_counter = itertools.count(1)


def reset_ids():
    global _counter
    _counter = itertools.count(1)


def next_id(prefix="P"):
    return f"{prefix}{next(_counter):04d}"


def build_proposal(*, symbol, side, qty, price, stop_price, sleeve, quote_ts=None,
                   market_cap=None, asset_class="stock", expected_edge_usd=None,
                   account_id=None, is_entry=True, hold_overnight=False, order_type="limit",
                   leveraged_inverse=False, session="regular", proposal_id=None, meta=None):
    s = str(symbol).upper()
    sym = s if s.startswith(("US.", "CC.", "HK.", "SH.", "SZ.", "JP.")) else f"US.{s}"
    p = {
        "proposal_id": proposal_id or next_id(),
        "symbol": sym,
        "side": str(side).upper(),
        "qty": int(qty),
        "price": float(price) if price is not None else None,
        "stop_price": float(stop_price) if stop_price is not None else None,
        "sleeve": sleeve,
        "asset_class": asset_class,
        "market_cap": market_cap,
        "quote_ts": quote_ts,
        "expected_edge_usd": expected_edge_usd,
        "account_id": account_id,
        "is_entry": bool(is_entry),
        "hold_overnight": bool(hold_overnight),
        "order_type": order_type,
        "leveraged_inverse": bool(leveraged_inverse),
        "session": session,
        "submitted_is_filled": False,
        "fill_verification": "history",
    }
    if meta:
        p["meta"] = meta
    return p


def exit_proposal(*, symbol, side, qty, price, sleeve, quote_ts=None, account_id=None,
                  reason="scheduled_exit", session="regular", proposal_id=None):
    """Closing an existing position: is_entry=False so entry-only rules are skipped."""
    return build_proposal(symbol=symbol, side=side, qty=qty, price=price, stop_price=None,
                          sleeve=sleeve, quote_ts=quote_ts, account_id=account_id,
                          is_entry=False, session=session, proposal_id=proposal_id,
                          meta={"exit_reason": reason})