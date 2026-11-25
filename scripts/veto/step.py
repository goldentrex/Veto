"""Earn sizing only from completed, broker-verified competition sessions."""
from __future__ import annotations
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import calendar as vcal

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULTS = {"enabled": True, "start_multiplier": 0.5, "full_multiplier": 1.0,
            "winning_sessions_to_step_up": 2}


def cfg(policy):
    return {**DEFAULTS, **(policy.get("earn_the_size") or {})}


def earn_multiplier(session_pnls, policy):
    c = cfg(policy)
    if not c["enabled"]:
        return float(c["full_multiplier"])
    mult, wins = float(c["start_multiplier"]), 0
    need = int(c["winning_sessions_to_step_up"])
    for pnl in session_pnls:
        try:
            pnl = float(pnl)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(pnl):
            continue
        if pnl > 0:
            wins += 1
            if wins >= need:
                mult = float(c["full_multiplier"])
        elif pnl < 0:
            mult, wins = float(c["start_multiplier"]), 0
        else:
            wins = 0
    return mult


def session_pnl_series(runs_root=None, account_id=None, now=None):
    root = Path(runs_root) if runs_root else ROOT / "runs"
    if account_id is None:
        account_id = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())["accounts"]["competition_id"]
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    now = now or datetime.now(timezone.utc)
    results = {}
    for f in sorted(root.glob("*/marks.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                p = json.loads(line)
                evidence = p.get("broker_evidence") or {}
                anchor = p.get("session_opening") or {}
                ts = float(evidence["observed_at"])
                anchor_ts = float(anchor["ts"])
                anchor_equity = float(anchor["equity"])
                hashes = evidence.get("sha256", {})
                anchor_stamp = datetime.fromtimestamp(anchor_ts, vcal.ET)
                stamp = datetime.fromtimestamp(ts, vcal.ET)
                pnl = float(p["session_pnl"])
                if (p.get("label") != "LIVE" or p.get("synthetic_data") is not False or
                        p.get("source") != "broker_verified" or p.get("rehearsal") or
                        str(p.get("account_id")) != str(account_id) or str(evidence.get("account_id")) != str(account_id) or
                        str(anchor.get("account_id")) != str(account_id) or anchor.get("source") != "paper_api" or
                        not math.isfinite(pnl) or ts > now.timestamp() or stamp.date().isoformat() != f.parent.name or
                        not str(cal["competition_window"]["trading_start"]) <= f.parent.name <= str(cal["competition_window"]["trading_end"]) or
                        not 0 < anchor_ts <= ts or not math.isfinite(anchor_equity) or anchor_equity <= 0 or
                        set(hashes) != {"funds", "orders", "positions"} or
                        any(not isinstance(h, str) or len(h) != 64 or any(c not in "0123456789abcdef" for c in h)
                            for h in hashes.values()) or
                        not math.isclose(float(p["equity"]) - anchor_equity, pnl, abs_tol=1e-6)):
                    continue
                op = vcal.rth_bounds(stamp, cal)[0]
                opening_time = stamp.replace(hour=int(op[:2]), minute=int(op[3:]), second=0, microsecond=0)
                previous_day = stamp.date() - timedelta(days=1)
                while previous_day.weekday() >= 5 or vcal.is_holiday(previous_day, cal):
                    previous_day -= timedelta(days=1)
                if not ((anchor_stamp.date() == stamp.date() and anchor_stamp <= opening_time)
                        or (anchor_stamp.date() == previous_day and anchor_stamp.strftime("%H:%M") >= vcal.rth_bounds(anchor_stamp, cal)[1])):
                    continue
                _, close = vcal.rth_bounds(stamp, cal)
                completed = p.get("completed") is True and p.get("phase") == "postmortem" and stamp.strftime("%H:%M") >= close
                if completed or (stamp.date() == vcal.to_et(now).date() and pnl < 0):
                    results[f.parent.name] = pnl
            except (ValueError, TypeError, KeyError, OverflowError, OSError):
                continue
    if not results:
        return []
    now_et = vcal.to_et(now)
    last_closed = now_et.date()
    if now_et.strftime("%H:%M") < vcal.rth_bounds(now_et, cal)[1]:
        last_closed -= timedelta(days=1)
    while last_closed.weekday() >= 5 or vcal.is_holiday(last_closed, cal):
        last_closed -= timedelta(days=1)
    tail = []
    day = datetime.fromisoformat(min(results)).date()
    end = max(last_closed, datetime.fromisoformat(max(results)).date())
    while day <= end:
        if day.weekday() < 5 and not vcal.is_holiday(day, cal):
            key = day.isoformat()
            if key in results:
                tail.append((key, results[key]))
            else:
                tail = []
        day += timedelta(days=1)
    return tail
