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
JEV_SERVER_NAME = "VetoJev"
JEV_TOOL = "jev_judge"
JEV_ROLES = {"veto-red-team", "veto-red-team-challenger"}
# Per docs, mcp_toolset configs[].name is the server's own tool name (bare, no mcp__ prefix).
PERMS = yaml.safe_load((ROOT / "config" / "tool_permissions.yaml").read_text())
POLICY = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
_bare = lambda n: n.split("__")[-1]  # noqa: E731
READ_TOOLS = [_bare(t) for t in PERMS["read"]]
CHART_TOOLS = [_bare(t) for t in PERMS["chart_read"]]
FLOW_TOOLS = [_bare(t) for t in PERMS["flow_read"]]
ORDER_TOOLS = [_bare(t) for t in PERMS["paper_write"]]
DENY_TOOLS = [_bare(t) for t in PERMS["deny"]]
BUILTIN = ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "WebFetch", "WebSearch"]
# agents/ is not in the released tarball: inside the cloud sandbox only phase_prompt is
# needed (via scripts/autopilot.py), so a missing ids file falls back to a placeholder.
_IDS_PATH = ROOT / "agents" / "qca-ids.json"
IDS = json.loads(_IDS_PATH.read_text()) if _IDS_PATH.exists() else {}
JEV_CONFIG = IDS.get("jev_mcp") or {}
JEV_URL = JEV_CONFIG.get("url")
JEV_VAULT_ID = JEV_CONFIG.get("static_bearer_vault_id")
JEV_READY = bool(JEV_URL and JEV_VAULT_ID)
JEV_PARTIAL = bool(JEV_URL) != bool(JEV_VAULT_ID)

# Cheapest capable model for chief and guard; chart/flow analysts (Qwen) and red team (DeepSeek)
# differ in family; the red-team challenger (GLM) differs from the champion. D1: the analysts
# have disjoint tool sets (chart_read / flow_read), enforced below in mcp_configs + validate.
AGENTS = {
    "veto-desk-chief": {"model": {"id": "qfmodel", "effort": "medium"}, "rounds": 40,
                        "builtin_off": [], "coordinator": True,
                        "skills": ["veto-regime-radar", "veto-risk-gate", "veto-post-mortem"],
                        "description": "VETO coordinator: runs cycle.py, fans out to chart/flow analysts, red team (+challenger, logged only), gates, delegates execution to guard."},
    "veto-desk-chief-lite": {"model": {"id": "qfmodel", "effort": "low"}, "rounds": 20,
                             "builtin_off": ["WebFetch", "WebSearch"], "coordinator": True,
                             "prompt_from": "veto-desk-chief",
                             "skills": ["veto-risk-gate", "veto-post-mortem"],
                             "description": "Cheap-tier VETO coordinator for monitor/stops/flatten/postmortem phases."},
    "veto-chart-analyst": {"model": {"id": "qmodel_latest_preview", "effort": "high"}, "rounds": 30,
                           "builtin_off": ["Write", "Edit"], "tool_scope": "chart",
                           "skills": ["veto-signal-engine", "veto-regime-radar"],
                           "description": "VETO Chart Analyst: price/volume/levels/indicators/regime only; fixed-JSON score. No news/flow tools. Never trades."},
    "veto-flow-analyst": {"model": {"id": "qmodel_latest_preview", "effort": "high"}, "rounds": 30,
                          "builtin_off": ["Write", "Edit"], "tool_scope": "flow",
                          "skills": ["veto-signal-engine"],
                          "description": "VETO Flow Analyst: news/announcements/flow/sentiment/calendar + last price only; fixed-JSON score. No candles. Never trades."},
    "veto-red-team": {"model": {"id": "dfmodel", "effort": "high"}, "rounds": 20,
                      "builtin_off": ["Write", "Edit"], "skills": ["veto-red-team-checklist"],
                      "description": "VETO Red Team: kill or keep each idea from both analyst outputs; veto/downsize only. Different model family from the analysts."},
    "veto-red-team-challenger": {"model": {"id": "gfmodel", "effort": "high"}, "rounds": 20,
                                 "builtin_off": ["Write", "Edit"], "prompt_from": "veto-red-team",
                                 "skills": ["veto-red-team-checklist"],
                                 "description": "D4 red-team challenger (GLM-5.3-Flash): same inputs/contract as champion; output logged and scored only, never decides."},
    "veto-guard": {"model": {"id": "qfmodel", "effort": "medium"}, "rounds": 30,
                   "builtin_off": ["WebFetch", "WebSearch"], "guard": True,
                   "skills": ["veto-risk-gate", "veto-order-guard"],
                   "description": "VETO Guard: sole execution path; never originates trades; approval follows autonomy_stage (1=human approves every order, 2=gate-clean auto-submit with exception notifications)."},
}
ROSTER = ["veto-chart-analyst", "veto-flow-analyst", "veto-red-team", "veto-red-team-challenger", "veto-guard"]
TIER_TEMPLATE = {"strong": "veto-desk-chief", "cheap": "veto-desk-chief-lite", "cheapest": "veto-desk-chief-lite"}
SRC = IDS.get("source_file") or {"id": None, "name": "<SOURCE_ARCHIVE>", "commit": None}
BOOTSTRAP = (f"mkdir -p /data/workspace/veto && "
             f"([ -f /data/workspace/veto/.source-{SRC['name']} ] || "
             f"(base64 -d /data/workspace/{SRC['name']} | tar xz -C /data/workspace/veto && "
             f"rm -f /data/workspace/veto/.source-* && touch /data/workspace/veto/.source-{SRC['name']}))")


