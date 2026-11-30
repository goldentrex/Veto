import json
import re

import pytest

import qca_payloads as qp


@pytest.fixture(scope="module")
def built():
    templates, sch, errs = qp.build(write=False)
    return templates, sch, errs


def test_no_validation_errors(built):
    assert built[2] == []


def test_models_in_live_catalog(built):
    catalog = {m["id"]: m for m in json.loads((qp.ROOT / "docs" / "qca-models.json").read_text())["models"]}
    for name, t in built[0].items():
        m = t["model"]
        assert m["id"] in catalog, name
        assert m["effort"] in catalog[m["id"]]["efforts"], name
        assert catalog[m["id"]]["price_factor"] <= 1, f"{name} uses an expensive model"


def test_order_tools_hidden_except_guard(monkeypatch):
    monkeypatch.setitem(qp.POLICY, "autonomy_stage", 1)
    templates, _, errs = qp.build(write=False)
    assert errs == []
    for name, t in templates.items():
        mcp = qp.mcp_toolset(t, "Moomoo")
        cfg = {c["name"]: c for c in mcp["configs"]}
        for tool in qp.ORDER_TOOLS:
            if name == "veto-guard":
                assert cfg[tool]["enabled"] and cfg[tool]["permission_policy"]["type"] == "always_ask"
            else:
                assert not cfg[tool]["enabled"] and cfg[tool]["permission_policy"]["type"] == "always_deny"


def test_guard_and_analysts_cannot_browse_or_write(built):
    t = built[0]
    off = lambda name: {c["name"] for c in t[name]["tools"][0]["configs"] if not c["enabled"]}  # noqa: E731
    for name in ("veto-chart-analyst", "veto-flow-analyst", "veto-red-team", "veto-red-team-challenger"):
        assert {"Bash", "Write", "Edit"} <= off(name)
        assert "scripts/preclear.py review" not in t[name]["system"]
    assert {"WebFetch", "WebSearch"} <= off("veto-guard")


def test_analyst_tool_lanes_are_disjoint_and_enforced(built):
    t = built[0]
    for name, granted, other in (("veto-chart-analyst", qp.CHART_TOOLS, qp.FLOW_TOOLS),
                                 ("veto-flow-analyst", qp.FLOW_TOOLS, qp.CHART_TOOLS)):
        cfg = {c["name"]: c for c in qp.mcp_toolset(t[name], "Moomoo")["configs"]}
        enabled = {n for n, c in cfg.items() if c["enabled"]}
        assert enabled == set(granted), name
        for tool in set(other) - set(granted):
            assert not cfg[tool]["enabled"] and cfg[tool]["permission_policy"]["type"] == "always_deny", (name, tool)
    assert "quote_cur_kline" in qp.CHART_TOOLS and "news_search" in qp.FLOW_TOOLS
    assert "news_search" not in qp.CHART_TOOLS and "quote_cur_kline" not in qp.FLOW_TOOLS


def test_challenger_same_prompt_different_cheap_family(built):
    t = built[0]
    champ, chall = t["veto-red-team"], t["veto-red-team-challenger"]
    assert chall["system"] == champ["system"]
    assert chall["model"]["id"] != champ["model"]["id"]
    assert chall["model"]["id"][0] != champ["model"]["id"][0]
    catalog = {m["id"]: m for m in json.loads((qp.ROOT / "docs" / "qca-models.json").read_text())["models"]}
    assert catalog[chall["model"]["id"]]["price_factor"] <= catalog[champ["model"]["id"]]["price_factor"]


def test_coordinators_have_roster(built):
    for name in ("veto-desk-chief", "veto-desk-chief-lite"):
        ma = built[0][name]["multiagent"]
        assert ma["type"] == "coordinator"
        assert [a["name"] for a in ma["agents"]] == qp.ROSTER
    assert "multiagent" not in built[0]["veto-guard"]


