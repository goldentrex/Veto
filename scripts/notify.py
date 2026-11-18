#!/usr/bin/env python3.11
"""Exception notifications (autonomy stage 2: humans see only these; stage 1 logs them for review).

Append-only runs/<date>/notifications.jsonl plus a rolling state/notifications.json (newest first,
50 max) for dashboards and reports. Fail-soft: a notification failure never breaks a trading cycle.

HIGH delivery: relay mode (VETO_TELEGRAM_RELAY_URL + VETO_TELEGRAM_RELAY_KEY, a send-only Worker
that holds the bot token) takes precedence over direct mode (VETO_TELEGRAM_BOT_TOKEN +
VETO_TELEGRAM_CHAT_ID). The cloud uses relay mode so the bot token never enters cloud config.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veto import ledger  # noqa: E402

KINDS = ("VETO", "DOWNSIZE", "RECONCILE", "HALT", "GATE_BLOCK", "BRIDGE_TIMEOUT", "SNAPSHOT", "REVIEW_CONFLICT")
MAX_ROLLING = 50


def _confirmed_message_id(result, chat):
    message = result.get("result") or {}
    if result.get("ok") is True and message.get("message_id") \
            and (chat is None or str((message.get("chat") or {}).get("id")) == chat):
        return message["message_id"]
    return None


def telegram_delivery(entry):
    text = "VETO HIGH | " + str(entry["kind"]) + "\n" + "\n".join(
        f"{key}: {entry[key]}" for key in ("ts", "phase", "symbol", "proposal_id", "reason") if entry.get(key))
    relay_url = os.environ.get("VETO_TELEGRAM_RELAY_URL", "")
    relay_key = os.environ.get("VETO_TELEGRAM_RELAY_KEY", "")
    if relay_url or relay_key:
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._/-]*)?", relay_url) \
                or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", relay_key):
            return {"status": "failed", "reason": "invalid Telegram relay configuration"}
        chat = os.environ.get("VETO_TELEGRAM_CHAT_ID", "")
        chat = chat if re.fullmatch(r"[0-9]+", chat) else None  # relay pins the chat server-side
        request = urllib.request.Request(
            relay_url, data=json.dumps({"text": text[:4000]}).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "veto-notify/1.0",
                     "Authorization": f"Bearer {relay_key}"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                result = json.load(response)
            message_id = _confirmed_message_id(result, chat)
            if message_id:
                return {"status": "succeeded", "message_id": message_id, "via": "relay"}
            return {"status": "failed", "reason": "relay did not confirm Telegram delivery"}
        except urllib.error.HTTPError as error:
            return {"status": "failed", "reason": f"relay_http_{error.code}"}
        except Exception as error:
            return {"status": "unknown", "reason": type(error).__name__}
    token = os.environ.get("VETO_TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("VETO_TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        return {"status": "unconfigured", "reason": "Telegram relay or bot token and private chat ID required"}
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not re.fullmatch(r"[0-9]+", chat):
        return {"status": "failed", "reason": "invalid Telegram configuration; usernames are not chat IDs"}
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps({"chat_id": chat, "text": text[:4000]}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            result = json.load(response)
        message_id = _confirmed_message_id(result, chat)
        if message_id:
            return {"status": "succeeded", "message_id": message_id}
        return {"status": "failed", "reason": "Telegram did not confirm delivery to the configured chat"}
    except Exception as error:
        # Exception text may contain the token-bearing request URL.
        return {"status": "unknown", "reason": type(error).__name__}


def exception(kind, *, phase=None, symbol=None, proposal_id=None, rule_ids=None, reason=None,
              severity="warn", date=None, extra=None):
    try:
        rec = {"ts": ledger._utcnow_iso(), "kind": kind, "severity": severity, "phase": phase, "symbol": symbol,
               "proposal_id": proposal_id, "rule_ids": rule_ids or [], "reason": reason}
        if extra:
            rec.update(extra)
        rec = {k: v for k, v in rec.items() if v is not None}
        ledger.append(rec, path=ledger.runs_dir(date) / "notifications.jsonl", date=date)
        entry = {"ts": ledger._utcnow_iso(), **rec}
        if severity == "high":
            entry["delivery"] = telegram_delivery(entry)
            ledger.append({"notification_ts": entry["ts"], "kind": kind, **entry["delivery"]},
                          path=ledger.runs_dir(date) / "notification-delivery.jsonl", date=date)
            delivery_path = ledger.ROOT / "state" / "telegram-delivery.json"
            delivery_path.parent.mkdir(parents=True, exist_ok=True)
            delivery_path.write_text(json.dumps({"ts": entry["ts"], **entry["delivery"]}) + "\n")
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