def _id(kind: str, key: str) -> str:
    return IDS.get(kind, {}).get(key) or f"<{kind.upper()}_ID:{key}>"


def system_prompt(name: str) -> str:
    text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
    marker = "## System prompt"
    if marker not in text:
        raise SystemExit(f"{name}.md has no '{marker}' section")
    return text.split(marker, 1)[1].strip()


def mcp_configs(guard: bool, scope: str | None = None) -> list:
    allow = {"enabled": True, "permission_policy": {"type": "always_allow"}}
    deny = {"enabled": False, "permission_policy": {"type": "always_deny"}}
    ask = {"enabled": True, "permission_policy": {"type": "always_ask"}}
    granted = {"chart": CHART_TOOLS, "flow": FLOW_TOOLS}.get(scope, READ_TOOLS)
    out = [{"name": t, **(allow if t in granted else deny)} for t in READ_TOOLS]
    # Stage 1: human approves every order. Stage 2: gate-clean orders auto-submit; the
    # deterministic gate stays the only authority and exceptions go to scripts/notify.py.
    order_policy = ask if int(POLICY.get("autonomy_stage", 1)) == 1 else allow
    out += [{"name": t, **(order_policy if guard else deny)} for t in ORDER_TOOLS]
    out += [{"name": t, **deny} for t in DENY_TOOLS]
    return out


def mcp_toolset(body: dict, server_name: str) -> dict | None:
    return next((x for x in body["tools"]
                 if x["type"] == "mcp_toolset" and x.get("mcp_server_name") == server_name), None)


