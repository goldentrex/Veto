"""Record chart-analyst / flow-analyst / red-team verdicts on today's pre-cleared ORB intents.

  python scripts/preclear.py show [--date YYYY-MM-DD]
  python scripts/preclear.py review --id 1117-orb-NVDA --by chart_analyst --verdict CLEAR \
      --output '{"score":2,"direction":"agree","evidence":[...3 dated items...],
                 "invalidation":"...","confidence":0.6}' --note "..."
  --output accepts inline JSON or @path/to/file.json. Reviews may only CLEAR, DOWNSIZE
  (--qty, never larger) or VETO. The code committee combines the stored outputs at trigger.

  python scripts/preclear.py challenge --id 1117-orb-NVDA --output '<challenger JSON>' --note "..."
  Logs the red-team challenger's verdict on the same intent to runs/<date>/challenger.jsonl
  (D4: logged and scored only, never affects a decision).
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml
import notify

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veto import calendar as vcal, ledger, preclear as vpre, tournament as vt  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["show", "review", "challenge"])
    ap.add_argument("--date", help="ET date (default today ET)")
    ap.add_argument("--file", help="explicit preclear doc path")
    ap.add_argument("--id")
    ap.add_argument("--by", choices=list(vpre.REVIEWERS))
    ap.add_argument("--role", default="red_team", choices=list(vt.ROLE_KEY))
    ap.add_argument("--verdict", choices=["CLEAR", "DOWNSIZE", "VETO"])
    ap.add_argument("--qty", type=int)
    ap.add_argument("--output", help="reviewer's fixed-contract JSON (inline or @file)")
    ap.add_argument("--note", default="")
    a = ap.parse_args(argv)
    d = a.date or vcal.to_et(datetime.now(vcal.ET)).date().isoformat()
    path = Path(a.file) if a.file else vpre.path_for(ledger.ROOT, d)
    doc = vpre.load(path)
    if not doc:
        print(json.dumps({"error": "no preclear doc", "path": str(path)}))
        return 2
    if a.cmd == "challenge":
        if not (a.id and a.output):
            ap.error("challenge needs --id --output")
        if not any(it["id"] == a.id for it in doc.get("intents", [])):
            print(json.dumps({"error": "unknown intent id", "id": a.id}))
            return 2
        raw = Path(a.output[1:]).read_text() if a.output.startswith("@") else a.output
        pol = yaml.safe_load((ledger.ROOT / "config" / "policy.yaml").read_text())
        challenger = ((pol.get("tournament") or {}).get("challengers") or {}).get(a.role)
        if not challenger:
            print(json.dumps({"error": "no challenger configured for role", "role": a.role}))
            return 2
        try:
            row = vt.log(ledger.ROOT / "runs", d, a.id, a.role, challenger, json.loads(raw), a.note)
        except ValueError as e:
            print(json.dumps({"error": str(e), "id": a.id}))
            return 2
        ledger.append(ledger.decision("preclear", "PRECLEAR_CHALLENGE", reason=a.note[:200],
                                      extra={"id": a.id, "role": a.role, "challenger": challenger,
                                             "decision_effect": False, "label": doc.get("label")}),
                      date=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
        print(json.dumps({"logged": row, "summary": vpre.summary(doc)}, separators=(",", ":")))
        return 0
    if a.cmd == "review":
        if not (a.id and a.by and a.verdict):
            ap.error("review needs --id --by --verdict")
        output = None
        if a.output:
            raw = Path(a.output[1:]).read_text() if a.output.startswith("@") else a.output
            output = json.loads(raw)
        try:
            it = vpre.review(doc, a.id, a.by, a.verdict, a.qty, a.note, output=output)
        except ValueError as error:
            notify.exception("REVIEW_CONFLICT", phase="preclear", proposal_id=a.id,
                             reason=str(error), severity="high", date=d)
            print(json.dumps({"error": str(error), "id": a.id, "action": "HOLD"}))
            return 2
        vpre.save(path, doc)
        ledger.append(ledger.decision("preclear", "PRECLEAR_REVIEW", reason=a.note[:200],
                                      extra={"id": a.id, "by": a.by, "verdict": a.verdict, "qty": it["qty"],
                                             "status": it["status"], "label": doc.get("label")}),
                      date=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    print(json.dumps(vpre.summary(doc), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
