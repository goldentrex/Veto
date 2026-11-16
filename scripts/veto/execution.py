"""Order-intent state machine + reconciliation, persisted in state/orders.json.

INTENT -> SUBMITTED -> PARTIAL -> FILLED -> EXIT_PENDING -> CLOSED   (+ CANCELLED, REJECTED)

Python cannot call MCP. The bridge is an outbox: `outbox()` returns the exact sim_trade_input_order
arguments for intents not yet at the broker; the operator/agent sends them and feeds the raw tool
responses back through `record_submit()` and `ingest_history()`. The idempotency key is written into
the broker `text` field, so an intent already present in broker history is adopted, never re-sent.
"""
from __future__ import annotations
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ORDERS_PATH = ROOT / "state" / "orders.json"

INTENT, SUBMITTED, PARTIAL, FILLED = "INTENT", "SUBMITTED", "PARTIAL", "FILLED"
EXIT_PENDING, CLOSED, CANCELLED, REJECTED = "EXIT_PENDING", "CLOSED", "CANCELLED", "REJECTED"
TERMINAL = {CLOSED, CANCELLED, REJECTED}
BROKER_STATUS = {2: SUBMITTED, 3: PARTIAL, 4: FILLED, 5: CANCELLED}
KEY_PREFIX = "veto:"
MARKET_US = 100


def _code(symbol):
    s = str(symbol).upper()
    return s.split(".", 1)[1] if "." in s else s


def make_key(et_date, phase, code, side, slot, tag=""):
    """Readable slug (hex-looking remarks are blocked upstream). <=100 chars, deterministic per cycle slot."""
    key = f"{KEY_PREFIX}{et_date}-{phase}-{slot}-{_code(code)}-{side.lower()}{('-' + tag) if tag else ''}"
    key = re.sub(r"[^A-Za-z0-9:_.\-]", "", key)
    if len(key) > 100:
        raise ValueError("idempotency key over 100 chars")
    return key