def template(name: str) -> dict:
    spec = AGENTS[name]
    model = dict(spec["model"])
    # D4 promotion: user-only one-line change tournament.promoted: red_team swaps the
    # champion/challenger models (families stay distinct). Code never writes `promoted`.
    if (POLICY.get("tournament") or {}).get("promoted") == "red_team" and \
            name in ("veto-red-team", "veto-red-team-challenger"):
        other = "veto-red-team-challenger" if name == "veto-red-team" else "veto-red-team"
        model = dict(AGENTS[other]["model"])
    builtin = [{"name": t, "enabled": t not in spec["builtin_off"],
                "permission_policy": {"type": "always_allow" if t not in spec["builtin_off"] else "always_deny"}}
               for t in BUILTIN]
    tools = [{"type": "agent_toolset_20260401", "configs": builtin},
             {"type": "mcp_toolset", "mcp_server_name": "Moomoo",
              "configs": mcp_configs(bool(spec.get("guard")), spec.get("tool_scope"))}]
    mcp_servers = [MOOMOO]
    vaults = {IDS["moomoo_oauth_vault_id"]: {"enabled": True}}
    if name in JEV_ROLES and JEV_READY:
        tools.append({"type": "mcp_toolset", "mcp_server_name": JEV_SERVER_NAME,
                      "configs": [{"name": JEV_TOOL, "enabled": True,
                                   "permission_policy": {"type": "always_allow"}}]})
        mcp_servers.append({"type": "http", "name": JEV_SERVER_NAME, "url": JEV_URL})
        vaults[JEV_VAULT_ID] = {"enabled": True}
    body = {
        "name": name,
        "description": spec["description"],
        "model": model,
        "environment_id": IDS["environment_id"],
        "system": system_prompt(spec.get("prompt_from", name)),
        "max_tool_rounds": spec["rounds"],
        "tools": tools,
        "managed_tool_config": {"enabled_tools": []},
        "mcp_servers": mcp_servers,
        "skills": [{"type": "custom", "skill_id": _id("skills", s), "enabled": True} for s in spec["skills"]],
        "vaults": vaults,
        "files": {SRC["id"]: {"enabled": True}},
        "environment_variables": {"VETO_TRADING_ENABLED": str(bool(POLICY.get("trading_enabled"))).lower()},
        "metadata": {"project": "veto", "policy_version": POLICY.get("version"), "source_commit": SRC["commit"],
                     "autonomy_stage": str(int(POLICY.get("autonomy_stage", 1))),
                     "deployment_status": "MANUAL_STAGE1" if POLICY.get("trading_enabled") else "MANUAL_ONLY_TRADING_DISABLED"},
    }
    if spec.get("coordinator"):
        body["multiagent"] = {"type": "coordinator", "agents": [
            {"type": "agent", "template_id": _id("templates", r), "name": r} for r in ROSTER]}
    return body