def test_different_families(built):
    assert built[0]["veto-chart-analyst"]["model"]["id"][0] != built[0]["veto-red-team"]["model"]["id"][0]
    assert built[0]["veto-flow-analyst"]["model"]["id"][0] != built[0]["veto-red-team"]["model"]["id"][0]


def test_system_prompts_present_and_bounded(built):
    for name, t in built[0].items():
        assert 500 < len(t["system"]) <= 100000, name
        assert "Paper only" in t["system"] or "paper" in t["system"].lower()


def test_no_secrets_only_placeholders(built):
    blob = json.dumps(built[0]) + json.dumps({k: v["create"] for k, v in built[1].items()})
    assert "github_repositories" not in blob and "authorization_token" not in blob
    assert not re.search(r"(ghp_[A-Za-z0-9]{20}|github_pat_|\bsk-[A-Za-z0-9]{16}|Bearer [A-Za-z0-9])", blob)


def test_schedules_created_manual_then_cron(built):
    sch = built[1]
    assert set(sch) == {"premarket", "preclear", "orb", "monitor", "swing", "flatten",
                        "flatten-halfday", "postmortem", "stops", "autopilot", "safety"}
    for key, s in sch.items():
        c = s["create"]
        assert c["trigger_policy"] == {"type": "manual"}, key
        assert c["execution"]["max_attempts"] in (1, 2)
        assert c["execution"]["max_concurrent_runs"] == 1
        assert c["initial_events"][0]["type"] == "user.message"
        if key in ("autopilot", "safety"):
            assert "scripts/autopilot.py" in c["initial_events"][0]["content"]
            assert c["execution"]["session_mode"] == "reuse_session"
        else:
            assert f"--phase {c['metadata']['phase']}" in c["initial_events"][0]["content"]
        tp = s["go_live"]["trigger_policy"]
        assert tp["type"] == "cron" and tp["timezone"] == "America/New_York"
        assert len(tp["expression"].split()) == 5
        if key == "flatten-halfday":
            assert tp["expression"] == "45 12 27 11 *"
        elif key == "autopilot":
            assert tp["expression"] == "*/5 9-16 * * 1-5"
        elif key == "safety":
            assert tp["expression"] == "*/5 9-16 * * 1-5"
        else:
            assert tp["expression"].endswith("1-5")


def test_autopilot_uses_strong_coordinator_and_one_session(built):
    auto = built[1]["autopilot"]
    assert auto["template"] == "veto-desk-chief"
    assert auto["create"]["template_id"] == qp.IDS["templates"]["veto-desk-chief"]
    msg = auto["create"]["initial_events"][0]["content"]
    assert "--lane entries" in msg and "--done <key>" in msg and "NO_OP" in msg
    assert "Stops and flatten run only on the independent safety schedule" in msg
    assert "Never originate a trade yourself" in msg
    assert auto["create"]["execution"] == {"session_mode": "reuse_session", "max_concurrent_runs": 1,
                                           "max_attempts": 1, "timeout_ms": 600000}


def test_safety_schedule_is_independent_bounded_and_owns_stops_flatten(built):
    safety = built[1]["safety"]
    assert safety["template"] == "veto-desk-chief-lite"
    assert safety["create"]["template_id"] == qp.IDS["templates"]["veto-desk-chief-lite"]
    assert safety["create"]["execution"] == {"session_mode": "reuse_session", "max_concurrent_runs": 1,
                                             "max_attempts": 1, "timeout_ms": 300000}
    msg = safety["create"]["initial_events"][0]["content"]
    assert "--lane safety" in msg and "stops first and flatten second" in msg
    assert "never mark stops done" in msg
    assert "Never run premarket, preclear, orb, monitor, swing or postmortem" in msg
    assert "independent safety tick" in msg


def test_strong_phases_use_strong_template(built):
    sch = built[1]
    for phase in ("premarket", "preclear", "swing"):
        assert sch[phase]["template"] == "veto-desk-chief"
    for phase in ("orb", "monitor", "stops", "flatten", "postmortem", "safety"):
        assert sch[phase]["template"] == "veto-desk-chief-lite"


