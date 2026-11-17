#!/usr/bin/env python3.11
"""T3a throwaway probe: does session_mode=reuse_session keep the sandbox filesystem between runs?

Creates ONE throwaway template (Bash only, no MCP, no broker tools) and ONE manual schedule,
triggers two manual runs, then deletes both. Dry-run by default; --apply performs it.
Budget: current measured spend + 40 credits, enforced per run.

  python3.11 scripts/probe_reuse_session.py           # print the plan only
  python3.11 scripts/probe_reuse_session.py --apply   # create, run twice, delete
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qca_api as api  # noqa: E402
import qca_schedules as qsch  # noqa: E402
import qca_session as qs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
IDS = json.loads((ROOT / "agents" / "qca-ids.json").read_text())
NAME = "veto-throwaway-reuse-probe"
TOKEN = "PROBE-ALIVE-7f3k"
PROBE_MSG = (
    "Persistence probe. Use Bash only. If /data/workspace/persistence_probe.txt exists, cat it and print "
    'compact JSON {"persisted": true, "content": "<exact file content>"}. If it does not exist, create it '
    f'with exactly the content {TOKEN} and print '
    '{"persisted": false, "created": true}. Do not rely on conversation memory; check the filesystem with '
    "Bash. Never place any order; no broker tools are available.")


def plan():
    template = {"name": NAME, "model": {"id": "qfmodel", "effort": "low"},
                "system": "You are a throwaway filesystem-persistence probe. Use Bash only.",
                "environment_id": IDS["environment_id"],
                "tools": [{"type": "agent_toolset_20260401",
                           "configs": [{"name": "Bash", "enabled": True,
                                        "permission_policy": {"type": "always_allow"}}]}],
                "environment_variables": {"VETO_TRADING_ENABLED": "false"},
                "metadata": {"project": "veto", "purpose": "throwaway-reuse-probe"}}
    schedule = {"identity_id": IDS["identity_id"], "name": NAME,
                "initial_events": [{"type": "user.message", "content": PROBE_MSG}],
                "trigger_policy": {"type": "manual"},
                "execution": {"session_mode": "reuse_session", "max_concurrent_runs": 1,
                              "max_attempts": 1, "timeout_ms": 300000},
                "environment_id": IDS["environment_id"],
                "metadata": {"project": "veto", "purpose": "throwaway-reuse-probe"}}
    return template, schedule


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="create the throwaway resources, run twice, delete both")
    a = ap.parse_args(argv)
    template, schedule = plan()
    cap = qs.spent() + 40.0
    if not a.apply:
        print(json.dumps({"mode": "DRY_RUN", "template": template, "schedule": schedule,
                          "credit_cap": round(cap, 2)}, indent=1))
        return 0
    out = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "credit_cap": round(cap, 2),
           "template_id": None, "schedule_id": None, "runs": [], "cleanup": []}
    st, t = api.call("POST", "/api/v1/forward/templates", body=template, idem="veto-reuse-probe-tmpl")
    if st >= 300:
        out.update(result="BLOCKED_TEMPLATE_CREATE", http=st, response=t)
        _save(out)
        return 1
    tid = out["template_id"] = t["id"]
    schedule["template_id"] = tid
    st, s = api.call("POST", "/api/v1/forward/schedules", body=schedule, idem="veto-reuse-probe-sched")
    if st >= 300:
        out.update(result="BLOCKED_SCHEDULE_CREATE", http=st, response=s)
        out["cleanup"].append(_delete("templates", tid))
        _save(out)
        return 1
    sid = out["schedule_id"] = s["id"]
    for i in (1, 2):
        rec = qsch.run_once(f"reuse-probe-{i}", sid, 420, cap)
        out["runs"].append({k: rec.get(k) for k in ("label", "status", "session_id", "total_credits",
                                                    "final_message", "denied_confirmations")})
    msg2 = out["runs"][1].get("final_message") or ""
    if re.search(r'"persisted"\s*:\s*true', msg2) and TOKEN in msg2:
        out["verdict"] = "PERSISTS"
    elif re.search(r'"persisted"\s*:\s*false', msg2):
        out["verdict"] = "DOES_NOT_PERSIST"
    else:
        out["verdict"] = "UNKNOWN"
    out["same_session_both_runs"] = out["runs"][0]["session_id"] == out["runs"][1]["session_id"]
    out["credits_spent_probe"] = round(sum(r.get("total_credits") or 0 for r in out["runs"]), 4)
    out["cleanup"].append(_delete("schedules", sid))
    out["cleanup"].append(_delete("templates", tid))
    out["result"] = "DONE"
    _save(out)
    print(json.dumps({k: out[k] for k in ("result", "verdict", "same_session_both_runs",
                                          "credits_spent_probe", "cleanup")}, indent=1))
    return 0


def _delete(kind, rid):
    st, r = api.call("DELETE", f"/api/v1/forward/{kind}/{rid}")
    rec = {"resource": f"{kind}/{rid}", "action": "DELETE", "http": st}
    if st >= 300:
        if kind == "schedules":
            pst, _ = api.call("POST", f"/api/v1/forward/schedules/{rid}/pause")
            rec.update(fallback="pause", fallback_http=pst)
        rec["response"] = str(r)[:200]
    return rec


def _save(out):
    p = ROOT / "runs" / "cloud" / "reuse-session-probe.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())