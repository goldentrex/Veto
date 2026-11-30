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
                           "builtin_off": ["Bash", "Write", "Edit"], "tool_scope": "chart",
                           "skills": ["veto-signal-engine", "veto-regime-radar"],
                           "description": "VETO Chart Analyst: price/volume/levels/indicators/regime only; fixed-JSON score. No news/flow tools. Never trades."},
    "veto-flow-analyst": {"model": {"id": "qmodel_latest_preview", "effort": "high"}, "rounds": 30,
                          "builtin_off": ["Bash", "Write", "Edit"], "tool_scope": "flow",
                          "skills": ["veto-signal-engine"],
                          "description": "VETO Flow Analyst: news/announcements/flow/sentiment/calendar + last price only; fixed-JSON score. No candles. Never trades."},
    "veto-red-team": {"model": {"id": "dfmodel", "effort": "high"}, "rounds": 20,
                      "builtin_off": ["Bash", "Write", "Edit"], "skills": ["veto-red-team-checklist"],
                      "description": "VETO Red Team: kill or keep each idea from both analyst outputs; veto/downsize only. Different model family from the analysts."},
    "veto-red-team-challenger": {"model": {"id": "gfmodel", "effort": "high"}, "rounds": 20,
                                 "builtin_off": ["Bash", "Write", "Edit"], "prompt_from": "veto-red-team",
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
    pre, acct, extra = "", "", (f" --broker state/broker --quotes /tmp/quotes.json "
                                f"--prepared-market /tmp/{phase}-market.json "
                                "--extra-symbols-file /tmp/quote-symbols.json")
    pin = str(POLICY.get("accounts", {}).get("competition_id"))
    broker = (
        f"Target only paper account {pin}; do not discover or substitute another account. "
        f"Call sim_trade_position_list once for account {pin} and write the untouched successful raw response "
        "to /tmp/quote-positions.json. This preliminary read is only for symbol discovery, not the snapshot. "
        f"Run `cd /data/workspace/veto && python3 scripts/broker_bridge.py symbols {phase} "
        "@/tmp/quote-positions.json --out /tmp/quote-symbols.json`; use only its symbols field, never "
        "ad-hoc universe parsing. Before fetching live quotes or the broker snapshot, run "
        "`cd /data/workspace/veto && python3 scripts/cycle.py "
        f"--prepare-market /tmp/{phase}-market.json --phase {phase} "
        "--account-state state/account.json --extra-symbols-file /tmp/quote-symbols.json`. "
        "If preparation fails, report HOLD and stop; if it prints "
        "NO_ACTION, stop. Historical loading must finish before live evidence is fetched. "
        "Call quote_stock_quote exactly once for those symbols and write the untouched raw response "
        "to /tmp/quotes.json. Immediately run `cd /data/workspace/veto && python3 scripts/broker_bridge.py "
        f"--account {pin} snapshot-start`. It returns a single-use capture path and three new response file paths; "
        "its receipt records the fetch start in code. Then, in one tool round, call sim_trade_position_list, "
        f"sim_trade_history_order_list (complete competition-window history, all pages), and sim_trade_cash_info for account {pin} in parallel. "
        "Write the untouched successful final responses to the corresponding paths from files, not old /tmp files. "
        "Immediately seal the capture and run the cycle in the ONE combined shell command below; "
        "do not insert another tool round between sealing and the cycle. If any broker read, pagination, "
        "account check, snapshot, symbol selection or quote validation fails, record HIGH using "
        f"`python3 scripts/notify.py --kind SNAPSHOT --phase {phase} --severity high --reason '<actual failure>'`, "
        "report HOLD and stop. On HOLD or an expired prepared market/capture, stop this phase for this tick; "
        "the next tick must repeat preparation, quote fetch, snapshot-start and all broker reads. "
        "Never reuse response files or edit a receipt, refresh a timestamp, re-prepare after live reads, "
        "or retry the cycle against the previous snapshot. Never invent data. "
    )
    if phase in ("orb", "stops"):
        pre = ("No analyst or red-team call in this phase: check pre-cleared intents on closed bars; "
               "hand only TRIGGERED intents with may_send to veto-guard. Breakouts expire when the next "
               "5-min bar closes; current price must remain beyond the range and within the fixed entry limit. ")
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
               "challenger never decides). Reviewers return JSON only; they cannot run Bash, Write or Edit. "
               "You alone run deterministic calculations and fastjudge and supply dated results to reviewers. "
               "You alone record responses by the actual delegated template; never trust a self-claimed role. "
               "Never put a challenger response in a champion slot or overwrite a conflicting review. "
               "Delegation must request the canonical contract: score/direction/three dated evidence items/"
               "invalidation/reviewer confidence for analysts; decision/reasons/downsize_factor for red team; "
               "each native batch row includes its supplied intent id. Never request stance/levels/events/notes "
               "or verdict/qty/reason substitutes. Preserve the ENTIRE returned JSON text unchanged. "
               "Never normalize, rewrite evidence, invent confidence or derive confidence from score. "
               "Record each champion response with python3 scripts/preclear.py "
               "review --id <ID> --by chart_analyst|flow_analyst|red_team "
               "--session-id <current QCA session id> --event-id <original reviewer response event id>. "
               "The CLI fetches authenticated platform events, verifies the actual champion template and selects "
               "the native row; never supply --response/--output/--verdict/--qty. Missing event access means HOLD; "
               "Use only the release-injected VETO_REVIEWER_EVENTS_URL and VETO_REVIEWER_EVENTS_KEY read-only gateway; "
               "Never seek QODER_PAT; never copy local credentials into the cloud workspace or fall back to hand-entered JSON. "
               "A malformed first response locks the intent to HOLD: never repair, delete or replace it. "
               "The code committee verifies raw receipts and combines them at trigger. ")
    if entry.get("flatten_scope") == "all":
        extra += " --flatten-scope all"
    preflight = pre if phase == "premarket" else ""
    followup = "" if phase == "premarket" else pre
    return (f"VETO scheduled phase: {phase}. Execute in order without exploratory Read, grep, ls, source inspection. "
            f"First run only {BOOTSTRAP}. {preflight}{broker}"
            f"`cd /data/workspace/veto && python3 scripts/broker_bridge.py --account {pin} snapshot "
            f"--capture <capture> && python3 scripts/cycle.py --phase {phase} "
            f"--account-state state/account.json{acct}{extra}`. {followup}The script refuses on holidays and outside the "
            f"competition window; if it prints NO_ACTION, stop there, but always report "
            "accounts_preflight when present. Follow the cycle's autonomy_stage and human_approval_required, "
            "never infer stage 1 from an old action or conversation. For READY_FOR_GUARD (stage 2), "
            "delegate every non-conditional verdict with may_send == true to veto-guard in this tick: "
            "match its proposal_id to the exact proposal in proposals_file and pass both proposal and verdict "
            "with adjusted_qty as the quantity ceiling and this phase's exact release bootstrap command. "
            "The Guard must run that bootstrap before reading canonical policy or executing scripts. "
            "Do not request human approval in stage 2. "
            "Preserve entry_signal, review_receipts and preclear_id in the exact proposal. "
            "The Guard must use risk_gate.py --prepare-order --quotes <fresh raw quote file> for entry re-gating, "
            "which checks the current quote, signal deadline and canonical raw reviewer receipts. "
            "For entries and reducing exits the Guard must use --prepare-order, send only the emitted exact "
            "broker_call.arguments (canonical remark included), then record the untouched response with "
            "broker_bridge.py submitted and reconcile raw history/positions with ingest. A prepared dispatch "
            "without broker confirmation is uncertain: never replay or resubmit it. Never hand-write fills or stops. "
            "Original decisions and notifications are append-only: corrections use veto.ledger.correction, never "
            "delete HOLD rows. Report audit_checkpoint and any integrity HOLD. "
            "The Guard must refresh evidence and re-gate the exact order before submitting; only the Guard "
            "may call order tools. Never delegate conditional, blocked or stale proposals, or replay a "
            "prior tick's approvals. Stage 1 READY_FOR_HUMAN_APPROVAL still requires explicit human consent. "
            "Report actual guard results; an acknowledgement is not a fill. If a required delegation fails, "
            "is missing, or returns HOLD, report HOLD and notify HIGH with kind GATE_BLOCK; do not mark "
            "the phase done and do not resubmit an uncertain order. Print compact JSON only.")