def phase_prompt(phase: str, entry: dict | None = None) -> str:
    entry = entry or {}
    pre, acct, extra = "", "", " --broker state/broker --quotes /tmp/quotes.json"
    if phase in ("orb", "stops"):
        pin = str(POLICY.get("accounts", {}).get("competition_id"))
        cycle = (f"cd /data/workspace/veto && python3 scripts/cycle.py --phase {phase} "
                 f"--account-state state/account.json{extra}")
        if phase == "orb":
            return (
                f"VETO scheduled phase: orb. Execute the following fast path in order without exploratory Read, "
                f"grep, ls, source inspection, or commentary between steps. (1) Run only this bootstrap command: "
                f"{BOOTSTRAP}. (2) Target only paper account {pin}; do not discover or substitute another account. "
                f"Call sim_trade_position_list once for account {pin} and immediately write its untouched successful "
                f"raw response to /tmp/quote-positions.json. This preliminary read is only for quote-symbol discovery, "
                f"not the broker snapshot. (3) Run `cd /data/workspace/veto && python3 scripts/broker_bridge.py symbols "
                f"orb @/tmp/quote-positions.json`; use only its `symbols` JSON field as the complete quote set. It "
                f"contains current positions plus actionable ARMED preclear intents, or SPY when both are empty. Call "
                f"quote_stock_quote exactly once for those symbols and immediately write the untouched raw response "
                f"to /tmp/quotes.json. (4) Immediately after that write, record fetch_start as the current Unix time "
                f"and, in one tool round, call sim_trade_position_list, sim_trade_history_order_list (all pages), and "
                f"sim_trade_cash_info for account {pin} in parallel. Immediately write the untouched successful final "
                f"responses to /tmp/positions.json, /tmp/orders.json, and /tmp/funds.json. (5) Run `cd "
                f"/data/workspace/veto && python3 scripts/broker_bridge.py --account {pin} snapshot "
                f"@/tmp/positions.json @/tmp/orders.json @/tmp/funds.json --observed-at <fetch_start>`. Do not inspect "
                f"code to confirm these instructions. If any broker read, pagination, account check, snapshot, symbol "
                f"selection, or quote validation fails, report HOLD and stop; never refresh a timestamp or invent "
                f"data. No analyst or red-team call in this phase: the script checks pre-cleared intents on closed "
                f"bars; hand only TRIGGERED intents with may_send to veto-guard. (6) Immediately run `{cycle}`. The "
                f"script refuses on holidays and outside the competition window; if it prints NO_ACTION, stop there. "
                f"Always report accounts_preflight when present and print compact JSON only."
            )
        return (
            f"VETO scheduled phase: stops. Execute the following fast path in order without exploratory Read, grep, "
            f"ls, source inspection, or commentary between steps. (1) Run only this bootstrap command: {BOOTSTRAP}. "
            f"(2) Target only paper account {pin}; do not discover or substitute another account. Record fetch_start "
            f"as the current Unix time and, in one tool round, call sim_trade_position_list, "
            f"sim_trade_history_order_list (all pages), and sim_trade_cash_info for account {pin} in parallel. "
            f"Immediately write the untouched successful raw responses to /tmp/positions.json, /tmp/orders.json, and "
            f"/tmp/funds.json. (3) Run `cd /data/workspace/veto && python3 scripts/broker_bridge.py --account {pin} "
            f"snapshot @/tmp/positions.json @/tmp/orders.json @/tmp/funds.json --observed-at <fetch_start>`. (4) Run "
            f"`cd /data/workspace/veto && python3 scripts/broker_bridge.py symbols stops @/tmp/positions.json`; use "
            f"only its `symbols` JSON field as the complete quote set. Call quote_stock_quote exactly once for those "
            f"symbols and immediately write the untouched raw response to /tmp/quotes.json. Do not inspect code to "
            f"confirm these instructions. If any broker read, pagination, account check, snapshot, symbol selection, "
            f"or quote validation fails, report HOLD and stop; never refresh a timestamp or invent data. (5) "
            f"Immediately run `{cycle}`. The script refuses on holidays and outside the competition window; if it "
            f"prints NO_ACTION, stop there. Always report accounts_preflight when present and print compact JSON only."
        )
    broker = ("Before the cycle, run risk_gate.py --print-config and use its pinned competition_id only. "
              "Record fetch_start = current Unix time, then call sim_trade_position_list, "
              "sim_trade_history_order_list (all pages), and sim_trade_cash_info for that exact paper account; "
              "write the successful raw JSON responses to /tmp/positions.json, /tmp/orders.json and "
              "/tmp/funds.json. Run python3 scripts/broker_bridge.py --account <PIN> snapshot "
              "@/tmp/positions.json @/tmp/orders.json @/tmp/funds.json --observed-at <fetch_start>. "
              "Also call quote_stock_quote for the phase's symbols from universe.yaml plus configured sleeve ETFs, "
              "and write the untouched raw response to /tmp/quotes.json; a missing/stale quote or market value "
              "must HOLD that proposal. If any broker read, pagination, account check or snapshot validation fails, "
              "do not run an entry phase; report HOLD. Never refresh a file timestamp to make old data look current. ")
    if phase == "premarket":
        pre = ("First call mcp__Moomoo__sim_trade_account_list and write its raw JSON result to "
               "/tmp/accounts.json (accounts preflight; never pin or trade an account from it). ")
        acct = " --accounts /tmp/accounts.json"
    if phase == "preclear":
        pre = ("This is the only ORB fan-out: after the script arms intents, review at most fanout.max_per_day "
               "intents (policy.yaml; highest RVOL first; the review command enforces the cap). For each, have "
               "veto-chart-analyst and veto-flow-analyst review it on their disjoint inputs (they never see each "
               "other's output), then veto-red-team with the proposal plus both analyst outputs, and record "
               "veto-red-team-challenger's verdict on the same inputs with python3 scripts/preclear.py "
               "challenge --id <ID> --output '<challenger JSON>' (logged to runs/<date>/challenger.jsonl; "
               "challenger never decides). Record each verdict with its full JSON: python3 scripts/preclear.py "
               "review --id <ID> --by chart_analyst|flow_analyst|red_team --verdict CLEAR|DOWNSIZE|VETO "
               "[--qty N] --output '<reviewer JSON>' --note '...'. The code committee combines them at trigger. ")
    if entry.get("flatten_scope") == "all":
        extra += " --flatten-scope all"
    return (f"VETO scheduled phase: {phase}. Follow your system prompt. {broker}{pre}Start with: "
            f"{BOOTSTRAP} && cd /data/workspace/veto && python3 scripts/cycle.py --phase {phase} "
            f"--account-state state/account.json{acct}{extra}. The script refuses on holidays and outside the "
            f"competition window; if it prints NO_ACTION, stop there, but always report "
            f"accounts_preflight when present. Print compact JSON only.")


