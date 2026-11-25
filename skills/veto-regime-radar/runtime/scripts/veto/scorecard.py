"""D2 scorecards: realised outcomes per judge, from persisted records only.

Analysts: realised R by score bucket, Spearman rank corr score<->R, Brier confidence vs profitable.
Red team: shadow P&L of killed vs kept ideas. Gate: the same shadow split per rule ID. Guard:
slippage vs decision price, time to fill, rejects. Every metric carries n; n < 10 is labelled
"insufficient data" and never presented as a finding. REPLAY / rehearsal records are backfilled
into the gate and guard cards, labelled and kept separate from live records.

  python3.11 scripts/veto/scorecard.py            # writes state/scorecards.json, prints it
"""
from __future__ import annotations
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    # run as a script: drop scripts/veto from sys.path (calendar.py would shadow stdlib calendar)
    here = str(Path(__file__).resolve().parent)
    if here in sys.path:
        sys.path.remove(here)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "veto"

import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from . import attribution, preclear  # noqa: E402
import preclear as reviewer_events  # noqa: E402

MIN_N = 10
ROOT = Path(__file__).resolve().parent.parent.parent


def _insufficient(n):
    return {"n": n, "insufficient_data": n < MIN_N}


def _rstats(rows):
    rs = [r for r in rows if r is not None]
    return {"n": len(rows), "n_with_r": len(rs),
            "sum_r": round(sum(rs), 3) if rs else None,
            "mean_r": round(sum(rs) / len(rs), 3) if rs else None}


def _spearman(pairs):
    pairs = [(x, y) for x, y in pairs if y is not None]
    if len(pairs) < 2:
        return None, len(pairs)
    s = pd.DataFrame(pairs, columns=["x", "y"])
    if s["x"].nunique() < 2 or s["y"].nunique() < 2:
        return None, len(pairs)
    c = s["x"].corr(s["y"], method="spearman")
    return (round(float(c), 3) if pd.notna(c) else None), len(pairs)


def _live(record, account_id=None):
    return (not record.get("synthetic_data") and not record.get("rehearsal") and
            str(record.get("label") or "LIVE").upper() == "LIVE" and
            (account_id is None or str(record.get("account_id")) == str(account_id)))


def _maps(runs_root, preclear_dir, dates, account_id, allow_network=True):
    """proposal_id -> committee outputs / rule_ids, from shadow rows, preclear docs and decisions."""
    comm, rules = {}, {}
    for d in dates:
        for line in (runs_root / d / "decisions.jsonl").read_text().splitlines() if (runs_root / d / "decisions.jsonl").exists() else []:
            if not line.strip():
                continue
            r = json.loads(line)
            if _live(r, account_id) and r.get("proposal_id") and r.get("rule_ids") is not None:
                rules[f"{d}:{r['proposal_id']}"] = r["rule_ids"]
    for f in sorted(preclear_dir.glob("*.json")) if preclear_dir.exists() else []:
        doc = json.loads(f.read_text())
        if not _live(doc, account_id) or f.stem not in dates or not allow_network:
            continue
        for it in doc.get("intents", []):
            if not preclear._review_ok(it, {"require_review": True})[0]:
                continue
            try:
                reviewer_events.verify_review_events(it, f.stem)
            except (ValueError, TypeError, KeyError):
                continue
            rev = it.get("review") or {}
            out = {}
            for role, key in (("chart_analyst", "chart"), ("flow_analyst", "flow"), ("red_team", "red")):
                o = (rev.get(role) or {}).get("output")
                if o:
                    out[key] = o
            if out:
                comm[f"{f.stem}:preclear:{it['id']}"] = out
    return comm, rules


def analyst_card(positions, comm, role):
    key = "chart" if role == "chart_analyst" else "flow"
    rows = []
    for p in positions:
        if not _live(p):
            continue
        out = (comm.get(p["proposal_id"]) or {}).get(key)
        if out and out.get("score") is not None and p.get("pnl") is not None:
            rows.append({"score": int(out["score"]), "confidence": out.get("confidence"),
                         "r": p.get("r"), "pnl": p["pnl"], "label": p.get("label")})
    by_score = {}
    for s in range(4):
        bucket = [x for x in rows if x["score"] == s]
        wins = sum(1 for x in bucket if x["pnl"] > 0)
        by_score[str(s)] = {**_rstats([x["r"] for x in bucket]),
                            "win_rate": round(wins / len(bucket), 3) if bucket else None}
    corr, n_corr = _spearman([(x["score"], x["r"]) for x in rows])
    brier_rows = [x for x in rows if x.get("confidence") is not None]
    brier = round(sum((x["confidence"] - (1.0 if x["pnl"] > 0 else 0.0)) ** 2 for x in brier_rows) / len(brier_rows), 3) \
        if brier_rows else None
    return {**_insufficient(len(rows)), "n_scored": len(rows), "by_score": by_score,
            "rank_corr": corr, "rank_corr_n": n_corr, "brier": brier, "brier_n": len(brier_rows)}