class Ledger:
    def __init__(self, path=ORDERS_PATH, clock=time.time):
        self.path = Path(path)
        self.clock = clock
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {"version": 1, "intents": {}}

    @property
    def intents(self):
        return self.data["intents"]

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1, sort_keys=True))
        tmp.replace(self.path)

    def _event(self, it, status, **kw):
        it["history"].append({"ts": self.clock(), "from": it["status"], "to": status, **kw})
        it["status"] = status
        it["updated_ts"] = self.clock()

    # --- creation ---------------------------------------------------------
    def open_entry_for(self, code, account_id):
        for it in self.intents.values():
            if it["purpose"] == "ENTRY" and it["code"] == code and it["account_id"] == str(account_id) \
                    and (it["status"] not in TERMINAL or self.open_qty(it["key"]) > 0):
                return it
        return None

    def create_entry(self, *, key, account_id, symbol, side, qty, price, stop_price, sleeve,
                     order_type="limit", proposal_id=None, meta=None):
        """Idempotent: same key -> existing intent; an open entry on the same symbol blocks a second one."""
        if key in self.intents:
            return self.intents[key], False
        code = _code(symbol)
        if self.open_entry_for(code, account_id) is not None:
            return self.open_entry_for(code, account_id), False
        it = {"key": key, "purpose": "ENTRY", "parent_key": None, "account_id": str(account_id),
              "code": code, "side": side.upper(), "qty": int(qty), "price": float(price),
              "order_type": order_type, "stop_price": float(stop_price) if stop_price is not None else None,
              "sleeve": sleeve, "proposal_id": proposal_id, "meta": meta or {}, "status": INTENT,
              "broker_order_id": None, "filled_qty": 0, "avg_fill_price": None, "exited_qty": 0,
              "created_ts": self.clock(), "updated_ts": self.clock(), "history": []}
        self.intents[key] = it
        return it, True

    def create_exit(self, parent_key, qty, reason, price=None, order_type="market"):
        """Exit covers FILLED qty only (never submitted/unfilled qty). Idempotent per (parent, reason)."""
        parent = self.intents[parent_key]
        key = f"{parent_key}-x-{re.sub(r'[^a-z0-9]', '', reason.lower())[:12]}"
        if len(key) > 100:
            key = key[:100]
        if key in self.intents:
            return self.intents[key], False
        coverable = self.open_qty(parent_key) - self.pending_exit_qty(parent_key)
        qty = min(int(qty), coverable)
        if qty < 1:
            return None, False
        it = {"key": key, "purpose": "EXIT", "parent_key": parent_key, "account_id": parent["account_id"],
              "code": parent["code"], "side": "SELL" if parent["side"] == "BUY" else "BUY", "qty": qty,
              "price": price, "order_type": order_type, "stop_price": None, "sleeve": parent["sleeve"],
              "reason": reason, "status": INTENT, "broker_order_id": None, "filled_qty": 0,
              "avg_fill_price": None, "created_ts": self.clock(), "updated_ts": self.clock(), "history": []}
        self.intents[key] = it
        if parent["status"] in (FILLED, PARTIAL, CANCELLED):
            self._event(parent, EXIT_PENDING, reason=reason)
        return it, True

    # --- quantities -------------------------------------------------------
    def exits_of(self, parent_key):
        return [i for i in self.intents.values() if i["parent_key"] == parent_key]

    def open_qty(self, parent_key):
        p = self.intents[parent_key]
        return int(p["filled_qty"]) - sum(int(x["filled_qty"]) for x in self.exits_of(parent_key))

    def pending_exit_qty(self, parent_key):
        return sum(int(x["qty"]) - int(x["filled_qty"]) for x in self.exits_of(parent_key)
                   if x["status"] not in TERMINAL and x["status"] != FILLED)

    def net_positions(self, account_id=None):
        net = {}
        for it in self.intents.values():
            if it["purpose"] != "ENTRY" or (account_id is not None and it["account_id"] != str(account_id)):
                continue
            q = self.open_qty(it["key"])
            if q:
                net[it["code"]] = net.get(it["code"], 0) + (q if it["side"] == "BUY" else -q)
        return {k: v for k, v in net.items() if v}

    def open_entries(self, account_id=None):
        return [it for it in self.intents.values() if it["purpose"] == "ENTRY"
                and (account_id is None or it["account_id"] == str(account_id)) and self.open_qty(it["key"]) > 0]

    def soft_stops(self, account_id=None):
        """Soft stops sized to FILLED, not-yet-exited qty."""
        out = []
        for it in self.open_entries(account_id):
            q = self.open_qty(it["key"]) - self.pending_exit_qty(it["key"])
            if q > 0 and it.get("stop_price"):
                out.append({"symbol": f"US.{it['code']}", "side": it["side"], "qty": q,
                            "stop_price": it["stop_price"], "sleeve": it["sleeve"], "parent_key": it["key"]})
        return out

    def state_positions(self, account_id=None):
        """Positions for the risk gate: verified filled qty only (fills come from broker history)."""
        out = []
        for it in self.open_entries(account_id):
            q = self.open_qty(it["key"])
            out.append({"symbol": f"US.{it['code']}", "qty": q if it["side"] == "BUY" else -q,
                        "cost_price": it["avg_fill_price"], "stop_price": it["stop_price"],
                        "market_val": q * (it["avg_fill_price"] or 0.0), "sleeve": it["sleeve"],
                        "parent_key": it["key"], "intraday": it["sleeve"] in ("A", "B", "D")})
        return out

    # --- broker bridge ----------------------------------------------------
    def outbox(self, market_id=None):
        calls = []
        for it in self.intents.values():
            if it["status"] != INTENT or it["broker_order_id"]:
                continue
            args = {"acc_id": it["account_id"], "market": market_id or MARKET_US, "symbol": it["code"],
                    "order_type": 1 if it["order_type"] == "limit" else 3,
                    "order_side": 1 if it["side"] == "BUY" else 2, "qty": str(int(it["qty"] - it["filled_qty"])),
                    "order_trade_time_type": 1, "text": it["key"]}
            if it["order_type"] == "limit":
                args["price"] = f"{float(it['price']):.2f}"
            calls.append({"key": it["key"], "tool": "mcp__moomoo__sim_trade_input_order", "arguments": args})
        return calls

    def record_submit(self, key, response):
        it = self.intents[key]
        if it["status"] != INTENT:
            return it
        oid = None
        if isinstance(response, dict):
            d = response.get("data") if isinstance(response.get("data"), dict) else response
            oid = d.get("order_id")
            if response.get("ret_code", 0) not in (0, None):
                oid = None
        if oid:
            it["broker_order_id"] = str(oid)
            self._event(it, SUBMITTED, order_id=str(oid))
        else:
            err = response.get("ret_msg") if isinstance(response, dict) else str(response)
            self._event(it, REJECTED, error=str(err)[:200])
        return it

    def ingest_history(self, orders):
        """Apply broker history (newest first or any order). Matches by text key, else by order_id."""
        by_key = {}
        for o in orders or []:
            t = str(o.get("text") or "")
            if t.startswith(KEY_PREFIX):
                by_key.setdefault(t, o)
        by_oid = {str(o.get("order_id")): o for o in orders or []}
        changed = []
        for it in self.intents.values():
            o = by_key.get(it["key"]) or (by_oid.get(it["broker_order_id"]) if it["broker_order_id"] else None)
            if o is None:
                continue
            if not it["broker_order_id"]:
                it["broker_order_id"] = str(o.get("order_id"))
                if it["status"] == INTENT:
                    self._event(it, SUBMITTED, order_id=it["broker_order_id"], adopted=True)
            cum = int(float(o.get("cum_qty") or 0))
            avg = float(o.get("avg_fill_price") or 0) or None
            st = BROKER_STATUS.get(int(o.get("status", -1)))
            if cum != it["filled_qty"]:
                it["filled_qty"] = cum
                it["avg_fill_price"] = avg
            if st is None:
                it.setdefault("unknown_status", int(o.get("status", -1)))
                continue
            target = st
            if st == SUBMITTED and 0 < cum < it["qty"]:
                target = PARTIAL
            if st == FILLED and cum < it["qty"]:
                target = PARTIAL
            if it["status"] == target or it["status"] in (EXIT_PENDING, CLOSED):
                continue
            if it["status"] in TERMINAL:
                continue
            self._event(it, target, cum_qty=cum, avg_fill_price=avg)
            changed.append(it["key"])
        for it in self.intents.values():
            if it["purpose"] == "EXIT" and it["status"] == FILLED:
                parent = self.intents[it["parent_key"]]
                if self.open_qty(parent["key"]) <= 0 and parent["status"] != CLOSED:
                    self._event(parent, CLOSED, by=it["key"])
                    changed.append(parent["key"])
            if it["purpose"] == "EXIT" and it["status"] == CANCELLED:
                parent = self.intents[it["parent_key"]]
                if parent["status"] == EXIT_PENDING and self.pending_exit_qty(parent["key"]) == 0 \
                        and self.open_qty(parent["key"]) > 0:
                    self._event(parent, FILLED, reason="exit cancelled; position still open")
        return changed


