"""Append-only JSONL decision ledger. Every cycle decision is recorded, including NO_ACTION,
SKIP, HOLD and VETO with the rule IDs that fired — so the audit trail shows what the gate
prevented, not just what traded. No mutation of prior lines.
"""
from __future__ import annotations
import hashlib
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


def audit_status(path=None, date=None):
    path = Path(path) if path else runs_dir(date) / "decisions.jsonl"
    blob = path.read_bytes() if path.exists() else b""
    checkpoint = path.with_suffix(".checkpoint.json")
    if checkpoint.exists():
        try:
            expected = json.loads(checkpoint.read_text())
            size, digest = expected["bytes"], expected["sha256"]
            if type(size) is not int or size < 0 or not isinstance(digest, str) or len(digest) != 64:
                raise ValueError("invalid checkpoint")
        except (ValueError, TypeError, KeyError):
            return {"status": "HOLD", "reason": "audit checkpoint malformed"}
        prefix = blob[:size]
        if len(prefix) != expected["bytes"] or hashlib.sha256(prefix).hexdigest() != expected["sha256"]:
            return {"status": "HOLD", "reason": "prior audit records changed", "expected": expected}
    return {"status": "CLEAN", "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}


def correction(record_index, reason, path=None, date=None):
    path = Path(path) if path else runs_dir(date) / "decisions.jsonl"
    if not reason.strip() or audit_status(path)["status"] != "CLEAN":
        raise ValueError("correction requires a reason and intact original records")
    original = path.read_bytes().splitlines()[record_index]
    return append({"action": "CORRECTION", "original_record_index": record_index,
                   "original_record_sha256": hashlib.sha256(original).hexdigest(), "reason": reason}, path=path)


def append(record: dict, path=None, date=None):
    """Append one JSON object as a line; create parent dirs; fsync. Returns the path."""
    path = Path(path) if path else runs_dir(date) / "decisions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    tracked = path.name in ("decisions.jsonl", "notifications.jsonl")
    integrity = audit_status(path) if tracked else None
    if integrity and integrity["status"] == "HOLD":
        path = path.with_name(f"{path.stem}.integrity-exceptions.jsonl")
        tracked = False
        record = {**record, "audit_integrity_hold": integrity}
    rec = {"ts": _utcnow_iso(), **record}
    line = json.dumps(rec, separators=(",", ":"), default=str)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())
    if tracked:
        blob = path.read_bytes()
        checkpoint = path.with_suffix(".checkpoint.json")
        tmp = checkpoint.with_suffix(".tmp")
        tmp.write_text(json.dumps({"bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}))
        tmp.replace(checkpoint)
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