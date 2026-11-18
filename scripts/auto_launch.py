#!/usr/bin/env python3
"""Full-auto stage-1 launch: drives the whole trading day on one continuous cloud session.

Orders are auto-confirmed locally only after qca_session._auto_order_check passes
(pinned competition account, plain US equity paper orders, session order cap).
The cloud risk gate R1-R20 runs before any order is proposed; Jev may only veto/downsize.

Usage: python3.11 scripts/auto_launch.py [--dry-run] [--date YYYY-MM-DD]
Stop everything: python3.11 scripts/qca_session.py stage1-stop
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import qca_session as qs  # noqa: E402
from veto import calendar as vcal  # noqa: E402


def day_plan(d, cal):
    """(phase, ET datetime) list for one trading day; [] when the day is not tradable."""
    if d.weekday() >= 5 or vcal.is_holiday(d, cal) or not vcal.in_window(d, cal):
        return []
    _, close = vcal.rth_bounds(d, cal)
    ch, cm = map(int, close.split(":"))
    close_min = ch * 60 + cm

    def at(hm):
        h, m = map(int, hm.split(":"))
        return vcal.to_et(datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc)).replace(
            hour=h, minute=m, second=0, microsecond=0)

    plan = [(p, at(t)) for p, t in (("premarket", "09:00"), ("preclear", "09:36"), ("orb", "09:51"))]
    minute = 10 * 60 + 5
    while minute <= close_min - 20:
        hh, mm = divmod(minute, 60)
        for phase in ("monitor", "stops"):
            plan.append((phase, at(f"{hh:02d}:{mm:02d}")))
        minute += 15
    for phase, offset in (("swing", 20), ("flatten", 10), ("postmortem", -10)):
        hh, mm = divmod(close_min - offset, 60)
        plan.append((phase, at(f"{hh:02d}:{mm:02d}")))
    return plan


def log(day_dir, record):
    day_dir.mkdir(parents=True, exist_ok=True)
    record = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
    with (day_dir / "auto_launch.jsonl").open("a") as f:
        f.write(json.dumps(record) + "\n")
    print(json.dumps(record), flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="print the day plan and exit")
    ap.add_argument("--date", help="ET trading date YYYY-MM-DD (default: today ET)")
    ap.add_argument("--budget", type=float, default=225.0, help="cloud session credit budget")
    ap.add_argument("--phase-timeout", type=int, default=900)
    a = ap.parse_args(argv)
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    now_et = vcal.to_et(datetime.now(timezone.utc))
    d = datetime.strptime(a.date, "%Y-%m-%d").date() if a.date else now_et.date()
    plan = day_plan(d, cal)
    if a.dry_run:
        print(json.dumps({"date": str(d), "plan": [[p, t.isoformat()] for p, t in plan]}, indent=1))
        return 0
    if not plan:
        print(json.dumps({"date": str(d), "status": "NOT_A_TRADING_DAY"}))
        return 0
    qs._stage1_policy()  # fail before waiting if the release/policy is not stage-1 ready
    day_dir = ROOT / "runs" / d.isoformat()
    started = qs.STAGE1_STATE.exists()
    log(day_dir, {"event": "launch_wait", "date": str(d), "phases": len(plan),
                  "first": plan[0][1].isoformat(), "resume": started})
    for phase, when in plan:
        delay = (when - vcal.to_et(datetime.now(timezone.utc))).total_seconds()
        if delay < -120:
            log(day_dir, {"event": "skip_past", "phase": phase, "scheduled": when.isoformat()})
            continue
        if delay > 0:
            time.sleep(delay)
        try:
            result = qs.stage1_phase(phase, start=not started, timeout_s=a.phase_timeout,
                                     budget=a.budget, auto=True)
            started = True
            log(day_dir, {"event": "phase_done", "phase": phase,
                          **{k: result[k] for k in ("session_id", "status", "confirmations")}})
        except SystemExit as e:
            log(day_dir, {"event": "phase_error", "phase": phase, "error": str(e)})
            if "stage-1" in str(e) or "release" in str(e):
                return 1  # policy/release problem: stop the launch, do not keep firing phases
    log(day_dir, {"event": "launch_complete", "date": str(d)})
    return 0


if __name__ == "__main__":
    sys.exit(main())