def _broker_qty(pos):
    try:
        return int(float(pos.get("qty") or 0))
    except (TypeError, ValueError):
        return 0


def reconcile(ledger, account_id, broker_positions, history_orders=None, order_list_error=None):
    """Broker vs ledger. Any mismatch -> HOLD on new entries, both sides logged.

    `order_list_error` = the error string when the order list call failed (e.g. Unauthorized). Positions
    alone are then used for quantities, but unknown/working orders cannot be ruled out -> HOLD.
    """
    acct = str(account_id)
    broker = {}
    for p in broker_positions or []:
        q = _broker_qty(p)
        if q:
            broker[_code(p.get("symbol"))] = broker.get(_code(p.get("symbol")), 0) + q
    ours = ledger.net_positions(acct)
    mismatches = []
    for code in sorted(set(broker) | set(ours)):
        if broker.get(code, 0) != ours.get(code, 0):
            mismatches.append({"type": "position_qty", "symbol": code,
                               "broker": broker.get(code, 0), "ledger": ours.get(code, 0)})
    if order_list_error is not None:
        mismatches.append({"type": "order_list_unavailable", "error": str(order_list_error)[:160],
                           "broker": "unknown", "ledger": len([i for i in ledger.intents.values()
                                                               if i["status"] in (SUBMITTED, PARTIAL)])})
    else:
        known = {i["key"] for i in ledger.intents.values()} | {i["broker_order_id"] for i in ledger.intents.values()
                                                               if i["broker_order_id"]}
        for o in history_orders or []:
            if int(o.get("status", -1)) in (2, 3) and str(o.get("text")) not in known \
                    and str(o.get("order_id")) not in known:
                mismatches.append({"type": "untracked_working_order", "order_id": str(o.get("order_id")),
                                   "broker": {"symbol": o.get("symbol"), "qty": o.get("qty"), "text": o.get("text")},
                                   "ledger": None})
        for it in ledger.intents.values():
            if it.get("unknown_status") is not None:
                mismatches.append({"type": "unknown_broker_status", "key": it["key"],
                                   "broker": it["unknown_status"], "ledger": it["status"]})
    return {"status": "HOLD" if mismatches else "CLEAN", "hold_new_entries": bool(mismatches),
            "broker": broker, "ledger": ours, "mismatches": mismatches, "account_id": acct}
