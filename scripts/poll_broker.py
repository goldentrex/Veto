#!/usr/bin/env python3.11
"""Local live-feed poller: reuse the autopilot's broker reads from the QCA event stream.

The cloud autopilot already calls sim_trade_cash_info / sim_trade_position_list /
sim_trade_history_order_list on the pinned competition account every tick. This script
makes no broker calls and spends no credits: it reads those tool results through the
Forward API (cursor-based), validates the newest complete triple and installs it as a
sha256-sealed bundle in state/broker_live/ for the cockpit. launchd runs it every 5 min.

  python3.11 scripts/poll_broker.py
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import broker_bridge  # noqa: E402
import qca_api as api  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "state" / "broker_live"
TOOLS = ("sim_trade_cash_info", "sim_trade_position_list", "sim_trade_history_order_list")
MAX_PAGES = 60


def epoch(iso: str) -> float:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def session_ids(ids: dict, cursors: dict) -> list:
    st, body = api.call(
        "GET", f"/api/v1/forward/schedule_runs?identity_id={ids['identity_id']}"
               f"&schedule_id={ids['schedules']['autopilot']}&limit=20&order=desc")
    out = []
    if st == 200:
        for r in body.get("data", []):
            sid = r.get("session_id")
            if sid and sid not in out:
                out.append(sid)
    for sid in cursors:
        if sid not in out:
            out.append(sid)
    return out


def fetch_events(sid: str, after: str | None) -> tuple[list, str | None, int]:
    evs, pages = [], 0
    while pages < MAX_PAGES:
        q = "?limit=100&order=asc" + (f"&after_id={after}" if after else "")
        st, body = api.call("GET", f"/api/v1/forward/sessions/{sid}/events{q}")
        if st != 200:
            return evs, after, st
        page = body.get("data", [])
        evs += page
        pages += 1
        if page:
            after = page[-1]["id"]
        if not body.get("has_more") or not page:
            break
    return evs, after, 200


def extract_triple(evs: list, pin: str) -> tuple[dict, float] | None:
    uses = {e["id"]: e for e in evs if e.get("type") == "agent.mcp_tool_use" and e.get("name") in TOOLS}
    latest: dict[str, tuple[float, dict]] = {}
    for e in evs:
        if e.get("type") != "agent.mcp_tool_result" or e.get("is_error"):
            continue
        use = uses.get(e.get("mcp_tool_use_id"))
        if not use or str((use.get("input") or {}).get("acc_id")) != str(pin):
            continue
        text = "".join(b.get("text", "") for b in e.get("content", []) if b.get("type") == "text")
        try:
            payload = json.loads(text)
        except (TypeError, ValueError):
            continue
        ts = epoch(use["processed_at"])
        name = use["name"]
        if name not in latest or ts > latest[name][0]:
            latest[name] = (ts, payload)
    if set(latest) != set(TOOLS):
        return None
    return {n: latest[n][1] for n in TOOLS}, min(t for t, _ in latest.values())


def validate(triple: dict, pin: str) -> str | None:
    for name, payload in triple.items():
        if not isinstance(payload, dict) or payload.get("ret_code") != 0:
            return f"{name}: ret_code"
        data = payload.get("data")
        if not isinstance(data, dict):
            return f"{name}: data"
        for source in (payload, data):
            for field in ("acc_id", "account_id"):
                if source.get(field) is not None and str(source[field]) != str(pin):
                    return f"{name}: account"
        if (payload.get("pagination") or {}).get("has_more"):
            return f"{name}: incomplete history"
    funds = triple["sim_trade_cash_info"]["data"]
    try:
        equity = float(funds["total_asset"])
    except (KeyError, TypeError, ValueError):
        return "funds: total_asset"
    if not math.isfinite(equity) or equity <= 0:
        return "funds: equity"
    for name, key in (("sim_trade_position_list", "positions"), ("sim_trade_history_order_list", "orders")):
        if not isinstance(triple[name]["data"].get(key), list):
            return f"{name}: {key} list"
    try:
        broker_bridge.validate_orders(triple["sim_trade_history_order_list"]["data"]["orders"], pin)
    except ValueError as error:
        return f"sim_trade_history_order_list: {error}"
    return None


def install(directory: Path, pin: str, observed_at: float, triple: dict) -> bool:
    directory = Path(directory)
    meta_path = directory / "snapshot.json"
    if meta_path.exists():
        old = json.loads(meta_path.read_text())
        if str(old.get("account_id")) == str(pin) and float(old.get("observed_at", 0)) >= observed_at:
            return False
    directory.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, key in (("funds", "sim_trade_cash_info"), ("positions", "sim_trade_position_list"),
                      ("orders", "sim_trade_history_order_list")):
        blob = (json.dumps(triple[key], separators=(",", ":")) + "\n").encode()
        hashes[name] = hashlib.sha256(blob).hexdigest()
        tmp = directory / f"{name}.json.tmp"
        tmp.write_bytes(blob)
        tmp.replace(directory / f"{name}.json")
    meta = {"account_id": str(pin), "observed_at": observed_at, "source": "qca_event_stream", "sha256": hashes}
    tmp = directory / "snapshot.json.tmp"
    tmp.write_text(json.dumps(meta))
    tmp.replace(meta_path)
    equity = float(triple["sim_trade_cash_info"]["data"]["total_asset"])
    hist = directory / "history.jsonl"
    point = json.dumps({"ts": datetime.fromtimestamp(observed_at, timezone.utc).isoformat(timespec="seconds"),
                        "equity": equity}, separators=(",", ":"))
    existing = hist.read_text().splitlines() if hist.exists() else []
    if not existing or json.loads(existing[-1]).get("ts") != json.loads(point)["ts"]:
        with hist.open("a") as fh:
            fh.write(point + "\n")
    return True


def main() -> int:
    ids = json.loads((ROOT / "agents" / "qca-ids.json").read_text())
    pin = str(yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())["accounts"]["competition_id"])
    BUNDLE.mkdir(parents=True, exist_ok=True)
    cursor_path = BUNDLE / "cursor.json"
    cursors = json.loads(cursor_path.read_text()) if cursor_path.exists() else {}
    installed, seen, errors = False, 0, []
    observed = equity = None
    for sid in session_ids(ids, cursors):
        evs, after, st = fetch_events(sid, cursors.get(sid))
        if st != 200:
            errors.append(f"{sid}: http {st}")
            continue
        seen += len(evs)
        if after:
            cursors[sid] = after
        got = extract_triple(evs, pin)
        if not got:
            continue
        triple, ts = got
        bad = validate(triple, pin)
        if bad:
            errors.append(f"{sid}: {bad}")
            continue
        if install(BUNDLE, pin, ts, triple):
            installed = True
            observed = datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")
            equity = float(triple["sim_trade_cash_info"]["data"]["total_asset"])
    cursor_path.write_text(json.dumps(cursors))
    print(json.dumps({"installed": installed, "observed_at": observed, "equity": equity,
                      "events_seen": seen, "errors": errors[:5], "ts": int(time.time())}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())