AUTOPILOT_CRON = "*/5 9-16 * * 1-5"
SAFETY_CRON = "*/5 9-16 * * 1-5"


def autopilot_tick_prompt() -> str:
    return (
        "VETO entry-lane autopilot tick (cloud autonomy). Stops and flatten run only on the independent "
        "safety schedule; never execute them in this lane. Execute in order without exploratory Read, "
        "grep, ls, source inspection, or commentary between steps. "
        f"(1) Run only this bootstrap command: {BOOTSTRAP}. "
        f"(2) Run `cd /data/workspace/veto && python3 scripts/autopilot.py --lane entries "
        f"--src-name {SRC['name']}`. "
        'It prints compact JSON: either {"status": "NO_OP", ...} or {"due": [{"key", "phase", '
        '"instructions"} ...]}. (3) If NO_OP, print it and stop immediately: no broker calls, no orders. '
        "(4) Otherwise execute each due phase's instructions exactly as printed, in the given order; they "
        "are the standard VETO phase prompts. READY_FOR_GUARD is not phase completion: finish the "
        "required veto-guard handoffs and report their actual results before marking the phase done. "
        "A missing or failed handoff is HOLD, not success. After a phase completes successfully, run `cd "
        "/data/workspace/veto && python3 scripts/autopilot.py --lane entries --done <key>` with that "
        "phase's key. If a phase reports HOLD or fails, do not mark it done; stop this lane. Never "
        "originate a trade yourself: only the printed phase instructions, the deterministic risk gate and "
        "veto-guard may lead to an order. If any broker read, prepared-market or snapshot validation "
        "fails, report HOLD and wait for the next tick's complete fresh-evidence sequence; never retry "
        "with cached responses, re-prepare after live reads, edit capture receipts, refresh a timestamp "
        "or invent data. Print compact JSON only."
    )


