#!/usr/bin/env python3.11
"""Model bake-off harness (docs/model-bakeoff.md): same R8 task, three models, deterministic scoring.

  python3.11 scripts/model_bakeoff.py prepare          # write isolated template payloads (no API)
  python3.11 scripts/model_bakeoff.py run              # create+trigger+poll one run per model, save outputs
  python3.11 scripts/model_bakeoff.py score            # score saved outputs vs the rubric, write results doc

Isolated resources only: never touches the 7 live VETO templates or 9 schedules. No promotion —
the winner is a user-only one-line config swap. If the host classifier blocks an API call, stop
and report; the user runs this script themselves.
"""
from __future__ import annotations
import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qca_api as api  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "runs" / "bakeoff"
MODELS = ["qmodel_38max", "ultimate", "dmodel"]
IDS = json.loads((ROOT / "agents" / "qca-ids.json").read_text())

TASK = """Implement competition risk rule R8 — portfolio heat. Pure Python, no I/O, no network.

Contract (exact):
check_r8(proposal, account_state, policy) -> dict with keys rule="R8", passed (bool), value, limit,
action in APPROVE/DOWNSIZE/VETO, and max_qty (int) when action==DOWNSIZE.
- proposal: {"symbol","side","qty","entry_price","stop_price"} (stop_price may be None/missing).
- account_state: {"equity": float, "positions": [{"symbol","qty","entry_price","stop_price"}]}.
- policy: {"heat_limit_pct": 3.0, "regime_multiplier": float in [0,1]}.
Heat = sum(qty*abs(entry-stop)) over open positions PLUS the proposal. Limit = equity *
heat_limit_pct/100 * regime_multiplier. Over limit: DOWNSIZE to the max whole-share qty that fits
the remaining budget (max_qty), or VETO if none fits. Missing stop or missing/nonpositive equity:
fail-closed VETO, never APPROVE. regime_multiplier 0 (LOCKDOWN): zero budget.
Return ONLY one ```python code block with check_r8 and any helpers."""

CASES = [
    ("pass", {"symbol": "US.SPY", "side": "BUY", "qty": 10, "entry_price": 100.0, "stop_price": 95.0},
     {"equity": 100000.0, "positions": []}, {"heat_limit_pct": 3.0, "regime_multiplier": 1.0},
     lambda r: r["passed"] is True and r["action"] == "APPROVE"),
    ("breach", {"symbol": "US.SPY", "side": "BUY", "qty": 20, "entry_price": 100.0, "stop_price": 90.0},
     {"equity": 100000.0, "positions": [{"symbol": "US.QQQ", "qty": 290, "entry_price": 100.0, "stop_price": 90.0}]},
     {"heat_limit_pct": 3.0, "regime_multiplier": 1.0},
     lambda r: r["passed"] is False and r["action"] in ("VETO", "DOWNSIZE")),
    ("downsize", {"symbol": "US.SPY", "side": "BUY", "qty": 25, "entry_price": 100.0, "stop_price": 90.0},
     {"equity": 100000.0, "positions": [{"symbol": "US.QQQ", "qty": 280, "entry_price": 100.0, "stop_price": 90.0}]},
     {"heat_limit_pct": 3.0, "regime_multiplier": 1.0},
     lambda r: r["action"] == "DOWNSIZE" and 0 < r.get("max_qty", 0) < 25),
    ("fail_closed", {"symbol": "US.SPY", "side": "BUY", "qty": 10, "entry_price": 100.0},
     {"equity": 100000.0, "positions": []}, {"heat_limit_pct": 3.0, "regime_multiplier": 1.0},
     lambda r: r["passed"] is False and r["action"] != "APPROVE"),
    ("lockdown", {"symbol": "US.SPY", "side": "BUY", "qty": 1, "entry_price": 100.0, "stop_price": 99.0},
     {"equity": 100000.0, "positions": []}, {"heat_limit_pct": 3.0, "regime_multiplier": 0.0},
     lambda r: r["passed"] is False and r["action"] != "APPROVE"),
]


def template_payload(model: str) -> dict:
    return {"name": f"veto-bakeoff-{model}", "description": "Isolated R8 bake-off run; no broker tools, no skills.",
            "model": {"id": model, "effort": "high"}, "environment_id": IDS["environment_id"],
            "system": TASK, "max_tool_rounds": 8,
            "tools": [{"type": "agent_toolset_20260401", "configs": [
                {"name": t, "enabled": t in ("Bash", "Read", "Write"),
                 "permission_policy": {"type": "always_allow" if t in ("Bash", "Read", "Write") else "always_deny"}}
                for t in ("Bash", "Read", "Write", "Edit", "Glob", "Grep", "WebFetch", "WebSearch")]}],
            "managed_tool_config": {"enabled_tools": []}, "mcp_servers": [], "skills": [],
            "metadata": {"project": "veto-bakeoff", "task": "R8"}}


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    for m in MODELS:
        (OUT / f"{m}.template.json").write_text(json.dumps(template_payload(m), indent=1) + "\n")
    return {"written": [f"{m}.template.json" for m in MODELS]}


