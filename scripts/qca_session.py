#!/usr/bin/env python3
"""Run deny-only QCA tests or a persistent user-driven stage-1 phase chain.

Test runs deny every `always_ask`; stage1-start/phase require exact terminal approval tokens.
Each run appends to runs/cloud/ledger.jsonl; the running credit total is capped (--cap, default 150).
"""
from __future__ import annotations
import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qca_api as api  # noqa: E402
import qca_payloads as qp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "runs" / "cloud" / "ledger.jsonl"
IDS = json.loads((ROOT / "agents" / "qca-ids.json").read_text())
STAGE1_STATE = ROOT / "state" / "cloud_stage1.json"
AUDIT = ROOT / "runs" / "cloud" / "auto_approvals.jsonl"
MAX_AUTO_ORDERS = 60  # R5 soft stop; a session never auto-submits more than this


def _stage1_policy():
    policy = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
    account = str((policy.get("accounts") or {}).get("competition_id"))
    if not policy.get("trading_enabled") or int(policy.get("autonomy_stage", 0)) != 1:
        raise SystemExit("stage-1 session requires trading_enabled=true and autonomy_stage=1")
    if account in ("", "None", "PENDING_DISCOVERY"):
        raise SystemExit("stage-1 session requires the pinned competition account")
    if IDS.get("deployment_status") != "RELEASED_MANUAL_STAGE1":
        raise SystemExit("cloud release is not marked stage 1; apply and verify it first")
    return policy


def _auto_order_check(event, policy, n_approved):
    """Deterministic local brake for full-auto mode. Returns (result, reason).

    The cloud risk gate (R1-R20) already ran before the Guard proposed the order;
    this second check only admits plain US equity paper orders on the pinned account.
    """
    bare = str(event.get("name") or "").split("__")[-1]
    if bare not in qp.ORDER_TOOLS:
        return "deny", "auto: tool is not a paper order tool"
    if n_approved >= MAX_AUTO_ORDERS:
        return "deny", f"auto: session order cap {MAX_AUTO_ORDERS} reached"
    args = event.get("arguments") or {}
    pin = str((policy.get("accounts") or {}).get("competition_id"))
    if str(args.get("acc_id")) != pin:
        return "deny", "auto: acc_id is not the pinned competition account"
    if args.get("market") != 100:
        return "deny", "auto: market must be 100 (US paper)"
    if bare == "sim_trade_input_order":
        if not re.fullmatch(r"US\.[A-Z][A-Z0-9]{0,5}", str(args.get("symbol") or "")):
            return "deny", "auto: symbol is not a plain US equity"
        if args.get("order_side") not in (1, 2) or args.get("order_type") not in (1, 3):
            return "deny", "auto: invalid side or order type"
        try:
            qty = int(str(args.get("qty")))
            if qty <= 0 or str(qty) != str(args.get("qty")).strip():
                raise ValueError
        except (TypeError, ValueError):
            return "deny", "auto: qty is not a positive whole number"
        if args.get("order_type") == 1:
            try:
                if float(args.get("price")) <= 0:
                    raise ValueError
            except (TypeError, ValueError):
                return "deny", "auto: limit order without a positive price"
    return "approve", "auto: pinned-account paper order; cloud gate verdict stands"


def _confirm_stage1(session_id, handled, auto=False, policy=None, n_approved=0):
    for event in events(session_id):
        event_id = event.get("id")
        if event_id in handled or event.get("type") not in ("agent.tool_use", "agent.mcp_tool_use") \
                or event.get("evaluated_permission") != "ask":
            continue
        name = str(event.get("name") or "")
        bare = name.split("__")[-1]
        if auto:
            result, reason = _auto_order_check(event, policy, n_approved)
            if result == "approve":
                n_approved += 1
            record = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      "session_id": session_id, "event_id": event_id, "tool": bare,
                      "result": result, "reason": reason, "arguments": api.redact(event.get("arguments") or {})}
            AUDIT.parent.mkdir(parents=True, exist_ok=True)
            with AUDIT.open("a") as f:
                f.write(json.dumps(record) + "\n")
            print(json.dumps({"auto_confirmation": record}), flush=True)
        elif bare not in qp.ORDER_TOOLS:
            result, reason = "deny", "Unexpected always_ask tool in VETO stage-1 session."
        else:
            print(json.dumps({"approval_required": api.redact(event)}, indent=1), flush=True)
            token = f"APPROVE {event_id}"
            result = "approve" if input(f"Type {token} to submit this exact paper order; anything else denies: ").strip() == token else "deny"
            reason = "Human stage-1 decision from the local terminal."
        confirmation = {"type": "user.tool_confirmation", "tool_use_id": event_id, "result": result}
        if result == "deny":
            confirmation["deny_message"] = reason
        status, response = api.call("POST", f"/api/v1/forward/sessions/{session_id}/events",
                                    body={"events": [confirmation]})
        if status >= 300:
            raise SystemExit(f"confirmation failed {status}: {json.dumps(response)[:300]}")
        handled.add(event_id)
    return handled, n_approved


