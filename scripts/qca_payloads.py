#!/usr/bin/env python3
"""Generate ready-to-send QCA Forward Mode payloads (M7) from one source of truth.

Templates: system prompt = the '## System prompt' section of agents/<name>.md; model IDs are
validated against the live catalog snapshot docs/qca-models.json (GET /api/v1/forward/models).
Schedules: built from config/calendar.yaml. Each is CREATED with a manual trigger (cannot fire;
the API has no "create paused" field) and switched to cron at go-live via
POST /api/v1/forward/schedules/{id} with the matching *.go-live.json body.

This script only writes JSON files. It never calls the QCA API.
Real resource IDs come from agents/qca-ids.json; missing template IDs stay as <TEMPLATES_ID:name> until created.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "agents" / "payloads"

MOOMOO = {"type": "http", "name": "Moomoo", "url": "https://mcp.moomoo.com/mcp"}
# Per docs, mcp_toolset configs[].name is the server's own tool name (bare, no mcp__ prefix).
PERMS = yaml.safe_load((ROOT / "config" / "tool_permissions.yaml").read_text())
POLICY = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
_bare = lambda n: n.split("__")[-1]  # noqa: E731
READ_TOOLS = [_bare(t) for t in PERMS["read"]]
ORDER_TOOLS = [_bare(t) for t in PERMS["paper_write"]]
DENY_TOOLS = [_bare(t) for t in PERMS["deny"]]
BUILTIN = ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "WebFetch", "WebSearch"]
IDS = json.loads((ROOT / "agents" / "qca-ids.json").read_text())

# Cheapest capable model for chief and guard; analyst (Qwen) and red team (DeepSeek) differ in family.
AGENTS = {
    "veto-desk-chief": {"model": {"id": "qfmodel", "effort": "medium"}, "rounds": 40,
                        "builtin_off": [], "coordinator": True,
                        "skills": ["veto-regime-radar", "veto-risk-gate", "veto-post-mortem"],
                        "description": "VETO coordinator: runs cycle.py, fans out to analyst/red-team, gates, delegates execution to guard."},
    "veto-desk-chief-lite": {"model": {"id": "qfmodel", "effort": "low"}, "rounds": 20,
                             "builtin_off": ["WebFetch", "WebSearch"], "coordinator": True,
                             "prompt_from": "veto-desk-chief",
                             "skills": ["veto-risk-gate", "veto-post-mortem"],
                             "description": "Cheap-tier VETO coordinator for monitor/stops/flatten/postmortem phases."},
    "veto-analyst": {"model": {"id": "qmodel_latest_preview", "effort": "high"}, "rounds": 30,
                     "builtin_off": ["Write", "Edit"], "skills": ["veto-signal-engine", "veto-regime-radar"],
                     "description": "VETO Bull analyst: dated-evidence proposals in risk-gate schema. Never trades."},
    "veto-red-team": {"model": {"id": "dfmodel", "effort": "high"}, "rounds": 20,
                      "builtin_off": ["Write", "Edit"], "skills": ["veto-red-team-checklist"],
                      "description": "VETO Red Team: kill or keep each idea; veto/downsize only. Different model family from analyst."},
    "veto-guard": {"model": {"id": "qfmodel", "effort": "medium"}, "rounds": 30,
                   "builtin_off": ["WebFetch", "WebSearch"], "guard": True,
                   "skills": ["veto-risk-gate", "veto-order-guard"],
                   "description": "VETO Guard: sole execution path; never originates trades; human approves every order (stage 1)."},
}
ROSTER = ["veto-analyst", "veto-red-team", "veto-guard"]
TIER_TEMPLATE = {"strong": "veto-desk-chief", "cheap": "veto-desk-chief-lite", "cheapest": "veto-desk-chief-lite"}
SRC = IDS["source_file"]
BOOTSTRAP = (f"[ -f /data/workspace/veto/scripts/cycle.py ] || (mkdir -p /data/workspace/veto && "
             f"base64 -d /data/workspace/{SRC['name']} | tar xz -C /data/workspace/veto)")


def _id(kind: str, key: str) -> str:
    return IDS.get(kind, {}).get(key) or f"<{kind.upper()}_ID:{key}>"


def system_prompt(name: str) -> str:
    text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
    marker = "## System prompt"
    if marker not in text:
        raise SystemExit(f"{name}.md has no '{marker}' section")
    return text.split(marker, 1)[1].strip()


def mcp_configs(guard: bool) -> list:
    allow = {"enabled": True, "permission_policy": {"type": "always_allow"}}
    deny = {"enabled": False, "permission_policy": {"type": "always_deny"}}
    ask = {"enabled": True, "permission_policy": {"type": "always_ask"}}
    out = [{"name": t, **allow} for t in READ_TOOLS]
    out += [{"name": t, **(ask if guard else deny)} for t in ORDER_TOOLS]
    out += [{"name": t, **deny} for t in DENY_TOOLS]
    return out


def template(name: str) -> dict:
    spec = AGENTS[name]
    builtin = [{"name": t, "enabled": t not in spec["builtin_off"],
                "permission_policy": {"type": "always_allow" if t not in spec["builtin_off"] else "always_deny"}}
               for t in BUILTIN]
    body = {
        "name": name,
        "description": spec["description"],
        "model": spec["model"],
        "environment_id": IDS["environment_id"],
        "system": system_prompt(spec.get("prompt_from", name)),
        "max_tool_rounds": spec["rounds"],
        "tools": [{"type": "agent_toolset_20260401", "configs": builtin},
                  {"type": "mcp_toolset", "mcp_server_name": "Moomoo", "configs": mcp_configs(bool(spec.get("guard")))}],
        "managed_tool_config": {"enabled_tools": []},
        "mcp_servers": [MOOMOO],
        "skills": [{"type": "custom", "skill_id": _id("skills", s), "enabled": True} for s in spec["skills"]],
        "vaults": {IDS["moomoo_oauth_vault_id"]: {"enabled": True}},
        "files": {SRC["id"]: {"enabled": True}},
        "environment_variables": {"VETO_TRADING_ENABLED": "false"},
        "metadata": {"project": "veto", "policy_version": POLICY.get("version"), "source_commit": SRC["commit"],
                     "deployment_status": "MANUAL_ONLY_TRADING_DISABLED"},
    }
    if spec.get("coordinator"):
        body["multiagent"] = {"type": "coordinator", "agents": [
            {"type": "agent", "template_id": _id("templates", r), "name": r} for r in ROSTER]}
    return body


def phase_prompt(phase: str, entry: dict | None = None) -> str:
    entry = entry or {}
    pre, acct, extra = "", "", ""
    if phase == "premarket":
        pre = ("First call mcp__Moomoo__sim_trade_account_list and write its raw JSON result to "
               "/tmp/accounts.json (accounts preflight; never pin or trade an account from it). ")
        acct = " --accounts /tmp/accounts.json"
    if phase == "preclear":
        pre = ("This is the only ORB fan-out: after the script arms intents, have veto-analyst and veto-red-team "
               "review each ARMED intent and record each verdict with python3 scripts/preclear.py review "
               "--id <ID> --by analyst|red_team --verdict CLEAR|DOWNSIZE|VETO [--qty N] --note '...'. ")
    elif phase == "orb":
        pre = ("No analyst or red-team call in this phase: the script checks pre-cleared intents on closed bars; "
               "hand only TRIGGERED intents with may_send to veto-guard. ")
    if entry.get("broker_state"):
        pre = ("Work from broker state alone: call mcp__Moomoo__sim_trade_position_list and "
               "mcp__Moomoo__sim_trade_history_order_list and write their raw JSON results to "
               "state/broker/positions.json and state/broker/orders.json (mkdir -p state/broker first). "
               "Do not read any other local state. ")
        extra = " --broker state/broker"
    if entry.get("flatten_scope") == "all":
        extra += " --flatten-scope all"
    return (f"VETO scheduled phase: {phase}. Follow your system prompt. {pre}Start with: "
            f"{BOOTSTRAP} && cd /data/workspace/veto && python3 scripts/cycle.py --phase {phase} "
            f"--account-state state/account.json{acct}{extra}. The script refuses on holidays and outside the "
            f"competition window; if it prints NO_ACTION, stop there, but always report "
            f"accounts_preflight when present. Print compact JSON only.")


def schedules(cal: dict) -> dict:
    sch = cal["schedule"]
    out = {}
    for p in sch["phases"]:
        phase = p["phase"]
        key = p.get("name", phase)
        tmpl = TIER_TEMPLATE[p["model_tier"]]
        cron = {"type": "cron", "expression": p["cron"], "timezone": sch["timezone"]}
        create = {
            "identity_id": IDS["identity_id"],
            "template_id": _id("templates", tmpl),
            "name": f"veto-{key}",
            "description": f"VETO {key} phase ({p['et']} ET, Mon-Fri)",
            "initial_events": [{"type": "user.message", "content": phase_prompt(phase, p)}],
            "trigger_policy": {"type": "manual"},
            "execution": {"session_mode": "new_session", "max_concurrent_runs": 1,
                          "max_attempts": 1, "timeout_ms": p["timeout_ms"]},
            "environment_id": IDS["environment_id"],
            "metadata": {"project": "veto", "phase": phase, "model_tier": p["model_tier"],
                         "live_cron": p["cron"], "delete_after": sch["delete_schedules_after"]},
        }
        out[key] = {"create": create, "go_live": {"trigger_policy": cron}, "template": tmpl}
    return out


def validate(templates: dict, catalog: dict) -> list:
    models = {m["id"]: m for m in catalog["models"]}
    errs = []
    for name, t in templates.items():
        m = t["model"]
        if m["id"] not in models:
            errs.append(f"{name}: unknown model {m['id']}")
        elif m.get("effort") and m["effort"] not in (models[m["id"]].get("efforts") or []):
            errs.append(f"{name}: effort {m['effort']} unsupported by {m['id']}")
        mcp = next(x for x in t["tools"] if x["type"] == "mcp_toolset")["configs"]
        names = [c["name"] for c in mcp]
        if len(names) != len(set(names)) or len(names) != PERMS["inventory_count"]:
            errs.append(f"{name}: MCP configs must list each of the {PERMS['inventory_count']} tools once")
        for c in mcp:
            if c["name"] in DENY_TOOLS and (c["enabled"] or c["permission_policy"]["type"] != "always_deny"):
                errs.append(f"{name}: {c['name']} must be hidden+denied")
            if c["name"] in ORDER_TOOLS:
                if name == "veto-guard" and c["permission_policy"]["type"] != "always_ask":
                    errs.append(f"guard: {c['name']} must be always_ask in stage 1")
                if name != "veto-guard" and (c["enabled"] or c["permission_policy"]["type"] != "always_deny"):
                    errs.append(f"{name}: order tool {c['name']} must be hidden+denied")
        if len(t["system"]) > 100000:
            errs.append(f"{name}: system prompt too long")
    fam = lambda i: i[0]  # noqa: E731 - catalog ids are family-prefixed (q*, d*, ...)
    if fam(templates["veto-analyst"]["model"]["id"]) == fam(templates["veto-red-team"]["model"]["id"]):
        errs.append("analyst and red-team must use different model families")
    return errs


def build(write=True):
    catalog = json.loads((ROOT / "docs" / "qca-models.json").read_text())
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    templates = {n: template(n) for n in AGENTS}
    sch = schedules(cal)
    errs = validate(templates, catalog)
    if write and not errs:
        (OUT / "schedules").mkdir(parents=True, exist_ok=True)
        for n, t in templates.items():
            (OUT / f"{n}.template.json").write_text(json.dumps(t, indent=1, ensure_ascii=False) + "\n")
        for ph, s in sch.items():
            (OUT / "schedules" / f"{ph}.create.json").write_text(json.dumps(s["create"], indent=1) + "\n")
            (OUT / "schedules" / f"{ph}.go-live.json").write_text(json.dumps(s["go_live"], indent=1) + "\n")
    return templates, sch, errs


def main():
    ap = argparse.ArgumentParser(description="Generate QCA template + schedule payloads (no API calls)")
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    args = ap.parse_args()
    templates, sch, errs = build(write=not args.check)
    print(json.dumps({"templates": sorted(templates), "schedules": sorted(sch),
                      "errors": errs, "deployable": False, "written": (not args.check and not errs)}))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())