#!/usr/bin/env python3
"""Cloud autopilot dispatcher: which VETO phase is due at this ET instant (pure logic).

Runs inside the QCA sandbox on the entry and safety cron lanes. Once-daily phases
become due at their ET time and stay due until the agent marks them done (--done
<key>) after a successful run; the safety lane polls stops every tick and owns
flatten; the entry lane owns preclear/orb/monitor/swing/postmortem. Holidays,
weekends, half-days and the competition window come from config/calendar.yaml. The
risk gate in cycle.py remains the only order authority; this script never calls a broker.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import qca_payloads as qp  # noqa: E402
from veto import calendar as vcal  # noqa: E402

STATE = ROOT / "state" / "autopilot"
ONCE_ORDER = ["premarket", "preclear", "orb", "swing", "flatten", "postmortem"]


def _min(hm: str) -> int:
    h, m = map(int, hm.split(":"))
    return h * 60 + m


def day_slots(d, cal):
    """Slot table for one ET date; None when the day is not tradable."""
    if d.weekday() >= 5 or vcal.is_holiday(d, cal) or not vcal.in_window(d, cal):
        return None
    _, close = vcal.rth_bounds(d, cal)
    close_min = _min(close)
    hd = vcal.half_day(d, cal)
    once = {"premarket": _min("09:15"), "preclear": _min("09:36"), "orb": _min("09:51"),
            "swing": close_min - 30, "flatten": _min(hd.get("flat_by_et", "12:45")) if hd else _min("15:50"),
            "postmortem": close_min + 10}
    monitor = list(range(10 * 60, close_min - 29, 30))
    return {"once": once, "monitor": monitor, "stops_start": _min("09:00"),
            "close": close_min, "half_day": bool(hd)}


def due_phases(now_et, cal, done, lane="entries"):
    """Ordered [(key, phase, entry)] for one independent execution lane."""
    if lane not in ("entries", "safety"):
        raise ValueError(f"unknown autopilot lane: {lane}")
    slots = day_slots(now_et.date(), cal)
    if slots is None:
        return []
    now = now_et.hour * 60 + now_et.minute
    done = set(done)
    due = []
    if lane == "safety":
        if slots["stops_start"] <= now < slots["close"]:
            due.append(("stops", "stops", None))
        if now >= slots["once"]["flatten"] and "flatten" not in done:
            entry = {"flatten_scope": "all"} if slots["half_day"] else None
            due.append(("flatten", "flatten", entry))
        return due
    if now < slots["once"]["flatten"]:
        orb_expiry = _min((qp.POLICY.get("preclear") or {}).get("expiry_et", "10:15"))
        for key in ("premarket", "preclear", "orb", "swing"):
            if key in ("preclear", "orb") and now >= orb_expiry:
                continue
            if now >= slots["once"][key] and key not in done:
                due.append((key, key, None))
        elapsed = [m for m in slots["monitor"] if m <= now]
        if elapsed:
            latest = max(elapsed)
            key = f"monitor@{latest // 60:02d}:{latest % 60:02d}"
            if key not in done:
                due.append((key, "monitor", None))
    if now >= slots["once"]["postmortem"] and "postmortem" not in done:
        due.append(("postmortem", "postmortem", None))
    return due


def instructions(phase, entry, src_name=None):
    text = qp.phase_prompt(phase, entry or {})
    if src_name:
        text = text.replace(qp.SRC["name"], src_name)
    return text


def _load_done(d):
    path = STATE / f"{d.isoformat()}.json"
    return json.loads(path.read_text()).get("done", []) if path.exists() else []


def mark_done(d, key):
    if key not in ONCE_ORDER and key != "stops" and not re.fullmatch(r"monitor@\d{2}:\d{2}", key):
        raise SystemExit(f"unknown phase key: {key}")
    STATE.mkdir(parents=True, exist_ok=True)
    path = STATE / f"{d.isoformat()}.json"
    done = _load_done(d)
    if key not in done:
        done.append(key)
    path.write_text(json.dumps({"date": d.isoformat(), "done": done}, indent=1) + "\n")
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description="VETO cloud autopilot phase dispatcher (no broker calls)")
    ap.add_argument("--now", help="ISO timestamp (default: current time); converted to ET")
    ap.add_argument("--src-name", help="released source archive name to embed in phase instructions")
    ap.add_argument("--lane", choices=("entries", "safety"), default="entries",
                    help="independent execution lane; safety owns stops and flatten")
    ap.add_argument("--done", help="mark a phase key done for the current ET date after success")
    a = ap.parse_args(argv)
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    now_et = vcal.to_et(datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc))
    d = now_et.date()
    if a.done:
        print(json.dumps({"date": d.isoformat(), "done": mark_done(d, a.done)}))
        return 0
    due = due_phases(now_et, cal, _load_done(d), a.lane)
    if not due:
        reason = "not_a_trading_day" if day_slots(d, cal) is None else "nothing_due"
        print(json.dumps({"date": d.isoformat(), "now_et": now_et.strftime("%H:%M"), "lane": a.lane,
                          "status": "NO_OP", "reason": reason}))
        return 0
    print(json.dumps({"date": d.isoformat(), "now_et": now_et.strftime("%H:%M"), "lane": a.lane,
                      "due": [{"key": k, "phase": p, "instructions": instructions(p, e, a.src_name)}
                              for k, p, e in due]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())