"""Order-intent state machine + reconciliation, persisted in state/orders.json.

INTENT -> SUBMITTED -> PARTIAL -> FILLED -> EXIT_PENDING -> CLOSED   (+ CANCELLED, REJECTED)

Python cannot call MCP. The bridge is an outbox: `outbox()` returns the exact sim_trade_input_order
arguments for intents not yet at the broker; the operator/agent sends them and feeds the raw tool
responses back through `record_submit()` and `ingest_history()`. The idempotency key is written into
the broker `text` field, so an intent already present in broker history is adopted, never re-sent.
"""
from __future__ import annotations
import json
import math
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


SLUG_RE = re.compile(r"^veto:\d{4}-[a-z]+-[A-Z0-9.]+-[A-Za-z0-9]+$")
SLEEVES = ("A", "B", "C", "D", "E", "core_beta")
REMARK_MAX = 100


def _positive(value, name):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite positive number")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{name} must be a finite positive number") from error
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be a finite positive number")
    return number


def make_key(et_date, phase, code, slot="1", tag=""):
    """Slug veto:MMDD-phase-CODE-slot (readable; hex-looking remarks are blocked upstream)."""
    d = str(et_date)
    key = f"{KEY_PREFIX}{d[5:7]}{d[8:10]}-{phase}-{_code(code)}-{slot}{tag}"
    if not SLUG_RE.match(key):
        raise ValueError(f"bad idempotency key {key!r}")
    return key


def _reason_tag(reason):
    return re.sub(r"[^a-z0-9]", "", str(reason).lower())[:12] or "exit"


def entry_remark(key, sleeve, stop_price, risk_pct=None):
    """Broker `text` for an entry: slug + sleeve + stop (+ risk %), so a cold start can rebuild the soft stop."""
    if not SLUG_RE.fullmatch(str(key)) or sleeve not in SLEEVES:
        raise ValueError("invalid entry remark identity")
    parts = [key, f"s={sleeve}"]
    if stop_price is not None:
        parts.append(f"stp={_positive(stop_price, 'stop')}")
    if risk_pct is not None:
        parts.append(f"r={_positive(risk_pct, 'risk'):g}")
    text = "|".join(parts)
    if len(text.encode()) > REMARK_MAX:
        text = "|".join(parts[:3])
    if len(text.encode()) > REMARK_MAX:
        raise ValueError("entry remark over 100 bytes")
    return text


def exit_remark(parent_key, reason, stop_price=None):
    if not SLUG_RE.fullmatch(str(parent_key)):
        raise ValueError("invalid exit remark parent")
    stop = _positive(stop_price, "stop") if stop_price is not None else None
    text = f"{parent_key}|x={_reason_tag(reason)}" + (f"|stp={stop:.2f}" if stop is not None else "")
    if len(text.encode()) > REMARK_MAX:
        raise ValueError("exit remark over 100 bytes")
    return text


def parse_remark(text):
    """{'key','slug','sleeve','stop','risk','exit'} for a VETO remark, else None (legacy/manual/smoke)."""
    parts = str(text or "").split("|")
    slug = parts[0]
    if not SLUG_RE.fullmatch(slug) or len(parts) < 2:
        return None
    kv = {}
    for part in parts[1:]:
        if "=" not in part:
            return None
        key, value = part.split("=", 1)
        if key in kv:
            return None
        kv[key] = value
    sleeve, ex = kv.get("s"), kv.get("x")
    if sleeve is None and ex is None:
        return None
    if sleeve is not None and sleeve not in SLEEVES:
        return None
    if ex is not None and not re.fullmatch(r"[a-z0-9]{1,12}", ex):
        return None
    try:
        stop = float(kv["stp"]) if "stp" in kv else None
        risk = float(kv["r"]) if "r" in kv else None
    except (TypeError, ValueError, OverflowError):
        return None
    if stop is not None and (not math.isfinite(stop) or stop <= 0):
        return None
    if risk is not None and (not math.isfinite(risk) or risk <= 0):
        return None
    return {"slug": slug, "key": f"{slug}-x-{ex}" if ex else slug, "sleeve": sleeve,
            "stop": stop, "risk": risk, "exit": ex}


