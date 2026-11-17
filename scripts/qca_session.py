#!/usr/bin/env python3
"""Run one QCA test session: create, send one message, poll to idle, record credits.

Every `always_ask` tool confirmation is answered `deny` (trading stays disabled in the cloud).
Each run appends to runs/cloud/ledger.jsonl; the running credit total is capped (--cap, default 150).
"""
from __future__ import annotations
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qca_api as api  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "runs" / "cloud" / "ledger.jsonl"
IDS = json.loads((ROOT / "agents" / "qca-ids.json").read_text())


def spent() -> float:
    if not LEDGER.exists():
        return 0.0
    return sum(float(json.loads(l).get("total_credits") or 0) for l in LEDGER.read_text().splitlines() if l.strip())


def events(sid: str) -> list:
    out, after = [], None
    while True:
        q = f"?limit=100&order=asc" + (f"&after_id={after}" if after else "")
        st, body = api.call("GET", f"/api/v1/forward/sessions/{sid}/events{q}")
        if st != 200:
            return out
        page = body.get("data", [])
        out += page
        if not body.get("has_more") or not page:
            return out
        after = page[-1]["id"]


def text_of(ev: dict) -> str:
    c = ev.get("content")
    if isinstance(c, list):
        return "".join(b.get("text", "") for b in c if isinstance(b, dict))
    return c if isinstance(c, str) else ""


def finalize(sid):
    """Re-read a session that was recorded too early and rewrite its ledger line."""
    _, s = api.call("GET", f"/api/v1/forward/sessions/{sid}")
    evs = events(sid)
    msgs = [text_of(e) for e in evs if e.get("type") == "agent.message"]
    lines = [json.loads(l) for l in LEDGER.read_text().splitlines() if l.strip()]
    for r in lines:
        if r["session_id"] == sid:
            u = s.get("usage") or {}
            r.update(status=s.get("status"), total_credits=u.get("total_credits"), model_credits=u.get("model_credits"),
                     sandbox_credits=u.get("sandbox_runtime_credits"), n_events=len(evs),
                     final_message=(msgs[-1] if msgs else "")[-4000:])
            (LEDGER.parent / f"{r['label']}.events.json").write_text(json.dumps(api.redact(evs), indent=1)[:2_000_000])
            out = r
    LEDGER.write_text("".join(json.dumps(r) + "\n" for r in lines))
    return out


def run(label, template, message, budget, timeout_s, cap, abort_at=None, idem=None):
    before = spent()
    if before + budget > cap:
        raise SystemExit(f"credit cap: spent {before:.2f} + budget {budget} > {cap}")
    t0 = time.time()
    # A fixed per-label key would replay the PREVIOUS release's session, whose skill snapshot
    # collides with the updated template (same install name, two skill ids). Scope it per release.
    st, sess = api.call("POST", "/api/v1/forward/sessions", body={
        "identity_id": IDS["identity_id"], "template_id": IDS["templates"][template], "title": f"veto-test-{label}",
        "budget": {"type": "limit", "max_credit_cost": f"{budget:.2f}"},
        "metadata": {"project": "veto", "test": label}}, idem=idem or f"veto-sess-{label}")
    if st >= 300:
        raise SystemExit(f"create failed {st}: {json.dumps(sess)[:500]}")
    sid = sess["id"]
    st, r = api.call("POST", f"/api/v1/forward/sessions/{sid}/events",
                     body={"events": [{"type": "user.message", "content": [{"type": "text", "text": message}]}]})
    if st >= 300:
        raise SystemExit(f"send failed {st}: {json.dumps(r)[:500]}")
    denied, seen_running, s, aborted = [], False, {}, False
    while time.time() - t0 < timeout_s:
        time.sleep(5)
        _, s = api.call("GET", f"/api/v1/forward/sessions/{sid}")
        status = s.get("status")
        seen_running |= status == "running"
        if abort_at is not None and float((s.get("usage") or {}).get("total_credits") or 0) >= abort_at:
            api.call("POST", f"/api/v1/forward/sessions/{sid}/cancel")
            aborted = True
            break
        evs = events(sid)
        n_denied = len(denied)
        for ev in evs:
            tid = ev.get("id")
            if ev.get("type") in ("agent.tool_use", "agent.mcp_tool_use") and ev.get("evaluated_permission") == "ask" \
                    and tid not in denied:
                api.call("POST", f"/api/v1/forward/sessions/{sid}/events", body={"events": [{
                    "type": "user.tool_confirmation", "tool_use_id": tid, "result": "deny",
                    "deny_message": "VETO cloud test: trading disabled, every order is refused."}]})
                denied.append(tid)
        if len(denied) > n_denied:
            continue
        if status == "terminated":
            break
        idles = [e for e in evs if e.get("type") == "session.status_idle"]
        waiting = idles and (idles[-1].get("stop_reason") or {}).get("type") == "requires_action"
        if status == "idle" and idles and not waiting and (seen_running or time.time() - t0 > 30):
            break
    evs = events(sid)
    _, s = api.call("GET", f"/api/v1/forward/sessions/{sid}")
    usage = s.get("usage") or {}
    msgs = [text_of(e) for e in evs if e.get("type") == "agent.message"]
    tools = [{"type": e["type"], "name": e.get("name"), "server": e.get("mcp_server_name"),
              "is_error": e.get("is_error")} for e in evs
             if e.get("type") in ("agent.tool_use", "agent.mcp_tool_use", "agent.mcp_tool_result", "agent.tool_result")]
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "label": label, "template": template,
           "session_id": sid, "status": s.get("status"), "duration_s": round(time.time() - t0, 1),
           "total_credits": usage.get("total_credits"), "model_credits": usage.get("model_credits"),
           "sandbox_credits": usage.get("sandbox_runtime_credits"), "denied_confirmations": len(denied),
           "n_events": len(evs), "tool_calls": tools[:60], "final_message": (msgs[-1] if msgs else "")[-4000:],
           "aborted_ceiling": aborted}
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    (LEDGER.parent / f"{label}.events.json").write_text(json.dumps(api.redact(evs), indent=1)[:2_000_000])
    rec["running_total_credits"] = round(spent(), 4)
    return rec


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--finalize":
        r = finalize(sys.argv[2])
        print(json.dumps({k: v for k, v in r.items() if k != "tool_calls"}))
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("label")
    ap.add_argument("template")
    ap.add_argument("--message", required=True)
    ap.add_argument("--budget", type=float, default=5.0)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--cap", type=float, default=150.0)
    a = ap.parse_args()
    rec = run(a.label, a.template, a.message, a.budget, a.timeout, a.cap)
    print(json.dumps({k: v for k, v in rec.items() if k != "tool_calls"} | {"n_tool_calls": len(rec["tool_calls"])}))


if __name__ == "__main__":
    main()