def test_orb_waits_for_fifteen_minute_range(built):
    assert built[1]["orb"]["go_live"]["trigger_policy"]["expression"] == "51 9 * * 1-5"
    assert built[1]["preclear"]["go_live"]["trigger_policy"]["expression"] == "36 9 * * 1-5"


def test_orb_phase_has_no_fanout_and_preclear_records_reviews(built):
    orb = built[1]["orb"]["create"]["initial_events"][0]["content"]
    pre = built[1]["preclear"]["create"]["initial_events"][0]["content"]
    assert "No analyst or red-team call" in orb and "scripts/preclear.py review" in pre


def test_orb_and_stops_use_bounded_no_exploration_fast_path(built):
    schedules = built[1]
    assert schedules["orb"]["create"]["execution"]["timeout_ms"] == 600000
    assert schedules["stops"]["create"]["execution"]["timeout_ms"] == 300000
    for phase in ("orb", "stops"):
        msg = schedules[phase]["create"]["initial_events"][0]["content"]
        assert "without exploratory Read, grep, ls, source inspection" in msg
        assert "in one tool round" in msg and "in parallel" in msg
        assert "quote_stock_quote exactly once" in msg
        assert "<PIN>" not in msg
        assert msg.index("broker_bridge.py symbols") < msg.index(f"scripts/cycle.py --phase {phase}")
    orb = schedules["orb"]["create"]["initial_events"][0]["content"]
    assert "broker_bridge.py symbols orb @/tmp/quote-positions.json --out /tmp/quote-symbols.json" in orb
    assert orb.count("sim_trade_position_list") == 2
    assert orb.index("quote_stock_quote exactly once") < orb.index("snapshot-start")
    assert orb.index("snapshot --capture <capture> && python3 scripts/cycle.py") < orb.index("scripts/cycle.py --phase orb")
    stops = schedules["stops"]["create"]["initial_events"][0]["content"]
    assert "broker_bridge.py symbols stops @/tmp/quote-positions.json" in stops
    for phase, schedule in schedules.items():
        if phase in ("autopilot", "safety"):
            continue
        msg = schedule["create"]["initial_events"][0]["content"]
        assert msg.index("quote_stock_quote exactly once") < msg.index("snapshot-start")
        assert msg.index("--capture <capture>") < msg.index("scripts/cycle.py --phase")
        assert "--observed-at" not in msg and "record fetch_start" not in msg
        assert "stop this phase for this tick" in msg
        assert "Never reuse response files or edit a receipt" in msg
        assert "never ad-hoc universe parsing" in msg
        phase = schedule["create"]["metadata"]["phase"]
        preparation = f"scripts/cycle.py --prepare-market /tmp/{phase}-market.json --phase {phase}"
        assert msg.index(preparation) < msg.index("quote_stock_quote exactly once")
        assert "--extra-symbols-file /tmp/quote-symbols.json" in msg
        assert f"--prepared-market /tmp/{phase}-market.json --extra-symbols-file /tmp/quote-symbols.json" in msg


def test_guard_system_requires_canonical_workspace_and_fresh_capture():
    text = qp.system_prompt("veto-guard")
    assert "canonical `/data/workspace/veto` scripts" in text
    assert "never sanitized" in text
    assert "snapshot-start" in text and "snapshot --capture <capture>" in text
    assert "never edit its receipt, reuse old responses" in text
    assert "--observed-at" not in text
    assert "the policy's approval mode" in text
    assert "stage-1 human approval" not in text
    assert "exact release bootstrap command supplied by the Desk Chief" in text
    assert "missing or failed bootstrap means HOLD" in text


def test_jev_absent_until_url_and_vault_are_configured(monkeypatch):
    monkeypatch.setattr(qp, "JEV_URL", None)
    monkeypatch.setattr(qp, "JEV_VAULT_ID", None)
    monkeypatch.setattr(qp, "JEV_READY", False)
    monkeypatch.setattr(qp, "JEV_PARTIAL", False)
    templates, _, errs = qp.build(write=False)
    assert errs == []
    for name, template in templates.items():
        assert qp.mcp_toolset(template, qp.JEV_SERVER_NAME) is None, name
        assert not any(server["name"] == qp.JEV_SERVER_NAME for server in template["mcp_servers"]), name


