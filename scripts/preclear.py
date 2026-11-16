"""Record analyst / red-team verdicts on today's pre-cleared ORB intents, or show them.

  python scripts/preclear.py show [--date YYYY-MM-DD]
  python scripts/preclear.py review --id 1117-orb-NVDA --by analyst --verdict CLEAR --note "..."
Reviews may only CLEAR, DOWNSIZE (--qty, never larger) or VETO.
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veto import calendar as vcal, ledger, preclear as vpre  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["show", "review"])
    ap.add_argument("--date", help="ET date (default today ET)")
    ap.add_argument("--file", help="explicit preclear doc path")
    ap.add_argument("--id")
    ap.add_argument("--by", choices=list(vpre.REVIEWERS))
    ap.add_argument("--verdict", choices=["CLEAR", "DOWNSIZE", "VETO"])
    ap.add_argument("--qty", type=int)
    ap.add_argument("--note", default="")
    a = ap.parse_args(argv)
    d = a.date or vcal.to_et(datetime.now(vcal.ET)).date().isoformat()
    path = Path(a.file) if a.file else vpre.path_for(ledger.ROOT, d)
    doc = vpre.load(path)
    if not doc:
        print(json.dumps({"error": "no preclear doc", "path": str(path)}))
        return 2
    if a.cmd == "review":
        if not (a.id and a.by and a.verdict):
            ap.error("review needs --id --by --verdict")
        it = vpre.review(doc, a.id, a.by, a.verdict, a.qty, a.note)
        vpre.save(path, doc)
        ledger.append(ledger.decision("preclear", "PRECLEAR_REVIEW", reason=a.note[:200],
                                      extra={"id": a.id, "by": a.by, "verdict": a.verdict, "qty": it["qty"],
                                             "status": it["status"], "label": doc.get("label")}),
                      date=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    print(json.dumps(vpre.summary(doc), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
