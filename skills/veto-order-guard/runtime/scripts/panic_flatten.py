#!/usr/bin/env python3.11
"""Panic flatten: list every open position and the exact closing orders. DRY-RUN by default.

  python3.11 scripts/panic_flatten.py --account ACC_ID --positions @positions.json [--history @history.json]
  python3.11 scripts/panic_flatten.py --account ACC_ID --from-ledger

positions/history = raw JSON from mcp__moomoo__sim_trade_position_list / sim_trade_history_order_list
(or the moomoo app). Output: cancel calls for working orders first, then one closing order per
non-zero position (market in RTH, marketable limit +-1% outside RTH). Nothing is sent from Python:
--execute queues the closes as EXIT intents in state/orders.json for the broker bridge; a human can
also type the printed orders into the app (Trade > Positions > Close).
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veto import execution, calendar as vcal   # noqa: E402
import yaml                                     # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _load(arg):
    if arg is None:
        return None
    raw = Path(arg[1:]).read_text() if arg.startswith("@") else arg
    return json.loads(raw)


def _rows(payload, key):
    if isinstance(payload, dict):
        d = payload.get("data", payload)
        return d.get(key, []) if isinstance(d, dict) else []
    return payload or []


def plan(account_id, positions, history=None, session="regular", market_id=100):
    cancels, closes = [], []
    for o in history or []:
        if int(o.get("status", -1)) in (2, 3):
            cancels.append({"tool": "mcp__moomoo__sim_trade_cancel_order",
                            "arguments": {"acc_id": str(account_id), "market": market_id,
                                          "order_id": str(o.get("order_id"))},
                            "why": f"working {o.get('symbol')} qty {o.get('qty')} text {o.get('text')!r}"})
    for p in positions or []:
        qty = int(float(p.get("qty") or 0))
        if qty == 0:
            continue
        code = str(p.get("symbol")).split(".", 1)[-1]
        side = 2 if qty > 0 else 1
        args = {"acc_id": str(account_id), "market": market_id, "symbol": code, "order_side": side,
                "qty": str(abs(qty)), "text": f"veto:panic-{code}-{'sell' if side == 2 else 'buy'}"}
        if session == "regular":
            args.update(order_type=3, order_trade_time_type=1)
        else:
            px = float(p.get("cur_price") or p.get("cost_price") or 0)
            if px <= 0:
                closes.append({"symbol": code, "error": "no price for extended-hours limit; close in app"})
                continue
            args.update(order_type=1, order_trade_time_type=2,
                        price=f"{px * (0.99 if side == 2 else 1.01):.2f}")
        closes.append({"tool": "mcp__moomoo__sim_trade_input_order", "arguments": args,
                       "position": {"symbol": code, "qty": qty, "cost_price": p.get("cost_price"),
                                    "cur_price": p.get("cur_price")}})
    return {"cancels": cancels, "closes": closes}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--account", required=True)
    ap.add_argument("--positions")
    ap.add_argument("--history")
    ap.add_argument("--from-ledger", action="store_true")
    ap.add_argument("--orders", default=str(execution.ORDERS_PATH))
    ap.add_argument("--session", choices=["auto", "regular", "premarket", "afterhours"], default="auto")
    ap.add_argument("--execute", action="store_true", help="queue EXIT intents in the ledger outbox")
    a = ap.parse_args(argv)
    book = execution.Ledger(a.orders)
    if a.from_ledger:
        positions = [{"symbol": c, "qty": q} for c, q in book.net_positions(a.account).items()]
    else:
        positions = _rows(_load(a.positions), "positions")
    history = _rows(_load(a.history), "orders") if a.history else None
    session = a.session
    if session == "auto":
        cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
        session = vcal.session_for(datetime.now(timezone.utc), cal)
    out = {"mode": "EXECUTE(queued)" if a.execute else "DRY_RUN", "account": a.account, "session": session,
           **plan(a.account, positions, history, session if session != "closed" else "afterhours")}
    if a.execute:
        queued = []
        for it in book.open_entries(a.account):
            q = book.open_qty(it["key"]) - book.pending_exit_qty(it["key"])
            x, new = book.create_exit(it["key"], q, "panic")
            if new:
                queued.append(x["key"])
        book.save()
        out["queued_exit_intents"] = queued
        out["outbox"] = book.outbox()
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