AUTOPILOT_CRON = "*/5 9-16 * * 1-5"


def autopilot_tick_prompt() -> str:
    return (
        "VETO autopilot tick (cloud autonomy). Execute in order without exploratory Read, grep, ls, "
        f"source inspection, or commentary between steps. (1) Run only this bootstrap command: {BOOTSTRAP}. "
        f"(2) Run `cd /data/workspace/veto && python3 scripts/autopilot.py --src-name {SRC['name']}`. "
        'It prints compact JSON: either {"status": "NO_OP", ...} or {"due": [{"key", "phase", '
        '"instructions"} ...]}. (3) If NO_OP, print it and stop immediately: no broker calls, no orders. '
        "(4) Otherwise execute each due phase's instructions exactly as printed, in the given order; they "
        "are the standard VETO phase prompts. After a phase completes successfully, run `cd "
        "/data/workspace/veto && python3 scripts/autopilot.py --done <key>` with that phase's key. If a "
        "phase reports HOLD or fails, do not mark it done; you may still run any remaining stops or "
        "flatten phase (safety), then stop. Never originate a trade yourself: only the printed phase "
        "instructions, the deterministic risk gate and veto-guard may lead to an order. If any broker "
        "read or snapshot validation fails, report HOLD; never refresh a timestamp or invent data. "
        "Print compact JSON only."
    )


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
    # Stage-2 autopilot: ONE cron schedule drives the whole day in a single reuse_session
    # (T3-proven persistence), so preclear ARMED intents survive into orb and postmortem
    # sees the day's ledgers. The dispatcher (scripts/autopilot.py) decides each tick's phase.
    auto_cron = {"type": "cron", "expression": AUTOPILOT_CRON, "timezone": sch["timezone"]}
    out["autopilot"] = {
        "create": {
            "identity_id": IDS["identity_id"],
            "template_id": _id("templates", "veto-desk-chief"),
            "name": "veto-autopilot",
            "description": "VETO autopilot tick (every 5 min 09:00-16:55 ET Mon-Fri); dispatcher decides the phase",
            "initial_events": [{"type": "user.message", "content": autopilot_tick_prompt()}],
            "trigger_policy": {"type": "manual"},
            "execution": {"session_mode": "reuse_session", "max_concurrent_runs": 1,
                          "max_attempts": 1, "timeout_ms": 600000},
            "environment_id": IDS["environment_id"],
            "metadata": {"project": "veto", "phase": "autopilot", "model_tier": "strong",
                         "live_cron": AUTOPILOT_CRON, "delete_after": sch["delete_schedules_after"]},
        },
        "go_live": {"trigger_policy": auto_cron},
        "template": "veto-desk-chief",
    }
    return out


