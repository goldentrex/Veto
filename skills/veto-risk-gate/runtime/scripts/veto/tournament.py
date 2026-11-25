"""D4 champion/challenger tournament: challenger verdicts are logged and scored, never decide.

One challenger per role (red team first), different model family, same inputs as the champion.
Comparison uses the D2 scorecard metrics on the same shadow outcomes, always with n and a plain
statement of whether the difference could be noise. Promotion is a USER-ONLY one-line change
(`tournament.promoted: <role>` in config/policy.yaml); this code never writes it.

  python3.11 scripts/veto/tournament.py                 # compare all configured challengers
  python3.11 scripts/veto/tournament.py --offline       # no network marks (unmarked stay unmarked)
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    here = str(Path(__file__).resolve().parent)
    if here in sys.path:
        sys.path.remove(here)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "veto"

import yaml  # noqa: E402

from . import committee, scorecard  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
ROLE_KEY = {"red_team": "red", "chart_analyst": "chart", "flow_analyst": "flow"}
MIN_PAIRED = 30  # below this, a recommendation is never more than "keep collecting data"


def log(runs_root, et_date, intent_id, role, challenger, output, note="", now=None, account_id=None, label=None):
    """Append one challenger verdict to runs/<date>/challenger.jsonl. Validates the same fixed
    contract as the champion; never touches the preclear doc or any decision path."""
    if role not in ROLE_KEY:
        raise ValueError(f"unknown challenger role: {role}")
    parsed = committee.parse_red(output) if role == "red_team" else committee.parse_analyst(output)
    if parsed is None:
        raise ValueError("malformed challenger output: fails the fixed JSON contract")
    now = now or datetime.now(timezone.utc)
    row = {"ts": now.isoformat(timespec="seconds"), "date": et_date,
           "proposal_id": f"preclear:{intent_id}", "intent_id": intent_id,
           "role": role, "challenger": challenger, "output": parsed,
           "note": note[:200], "decision_effect": False, "account_id": account_id, "label": label}
    d = Path(runs_root) / et_date
    d.mkdir(parents=True, exist_ok=True)
    with (d / "challenger.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    return row


def challenger_comm(runs_root, dates, account_id=None):
    comm = {}
    for d in dates:
        f = Path(runs_root) / d / "challenger.jsonl"
        if not f.exists():
            continue
        for line in f.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            key = ROLE_KEY.get(r.get("role"))
            if key and r.get("proposal_id") and scorecard._live(r, account_id):
                comm.setdefault(f"{d}:{r['proposal_id']}", {})[key] = r["output"]
    return comm


def _paired_red(marked, champ_comm, chall_comm):
    n_paired, n_agree, disagree = 0, 0, []
    for p in marked:
        pid = p["proposal_id"]
        c = (champ_comm.get(pid) or {}).get("red")
        h = (chall_comm.get(pid) or {}).get("red")
        if not c or not h:
            continue
        n_paired += 1
        ck, hk = c.get("decision") == "VETO", h.get("decision") == "VETO"
        if ck == hk:
            n_agree += 1
        else:
            disagree.append({"proposal_id": pid, "champion": c.get("decision"),
                             "challenger": h.get("decision"), "pnl": p["pnl"], "r": p.get("r")})
    avoided = round(sum(x["pnl"] for x in disagree
                        if x["champion"] != "VETO" and x["challenger"] == "VETO"), 2)
    missed = round(sum(x["pnl"] for x in disagree
                       if x["champion"] == "VETO" and x["challenger"] != "VETO"), 2)
    return {"n_paired": n_paired, "n_agree": n_agree, "n_disagree": len(disagree),
            "challenger_veto_champion_keep_pnl": avoided,
            "champion_veto_challenger_keep_pnl": missed, "disagreements": disagree}


def compare_role(role, marked, champ_comm, chall_comm):
    if role == "red_team":
        champ = scorecard.red_card(marked, champ_comm)
        chall = scorecard.red_card(marked, chall_comm)
        paired = _paired_red(marked, champ_comm, chall_comm)
    else:
        champ = scorecard.analyst_card(marked, champ_comm, role)
        chall = scorecard.analyst_card(marked, chall_comm, role)
        paired = {"n_paired": sum(1 for p in marked
                                  if (champ_comm.get(p["proposal_id"]) or {}).get(ROLE_KEY[role])
                                  and (chall_comm.get(p["proposal_id"]) or {}).get(ROLE_KEY[role]))}
    n = paired["n_paired"]
    if n < scorecard.MIN_N:
        noise = (f"insufficient data: n_paired={n} (<{scorecard.MIN_N}); "
                 "any observed difference could be noise and is not a finding")
    elif n < MIN_PAIRED:
        noise = (f"n_paired={n}: the difference could still be noise; "
                 f"keep collecting until n_paired>={MIN_PAIRED} before considering promotion")
    else:
        noise = (f"n_paired={n}: enough pairs to review, but a P&L difference over this sample "
                 "could still be noise; promotion stays a user decision on sustained evidence")
    rec = "keep_champion" if n < MIN_PAIRED else "review_for_promotion_user_only"
    return {"champion": champ, "challenger": chall, "paired": paired,
            "noise_statement": noise, "recommendation": rec}


def compare(runs_root=None, orders_path=None, preclear_dir=None, policy=None, now=None, allow_network=True):
    policy = policy or yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
    tour = policy.get("tournament") or {}
    data = scorecard.collect(runs_root, orders_path, preclear_dir, now, allow_network)
    chall_comm = challenger_comm(data["runs_root"], data["dates"], data["account_id"])
    roles = {}
    for role, challenger in (tour.get("challengers") or {}).items():
        if role not in ROLE_KEY:
            continue
        roles[role] = {"challenger_template": challenger,
                       **compare_role(role, data["marked"], data["comm"], chall_comm)}
    return {"generated_at": data["now"].isoformat(timespec="seconds"),
            "enabled": bool(tour.get("enabled")), "promoted": tour.get("promoted"),
            "shadow_marked": len(data["marked"]), "roles": roles,
            "promotion": "USER-ONLY one-line change: tournament.promoted: <role> in config/policy.yaml; "
                         "code never promotes and the challenger never affects a decision"}


def main():
    ap = argparse.ArgumentParser(description="Champion vs challenger on scorecard metrics (logged only)")
    ap.add_argument("--offline", action="store_true", help="no network marks")
    ap.add_argument("--runs-root")
    ap.add_argument("--orders-path")
    ap.add_argument("--preclear-dir")
    a = ap.parse_args()
    out = compare(runs_root=a.runs_root, orders_path=a.orders_path, preclear_dir=a.preclear_dir,
                  allow_network=not a.offline)
    (ROOT / "state" / "tournament.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps(out, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())