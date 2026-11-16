"""Append-only JSONL decision ledger. Every cycle decision is recorded, including NO_ACTION,
SKIP, HOLD and VETO with the rule IDs that fired — so the audit trail shows what the gate
prevented, not just what traded. No mutation of prior lines.
"""
from __future__ import annotations
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _utcnow_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def runs_dir(date=None):
    date = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return ROOT / "runs" / date


def append(record: dict, path=None, date=None):
    """Append one JSON object as a line; create parent dirs; fsync. Returns the path."""
    path = Path(path) if path else runs_dir(date) / "decisions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": _utcnow_iso(), **record}
    line = json.dumps(rec, separators=(",", ":"), default=str)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())
    return path


def decision(phase, action, *, proposal_id=None, symbol=None, side=None, qty=None,
             rule_ids=None, verdict=None, dominant_action=None, reason=None, extra=None):
    """Standard ledger record shape. action in {NO_ACTION,SKIP,HOLD,VETO,APPROVE,DOWNSIZE,ORDER,...}."""
    rec = {
        "phase": phase,
        "action": action,
        "proposal_id": proposal_id,
        "symbol": symbol,
        "side": side,
        "qty": qty,
        "rule_ids": rule_ids or [],
        "verdict": verdict,
        "dominant_action": dominant_action,
        "reason": reason,
    }
    if extra:
        rec.update(extra)
    return {k: v for k, v in rec.items() if v is not None}


def read(path=None, date=None):
    path = Path(path) if path else runs_dir(date) / "decisions.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out