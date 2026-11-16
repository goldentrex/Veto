#!/usr/bin/env python3.11
"""Bridge between the order ledger (state/orders.json) and Moomoo MCP tool calls made by the agent.

  outbox                         -> exact sim_trade_input_order arguments still to send
  submitted KEY RESPONSE_JSON    -> record the tool response (order_id or error) for KEY
  ingest HISTORY_JSON POSITIONS_JSON [--order-list-error MSG]
                                 -> apply broker history, reconcile, write state/reconcile.json
  log EVENT_JSON                 -> append an event to runs/<ET date>/rehearsal.jsonl

JSON args may be inline or @path. Prints compact JSON only; never prints secrets.
"""
from __future__ import annotations
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veto import execution, calendar as vcal   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _load(arg):
    if arg is None:
        return None
    if arg.startswith("@"):
        return json.loads(Path(arg[1:]).read_text())
    return json.loads(arg)


def _unwrap(payload, key):
    if isinstance(payload, dict):
        d = payload.get("data", payload)
        if isinstance(d, dict) and key in d:
            return d[key]
        if key in payload:
            return payload[key]
    return payload or []


def rehearsal_log(event, log_dir=None):
    et_date = vcal.to_et(datetime.now(timezone.utc)).date().isoformat()
    path = Path(log_dir or ROOT / "runs" / et_date) / "rehearsal.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {"ts": time.time(), "now_et": vcal.to_et(datetime.now(timezone.utc)).strftime("%H:%M:%S"), **event}
    with path.open("a") as fh:
        fh.write(json.dumps(event, separators=(",", ":"), default=str) + "\n")
    return path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--orders", default=str(execution.ORDERS_PATH))
    ap.add_argument("--account", default=None)
    ap.add_argument("--market-id", type=int, default=100)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("outbox")
    s = sub.add_parser("submitted"); s.add_argument("key"); s.add_argument("response")
    i = sub.add_parser("ingest"); i.add_argument("history"); i.add_argument("positions")
    i.add_argument("--order-list-error", default=None)
    lg = sub.add_parser("log"); lg.add_argument("event")
    a = ap.parse_args(argv)
    book = execution.Ledger(a.orders)
    if a.cmd == "outbox":
        out = book.outbox(a.market_id)
    elif a.cmd == "submitted":
        it = book.record_submit(a.key, _load(a.response))
        book.save()
        out = {"key": it["key"], "status": it["status"], "order_id": it["broker_order_id"]}
        rehearsal_log({"event": "submitted", **out})
    elif a.cmd == "ingest":
        hist = _unwrap(_load(a.history), "orders")
        pos = _unwrap(_load(a.positions), "positions")
        changed = book.ingest_history(hist)
        book.save()
        acct = a.account or next((it["account_id"] for it in book.intents.values()), None)
        rec = execution.reconcile(book, acct, pos, hist, a.order_list_error)
        (ROOT / "state").mkdir(exist_ok=True)
        (ROOT / "state" / "reconcile.json").write_text(json.dumps({**rec, "ts": time.time()}, indent=1))
        out = {"changed": changed, "reconcile": rec,
               "intents": {k: {"status": v["status"], "filled": v["filled_qty"], "avg": v["avg_fill_price"]}
                           for k, v in book.intents.items()}}
        rehearsal_log({"event": "reconcile", "status": rec["status"], "mismatches": rec["mismatches"],
                       "broker": rec["broker"], "ledger": rec["ledger"], "changed": changed})
    else:
        out = {"log": str(rehearsal_log(_load(a.event)))}
    print(json.dumps(out, separators=(",", ":"), default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