def safety_tick_prompt() -> str:
    return (
        "VETO safety-lane tick. This lane is independent of the entry/reviewer chain and owns only "
        "stops and flatten. Execute in order without exploratory Read, grep, ls, source inspection, or "
        f"commentary between steps. (1) Run only this bootstrap command: {BOOTSTRAP}. "
        f"(2) Run `cd /data/workspace/veto && python3 scripts/autopilot.py --lane safety "
        f"--src-name {SRC['name']}`. "
        'It prints compact JSON: either {"status": "NO_OP", ...} or {"due": [{"key", "phase", '
        '"instructions"} ...]}. (3) If NO_OP, print it and stop immediately: no broker calls, no orders. '
        "(4) Otherwise execute stops first and flatten second, exactly as printed. Never run premarket, "
        "preclear, orb, monitor, swing or postmortem in this lane. READY_FOR_GUARD is not phase "
        "completion: finish the required veto-guard handoffs and report actual results. A missing or "
        "failed handoff is HOLD, not success. After flatten completes successfully, run `cd "
        "/data/workspace/veto && python3 scripts/autopilot.py --lane safety --done flatten`; never mark "
        "stops done because it is polled every tick. If stops HOLD or fail, do not mark anything done; "
        "still attempt flatten when due because it is protective. If flatten HOLDs or fails, leave it "
        "due for the next independent safety tick. Never originate a trade yourself: only the printed "
        "phase instructions, the deterministic risk gate and veto-guard may lead to an order. If any "
        "broker read, prepared-market or snapshot validation fails, report HOLD and wait for the next "
        "tick's complete fresh-evidence sequence; never retry with cached responses, re-prepare after "
        "live reads, edit capture receipts, refresh a timestamp or invent data. Print compact JSON only."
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
    # The entry lane keeps one reuse_session so ARMED intents survive into orb. The
    # safety lane has its own reuse_session and cannot queue behind a long reviewer run.
    auto_cron = {"type": "cron", "expression": AUTOPILOT_CRON, "timezone": sch["timezone"]}
    out["autopilot"] = {
        "create": {
            "identity_id": IDS["identity_id"],
            "template_id": _id("templates", "veto-desk-chief"),
            "name": "veto-autopilot",
            "description": "VETO entry lane (every 5 min 09:00-16:55 ET Mon-Fri); excludes stops/flatten",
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
    safety_cron = {"type": "cron", "expression": SAFETY_CRON, "timezone": sch["timezone"]}
    out["safety"] = {
        "create": {
            "identity_id": IDS["identity_id"],
            "template_id": _id("templates", "veto-desk-chief-lite"),
            "name": "veto-safety",
            "description": "VETO safety lane (every 5 min 09:00-16:59 ET Mon-Fri); stops then flatten",
            "initial_events": [{"type": "user.message", "content": safety_tick_prompt()}],
            "trigger_policy": {"type": "manual"},
            "execution": {"session_mode": "reuse_session", "max_concurrent_runs": 1,
                          "max_attempts": 1, "timeout_ms": 300000},
            "environment_id": IDS["environment_id"],
            "metadata": {"project": "veto", "phase": "safety", "model_tier": "cheapest",
                         "live_cron": SAFETY_CRON, "delete_after": sch["delete_schedules_after"]},
        },
        "go_live": {"trigger_policy": safety_cron},
        "template": "veto-desk-chief-lite",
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
        if name in ("veto-chart-analyst", "veto-flow-analyst", "veto-red-team", "veto-red-team-challenger"):
            builtin = {c["name"]: c for c in t["tools"][0]["configs"]}
            for tool in ("Bash", "Write", "Edit"):
                if builtin[tool]["enabled"] or builtin[tool]["permission_policy"]["type"] != "always_deny":
                    errs.append(f"{name}: reviewer {tool} must be hidden+denied")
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