def red_card(positions, comm):
    buckets = {"killed": [], "kept": []}
    for p in positions:
        if not _live(p):
            continue
        red = (comm.get(p["proposal_id"]) or {}).get("red")
        if not red or p.get("pnl") is None:
            continue
        buckets["killed" if red.get("decision") == "VETO" else "kept"].append(p)
    out = {}
    for k, ps in buckets.items():
        out[k] = {**_rstats([p.get("r") for p in ps]),
                  "pnl": round(sum(p["pnl"] for p in ps), 2) if ps else None}
    n = out["killed"]["n"] + out["kept"]["n"]
    return {**_insufficient(n), **out}


def gate_card(positions, rules, runs_root, dates, account_id=None):
    by_rule = {}

    def slot(rid, label):
        return by_rule.setdefault(rid, {}).setdefault(label, {"flagged": 0, "shadow_n": 0,
                                                              "shadow_sum_r": None, "shadow_mean_r": None})
    for d in dates:
        f = runs_root / d / "decisions.jsonl"
        if not f.exists():
            continue
        for line in f.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if _live(r, account_id):
                    for rid in r.get("rule_ids") or []:
                        slot(rid, "live")["flagged"] += 1
    positions = [p for p in positions if _live(p)]
    for p in positions:
        for rid in rules.get(p["proposal_id"]) or []:
            s = slot(rid, "live")
            s["shadow_n"] += 1
            if p.get("r") is not None:
                s["shadow_sum_r"] = round((s["shadow_sum_r"] or 0.0) + p["r"], 3)
    for rid, labels in by_rule.items():
        s = labels.get("live")
        if s and s["shadow_n"]:
            rs = [p["r"] for p in positions if p.get("r") is not None and rid in (rules.get(p["proposal_id"]) or [])]
            s["shadow_mean_r"] = round(sum(rs) / len(rs), 3) if rs else None
    backfill = {"REPLAY": [], "REHEARSAL": []}
    for f in sorted(runs_root.glob("*/h3/*/replay.json")) + sorted(runs_root.glob("*/desk2/replay.json")):
        doc = json.loads(f.read_text())
        for v in doc.get("variants", []):
            for step in v.get("steps", []):
                for verdict in step.get("verdicts") or []:
                    if not verdict.get("synthetic_data"):
                        backfill["REPLAY"].extend(verdict.get("failed_rules") or [])
    for f in sorted(runs_root.glob("*/rehearsal.jsonl")):
        for line in f.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                for verdict in r.get("verdicts") or []:
                    backfill["REHEARSAL"].extend(verdict.get("failed_rules") or [])
    for label, rids in backfill.items():
        for rid in rids:
            slot(rid, label)["flagged"] += 1
    return {"by_rule": by_rule,
            "backfill_n": {k: len(v) for k, v in backfill.items()},
            "note": "REPLAY/rehearsal backfill counts gate flags only; their 1-share/probe fills are in the guard card"}


def guard_card(orders_path, account_id=None):
    if account_id is None:
        account_id = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())["accounts"]["competition_id"]
    intents = json.loads(orders_path.read_text()).get("intents", {}) if orders_path.exists() else {}
    labels = {}
    for key, it in intents.items():
        meta = it.get("meta") or {}
        if not it.get("account_id") or meta.get("synthetic_data"):
            continue
        probe = key.split("-")[-1].endswith("p") or meta.get("setup") == "PROBE"
        label = ("rehearsal" if probe else "practice") if str(it["account_id"]) != str(account_id) else "live"
        if meta.get("label") and str(meta["label"]).upper() != "LIVE":
            label = str(meta["label"]).upper()
        if probe and label == "live":
            label = "rehearsal"
        s = labels.setdefault(label, {"n_fills": 0, "slippage_bps": [], "time_to_fill_s": [], "rejects": 0})
        if it.get("status") in ("REJECTED", "FAILED"):
            s["rejects"] += 1
        if not (it.get("broker_order_id") and it.get("filled_qty") and it.get("avg_fill_price")):
            continue
        d = 1.0 if it["side"] == "BUY" else -1.0
        s["n_fills"] += 1
        if it.get("price"):
            s["slippage_bps"].append(round(d * (float(it["avg_fill_price"]) - float(it["price"])) / float(it["price"]) * 1e4, 2))
        fill_ts = it.get("filled_at")
        if fill_ts and it.get("created_ts"):
            s["time_to_fill_s"].append(round(float(fill_ts) - float(it["created_ts"]), 1))
    out = {}
    for label, s in labels.items():
        sl, tt = s["slippage_bps"], s["time_to_fill_s"]
        out[label] = {**_insufficient(s["n_fills"]), "rejects": s["rejects"],
                      "mean_slippage_bps": round(sum(sl) / len(sl), 2) if sl else None,
                      "worst_slippage_bps": max(sl) if sl else None,
                      "mean_time_to_fill_s": round(sum(tt) / len(tt), 1) if tt else None,
                      "time_to_fill_n": len(tt), "slippage_n": len(sl), "slippage_reference": "recorded order limit"}
    return out


