"""D6 earn-the-size stepping. The step multiplier is rebuilt every load from the runs
ledger (session P&L from marks.jsonl) or the order ledger — never from a local step file.

Start at start_multiplier (0.5x the tier's risk per trade); step to full_multiplier (1.0x)
after `winning_sessions_to_step_up` consecutive profitable sessions; step back to start
after any losing session. A flat session breaks the win streak but does not step down.
R11/R12 halving in the gate still applies on top of this.
"""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

DEFAULTS = {"enabled": True, "start_multiplier": 0.5, "full_multiplier": 1.0,
            "winning_sessions_to_step_up": 2}


def cfg(policy):
    return {**DEFAULTS, **(policy.get("earn_the_size") or {})}


def earn_multiplier(session_pnls, policy):
    """Pure. session_pnls: chronological list of session P&L ($, any consistent unit)."""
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
        if pnl > 0:
            wins += 1
            if wins >= need:
                mult = float(c["full_multiplier"])
        elif pnl < 0:
            mult, wins = float(c["start_multiplier"]), 0
        else:
            wins = 0
    return mult


def session_pnl_series(runs_root=None, orders_path=None):
    """Chronological [(et_date, pnl)] rebuilt from persisted records, not a step file.

    Primary: runs/<date>/marks.jsonl — the last non-null veto-book P&L of each session
    (the attribution book is per-session, so its final mark is the session result).
    REPLAY-labelled points are used only for dates with no live point.
    Fallback when no marks exist: realized P&L per ET date from the order ledger fills.
    """
    root = Path(runs_root) if runs_root else ROOT / "runs"
    live, replay = {}, {}
    if root.exists():
        for d in sorted(root.iterdir()):
            f = d / "marks.jsonl"
            if not (d.is_dir() and f.exists()):
                continue
            last_live, last_replay = None, None
            for line in f.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    pt = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if pt.get("veto") is None:
                    continue
                if str(pt.get("label") or "").upper().startswith("REPLAY"):
                    last_replay = float(pt["veto"])
                else:
                    last_live = float(pt["veto"])
            if last_live is not None:
                live[d.name] = last_live
            elif last_replay is not None:
                replay[d.name] = last_replay
    if live or replay:
        merged = {**replay, **live}
        return sorted(merged.items())
    return _orders_realized(orders_path)


def _orders_realized(orders_path=None):
    from . import calendar as vcal
    path = Path(orders_path) if orders_path else ROOT / "state" / "orders.json"
    if not path.exists():
        return []
    intents = json.loads(path.read_text()).get("intents", {})
    by_date = {}
    entries = {k: i for k, i in intents.items() if i.get("purpose") == "ENTRY" and i.get("filled_qty")}
    for i in intents.values():
        if i.get("purpose") != "EXIT" or not i.get("filled_qty") or not i.get("avg_fill_price"):
            continue
        parent = entries.get(i.get("parent_key"))
        if not parent or not parent.get("avg_fill_price"):
            continue
        d = 1.0 if parent["side"] == "BUY" else -1.0
        pnl = d * int(i["filled_qty"]) * (float(i["avg_fill_price"]) - float(parent["avg_fill_price"]))
        ts = i.get("filled_ts") or i.get("created_ts")
        if ts is None:
            continue
        et = vcal.to_et(datetime.fromtimestamp(float(ts), timezone.utc)).date().isoformat()
        by_date[et] = by_date.get(et, 0.0) + pnl
    return sorted(by_date.items())