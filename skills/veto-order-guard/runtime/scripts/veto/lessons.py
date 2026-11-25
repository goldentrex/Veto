"""D3 lessons: postmortem writes state/lessons.md — <=10 dated one-liners, newest first.

Every lesson cites a ledger record and may only tighten or add a check. Text that would raise
size, loosen a limit or remove a rule is never a lesson: it is returned as a proposed policy
change for the user. Templates read their role-tagged lessons ([chart] [flow] [red] [guard]
[desk]) at session start. Persistence is the release source archive: state/lessons.md is in
qca_release.SRC_PATHS, so every cloud session bootstraps the same file from the pinned commit.

  python3.11 scripts/veto/lessons.py --date YYYY-MM-DD   # postmortem merge, prints the file
"""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

if __package__ in (None, ""):
    here = str(Path(__file__).resolve().parent)
    if here in sys.path:
        sys.path.remove(here)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "veto"

from . import attribution, ledger  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
TAGS = ("chart", "flow", "red", "guard", "desk")
MAX_LESSONS = 10
LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) \[(chart|flow|red|guard|desk)\] (.+)$")
LOOSEN = re.compile(r"(?<!never )(?<!do not )(?<!don't )\b(upsize|increase (the )?(size|risk|limit|cap)"
                    r"|raise (the )?(size|risk|limit|cap|weight)"
                    r"|loosen|relax|remove (the )?(rule|check|stop|limit)|widen|skip (the )?(check|rule|gate)"
                    r"|disable (the )?(gate|stop|rule|check)|larger size|more risk)\b", re.I)

HEADER = ("# VETO lessons (postmortem-maintained; max 10 dated one-liners, newest first)\n\n"
          "Lessons may tighten or add checks. Raising size, loosening limits or removing rules is a "
          "proposed policy change for the user, never a lesson. Tags: [chart] [flow] [red] [guard] [desk]. "
          "Each line cites a ledger record (runs/<date>/decisions.jsonl ts or order key). Carried to cloud "
          "sessions via the release source archive (state/lessons.md in SRC_PATHS).\n")


def parse(text):
    out = []
    for line in text.splitlines():
        m = LINE.match(line.strip())
        if m:
            out.append({"date": m.group(1), "tag": m.group(2), "text": m.group(3)})
    return out


def render(lessons):
    lines = [f"- {l['date']} [{l['tag']}] {l['text']}" for l in lessons[:MAX_LESSONS]]
    return HEADER + "\n" + "\n".join(lines) + ("\n" if lines else "")


def classify(text):
    """'lesson' (tighten/add only) or 'policy_change_proposal' (anything that loosens)."""
    return "policy_change_proposal" if LOOSEN.search(text) else "lesson"


def add(lessons, date, tag, text, ref):
    """Pure merge: newest first, deduped by body, capped at 10. Loosening text is refused."""
    if tag not in TAGS:
        raise ValueError(f"tag must be one of {TAGS}")
    text = " ".join(str(text).split())
    if not text or "\n" in str(text):
        raise ValueError("lesson must be one non-empty line")
    if not ref:
        raise ValueError("lesson must cite a ledger record")
    if classify(text) != "lesson":
        raise ValueError("loosening text is a proposed policy change, not a lesson")
    body = f"{text} ({ref})"
    if any(l["text"] == body for l in lessons):
        return lessons, False
    out = [{"date": date, "tag": tag, "text": body}] + lessons
    return out[:MAX_LESSONS], True


