#!/usr/bin/env python3
"""Deny-only release tests on MANUAL schedules; never use this as the live stage-1 runner.

Every `always_ask` confirmation on a run's session is denied. Results append to runs/cloud/ledger.jsonl.
Refuses any create payload whose trigger_policy is not {"type": "manual"}.
"""
from __future__ import annotations
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qca_api as api  # noqa: E402
import qca_session as qs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PAY = ROOT / "agents" / "payloads" / "schedules"
IDS_PATH = ROOT / "agents" / "qca-ids.json"
PHASES = ["premarket", "preclear", "orb", "monitor", "stops", "swing", "flatten", "postmortem"]


def ensure(phase: str, ids: dict) -> str:
    sched = ids.setdefault("schedules", {})
    if phase in sched:
        return sched[phase]
    body = json.loads((PAY / f"{phase}.create.json").read_text())
    if body.get("trigger_policy") != {"type": "manual"}:
        raise SystemExit(f"{phase}: refusing non-manual trigger_policy")
    st, r = api.call("POST", "/api/v1/forward/schedules", body=body, idem=f"veto-sched-{phase}-v11a")
    if st >= 300:
        raise SystemExit(f"{phase}: create failed {st} {json.dumps(r)[:500]}")
    if (r.get("trigger_policy") or {}).get("type") != "manual":
        raise SystemExit(f"{phase}: server reports non-manual trigger {r.get('trigger_policy')}")
    sched[phase] = r["id"]
    IDS_PATH.write_text(json.dumps(ids, indent=1) + "\n")
    return r["id"]


def run_once(phase: str, sid: str, timeout_s: int, cap: float) -> dict:
    if qs.spent() + 5 > cap:
        raise SystemExit(f"credit cap reached ({qs.spent():.2f})")
    t0 = time.time()
    st, run = api.call("POST", f"/api/v1/forward/schedules/{sid}/run", idem=f"veto-srun-{phase}-{int(t0)}")
    if st >= 300:
        raise SystemExit(f"{phase}: run failed {st} {json.dumps(run)[:500]}")
    rid, denied, sess = run["id"], [], None
    while time.time() - t0 < timeout_s:
        time.sleep(6)
        _, run = api.call("GET", f"/api/v1/forward/schedule_runs/{rid}")
        sess = run.get("session_id")
        if sess:
            for ev in qs.events(sess):
                if ev.get("type") in ("agent.tool_use", "agent.mcp_tool_use") and \
                        ev.get("evaluated_permission") == "ask" and ev["id"] not in denied:
                    api.call("POST", f"/api/v1/forward/sessions/{sess}/events", body={"events": [{
                        "type": "user.tool_confirmation", "tool_use_id": ev["id"], "result": "deny",
                        "deny_message": "VETO cloud test: trading disabled, every order is refused."}]})
                    denied.append(ev["id"])
        if run.get("status") in ("completed", "failed", "skipped"):
            break
    usage, evs = {}, []
    if sess:
        time.sleep(3)
        _, s = api.call("GET", f"/api/v1/forward/sessions/{sess}")
        usage = s.get("usage") or {}
        evs = qs.events(sess)
        (qs.LEDGER.parent / f"run-{phase}.events.json").write_text(json.dumps(api.redact(evs), indent=1)[:2_000_000])
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "label": f"run-{phase}",
           "template": run.get("template_id"), "schedule_id": sid, "run_id": rid, "session_id": sess,
           "status": run.get("status"), "error": run.get("error"), "duration_s": round(time.time() - t0, 1),
           "duration_ms": run.get("duration_ms"), "total_credits": usage.get("total_credits"),
           "model_credits": usage.get("model_credits"), "sandbox_credits": usage.get("sandbox_runtime_credits"),
           "denied_confirmations": len(denied), "n_events": len(evs),
           "tool_calls": [{"type": e["type"], "name": e.get("name")} for e in evs
                          if e.get("type") in ("agent.tool_use", "agent.mcp_tool_use")][:60],
           "final_message": (run.get("result_payload") or "")[-4000:]}
    with qs.LEDGER.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    rec["running_total_credits"] = round(qs.spent(), 4)
    return rec


def stop_all(ids, apply=False):
    from urllib.parse import urlencode
    results = []
    for phase, sid in ids.get("schedules", {}).items():
        path = f"/api/v1/forward/schedules/{sid}/pause"
        st, response = api.call("POST", path) if apply else (None, {})
        results.append({"phase": phase, "schedule_id": sid, "action": "pause", "http": st,
                        "status": response.get("status"), "path": path})
    params = {"identity_ids": ids["identity_id"], "limit": 100}
    templates = set(ids["templates"].values())
    while True:
        st, page = api.call("GET", "/api/v1/forward/sessions?" + urlencode(params))
        if st >= 300:
            results.append({"action": "list_sessions", "http": st, "status": "ERROR"})
            break
        for session in page["data"]:
            if session.get("identity_id") != ids["identity_id"] or (session.get("template") or {}).get("id") not in templates:
                continue
            if session.get("status") not in ("idle", "terminated"):
                path = f"/api/v1/forward/sessions/{session['id']}/cancel"
                code, response = api.call("POST", path) if apply else (None, {})
                results.append({"session_id": session["id"], "action": "cancel_turn", "http": code,
                                "status": response.get("status"), "path": path})
        if not page.get("has_more"):
            break
        params["after_id"] = page["last_id"]
    return {"mode": "APPLY" if apply else "DRY_RUN", "results": results,
            "broker_orders_touched": False, "cancellation_requires_verification": apply}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phases", default=",".join(PHASES))
    ap.add_argument("--create-only", action="store_true")
    ap.add_argument("--timeout", type=int, default=660)
    ap.add_argument("--cap", type=float, default=150.0)
    ap.add_argument("--stop-all", action="store_true", help="plan pausing all VETO schedules and cancelling their active turns")
    ap.add_argument("--apply", action="store_true", help="apply --stop-all; never touches broker orders")
    a = ap.parse_args()
    if a.apply and not a.stop_all:
        ap.error("--apply requires --stop-all")
    ids = json.loads(IDS_PATH.read_text())
    policy = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
    if policy.get("trading_enabled") and not a.stop_all:
        raise SystemExit("qca_schedules.py is deny-all release testing only; use qca_session.py stage1-start/phase")
    if a.stop_all:
        out = stop_all(ids, a.apply)
        print(json.dumps(out))
        raise SystemExit(1 if any(r["http"] is not None and r["http"] >= 300 for r in out["results"]) else 0)
    for ph in a.phases.split(","):
        sid = ensure(ph, ids)
        if a.create_only:
            print(json.dumps({"phase": ph, "schedule_id": sid}))
            continue
        rec = run_once(ph, sid, a.timeout, a.cap)
        print(json.dumps({k: v for k, v in rec.items() if k not in ("tool_calls", "final_message")}
                         | {"final": rec["final_message"][-300:]}), flush=True)


if __name__ == "__main__":
    main()