def test_jev_is_available_only_to_red_team_roles(monkeypatch):
    url = "https://veto-jev-mcp.example.workers.dev/mcp"
    vault_id = "vault_static_bearer_test"
    monkeypatch.setattr(qp, "JEV_URL", url)
    monkeypatch.setattr(qp, "JEV_VAULT_ID", vault_id)
    monkeypatch.setattr(qp, "JEV_READY", True)
    monkeypatch.setattr(qp, "JEV_PARTIAL", False)
    templates, _, errs = qp.build(write=False)
    assert errs == []
    for name, template in templates.items():
        toolset = qp.mcp_toolset(template, qp.JEV_SERVER_NAME)
        server = next((s for s in template["mcp_servers"] if s["name"] == qp.JEV_SERVER_NAME), None)
        if name in qp.JEV_ROLES:
            assert toolset["configs"] == [{"name": qp.JEV_TOOL, "enabled": True,
                                           "permission_policy": {"type": "always_allow"}}]
            assert server == {"type": "http", "name": qp.JEV_SERVER_NAME, "url": url}
            assert template["vaults"][vault_id] == {"enabled": True}
        else:
            assert toolset is None and server is None and vault_id not in template["vaults"]


def test_partial_jev_configuration_fails_closed(monkeypatch):
    monkeypatch.setattr(qp, "JEV_URL", "https://veto-jev-mcp.example.workers.dev/mcp")
    monkeypatch.setattr(qp, "JEV_VAULT_ID", None)
    monkeypatch.setattr(qp, "JEV_READY", False)
    monkeypatch.setattr(qp, "JEV_PARTIAL", True)
    _, _, errs = qp.build(write=False)
    assert any("must be configured together" in error for error in errs)


def test_written_files_match_build(built):
    for name, t in built[0].items():
        on_disk = json.loads((qp.OUT / f"{name}.template.json").read_text())
        assert on_disk == t, f"{name}: regenerate with python scripts/qca_payloads.py"

def test_deny_list_on_every_template(built):
    for name, t in built[0].items():
        cfg = {c["name"]: c for c in qp.mcp_toolset(t, "Moomoo")["configs"]}
        assert len(cfg) == qp.PERMS["inventory_count"], name
        for tool in qp.DENY_TOOLS:
            assert not cfg[tool]["enabled"] and cfg[tool]["permission_policy"]["type"] == "always_deny", (name, tool)
        assert not any(n.startswith("mcp__") for n in cfg), name


def test_cheapest_capable_for_chief_and_guard(built):
    for name in ("veto-desk-chief", "veto-guard"):
        assert built[0][name]["model"]["id"] == "qfmodel"


def _guard_order_cfg(templates):
    mcp = qp.mcp_toolset(templates["veto-guard"], "Moomoo")
    return {c["name"]: c for c in mcp["configs"] if c["name"] in qp.ORDER_TOOLS}


def test_stage2_guard_auto_allow_and_validates(monkeypatch):
    monkeypatch.setitem(qp.POLICY, "autonomy_stage", 2)
    templates, _, errs = qp.build(write=False)
    assert errs == []
    for tool, c in _guard_order_cfg(templates).items():
        assert c["enabled"] and c["permission_policy"]["type"] == "always_allow", tool
    assert templates["veto-guard"]["metadata"]["autonomy_stage"] == "2"
    assert all(isinstance(v, str) or v is None for v in templates["veto-guard"]["metadata"].values())
    # non-guard templates keep order tools hidden+denied in stage 2
    for name, t in templates.items():
        if name == "veto-guard":
            continue
        cfg = {c["name"]: c for c in qp.mcp_toolset(t, "Moomoo")["configs"]}
        for tool in qp.ORDER_TOOLS:
            assert not cfg[tool]["enabled"] and cfg[tool]["permission_policy"]["type"] == "always_deny"