def candidates(et_date, positions, decisions, actual_positions=()):
    """Deterministic tightening lessons from today's records. Each cites its ledger source."""
    out = []
    for p in positions:
        if p.get("pnl") is None:
            continue
        ref = f"runs/{et_date}/shadow.jsonl {p['proposal_id']}"
        if p["pnl"] < 0 and p.get("gate_bucket") in ("vetoed", "downsized"):
            out.append(("desk", f"{p['code']} modelled shadow loss was ${abs(p['pnl']):.2f}, not an actual fill; "
                        f"keep the gate/committee check that flagged it", ref))
        if p["pnl"] < 0 and p.get("exit_reason") == "soft_stop" and p.get("stop") is not None \
                and p.get("exit") is not None and ((p.get("side", "BUY") == "BUY" and p["exit"] < float(p["stop"]))
                                                  or (p.get("side") == "SELL" and p["exit"] > float(p["stop"]))):
            out.append(("guard", f"{p['code']} stop gapped through ({p['exit']} vs stop {p['stop']}); "
                        f"keep the 5-min soft-stop poll, never widen the stop", ref))
    for p in actual_positions:
        if p.get("source") != "broker_fills" or p.get("status") != "CLOSED" or p.get("pnl") is None or p["pnl"] >= 0:
            continue
        out.append(("guard", f"{p['code']} broker-confirmed closed gross loss ${abs(p['pnl']):.2f}; "
                    "retain recorded stops and scheduled closeout checks, never widen the stop",
                    f"state/orders.json {p['key']}"))
    for d in decisions:
        if "R10" in (d.get("rule_ids") or []) and d.get("verdict") == "VETO":
            out.append(("desk", "daily-loss halt fired today; keep the tier halt/flatten levels as set",
                        f"runs/{d.get('ledger_date', et_date)}/decisions.jsonl {d['ts']}"))
    return out


def postmortem(et_date, lessons_path=None, runs_root=None, orders_path=None, now=None, allow_network=True):
    """Merge today's evidence into state/lessons.md. Returns (lessons, proposals, written)."""
    import yaml
    from datetime import datetime, timedelta, timezone
    from . import calendar as vcal
    path = Path(lessons_path) if lessons_path else ROOT / "state" / "lessons.md"
    runs_root = Path(runs_root) if runs_root else ledger.ROOT / "runs"
    existing = parse(path.read_text()) if path.exists() else []
    pol = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    now = now or datetime.now(timezone.utc)
    start = str((cal.get("competition_window") or {}).get("trading_start"))
    orders_path = Path(orders_path) if orders_path else ledger.ROOT / "state" / "orders.json"
    account_id = str(pol["accounts"]["competition_id"])
    rep = attribution.report(et_date, now, orders_path, account_id, start, allow_network=allow_network)
    decisions = []
    day = datetime.fromisoformat(et_date)
    for date in (et_date, (day + timedelta(days=1)).date().isoformat()):
        source = runs_root / date / "decisions.jsonl"
        if ledger.audit_status(source)["status"] != "CLEAN":
            continue
        for d in ledger.read(path=source):
            if (not d.get("synthetic_data") and not d.get("rehearsal") and
                    str(d.get("label") or "LIVE").upper() == "LIVE" and str(d.get("account_id")) == account_id and
                    vcal.to_et(datetime.fromisoformat(d["ts"].replace("Z", "+00:00"))).date().isoformat() == et_date):
                decisions.append({**d, "ledger_date": date})
    positions = [p for p in rep["shadow_book"]["positions"] if str(p.get("account_id")) == account_id
                 and str(p.get("label") or "LIVE").upper() == "LIVE"]
    lessons, proposals, added = existing, [], 0
    actual = [p for p in rep["veto_book"]["trades"] if str(p.get("account_id")) == account_id
              and str(p.get("label") or "LIVE").upper() == "LIVE"]
    for tag, text, ref in candidates(et_date, positions, decisions, actual):
        if classify(text) != "lesson":
            proposals.append({"date": et_date, "tag": tag, "text": text, "ref": ref})
            continue
        lessons, new = add(lessons, et_date, tag, text, ref)
        added += int(new)
    if added:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(lessons))
    return lessons, proposals, added


def main():
    import argparse
    from datetime import datetime
    from . import calendar as vcal
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="ET date (default today ET)")
    a = ap.parse_args()
    d = a.date or vcal.to_et(datetime.now(vcal.ET)).date().isoformat()
    lessons, proposals, added = postmortem(d)
    print(json.dumps({"date": d, "added": added, "n_lessons": len(lessons),
                      "policy_change_proposals": proposals}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())