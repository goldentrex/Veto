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
import hashlib
import json
import math
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

PHASES = ("premarket", "preclear", "orb", "monitor", "swing", "stops", "flatten", "postmortem")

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


def load_snapshot(directory, account_id, now_ts=None, max_age=60):
    directory = Path(directory)
    now_ts = time.time() if now_ts is None else now_ts
    try:
        meta = json.loads((directory / "snapshot.json").read_text())
        age = now_ts - float(meta["observed_at"])
        if str(meta["account_id"]) != str(account_id):
            raise ValueError("broker snapshot account does not match target")
        if not math.isfinite(age) or not 0 <= age <= max_age:
            raise ValueError("broker snapshot is stale or future-dated")
        payloads = {}
        for name in ("positions", "orders", "funds"):
            blob = (directory / f"{name}.json").read_bytes()
            if hashlib.sha256(blob).hexdigest() != meta["sha256"][name]:
                raise ValueError(f"broker {name} changed without a complete snapshot")
            payloads[name] = json.loads(blob)
        positions = _unwrap(payloads["positions"], "positions")
        orders = _unwrap(payloads["orders"], "orders")
        funds = payloads["funds"].get("data", payloads["funds"])
        if not isinstance(positions, list) or not isinstance(orders, list) or not isinstance(funds, dict):
            raise ValueError("malformed broker snapshot")
        equity = float(funds["total_asset"])
        if not math.isfinite(equity) or equity <= 0:
            raise ValueError("broker equity missing or nonpositive")
        return positions, orders, {"status": "FRESH", "account_id": str(account_id),
                                   "observed_at": meta["observed_at"], "age_seconds": age,
                                   "total_equity": equity}
    except (OSError, ValueError, TypeError, KeyError) as error:
        return [], [], {"status": "HOLD", "account_id": str(account_id), "reason": str(error)[:200]}


def write_snapshot(directory, account_id, observed_at, positions, orders, funds):
    age = time.time() - observed_at
    if not math.isfinite(age) or not 0 <= age <= 60:
        raise ValueError("observed-at must be the actual recent API fetch start, not a refreshed file time")
    payloads = {"positions": positions, "orders": orders, "funds": funds}
    for name, payload in payloads.items():
        if not isinstance(payload, dict) or payload.get("ret_code") != 0:
            raise ValueError(f"{name}: successful raw paper API response required")
        if (payload.get("pagination") or {}).get("has_more"):
            raise ValueError(f"{name}: collect complete broker history before snapshot")
        data = payload.get("data")
        if not isinstance(data, dict):
            raise ValueError(f"{name}: explicit data object required")
        for source in (payload, data):
            for field in ("acc_id", "account_id"):
                if source.get(field) is not None and str(source[field]) != str(account_id):
                    raise ValueError(f"{name}: account mismatch")
    if not isinstance(_unwrap(positions, "positions"), list) or not isinstance(_unwrap(orders, "orders"), list):
        raise ValueError("positions and orders must contain explicit lists, including when empty")
    equity = float(funds["data"]["total_asset"])
    if not math.isfinite(equity) or equity <= 0:
        raise ValueError("funds: positive total_asset required")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, payload in payloads.items():
        blob = (json.dumps(payload, separators=(",", ":")) + "\n").encode()
        hashes[name] = hashlib.sha256(blob).hexdigest()
        tmp = directory / f"{name}.json.tmp"
        tmp.write_bytes(blob)
        tmp.replace(directory / f"{name}.json")
    meta = {"account_id": str(account_id), "observed_at": observed_at,
            "source": "paper_api", "sha256": hashes}
    tmp = directory / "snapshot.json.tmp"
    tmp.write_text(json.dumps(meta))
    tmp.replace(directory / "snapshot.json")
    return meta


def start_snapshot(directory, account_id):
    captures = Path(directory) / "captures"
    captures.mkdir(parents=True, exist_ok=True)
    capture = Path(tempfile.mkdtemp(prefix="fetch-", dir=captures))
    receipt = {"account_id": str(account_id), "observed_at": time.time()}
    with (capture / "receipt.json").open("x") as fh:
        json.dump(receipt, fh)
    return {"capture": str(capture), **receipt,
            "files": {name: str(capture / f"{name}.json") for name in ("positions", "orders", "funds")}}