def stage1_phase(phase, start=False, timeout_s=900, budget=225.0, auto=False):
    policy = _stage1_policy()
    if phase not in qp.schedules(yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())):
        if phase not in ("premarket", "preclear", "orb", "monitor", "stops", "swing", "flatten", "postmortem"):
            raise SystemExit(f"unknown phase {phase}")
    if start:
        status, session = api.call("POST", "/api/v1/forward/sessions", body={
            "identity_id": IDS["identity_id"], "template_id": IDS["templates"]["veto-desk-chief"],
            "title": f"veto-stage1-{datetime.now(timezone.utc).date()}",
            "budget": {"type": "limit", "max_credit_cost": f"{budget:.2f}"},
            "metadata": {"project": "veto", "mode": "stage1-manual-chain"}},
            idem=f"veto-stage1-{datetime.now(timezone.utc).date()}-{int(time.time())}")
        if status >= 300:
            raise SystemExit(f"stage-1 session create failed {status}: {json.dumps(session)[:300]}")
        state = {"session_id": session["id"], "handled": [], "phases": [], "auto_approvals": 0, "auto": auto}
    else:
        if not STAGE1_STATE.exists():
            raise SystemExit("no active stage-1 chain; run stage1-start first")
        state = json.loads(STAGE1_STATE.read_text())
    sid, handled = state["session_id"], set(state.get("handled") or [])
    n_approved = int(state.get("auto_approvals") or 0)
    message = qp.phase_prompt(phase)
    status, response = api.call("POST", f"/api/v1/forward/sessions/{sid}/events",
                                body={"events": [{"type": "user.message", "content": [{"type": "text", "text": message}]}]})
    if status >= 300:
        raise SystemExit(f"phase send failed {status}: {json.dumps(response)[:300]}")
    deadline, seen_running = time.time() + timeout_s, False
    while time.time() < deadline:
        time.sleep(3)
        _, session = api.call("GET", f"/api/v1/forward/sessions/{sid}")
        seen_running |= session.get("status") == "running"
        handled, n_approved = _confirm_stage1(sid, handled, auto=auto, policy=policy, n_approved=n_approved)
        evs = events(sid)
        idle = [e for e in evs if e.get("type") == "session.status_idle"]
        waiting = idle and (idle[-1].get("stop_reason") or {}).get("type") == "requires_action"
        if session.get("status") in ("terminated", "failed") or session.get("status") == "idle" and idle and not waiting and seen_running:
            break
    else:
        raise SystemExit(f"stage-1 phase {phase} timed out; session left intact for inspection")
    state.update(handled=sorted(handled), phases=state.get("phases", []) + [phase], updated_at=time.time(),
                 auto_approvals=n_approved)
    STAGE1_STATE.write_text(json.dumps(state, indent=1))
    messages = [text_of(e) for e in events(sid) if e.get("type") == "agent.message"]
    return {"session_id": sid, "phase": phase, "status": session.get("status"),
            "confirmations": len(handled), "final_message": (messages[-1] if messages else "")[-4000:]}


def stage1_stop():
    if not STAGE1_STATE.exists():
        return {"status": "NOT_RUNNING"}
    state = json.loads(STAGE1_STATE.read_text())
    status, response = api.call("POST", f"/api/v1/forward/sessions/{state['session_id']}/cancel")
    if status >= 300:
        raise SystemExit(f"stage-1 stop failed {status}: {json.dumps(response)[:300]}")
    STAGE1_STATE.unlink()
    return {"status": "STOPPED", "session_id": state["session_id"]}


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
    if len(sys.argv) >= 2 and sys.argv[1] in ("stage1-start", "stage1-phase", "stage1-stop",
                                             "stage1-auto-start", "stage1-auto-phase"):
        command = sys.argv[1]
        if command == "stage1-stop":
            if len(sys.argv) != 2:
                raise SystemExit("usage: qca_session.py stage1-stop")
            print(json.dumps(stage1_stop()))
            return
        if len(sys.argv) != 3:
            raise SystemExit(f"usage: qca_session.py {command} PHASE")
        print(json.dumps(stage1_phase(sys.argv[2], start=command.endswith("-start"),
                                      auto="-auto-" in command), indent=1))
        return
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
