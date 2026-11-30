#!/usr/bin/env python3.11
"""QUIET live-ops watch: Telegram alerts only for failed/skipped autopilot ticks, new broker
orders, position-count changes, equity moves, poller errors/staleness. Healthy ticks stay silent.

Reads the local sealed bundle (state/broker_live/, written by poll_broker.py) plus one free
schedule_runs API read per sweep — no broker calls, no credits. Delivery reuses notify.py's
send-only relay; events are retried next sweep until Telegram confirms. Fail-soft throughout.

  python3.11 scripts/live_ops_watch.py --once              # single sweep (baseline seeds silently)
  python3.11 scripts/live_ops_watch.py --interval 120      # loop; --announce sends an armed ping
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notify  # noqa: E402
import qca_api as api  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "state" / "broker_live"
STATE = ROOT / "state" / "live_ops_watch.json"
LOG = ROOT / "runs" / "live_ops_watch.log"
ET = ZoneInfo("America/New_York")
MAX_SEEN_RUNS = 300
EQUITY_ALERT_DELTA = 1.0
POLLER_STALE_S = 900
AUTOPILOT_SILENT_MIN = 15


def load_relay_env():
    path = ROOT / ".env.local"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        for key in ("VETO_TELEGRAM_RELAY_URL", "VETO_TELEGRAM_RELAY_KEY"):
            if line.startswith(key + "="):
                os.environ.setdefault(key, line.split("=", 1)[1].strip().strip('"').strip("'"))


def load_state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def save_state(state: dict):
    STATE.write_text(json.dumps(state, separators=(",", ":")))


def log_line(record: dict):
    record = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
    line = json.dumps(record, separators=(",", ":"), default=str)
    with LOG.open("a") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def alert(state: dict, kind: str, reason: str, symbol=None) -> bool:
    entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kind": kind,
             "phase": "live-ops", "reason": reason}
    if symbol:
        entry["symbol"] = symbol
    delivery = notify.telegram_delivery(entry)
    log_line({"event": kind, "reason": reason, "symbol": symbol, "delivery": delivery})
    return delivery.get("status") == "succeeded"


def market_open_now() -> bool:
    now = datetime.now(ET)
    return now.weekday() < 5 and (9, 30) <= (now.hour, now.minute) < (16, 0)


def autopilot_silence(now: datetime, last_run_at: str | None) -> str | None:
    """The 2026-11-20 incident: a cron trigger fired but the run died without a record,
    and the scheduler never advanced again. Failed/skipped-run alerts cannot see a run
    that was never created, so watch the trigger timestamp itself during the cron window."""
    if now.astimezone(ET).weekday() >= 5 or not (9, 0) <= (now.astimezone(ET).hour, now.astimezone(ET).minute) < (16, 55):
        return None
    if not last_run_at:
        return "no autopilot trigger timestamp during the cron window"
    try:
        last = datetime.fromisoformat(str(last_run_at).replace("Z", "+00:00"))
    except ValueError:
        return None
    minutes = (now - last).total_seconds() / 60
    if minutes > AUTOPILOT_SILENT_MIN:
        return (f"autopilot scheduler silent: last trigger {int(minutes)} min ago during the cron "
                "window — runs may be dying unrecorded; check Qoder credits, then pause/unpause "
                "the autopilot schedule or trigger one manual run")
    return None


def order_key(o: dict) -> str:
    return str(o.get("order_id") or o.get("id") or json.dumps(o, sort_keys=True, default=str))


def order_brief(o: dict) -> str:
    sym = o.get("symbol") or o.get("stock_code") or o.get("code") or "?"
    qty = o.get("qty") or o.get("quantity") or o.get("entrust_qty") or "?"
    side = o.get("side") or o.get("order_side") or o.get("entrust_side") or ""
    status = o.get("order_status") or o.get("status") or ""
    return f"{sym} {side} qty={qty} status={status}".strip()


def sweep(state: dict) -> dict:
    baseline = not state.get("initialized")
    ids = json.loads((ROOT / "agents" / "qca-ids.json").read_text())
    seen_runs = state.get("seen_runs", {})

    st, body = api.call(
        "GET", f"/api/v1/forward/schedule_runs?identity_id={ids['identity_id']}"
               f"&schedule_id={ids['schedules']['autopilot']}&limit=20&order=desc")
    if st == 200:
        state["api_fail_streak"] = 0
        runs = body.get("data", [])
        if runs and runs[0].get("status") == "completed":
            state["last_tick_failure"] = None
        elif runs and runs[0].get("status") in ("failed", "skipped"):
            latest = runs[0]
            if seen_runs.get(latest.get("id")) == latest.get("status"):
                detail = latest.get("error") or latest.get("skip_reason") or "no reason given"
                state["last_tick_failure"] = json.dumps(
                    {"status": latest.get("status"), "detail": detail}, sort_keys=True, default=str)
        for r in runs:
            rid, status = r.get("id"), r.get("status")
            prev = seen_runs.get(rid)
            if not baseline and status in ("failed", "skipped") and prev != status:
                detail = r.get("error") or r.get("skip_reason") or "no reason given"
                signature = json.dumps({"status": status, "detail": detail}, sort_keys=True, default=str)
                if signature != state.get("last_tick_failure"):
                    if not alert(state, "TICK_" + status.upper(),
                                 f"autopilot run {rid} {status} at {r.get('started_at')}: {detail}"):
                        continue
                    state["last_tick_failure"] = signature
            seen_runs[rid] = status
        state["seen_runs"] = dict(list(seen_runs.items())[-MAX_SEEN_RUNS:])
    else:
        streak = state.get("api_fail_streak", 0) + 1
        state["api_fail_streak"] = streak
        if streak == 3:
            alert(state, "WATCH_API", f"schedule_runs read failing (http {st}) for 3 sweeps")

    st, sch = api.call("GET", f"/api/v1/forward/schedules/{ids['schedules']['autopilot']}")
    if st == 200:
        d = sch.get("data", sch)
        trig = d.get("trigger_policy") or {}
        if d.get("status") == "active" and trig.get("type") == "cron":
            reason = autopilot_silence(datetime.now(timezone.utc), trig.get("last_run_at"))
            if reason and not state.get("autopilot_silent_alerted"):
                if alert(state, "AUTOPILOT_SILENT", reason):
                    state["autopilot_silent_alerted"] = True
            elif not reason:
                state["autopilot_silent_alerted"] = False

    try:
        orders = json.loads((BUNDLE / "orders.json").read_text())["data"]["orders"]
        positions = json.loads((BUNDLE / "positions.json").read_text())["data"]["positions"]
        equity = float(json.loads((BUNDLE / "funds.json").read_text())["data"]["total_asset"])
    except Exception as error:
        if not baseline:
            alert(state, "BUNDLE_READ", f"sealed broker bundle unreadable: {type(error).__name__}")
        return state

    known_orders = set(state.get("order_ids", []))
    fresh = [o for o in orders if order_key(o) not in known_orders]
    if not baseline:
        for o in fresh:
            if alert(state, "NEW_ORDER", order_brief(o),
                     symbol=o.get("symbol") or o.get("stock_code")):
                known_orders.add(order_key(o))
    else:
        known_orders.update(order_key(o) for o in orders)
    state["order_ids"] = sorted(known_orders)[-500:]

    n_pos = len(positions)
    if not baseline and state.get("n_positions") is not None and n_pos != state["n_positions"]:
        syms = ", ".join(str(p.get("symbol") or p.get("stock_code") or "?") for p in positions) or "flat"
        if alert(state, "POSITIONS", f"position count {state['n_positions']} -> {n_pos} ({syms})"):
            state["n_positions"] = n_pos
    else:
        state["n_positions"] = n_pos

    last_equity = state.get("alerted_equity")
    if last_equity is None:
        state["alerted_equity"] = equity
    elif abs(equity - last_equity) > EQUITY_ALERT_DELTA:
        if alert(state, "EQUITY", f"equity {last_equity:,.2f} -> {equity:,.2f} "
                                  f"({equity - last_equity:+,.2f})"):
            state["alerted_equity"] = equity

    try:
        last_poll = json.loads(LOG.with_name("broker_poll.log").read_text().splitlines()[-1])
        poll_age = time.time() - float(last_poll.get("ts", 0))
        errors = last_poll.get("errors") or []
        if errors and errors != state.get("last_poll_errors"):
            alert(state, "POLL_ERRORS", f"poll_broker reported: {errors}")
        state["last_poll_errors"] = errors
        stale = market_open_now() and poll_age > POLLER_STALE_S
        if stale and not state.get("poller_stale_alerted"):
            if alert(state, "POLLER_STALE", f"no poll_broker tick for {int(poll_age / 60)} min "
                                            "during market hours (laptop asleep or launchd stopped?)"):
                state["poller_stale_alerted"] = True
        if not stale:
            state["poller_stale_alerted"] = False
    except Exception:
        pass

    try:
        import subprocess
        pm = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5).stdout
        on_battery = "Battery Power" in pm
        import re
        m = re.search(r"(\d+:\d+) remaining", pm)
        minutes_left = None
        if m:
            h, mn = m.group(1).split(":")
            minutes_left = int(h) * 60 + int(mn)
        low = on_battery and minutes_left is not None and minutes_left <= 90
        if low and not state.get("power_alerted"):
            if alert(state, "POWER", f"laptop on battery, ~{minutes_left} min left — plug in power "
                                     "to keep local monitoring alive; cloud trading unaffected"):
                state["power_alerted"] = True
        if not on_battery:
            state["power_alerted"] = False
    except Exception:
        pass

    state["initialized"] = True
    return state


def main(argv=None):
    ap = argparse.ArgumentParser(description="QUIET live-ops watch (Telegram via send-only relay)")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--interval", type=int, default=120)
    ap.add_argument("--announce", action="store_true", help="send an armed confirmation on start")
    args = ap.parse_args(argv)
    load_relay_env()
    state = load_state()
    while True:
        try:
            state = sweep(state)
            save_state(state)
        except Exception as error:
            log_line({"event": "WATCH_ERROR", "reason": f"{type(error).__name__}: {error}"})
        if args.once:
            break
        if args.announce:
            alert(state, "WATCH_ARMED", "QUIET live-ops watch active: alerts for failed/skipped "
                                        "ticks, new orders, position/equity moves, poller trouble. "
                                        "Healthy ticks stay silent.")
            args.announce = False
        time.sleep(args.interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())