def seal_snapshot(directory, account_id, capture):
    directory, capture = Path(directory), Path(capture).resolve()
    if capture.parent != (directory / "captures").resolve():
        raise ValueError("capture must belong to the target broker directory")
    receipt = json.loads((capture / "receipt.json").read_text())
    if str(receipt["account_id"]) != str(account_id):
        raise ValueError("capture account does not match target")
    observed_at = float(receipt["observed_at"])
    age = time.time() - observed_at
    if not math.isfinite(age) or not 0 <= age <= 60:
        raise ValueError("capture expired: start a new capture and repeat the broker reads")
    payloads = []
    for name in ("positions", "orders", "funds"):
        path = capture / f"{name}.json"
        if path.is_symlink() or path.stat().st_mtime < observed_at:
            raise ValueError(f"{name}: response must be written after this capture started")
        payloads.append(json.loads(path.read_text()))
    try:
        with (capture / "sealed").open("x") as fh:
            fh.write(str(observed_at))
    except FileExistsError:
        raise ValueError("capture already consumed: repeat the broker reads in a new capture") from None
    return write_snapshot(directory, account_id, observed_at, *payloads)


def quote_symbols(phase, positions, now=None, root=None):
    if phase not in PHASES:
        raise ValueError("unknown quote phase")
    if not isinstance(positions, dict) or positions.get("ret_code") != 0:
        raise ValueError("successful raw positions response required")
    rows = _unwrap(positions, "positions")
    if not isinstance(rows, list) or (positions.get("pagination") or {}).get("has_more"):
        raise ValueError("complete explicit positions list required")
    root = Path(root or ROOT)
    now = now or datetime.now(timezone.utc)
    et_date = vcal.to_et(now).date().isoformat()
    codes = []

    def add(value):
        code = str(value or "").upper()
        if code.startswith("US."):
            code = code[3:]
        if not code or not all(c.isalnum() or c in ".-" for c in code):
            raise ValueError("invalid quote symbol")
        if code not in codes:
            codes.append(code)

    for position in rows:
        add(position.get("code") or position.get("symbol"))
    if phase in ("premarket", "preclear", "monitor", "swing"):
        universe = yaml.safe_load((root / "config" / "universe.yaml").read_text())
        policy = yaml.safe_load((root / "config" / "policy.yaml").read_text())
        for item in universe.get("leaders", []):
            add(item["symbol"])
        for item in universe.get("etfs", []):
            add(item["symbol"])
        if phase == "preclear":
            for code in universe.get("groups", {}).get("orb_wide", []):
                add(code)
            for item in universe.get("ipo_probation", []) or []:
                add(item["symbol"])
        for sleeve in policy.get("sleeves", {}).values():
            for code in sleeve.get("symbols", []):
                add(code)
        add("SPY")
        add("QQQ")

    preclear = root / "state" / "preclear" / f"{et_date}.json"
    if preclear.exists():
        doc = json.loads(preclear.read_text())
        for intent in doc.get("intents", []):
            statuses = ("ARMED",) if phase == "orb" else ("ARMED", "VETOED")
            if intent.get("status") in statuses and intent.get("would_trigger") is None:
                add(intent.get("symbol"))

    if phase == "stops":
        stops = root / "state" / "stops.json"
        if stops.exists():
            for stop in json.loads(stops.read_text()):
                add(stop.get("symbol"))
    if not codes:
        add("SPY")
    return [f"US.{code}" for code in codes]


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
    begin = sub.add_parser("snapshot-start")
    begin.add_argument("--directory", default=str(ROOT / "state" / "broker"))
    snap = sub.add_parser("snapshot")
    snap.add_argument("--capture", required=True)
    snap.add_argument("--directory", default=str(ROOT / "state" / "broker"))
    sub.add_parser("check")
    symbols = sub.add_parser("symbols")
    symbols.add_argument("phase", choices=PHASES)
    symbols.add_argument("positions")
    s = sub.add_parser("submitted"); s.add_argument("key"); s.add_argument("response")
    i = sub.add_parser("ingest"); i.add_argument("history"); i.add_argument("positions")
    i.add_argument("--order-list-error", default=None)
    lg = sub.add_parser("log"); lg.add_argument("event")
    a = ap.parse_args(argv)
    book = execution.Ledger(a.orders)
    if a.cmd in ("snapshot-start", "snapshot", "check", "outbox") and not a.account:
        ap.error("explicit --account is required")
    if a.cmd == "snapshot-start":
        out = start_snapshot(a.directory, a.account)
    elif a.cmd == "snapshot":
        out = seal_snapshot(a.directory, a.account, a.capture)
    elif a.cmd == "check":
        _, _, out = load_snapshot(ROOT / "state" / "broker", a.account)
    elif a.cmd == "symbols":
        out = {"symbols": quote_symbols(a.phase, _load(a.positions))}
    elif a.cmd == "outbox":
        _, _, freshness = load_snapshot(ROOT / "state" / "broker", a.account)
        calls = book.outbox(a.market_id)
        out = [c for c in calls if str(c["arguments"]["acc_id"]) == str(a.account)
               and freshness["status"] == "FRESH"]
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