def collect(runs_root=None, orders_path=None, preclear_dir=None, now=None, allow_network=True):
    runs_root = Path(runs_root) if runs_root else ROOT / "runs"
    orders_path = Path(orders_path) if orders_path else ROOT / "state" / "orders.json"
    preclear_dir = Path(preclear_dir) if preclear_dir else ROOT / "state" / "preclear"
    now = now or datetime.now(timezone.utc)
    pol = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    start = str((cal.get("competition_window") or {}).get("trading_start"))
    dates = sorted(d.name for d in runs_root.iterdir()
                   if d.is_dir() and len(d.name) == 10 and d.name[4] == "-" and (d / "shadow.jsonl").exists()) \
        if runs_root.exists() else []
    account_id = str(pol["accounts"]["competition_id"])
    book = json.loads(orders_path.read_text()).get("intents", {}) if orders_path.exists() else {}
    fill_dates = {attribution.vcal.to_et(datetime.fromtimestamp(it["created_ts"], timezone.utc)).date().isoformat()
                  for it in book.values() if it.get("purpose") == "ENTRY" and _live(it.get("meta") or {})
                  and str(it.get("account_id")) == account_id and it.get("broker_order_id") and it.get("filled_at")}
    dates = sorted(set(dates) | fill_dates)
    comm, rules = _maps(runs_root, preclear_dir, dates, account_id, allow_network)
    positions, actual, unmarked = [], [], 0
    for d in dates:
        rep = attribution.report(d, now, orders_path, account_id, start, allow_network=allow_network)
        scoped = [{**p, "proposal_id": f"{d}:{p['proposal_id']}"} for p in rep["shadow_book"]["positions"]
                  if _live(p) and (f"{d}:{p['proposal_id']}" in comm or f"{d}:{p['proposal_id']}" in rules)]
        positions.extend(scoped)
        actual.extend(p for p in rep["veto_book"]["trades"] if p.get("source") == "broker_fills")
        unmarked += sum(1 for p in scoped if p.get("pnl") is None)
    marked = [p for p in positions if p.get("pnl") is not None]
    return {"now": now, "dates": dates, "positions": positions, "marked": marked,
            "unmarked": unmarked, "comm": comm, "rules": rules,
            "runs_root": runs_root, "orders_path": orders_path, "account_id": account_id, "actual": actual}


def build(runs_root=None, orders_path=None, preclear_dir=None, now=None, allow_network=True):
    data = collect(runs_root, orders_path, preclear_dir, now, allow_network)
    now, dates = data["now"], data["dates"]
    positions, marked, comm, rules = data["positions"], data["marked"], data["comm"], data["rules"]
    return {
        "generated_at": now.isoformat(timespec="seconds"), "min_n": MIN_N,
        "dates": dates, "shadow_positions": len(positions), "shadow_marked": len(marked),
        "shadow_unmarked": data["unmarked"],
        "analysts": {role: analyst_card(marked, comm, role) for role in ("chart_analyst", "flow_analyst")},
        "red_team": red_card(marked, comm),
        "gate": gate_card(positions, rules, data["runs_root"], dates, data["account_id"]),
        "guard": guard_card(data["orders_path"], data["account_id"]),
        "actual_book": {"account_id": data["account_id"], "n": len(data["actual"]),
                        "closed_n": sum(p["status"] == "CLOSED" for p in data["actual"]),
                        "closed_gross_pnl": round(sum(p["pnl"] for p in data["actual"] if p["status"] == "CLOSED"), 2),
                        "pnl": round(sum(p["pnl"] for p in data["actual"]), 2)
                        if all(p["pnl"] is not None for p in data["actual"]) else None},
        "note": "Analyst/red metrics use modelled shadow outcomes and authenticated native reviews only; unavailable reviews are excluded. Actual fills are separate gross P&L, not net account equity. n<10 is insufficient data, not a finding.",
    }


def main():
    card = build()
    out = ROOT / "state" / "scorecards.json"
    out.write_text(json.dumps(card, indent=1, default=str) + "\n")
    print(json.dumps(card, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())