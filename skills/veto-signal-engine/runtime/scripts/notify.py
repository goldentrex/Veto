#!/usr/bin/env python3.11
"""Exception notifications (autonomy stage 2: humans see only these; stage 1 logs them for review).

Append-only runs/<date>/notifications.jsonl plus a rolling state/notifications.json (newest first,
50 max) for dashboards and reports. Fail-soft: a notification failure never breaks a trading cycle.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veto import ledger  # noqa: E402

KINDS = ("VETO", "DOWNSIZE", "RECONCILE", "HALT", "GATE_BLOCK", "BRIDGE_TIMEOUT")
MAX_ROLLING = 50


def exception(kind, *, phase=None, symbol=None, proposal_id=None, rule_ids=None, reason=None,
              severity="warn", date=None, extra=None):
    try:
        rec = {"kind": kind, "severity": severity, "phase": phase, "symbol": symbol,
               "proposal_id": proposal_id, "rule_ids": rule_ids or [], "reason": reason}
        if extra:
            rec.update(extra)
        rec = {k: v for k, v in rec.items() if v is not None}
        ledger.append(rec, path=ledger.runs_dir(date) / "notifications.jsonl", date=date)
        entry = {"ts": ledger._utcnow_iso(), **rec}
        rolling_path = ledger.ROOT / "state" / "notifications.json"
        try:
            rolling = json.loads(rolling_path.read_text()) if rolling_path.exists() else []
        except Exception:
            rolling = []
        rolling_path.parent.mkdir(parents=True, exist_ok=True)
        rolling_path.write_text(json.dumps([entry] + rolling[:MAX_ROLLING - 1], indent=1, default=str) + "\n")
        return entry
    except Exception:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Log a VETO exception notification (fail-soft)")
    ap.add_argument("--kind", required=True, choices=KINDS)
    ap.add_argument("--phase")
    ap.add_argument("--symbol")
    ap.add_argument("--proposal-id")
    ap.add_argument("--rules", help="comma-separated rule ids, e.g. R8,R9")
    ap.add_argument("--reason")
    ap.add_argument("--severity", default="warn", choices=("warn", "high"))
    args = ap.parse_args(argv)
    entry = exception(args.kind, phase=args.phase, symbol=args.symbol, proposal_id=args.proposal_id,
                      rule_ids=[r for r in (args.rules or "").split(",") if r], reason=args.reason,
                      severity=args.severity)
    print(json.dumps({"logged": entry is not None, **(entry or {})}, separators=(",", ":"), default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())