def test_phase_prompts_require_current_stage_guard_handoff_before_completion():
    for phase in ("premarket", "preclear", "orb", "monitor", "swing", "stops", "flatten", "postmortem"):
        text = qp.phase_prompt(phase)
        assert "Follow the cycle's autonomy_stage and human_approval_required" in text
        assert "For READY_FOR_GUARD (stage 2)" in text
        assert "non-conditional verdict with may_send == true to veto-guard in this tick" in text
        assert "exact proposal in proposals_file" in text
        assert "adjusted_qty as the quantity ceiling" in text
        assert "this phase's exact release bootstrap command" in text
        assert "run that bootstrap before reading canonical policy" in text
        assert "Do not request human approval in stage 2" in text
        assert "Stage 1 READY_FOR_HUMAN_APPROVAL still requires explicit human consent" in text
        assert "do not mark the phase done" in text
        assert "do not resubmit an uncertain order" in text
    tick = qp.autopilot_tick_prompt()
    assert tick.index("required veto-guard handoffs") < tick.index("--done <key>")
    assert "A missing or failed handoff is HOLD, not success" in tick
    system = qp.system_prompt("veto-desk-chief")
    assert "READY_FOR_GUARD" in system and "Report `autonomy_stage`" in system
    assert '"human_approval_required":true' not in system
    assert "current phase's release bootstrap command, unchanged" in system


def test_preclear_prompt_requires_native_authenticated_reviewer_outputs():
    text = qp.phase_prompt("preclear")
    assert "score/direction/three dated evidence items/invalidation/reviewer confidence" in text
    assert "decision/reasons/downsize_factor" in text
    assert "each native batch row includes its supplied intent id" in text
    assert "Never normalize, rewrite evidence, invent confidence or derive confidence from score" in text
    assert "--session-id <current QCA session id> --event-id <original reviewer response event id>" in text
    assert "never supply --response/--output/--verdict/--qty" in text
    assert "Missing event access means HOLD" in text
    assert "never copy local credentials into the cloud workspace" in text
    assert "A malformed first response locks the intent to HOLD" in text


def test_entry_handoff_preserves_current_signal_and_original_receipts():
    for phase in ("orb", "stops", "monitor", "swing"):
        text = qp.phase_prompt(phase)
        assert "Preserve entry_signal, review_receipts and preclear_id" in text
        assert "risk_gate.py --prepare-order --quotes <fresh raw quote file>" in text
        assert "current quote, signal deadline and canonical raw reviewer receipts" in text
        assert "Never delegate conditional, blocked or stale proposals" in text


def test_stage2_rejects_always_ask_guard(monkeypatch):
    monkeypatch.setitem(qp.POLICY, "autonomy_stage", 2)
    templates, _, _ = qp.build(write=False)
    catalog = json.loads((qp.ROOT / "docs" / "qca-models.json").read_text())
    for c in _guard_order_cfg(templates).values():
        c["permission_policy"]["type"] = "always_ask"
    errs = qp.validate(templates, catalog)
    assert any("stage 2" in e and "always_allow" in e for e in errs)


def test_stage1_rejects_always_allow_guard(monkeypatch):
    import copy
    monkeypatch.setitem(qp.POLICY, "autonomy_stage", 1)
    templates, _, errs = qp.build(write=False)
    assert errs == []
    templates = copy.deepcopy(templates)
    catalog = json.loads((qp.ROOT / "docs" / "qca-models.json").read_text())
    for c in _guard_order_cfg(templates).values():
        c["permission_policy"]["type"] = "always_allow"
    errs = qp.validate(templates, catalog)
    assert any("stage 1" in e and "always_ask" in e for e in errs)


def test_unknown_stage_fail_closed(monkeypatch):
    monkeypatch.setitem(qp.POLICY, "autonomy_stage", 3)
    _, _, errs = qp.build(write=False)
    assert any("autonomy_stage must be 1 or 2" in e for e in errs)