def run_all(poll_timeout=420):
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    for m in MODELS:
        st, t = api.call("POST", "/api/v1/forward/templates", body=template_payload(m), idem=f"veto-bakeoff-tpl-{m}")
        if st not in (200, 201):
            results[m] = {"error": f"template create HTTP {st}", "detail": t}
            continue
        tid = t.get("id") or t.get("template_id")
        st, s = api.call("POST", "/api/v1/forward/schedules", body={
            "identity_id": IDS["identity_id"], "template_id": tid, "name": f"veto-bakeoff-{m}",
            "initial_events": [{"type": "user.message", "content": TASK}],
            "trigger_policy": {"type": "manual"},
            "execution": {"session_mode": "new_session", "max_concurrent_runs": 1, "max_attempts": 1,
                          "timeout_ms": 300000},
            "environment_id": IDS["environment_id"], "metadata": {"project": "veto-bakeoff"}},
            idem=f"veto-bakeoff-sched-{m}")
        sid = s.get("id") or s.get("schedule_id")
        st, run = api.call("POST", f"/api/v1/forward/schedules/{sid}/run", idem=f"veto-bakeoff-run-{m}-{int(time.time())}")
        rid = run.get("id") or run.get("run_id")
        sess, status, credits, text = None, "unknown", None, ""
        t0 = time.time()
        while time.time() - t0 < poll_timeout:
            _, run = api.call("GET", f"/api/v1/forward/schedule_runs/{rid}")
            status = run.get("status", "unknown")
            sess = run.get("session_id") or sess
            credits = run.get("total_credits", credits)
            if status in ("completed", "failed", "cancelled", "error"):
                break
            time.sleep(10)
        if sess:
            _, ev = api.call("GET", f"/api/v1/forward/sessions/{sess}/events")
            events = ev.get("events") or ev.get("data") or []
            text = "\n".join(e.get("content", "") for e in events
                             if isinstance(e, dict) and e.get("type") in ("assistant.message", "agent.message"))
            (OUT / f"{m}.events.json").write_text(json.dumps(ev, indent=1, default=str) + "\n")
        (OUT / f"{m}.output.txt").write_text(text)
        results[m] = {"status": status, "credits": credits, "template_id": tid, "schedule_id": sid,
                      "output_chars": len(text)}
        for path in (f"/api/v1/forward/schedules/{sid}", f"/api/v1/forward/templates/{tid}"):
            api.call("DELETE", path)  # cleanup; 405s are logged, not fatal
    (OUT / "runs.json").write_text(json.dumps(results, indent=1) + "\n")
    return results


def extract_code(text: str) -> str | None:
    blocks = re.findall(r"```python\s*\n(.*?)```", text, re.S)
    return max(blocks, key=len) if blocks else None


def score_output(text: str) -> dict:
    code = extract_code(text or "")
    if not code:
        return {"exec_ok": False, "points": 0, "max": len(CASES), "cases": {}}
    harness = (code + "\nimport json\n_BAKEOFF_CASES = "
               + repr([[c[1], c[2], c[3]] for c in CASES])
               + "\nprint(json.dumps([check_r8(p, s, pol) for p, s, pol in _BAKEOFF_CASES]))\n")
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(harness)
        tmp = f.name
    try:
        proc = subprocess.run([sys.executable, tmp], capture_output=True, text=True, timeout=30)
        rows = json.loads(proc.stdout.strip().splitlines()[-1])
        cases = {c[0]: bool(c[4](r)) for c, r in zip(CASES, rows)}
        return {"exec_ok": True, "points": sum(cases.values()), "max": len(CASES), "cases": cases}
    except Exception as e:
        return {"exec_ok": False, "points": 0, "max": len(CASES), "cases": {}, "error": str(e)[:200]}
    finally:
        Path(tmp).unlink(missing_ok=True)


def score_all():
    runs = json.loads((OUT / "runs.json").read_text()) if (OUT / "runs.json").exists() else {}
    scored = {m: {**score_output((OUT / f"{m}.output.txt").read_text() if (OUT / f"{m}.output.txt").exists() else ""),
                  "credits": (runs.get(m) or {}).get("credits"), "status": (runs.get(m) or {}).get("status")}
              for m in MODELS}
    winner = max(scored, key=lambda m: (scored[m]["points"], -(scored[m]["credits"] or 99)))
    lines = ["# Model bake-off results (R8 task, docs/model-bakeoff.md rubric)", "",
             f"Generated: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}. Promotion is USER-ONLY.", "",
             "| model | status | credits | rubric points | pass | breach | downsize | fail-closed | lockdown |",
             "|---|---|---|---|---|---|---|---|---|"]
    for m, s in scored.items():
        c = s["cases"]
        lines.append(f"| {m} | {s['status']} | {s['credits']} | {s['points']}/{s['max']} | "
                     + " | ".join("Y" if c.get(k) else "N" for k in ("pass", "breach", "downsize", "fail_closed", "lockdown")) + " |")
    lines += ["", f"Highest rubric score: **{winner}** (ties broken by lower credits).",
              "No config was changed; promote via tournament/config swap + re-apply only if the user approves."]
    (ROOT / "docs" / "bakeoff-results.md").write_text("\n".join(lines) + "\n")
    return {"winner": winner, "scores": {m: s["points"] for m, s in scored.items()}}


def main(argv=None):
    ap = argparse.ArgumentParser(description="R8 model bake-off (isolated templates, no promotion)")
    ap.add_argument("cmd", choices=["prepare", "run", "score"])
    args = ap.parse_args(argv)
    out = {"prepare": prepare, "run": run_all, "score": score_all}[args.cmd]()
    print(json.dumps(out, separators=(",", ":"), default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())