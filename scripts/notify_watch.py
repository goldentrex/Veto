#!/usr/bin/env python3.11
"""macOS push notifications for new HIGH-severity VETO exceptions (blocked exits, reconcile breaks).

Reads the rolling state/notifications.json written by scripts/notify.py, dedups by ts+kind+subject,
persists seen keys in state/notify_watch_seen.json. Fail-soft: never raises into a session.
  python3.11 scripts/notify_watch.py --once            # single sweep (automation-friendly)
  python3.11 scripts/notify_watch.py --interval 30     # loop until --stop-file appears or Ctrl-C
"""
from __future__ import annotations
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROLLING = ROOT / "state" / "notifications.json"
SEEN = ROOT / "state" / "notify_watch_seen.json"
MAX_SEEN = 500


def key(e: dict) -> str:
    return f"{e.get('ts')}|{e.get('kind')}|{e.get('proposal_id') or e.get('symbol') or ''}"


def new_high(entries: list, seen: set) -> list:
    out, batch = [], set()
    for e in entries:
        k = key(e)
        if e.get("severity") == "high" and k not in seen and k not in batch:
            out.append(e)
            batch.add(k)
    return out


def push(title: str, message: str) -> bool:
    try:
        subprocess.run(["osascript", "-e", "on run argv", "-e",
                        "display notification (item 1 of argv) with title (item 2 of argv)",
                        "-e", "end run", message[:200], title[:80]],
                       capture_output=True, timeout=10, check=True)
        return True
    except Exception:
        return False


def load_seen() -> set:
    try:
        return set(json.loads(SEEN.read_text()))
    except Exception:
        return set()


def save_seen(seen: set):
    try:
        SEEN.parent.mkdir(parents=True, exist_ok=True)
        SEEN.write_text(json.dumps(sorted(seen)[-MAX_SEEN:], indent=0))
    except Exception:
        pass


def sweep() -> int:
    try:
        entries = json.loads(ROLLING.read_text()) if ROLLING.exists() else []
    except Exception:
        return 0
    seen = load_seen()
    fresh = new_high(entries, seen)
    for e in fresh:
        subject = e.get("symbol") or e.get("proposal_id") or e.get("phase") or "portfolio"
        if push(f"VETO {e.get('kind')} — {subject}", e.get("reason") or "high-severity exception"):
            seen.add(key(e))
    if fresh:
        save_seen(seen)
    return sum(key(e) in seen for e in fresh)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Push HIGH-severity VETO exceptions to macOS notifications")
    ap.add_argument("--once", action="store_true", help="single sweep then exit")
    ap.add_argument("--interval", type=float, default=30.0)
    ap.add_argument("--stop-file", default=str(ROOT / "state" / "notify_watch.stop"))
    args = ap.parse_args(argv)
    stop = Path(args.stop_file)
    if stop.exists():
        stop.unlink()
    if args.once:
        print(json.dumps({"pushed": sweep()}))
        return 0
    while not stop.exists():
        sweep()
        time.sleep(max(5.0, args.interval))
    print(json.dumps({"stopped": True}))
    return 0


if __name__ == "__main__":
    sys.exit(main())