def validate(templates: dict, catalog: dict) -> list:
    models = {m["id"]: m for m in catalog["models"]}
    errs = []
    stage = int(POLICY.get("autonomy_stage", 1))
    if stage not in (1, 2):
        errs.append(f"policy: autonomy_stage must be 1 or 2, got {stage}")
    guard_order_policy = "always_ask" if stage == 1 else "always_allow"
    if JEV_PARTIAL:
        errs.append("jev_mcp: url and static_bearer_vault_id must be configured together")
    if JEV_URL and (not isinstance(JEV_URL, str) or not JEV_URL.startswith("https://") or not JEV_URL.endswith("/mcp")):
        errs.append("jev_mcp: url must be an https URL ending in /mcp")
    for name, t in templates.items():
        m = t["model"]
        if m["id"] not in models:
            errs.append(f"{name}: unknown model {m['id']}")
        elif m.get("effort") and m["effort"] not in (models[m["id"]].get("efforts") or []):
            errs.append(f"{name}: effort {m['effort']} unsupported by {m['id']}")
        moomoo = mcp_toolset(t, "Moomoo")
        if not moomoo:
            errs.append(f"{name}: missing Moomoo toolset")
            continue
        mcp = moomoo["configs"]
        names = [c["name"] for c in mcp]
        if len(names) != len(set(names)) or len(names) != PERMS["inventory_count"]:
            errs.append(f"{name}: Moomoo configs must list each of the {PERMS['inventory_count']} tools once")
        for c in mcp:
            if c["name"] in DENY_TOOLS and (c["enabled"] or c["permission_policy"]["type"] != "always_deny"):
                errs.append(f"{name}: {c['name']} must be hidden+denied")
            if c["name"] in ORDER_TOOLS:
                if name == "veto-guard" and (not c["enabled"] or c["permission_policy"]["type"] != guard_order_policy):
                    errs.append(f"guard: {c['name']} must be enabled+{guard_order_policy} in stage {stage}")
                if name != "veto-guard" and (c["enabled"] or c["permission_policy"]["type"] != "always_deny"):
                    errs.append(f"{name}: order tool {c['name']} must be hidden+denied")
        jev = mcp_toolset(t, JEV_SERVER_NAME)
        jev_server = next((s for s in t["mcp_servers"] if s.get("name") == JEV_SERVER_NAME), None)
        has_jev_vault = bool(JEV_VAULT_ID and JEV_VAULT_ID in t["vaults"])
        if name in JEV_ROLES and JEV_READY:
            expected = [{"name": JEV_TOOL, "enabled": True,
                         "permission_policy": {"type": "always_allow"}}]
            if not jev or jev["configs"] != expected or jev_server != {
                    "type": "http", "name": JEV_SERVER_NAME, "url": JEV_URL} or not has_jev_vault:
                errs.append(f"{name}: Jev tool, server and static bearer vault must be enabled exactly")
        elif jev or jev_server or has_jev_vault:
            errs.append(f"{name}: Jev must be absent outside configured red-team roles")
        if len(t["system"]) > 100000:
            errs.append(f"{name}: system prompt too long")
    fam = lambda i: i[0]  # noqa: E731 - catalog ids are family-prefixed (q*, d*, ...)
    red_fam = fam(templates["veto-red-team"]["model"]["id"])
    for a in ("veto-chart-analyst", "veto-flow-analyst"):
        if fam(templates[a]["model"]["id"]) == red_fam:
            errs.append(f"{a} and red-team must use different model families")
    if fam(templates["veto-red-team-challenger"]["model"]["id"]) == red_fam:
        errs.append("red-team challenger must use a different model family from the champion")
    # D1: prove the disjoint tool sets at the payload level (each analyst denied the other's data)
    for name, granted in (("veto-chart-analyst", CHART_TOOLS), ("veto-flow-analyst", FLOW_TOOLS)):
        cfg = {c["name"]: c for c in mcp_toolset(templates[name], "Moomoo")["configs"]}
        enabled = {n for n, c in cfg.items() if c["enabled"]}
        if enabled != set(granted):
            errs.append(f"{name}: enabled tools must be exactly its slice; extra={sorted(enabled - set(granted))} missing={sorted(set(granted) - enabled)}")
        for n, c in cfg.items():
            if n not in granted and (c["enabled"] or c["permission_policy"]["type"] != "always_deny"):
                errs.append(f"{name}: {n} outside its slice must be hidden+denied")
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