def remark_key(text):
    """Ledger key a broker `text` refers to (new remarks parsed; legacy bare keys passed through)."""
    p = parse_remark(text)
    if p:
        return p["key"]
    t = str(text or "")
    return t if SLUG_RE.fullmatch(t) else None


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
                     order_type="limit", proposal_id=None, meta=None, risk_pct=None, extended_hours=False):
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
              "created_ts": self.clock(), "updated_ts": self.clock(), "history": [],
              "remark": entry_remark(key, sleeve, stop_price, risk_pct), "extended_hours": bool(extended_hours)}
        self.intents[key] = it
        return it, True

    def create_exit(self, parent_key, qty, reason, price=None, order_type="market", extended_hours=False):
        """Exit covers FILLED qty only (never submitted/unfilled qty). Idempotent per (parent, reason)."""
        parent = self.intents[parent_key]
        key = f"{parent_key}-x-{_reason_tag(reason)}"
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
              "avg_fill_price": None, "created_ts": self.clock(), "updated_ts": self.clock(), "history": [],
              "remark": exit_remark(parent_key, reason), "extended_hours": bool(extended_hours)}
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
        """Soft stops sized to FILLED, not-yet-exited qty. Sleeve E's stop is close-only (SMA100)."""
        out = []
        for it in self.open_entries(account_id):
            q = self.open_qty(it["key"]) - self.pending_exit_qty(it["key"])
            if q > 0 and it.get("stop_price") and it["sleeve"] != "E":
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
                    "order_trade_time_type": 2 if it.get("extended_hours") else 1,
                    "text": it.get("remark") or it["key"]}
            if it["order_type"] == "limit":
                args["price"] = f"{float(it['price']):.2f}"
            calls.append({"key": it["key"], "tool": "mcp__moomoo__sim_trade_input_order", "arguments": args})
        return calls

    def record_submit(self, key, response):
        it = self.intents[key]
        if it["status"] not in (INTENT, SUBMITTED) or it.get("broker_order_id"):
            return it
        oid = None
        if isinstance(response, dict):
            d = response.get("data") if isinstance(response.get("data"), dict) else response
            oid = d.get("order_id")
            if response.get("ret_code", 0) not in (0, None):
                oid = None
        if oid:
            it["broker_order_id"] = str(oid)
            it.pop("submit_uncertain", None)
            self._event(it, SUBMITTED, order_id=str(oid))
        elif isinstance(response, dict) and response.get("ret_code") not in (None, 0):
            err = response.get("ret_msg") if isinstance(response, dict) else str(response)
            self._event(it, REJECTED, error=str(err)[:200])
        elif not it.get("submit_uncertain"):
            it["submit_uncertain"] = True
            self._event(it, SUBMITTED, dispatch_uncertain=True)
        return it

    def ingest_history(self, orders):
        """Apply broker history (newest first or any order). Matches by text key, else by order_id."""
        by_key = {}
        for o in orders or []:
            k = remark_key(o.get("text"))
            if k:
                by_key.setdefault(k, o)
        by_oid = {str(o.get("order_id")): o for o in orders or []}
        changed = []
        for it in self.intents.values():
            o = by_key.get(it["key"]) or (by_oid.get(it["broker_order_id"]) if it["broker_order_id"] else None)
            if o is None or any(o.get(k) is not None and str(o[k]) != it["account_id"] for k in ("account_id", "acc_id")):
                continue
            if not it["broker_order_id"]:
                it["broker_order_id"] = str(o.get("order_id"))
                it.pop("submit_uncertain", None)
                if it["status"] == INTENT:
                    self._event(it, SUBMITTED, order_id=it["broker_order_id"], adopted=True)
            cum = int(float(o.get("cum_qty") or 0))
            avg = float(o.get("avg_fill_price") or 0) or None
            st = BROKER_STATUS.get(int(o.get("status", -1)))
            if cum and o.get("update_time"):
                it["filled_at"] = int(o["update_time"]) / 1e6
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

    A broker position in a symbol VETO never traded (no VETO remark) is `unmanaged`: reported, left
    alone (no stop, no exit) and does not by itself hold new entries.
    `order_list_error` = the error string when the order list call failed. Unknown working orders
    cannot then be ruled out -> HOLD.
    """
    acct = str(account_id)
    broker = {}
    for p in broker_positions or []:
        q = _broker_qty(p)
        if q:
            broker[_code(p.get("symbol"))] = broker.get(_code(p.get("symbol")), 0) + q
    ours = ledger.net_positions(acct)
    traded = {it["code"] for it in ledger.intents.values() if it["account_id"] == acct}
    mismatches, unmanaged = [], []
    for code in sorted(set(broker) | set(ours)):
        if broker.get(code, 0) == ours.get(code, 0):
            continue
        if code not in traded:
            unmanaged.append({"symbol": code, "qty": broker[code], "action": "reported, left alone"})
            continue
        mismatches.append({"type": "position_qty", "symbol": code,
                           "broker": broker.get(code, 0), "ledger": ours.get(code, 0)})
    if order_list_error is not None:
        mismatches.append({"type": "order_list_unavailable", "error": str(order_list_error)[:160],
                           "broker": "unknown", "ledger": len([i for i in ledger.intents.values()
                                                               if i["status"] in (SUBMITTED, PARTIAL)])})
    else:
        known = set(ledger.intents) | {i["broker_order_id"] for i in ledger.intents.values() if i["broker_order_id"]}
        for o in history_orders or []:
            if int(o.get("status", -1)) in (2, 3) and remark_key(o.get("text")) not in known \
                    and str(o.get("order_id")) not in known:
                mismatches.append({"type": "untracked_working_order", "order_id": str(o.get("order_id")),
                                   "broker": {"symbol": o.get("symbol"), "qty": o.get("qty"), "text": o.get("text")},
                                   "ledger": None})
        for it in ledger.intents.values():
            if it.get("unknown_status") is not None:
                mismatches.append({"type": "unknown_broker_status", "key": it["key"],
                                   "broker": it["unknown_status"], "ledger": it["status"]})
    return {"status": "HOLD" if mismatches else "CLEAN", "hold_new_entries": bool(mismatches),
            "broker": broker, "ledger": ours, "mismatches": mismatches, "unmanaged": unmanaged,
            "account_id": acct}


def _ts(o):
    try:
        return int(o.get("create_time") or 0) / 1e6
    except (TypeError, ValueError):
        return 0.0


def _fill(o):
    try:
        cum = int(float(o.get("cum_qty") or 0))
    except (TypeError, ValueError):
        cum = 0
    try:
        avg = float(o.get("avg_fill_price") or 0) or None
    except (TypeError, ValueError):
        avg = None
    return cum, avg


def _status_of(o, qty, cum):
    try:
        st = BROKER_STATUS.get(int(o.get("status", -1)))
    except (TypeError, ValueError):
        st = None
    if st is None:
        return SUBMITTED, True
    if st in (SUBMITTED, FILLED) and 0 < cum < qty:
        return PARTIAL, False
    return st, False


def _receipt_remark(order, account_id, receipts):
    for receipt in receipts or []:
        if not isinstance(receipt, dict) or str(receipt.get("account_id")) != str(account_id):
            continue
        event_id = receipt.get("source_event_id")
        if not isinstance(event_id, str) or not re.fullmatch(r"evt_[A-Za-z0-9]+", event_id):
            continue
        fields = ("order_id", "symbol", "side", "qty", "text", "create_time")
        if any(str(order.get(k)) != str(receipt.get(k)) for k in fields):
            continue
        key = receipt.get("key")
        if not isinstance(key, str) or not SLUG_RE.fullmatch(key):
            continue
        reason = receipt.get("exit_reason")
        stop = receipt.get("stop_price")
        if stop is not None:
            try:
                _positive(stop, "receipt stop")
            except ValueError:
                continue
        if not reason and (receipt.get("sleeve") not in SLEEVES or stop is None):
            continue
        return {"slug": key, "key": f"{key}-x-{_reason_tag(reason)}" if reason else key,
                "sleeve": receipt.get("sleeve"), "stop": stop, "risk": None,
                "exit": reason, "receipt": receipt}
    return None


def rebuild_from_broker(account_id, positions, orders, path=None, clock=time.time, receipts=None):
    """Stateless recovery: entries, exits and soft stops from broker order history remarks alone."""
    acct = str(account_id)
    book = Ledger(path or ORDERS_PATH, clock)
    book.data = {"version": 1, "intents": {}, "rebuilt_from_broker_ts": clock()}
    report = {"entries": 0, "exits": 0, "duplicates": [], "orphan_exits": [], "ignored_remarks": [],
              "stops": []}
    parsed = []
    for o in orders or []:
        if any(o.get(k) is not None and str(o[k]) != acct for k in ("account_id", "acc_id")):
            continue
        p = parse_remark(o.get("text")) or _receipt_remark(o, acct, receipts)
        if p is None:
            if str(o.get("text") or "").startswith(KEY_PREFIX):
                report["ignored_remarks"].append(str(o.get("text"))[:100])
            continue
        parsed.append((o, p))
    parsed.sort(key=lambda x: _ts(x[0]))
    for want_exit in (False, True):
        for o, p in parsed:
            if bool(p["exit"]) != want_exit:
                continue
            key, code = p["key"], _code(o.get("symbol"))
            qty = int(float(o.get("qty") or 0))
            cum, avg = _fill(o)
            if key in book.intents:
                report["duplicates"].append({"key": key, "order_id": str(o.get("order_id"))})
                continue
            parent = None
            if want_exit:
                parent = book.intents.get(p["slug"])
                if parent is None:
                    report["orphan_exits"].append({"key": key, "order_id": str(o.get("order_id"))})
                    continue
            status, unknown = _status_of(o, qty, cum)
            side = "BUY" if int(o.get("side", 0)) == 1 else "SELL"
            it = {"key": key, "purpose": "EXIT" if want_exit else "ENTRY", "parent_key": p["slug"] if want_exit else None,
                  "account_id": acct, "code": code, "side": side, "qty": qty,
                  "price": float(o.get("price") or 0) or avg or 0.0,
                  "order_type": "limit" if int(o.get("order_type", 1)) == 1 else "market",
                  "stop_price": None if want_exit else p["stop"],
                  "sleeve": (parent or {}).get("sleeve") if want_exit else (p["sleeve"] or "A"),
                  "proposal_id": (p.get("receipt") or {}).get("proposal_id"),
                  "meta": {"risk_pct": p["risk"], "recovery_receipt": p["receipt"]} if p.get("receipt") else
                          ({"risk_pct": p["risk"]} if not want_exit else {}),
                  "status": status, "broker_order_id": str(o.get("order_id")), "filled_qty": cum,
                  "avg_fill_price": avg, "exited_qty": 0, "created_ts": _ts(o), "updated_ts": clock(),
                  "filled_at": int(o["update_time"]) / 1e6 if cum and o.get("update_time") else None,
                  "history": [{"ts": clock(), "from": None, "to": status, "rebuilt": True}],
                  "remark": str(o.get("text")), "extended_hours": int(o.get("order_trade_time_type", 1)) == 2}
            if want_exit:
                it["reason"] = p["exit"]
            if unknown:
                it["unknown_status"] = o.get("status")
            book.intents[key] = it
            report["exits" if want_exit else "entries"] += 1
            if want_exit and status == FILLED and p["exit"].startswith("partial"):
                parent["stop_price"] = p["stop"] if p["stop"] is not None else (parent["avg_fill_price"] or parent["price"])
    for it in book.intents.values():
        if it["purpose"] != "ENTRY" or it["filled_qty"] <= 0:
            continue
        exits = book.exits_of(it["key"])
        if exits and book.open_qty(it["key"]) <= 0:
            it["status"] = CLOSED
        elif any(x["status"] in (INTENT, SUBMITTED, PARTIAL) for x in exits):
            it["status"] = EXIT_PENDING
    report["stops"] = book.soft_stops(acct)
    return book, report


def _tighter(side, a, b):
    if a is None or b is None:
        return a if b is None else b
    return max(a, b) if side == "BUY" else min(a, b)


def _closed_history(local, it):
    """Flat, finished local record (e.g. pre-remark keys): no exposure, so not a mismatch."""
    if it["purpose"] == "ENTRY":
        return it["status"] == CLOSED
    parent = local.intents.get(it.get("parent_key")) or {}
    return it["status"] == FILLED and parent.get("status") == CLOSED


def merge_local(book, local, report):
    """Fold a surviving local ledger into the broker rebuild. Broker wins on status/fills."""
    merged = {"kept_local_intents": [], "kept_history": [], "ledger_only": [], "stop_tightened": []}
    rebuilt = set(book.intents)
    for key, it in (local.intents if local else {}).items():
        b = book.intents.get(key)
        if b is not None:
            b["proposal_id"] = it.get("proposal_id")
            b["meta"] = {**(it.get("meta") or {}), **(b.get("meta") or {})}
            b["history"] = list(it.get("history") or []) + b["history"]
            if b["purpose"] == "ENTRY":
                t = _tighter(b["side"], b.get("stop_price"), it.get("stop_price"))
                if t != b.get("stop_price"):
                    merged["stop_tightened"].append({"key": key, "broker_remark": b.get("stop_price"), "local": t})
                    b["stop_price"] = t
            continue
        parent_ok = it["purpose"] == "ENTRY" or it.get("parent_key") in book.intents
        if it["status"] == INTENT and not it.get("broker_order_id") and parent_ok:
            book.intents[key] = it
            merged["kept_local_intents"].append(key)
        elif it["status"] in (REJECTED, CANCELLED) and not int(it.get("filled_qty") or 0):
            book.intents[key] = it
        elif _closed_history(local, it) and it.get("parent_key") not in rebuilt:
            book.intents[key] = it
            merged["kept_history"].append(key)
        else:
            book.intents[key] = it
            merged["ledger_only"].append({"key": key, "status": it["status"]})
    report["merge"] = merged
    return book


def recover(account_id, positions, orders, path=None, order_list_error=None, clock=time.time, receipts=None):
    """Cycle start: rebuild from broker, fold in any local ledger, reconcile. Saves the result."""
    path = Path(path or ORDERS_PATH)
    local = Ledger(path, clock) if path.exists() else None
    book, report = rebuild_from_broker(account_id, positions, orders, path=path, clock=clock, receipts=receipts)
    other_accounts = {k: it for k, it in (local.intents if local else {}).items()
                      if it["account_id"] != str(account_id)}
    if local:
        local.data = {**local.data, "intents": {k: it for k, it in local.intents.items()
                                               if it["account_id"] == str(account_id)}}
    merge_local(book, local, report)
    if any(k in book.intents for k in other_accounts):
        raise ValueError("order ledger key collision across accounts")
    book.intents.update(other_accounts)
    rec = reconcile(book, account_id, positions, orders, order_list_error)
    for d in report["duplicates"]:
        rec["mismatches"].append({"type": "duplicate_remark", **d, "broker": "2+ orders", "ledger": 1})
    for d in report["orphan_exits"]:
        rec["mismatches"].append({"type": "orphan_exit", **d, "broker": "exit", "ledger": None})
    for d in report["merge"]["ledger_only"]:
        rec["mismatches"].append({"type": "ledger_only", **d, "broker": None})
    rec["status"] = "HOLD" if rec["mismatches"] else "CLEAN"
    rec["hold_new_entries"] = bool(rec["mismatches"])
    report["reconcile"] = rec
    report["cold_start"] = local is None
    book.save()
    report["stops"] = book.soft_stops(account_id)
    return book, report
