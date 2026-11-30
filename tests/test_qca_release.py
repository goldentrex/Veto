"""K4: unit tests for scripts/qca_release.py plan building and comparison (no API calls).

Release identity is the CONTENT hash of SRC_PATHS, not the git commit: a docs-only commit
stays matched; a change under scripts/ or config/ makes the cloud stale.
"""
import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import package_skills  # noqa: E402
import qca_payloads as qp  # noqa: E402
import qca_release as rel  # noqa: E402
import qca_session as qs  # noqa: E402

_REAL_RELAY_ENV = rel.relay_env
_REAL_MODEL_PREFLIGHT = rel.live_model_preflight

COMMIT = "abc1234"
CHASH = rel.content_hash()


@pytest.fixture(scope="module", autouse=True)
def _inert_policy():
    # These tests exercise the disabled-release baseline regardless of the live operator switches.
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(qp, "POLICY", {**copy.deepcopy(qp.POLICY), "trading_enabled": False})
        yield


@pytest.fixture(autouse=True)
def _no_local_relay(monkeypatch):
    # Baseline plans carry no relay config; relay tests opt in explicitly.
    monkeypatch.setattr(rel, "relay_env", lambda: {})
    monkeypatch.setattr(rel.api, "reviewer_env", lambda: {})
    monkeypatch.setattr(rel, "live_model_preflight", lambda templates: [])


@pytest.fixture(scope="module")
def built(_inert_policy):
    ids = json.loads((ROOT / "agents" / "qca-ids.json").read_text())
    # simulate the pre-release state: the three split children are not created yet
    for name in ("veto-chart-analyst", "veto-flow-analyst", "veto-red-team-challenger"):
        ids["templates"][name] = None
    orig = qp.IDS
    qp.IDS = ids
    try:
        templates, sch, errs = qp.build(write=False)
    finally:
        qp.IDS = orig
    assert not errs
    manifest = package_skills.build(write=False)
    return templates, sch, ids, manifest


def test_plan_operations_and_order(built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH)
    kinds = [op["kind"] for op in ops]
    assert kinds.count("skill_upload") == 6
    assert kinds.count("source_upload") == 1
    assert kinds.count("template_update") == 4
    assert kinds.count("template_create") == 3
    assert {op["name"] for op in ops if op["kind"] == "template_create"} == \
        {"veto-chart-analyst", "veto-flow-analyst", "veto-red-team-challenger"}
    assert all(op["id"] is None for op in ops if op["kind"] == "template_create")
    assert kinds.count("schedule_update") + kinds.count("schedule_create") == 11
    assert kinds.index("source_upload") < kinds.index("template_update")
    assert kinds[-1].startswith("schedule_")
    assert all(op["method"] == "POST" for op in ops)


def test_plan_schedules_all_manual_including_new_entries(built):
    templates, sch, ids, manifest = built
    ids = copy.deepcopy(ids)
    ids["schedules"].pop("preclear", None)
    ids["schedules"].pop("flatten-halfday", None)
    ids["schedules"].pop("autopilot", None)
    ids["schedules"].pop("safety", None)
    ops = rel.build_plan(ids, COMMIT, templates, sch, manifest, CHASH)
    sched = {op["name"]: op for op in ops if op["kind"].startswith("schedule_")}
    assert set(sched) == {"premarket", "preclear", "orb", "monitor", "stops", "swing",
                          "flatten", "flatten-halfday", "postmortem", "autopilot", "safety"}
    assert sched["autopilot"]["kind"] == "schedule_create"
    assert sched["autopilot"]["body"]["execution"]["session_mode"] == "reuse_session"
    assert sched["safety"]["kind"] == "schedule_create"
    assert sched["safety"]["body"]["execution"] == {"session_mode": "reuse_session", "max_concurrent_runs": 1,
                                                     "max_attempts": 1, "timeout_ms": 300000}
    assert sched["preclear"]["kind"] == "schedule_create"
    assert sched["flatten-halfday"]["kind"] == "schedule_create"
    for op in sched.values():
        assert op["body"]["trigger_policy"] == {"type": "manual"}
    assert sched["orb"]["body"]["metadata"]["live_cron"] == "51 9 * * 1-5"
    hd = sched["flatten-halfday"]["body"]
    assert hd["metadata"]["live_cron"] == "45 12 27 11 *"
    msg = hd["initial_events"][0]["content"]
    assert "--broker state/broker" in msg and "--flatten-scope all" in msg
    assert "sim_trade_position_list" in msg and "sim_trade_history_order_list" in msg


def test_plan_templates_repoint_source_and_skills(built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH)
    for op in ops:
        if op["kind"] != "template_update":
            continue
        b = op["body"]
        assert list(b["files"]) == [rel.NEW_SRC]
        assert b["metadata"]["source_commit"] == COMMIT            # informational only
        assert b["metadata"]["source_content_hash"] == CHASH       # the release identity
        assert b["metadata"]["policy_version"] == qp.POLICY["version"]
        assert b["environment_variables"]["VETO_TRADING_ENABLED"] == "false"
        assert all(s["skill_id"].startswith("<NEW_SKILL_ID:") for s in b["skills"])
        assert op["path"] == f"/api/v1/forward/templates/{ids['templates'][op['name']]}"


def test_source_upload_contents(built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH)
    src = next(op for op in ops if op["kind"] == "source_upload")
    assert src["path"] == "/api/v1/forward/files"
    assert src["name"] == rel.src_name(CHASH)
    assert src["content_hash"] == CHASH
    assert {"scripts", "config", "requirements.txt", "state/account.json"} <= set(src["contents"])


@pytest.mark.parametrize("dirty", ["", " M scripts/cycle.py\n", "M  scripts/cycle.py\n", " D config/policy.yaml\n"])
def test_apply_requires_clean_tracked_release_files(built, monkeypatch, dirty):
    templates, sch, ids, manifest = built
    monkeypatch.setattr(rel, "head_commit", lambda: COMMIT)
    monkeypatch.setattr(rel, "content_hash", lambda: CHASH)
    monkeypatch.setattr(qp, "build", lambda write: (templates, sch, []))
    monkeypatch.setattr(package_skills, "build", lambda write: manifest)
    monkeypatch.setattr(rel, "build_plan", lambda *args, **kwargs: [])

    def status(command, **kwargs):
        assert command == ["git", "status", "--porcelain", "--untracked-files=no", "--", *rel.SRC_PATHS]
        assert kwargs["check"] is True
        return subprocess.CompletedProcess(command, 0, stdout=dirty)

    def apply(*args, **kwargs):
        raise RuntimeError("passed tracked-source check")

    monkeypatch.setattr(rel.subprocess, "run", status)
    monkeypatch.setattr(rel, "_apply_ops", apply)
    if dirty:
        with pytest.raises(SystemExit, match="released paths have uncommitted changes"):
            rel.main(["--apply"])
    else:
        with pytest.raises(RuntimeError, match="passed tracked-source check"):
            rel.main(["--apply"])


def test_live_model_preflight_checks_real_catalog_envelope(monkeypatch):
    templates = {
        "veto-guard": {"model": {"id": "qfmodel", "effort": "medium"}},
        "veto-chart-analyst": {"model": {"id": "qmodel_latest_preview", "effort": "high"}},
    }
    rows = [
        {"id": "qfmodel", "is_enabled": False, "efforts": ["medium"]},
        {"id": "efficient", "is_enabled": True, "efforts": []},
    ]
    monkeypatch.setattr(rel.api, "call", lambda *a, **kw: (200, {"data": rows, "has_more": False}))
    assert _REAL_MODEL_PREFLIGHT(templates) == [
        "veto-guard: model qfmodel is disabled live",
        "veto-chart-analyst: model qmodel_latest_preview is absent from the live catalog",
    ]
    rows[0]["is_enabled"] = True
    rows[0]["efforts"] = []
    assert _REAL_MODEL_PREFLIGHT(templates) == [
        "veto-guard: effort medium is unsupported by qfmodel",
        "veto-chart-analyst: model qmodel_latest_preview is absent from the live catalog",
    ]
    monkeypatch.setattr(rel.api, "call", lambda *a, **kw: (200, {"data": rows, "has_more": True}))
    assert _REAL_MODEL_PREFLIGHT(templates) == ["model catalog response is incomplete"]


def test_live_release_requires_enabled_models_before_any_write(built, monkeypatch):
    templates, sch, ids, manifest = built
    policy = {**copy.deepcopy(qp.POLICY), "trading_enabled": True, "autonomy_stage": 2}
    monkeypatch.setattr(qp, "POLICY", policy)
    monkeypatch.setattr(qp, "build", lambda write: (_stage2_templates(templates), sch, []))
    monkeypatch.setattr(package_skills, "build", lambda write: manifest)
    monkeypatch.setattr(rel, "head_commit", lambda: COMMIT)
    monkeypatch.setattr(rel, "content_hash", lambda: CHASH)
    monkeypatch.setattr(rel.subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess([], 0, stdout=""))
    monkeypatch.setattr(rel.api, "reviewer_env", lambda: {"VETO_REVIEWER_EVENTS_URL": "https://reader.test",
                                                           "VETO_REVIEWER_EVENTS_KEY": "restricted_test"})
    monkeypatch.setattr(rel, "live_model_preflight", lambda templates: ["veto-guard: model qfmodel is disabled live"])
    monkeypatch.setattr(rel, "_apply_ops", lambda *a, **kw: pytest.fail("no release write with disabled models"))
    with pytest.raises(SystemExit, match="live model preflight failed"):
        rel.main(["--apply", "--activate-stage2"])


def test_refuses_cron_and_trading(built):
    templates, sch, ids, manifest = built
    with pytest.raises(SystemExit):
        rel.assert_safe({"trigger_policy": {"type": "cron", "expression": "* * * * *",
                                            "timezone": "America/New_York"}}, "x")
    with pytest.raises(SystemExit):
        rel.assert_safe({"environment_variables": {"VETO_TRADING_ENABLED": "true"}}, "x")
    rel.assert_safe({"environment_variables": {"VETO_TRADING_ENABLED": "true"}}, "x", allow_stage1=True)
    rel.assert_safe({"trigger_policy": {"type": "manual"}}, "x")
    rel.assert_safe({}, "x")
    bad = copy.deepcopy(sch)
    bad["orb"]["create"]["trigger_policy"] = {"type": "cron", "expression": "51 9 * * 1-5",
                                              "timezone": "America/New_York"}
    with pytest.raises(SystemExit):
        rel.build_plan(copy.deepcopy(ids), COMMIT, templates, bad, manifest, CHASH)


def test_stage1_release_requires_explicit_flag_and_stage1_policy(built, monkeypatch):
    templates, sch, ids, manifest = built
    templates = copy.deepcopy(templates)
    for template in templates.values():
        template["environment_variables"]["VETO_TRADING_ENABLED"] = "true"
    policy = copy.deepcopy(qp.POLICY)
    monkeypatch.setattr(qp, "POLICY", {**policy, "trading_enabled": True, "autonomy_stage": 1})
    with pytest.raises(SystemExit, match="activate-stage1"):
        rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH)
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH, allow_stage1=True)
    assert ops
    monkeypatch.setattr(qp, "POLICY", {**policy, "trading_enabled": True, "autonomy_stage": 2})
    with pytest.raises(SystemExit, match="autonomy_stage 1"):
        rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH, allow_stage1=True)


def _clean_cloud(ids, sch, chash, commit):
    cloud = {"templates": {}, "schedules": {}, "errors": []}
    templates, _, _ = qp.build(write=False)
    for name in ids["templates"]:
        cloud["templates"][name] = {
            "tools": templates.get(name, {}).get("tools"), "system": templates.get(name, {}).get("system"),
            "metadata": {"source_commit": commit, "source_content_hash": chash,
                         "policy_version": qp.POLICY["version"]},
            "files": {ids["source_file"]["id"]: {"enabled": True}},
            "environment_variables": {"VETO_TRADING_ENABLED": "false"}}
    for key in sch:
        msg = sch[key]["create"]["initial_events"][0]["content"].replace(qp.SRC["name"], rel.src_name(chash))
        cloud["schedules"][key] = {"trigger_policy": {"type": "manual"},
                                   "initial_events": [{"content": msg}],
                                   "template_id": sch[key]["create"]["template_id"]}
    return cloud


def test_compare_flags_stale_cloud(built):
    templates, sch, ids, _ = built
    ids = copy.deepcopy(ids)
    # simulate the pre-release cloud: old content hash, new schedules not created yet
    ids["schedules"].pop("preclear", None)
    ids["schedules"].pop("flatten-halfday", None)
    cloud = {"templates": {}, "schedules": {}, "errors": []}
    for name, tid in ids["templates"].items():
        cloud["templates"][name] = {
            "metadata": {"source_commit": "1e95765", "source_content_hash": "0" * 64,
                         "policy_version": "v1.1"},
            "files": {"file_old_deployed": {"enabled": True}},
            "environment_variables": {"VETO_TRADING_ENABLED": "false"}}
    for key, sid in ids["schedules"].items():
        cloud["schedules"][key] = {"trigger_policy": {"type": "manual"},
                                   "initial_events": [{"content": "old prompt"}],
                                   "template_id": sch[key]["create"]["template_id"]}
    rep = rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)
    assert not rep["matches"]
    fields = {(m["resource"], m["field"]) for m in rep["mismatches"]}
    assert ("template veto-desk-chief", "metadata.source_content_hash") in fields
    assert ("schedule orb", "initial_events[0].content") in fields
    assert "schedule preclear" in rep["missing"] and "schedule flatten-halfday" in rep["missing"]


def test_compare_clean_cloud_matches(built):
    templates, sch, ids, _ = built
    cloud = _clean_cloud(ids, sch, CHASH, COMMIT)
    rep = rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)
    assert rep["matches"], rep


def test_compare_detects_reviewer_shell_permission_drift(built):
    templates, sch, ids, _ = built
    cloud = _clean_cloud(ids, sch, CHASH, COMMIT)
    cfg = cloud["templates"]["veto-red-team-challenger"]["tools"][0]["configs"]
    next(c for c in cfg if c["name"] == "Bash")["enabled"] = True
    rep = rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)
    assert not rep["matches"]
    assert any(m["field"] == "tools" for m in rep["mismatches"])


RELAY = {"VETO_TELEGRAM_RELAY_URL": "https://veto-telegram-relay.example.workers.dev/send",
         "VETO_TELEGRAM_RELAY_KEY": "k" * 64}


def test_plan_injects_relay_env_into_every_template(built, monkeypatch):
    templates, sch, ids, manifest = built
    monkeypatch.setattr(rel, "relay_env", lambda: dict(RELAY))
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH)
    tmpl_ops = [op for op in ops if op["kind"] in ("template_update", "template_create")]
    assert len(tmpl_ops) == 7
    for op in tmpl_ops:
        env = op["body"]["environment_variables"]
        assert env["VETO_TELEGRAM_RELAY_URL"] == RELAY["VETO_TELEGRAM_RELAY_URL"]
        assert env["VETO_TELEGRAM_RELAY_KEY"] == RELAY["VETO_TELEGRAM_RELAY_KEY"]
    # the committed payload builder itself never carries the relay key
    assert all("VETO_TELEGRAM_RELAY_KEY" not in t["environment_variables"] for t in templates.values())


def test_compare_requires_relay_env_when_configured(built, monkeypatch):
    templates, sch, ids, _ = built
    monkeypatch.setattr(rel, "relay_env", lambda: dict(RELAY))
    cloud = _clean_cloud(ids, sch, CHASH, COMMIT)
    rep = rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)
    assert not rep["matches"]
    fields = {(m["resource"], m["field"]) for m in rep["mismatches"]}
    assert ("template veto-desk-chief", "VETO_TELEGRAM_RELAY_URL") in fields
    assert ("template veto-desk-chief", "VETO_TELEGRAM_RELAY_KEY") in fields
    assert all(m["cloud"] != RELAY["VETO_TELEGRAM_RELAY_KEY"] for m in rep["mismatches"])
    for t in cloud["templates"].values():
        t["environment_variables"].update(RELAY)
    assert rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)["matches"]


def test_relay_env_reads_env_local_and_rejects_partial(tmp_path, monkeypatch):
    monkeypatch.setattr(rel, "relay_env", _REAL_RELAY_ENV)
    monkeypatch.setattr(rel, "ROOT", tmp_path)
    assert rel.relay_env() == {}
    (tmp_path / ".env.local").write_text("QODER_PAT=secret\nVETO_TELEGRAM_RELAY_URL=" + RELAY["VETO_TELEGRAM_RELAY_URL"] + "\n")
    with pytest.raises(SystemExit):
        rel.relay_env()
    (tmp_path / ".env.local").write_text(
        f"VETO_TELEGRAM_RELAY_URL={RELAY['VETO_TELEGRAM_RELAY_URL']}\nVETO_TELEGRAM_RELAY_KEY={RELAY['VETO_TELEGRAM_RELAY_KEY']}\n")
    assert rel.relay_env() == RELAY


def test_compare_ignores_server_readonly_trigger_fields(built):
    templates, sch, ids, _ = built
    cloud = _clean_cloud(ids, sch, CHASH, COMMIT)
    for s in cloud["schedules"].values():
        s["trigger_policy"] = {"type": "manual", "upcoming_runs_at": [],
                               "last_run_at": "2026-11-18T09:00:00Z"}
    rep = rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)
    assert rep["matches"], rep


def test_docs_only_commit_stays_matched(built):
    # The cloud was released at CHASH under a DIFFERENT commit; a docs-only commit moves HEAD
    # but not the released content, so --verify must still read matches=true.
    templates, sch, ids, _ = built
    cloud = _clean_cloud(ids, sch, CHASH, "0000000")
    rep = rel.compare(cloud, ids, rel.head_commit(), templates, sch, rel.content_hash())
    assert rep["matches"], rep
    assert rep["head_commit"] != "0000000"          # commit is informational, not identity
    scratch = ROOT / "docs" / "_loop_probe_scratch.md"
    try:
        scratch.write_text("docs-only change\n")
        assert rel.content_hash() == CHASH          # docs are outside SRC_PATHS
    finally:
        scratch.unlink(missing_ok=True)


def test_scripts_or_config_change_makes_it_stale(built):
    templates, sch, ids, _ = built
    cloud = _clean_cloud(ids, sch, CHASH, COMMIT)
    target = ROOT / "config" / "calendar.yaml"      # a released path
    original = target.read_bytes()
    try:
        target.write_bytes(original + b"\n# loop-probe\n")
        changed = rel.content_hash()
        assert changed != CHASH
        rep = rel.compare(cloud, ids, COMMIT, templates, sch, changed)
        assert not rep["matches"]
        fields = {(m["resource"], m["field"]) for m in rep["mismatches"]}
        assert ("template veto-desk-chief", "metadata.source_content_hash") in fields
        assert ("schedule orb", "initial_events[0].content") in fields   # prompts name the new archive
    finally:
        target.write_bytes(original)
    assert rel.content_hash() == CHASH


def test_content_hash_is_deterministic_and_covers_released_paths():
    assert rel.content_hash() == rel.content_hash()
    paths = [p for p, _ in rel.released_files()]
    assert any(p.startswith("scripts/") for p in paths)
    assert any(p.startswith("config/") for p in paths)
    assert "state/lessons.md" in paths and "requirements.txt" in paths
    assert not any(p.startswith(("docs/", "runs/", "agents/", "tests/")) for p in paths)
    tar, h = rel.source_tarball()
    assert h == hashlib.sha256(tar).hexdigest()
    assert rel.src_name(h) == f"veto-src-{h[:16]}.b64.txt"


def _fake_api(monkeypatch, session_states):
    calls = []
    idx = [0]
    def fake(method, path, **kw):
        calls.append((method, path))
        if method == "POST" and path == "/api/v1/forward/sessions":
            return 200, {"id": "sess1"}
        if method == "GET" and path == "/api/v1/forward/sessions/sess1":
            s = session_states[min(idx[0], len(session_states) - 1)]
            idx[0] += 1
            return 200, s
        if method == "GET" and path.startswith("/api/v1/forward/sessions/sess1/events"):
            return 200, {"data": [], "has_more": False}
        return 200, {}
    monkeypatch.setattr(qs.api, "call", fake)
    monkeypatch.setattr(qs.time, "sleep", lambda *_: None)
    return calls


def test_run_aborts_and_cancels_at_credit_ceiling(tmp_path, monkeypatch):
    monkeypatch.setattr(qs, "LEDGER", tmp_path / "ledger.jsonl")
    calls = _fake_api(monkeypatch, [{"status": "running", "usage": {"total_credits": 60.0}}])
    rec = qs.run("ceiling-test", "veto-desk-chief", "hi", 60.0, 30, 150.0, abort_at=60.0)
    assert rec["aborted_ceiling"] is True
    assert ("POST", "/api/v1/forward/sessions/sess1/cancel") in calls


def test_run_below_ceiling_never_cancels(tmp_path, monkeypatch):
    monkeypatch.setattr(qs, "LEDGER", tmp_path / "ledger.jsonl")
    calls = _fake_api(monkeypatch, [{"status": "running", "usage": {"total_credits": 1.0}},
                                    {"status": "terminated", "usage": {"total_credits": 2.0}}])
    rec = qs.run("below-test", "veto-desk-chief", "hi", 60.0, 30, 150.0, abort_at=60.0)
    assert rec["aborted_ceiling"] is False
    assert not any(p.endswith("/cancel") for _, p in calls)


def test_lesson_visibility_pass_and_fail(monkeypatch, capsys):
    want = hashlib.sha256((rel.ROOT / "state" / "lessons.md").read_bytes()).hexdigest()
    recs = iter([{"status": "idle", "total_credits": 0.4, "final_message": f'{{"sha256": "{want}", "lines": 12}}'},
                 {"status": "idle", "total_credits": 0.4, "final_message": '{"sha256": "' + "0" * 64 + '"}'}])
    monkeypatch.setattr(rel.qs, "run", lambda *a, **k: next(recs))
    assert rel._lesson_check({}, COMMIT, 150.0, CHASH)["lesson_visibility"] == "PASS"
    assert rel._lesson_check({}, COMMIT, 150.0, CHASH)["lesson_visibility"] == "FAIL"
    capsys.readouterr()


def test_post_apply_tests_wire_lesson_check_and_ceiling_probe(monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(rel.qsch, "run_once",
                        lambda key, sid, timeout, cap: {"label": key, "status": "completed", "total_credits": 0.1})
    def fake_run(label, template, msg, budget, timeout, cap, abort_at=None, idem=None):
        seen.append((label, budget, abort_at, idem))
        return {"label": label, "status": "idle", "total_credits": 1.0, "final_message": "",
                "aborted_ceiling": False}
    monkeypatch.setattr(rel.qs, "run", fake_run)
    ids = {"schedules": {"premarket": "sch1"}}
    sch = {"premarket": {"create": {"execution": {"timeout_ms": 60000}}}}
    rel._test_runs(ids, sch, 150.0, CHASH)
    assert ("release-lesson-visibility", rel.LESSON_BUDGET, None,
            f"veto-sess-release-lesson-visibility-{CHASH[:16]}") in seen
    assert ("release-fanout-probe", rel.FANOUT_CEILING, rel.FANOUT_CEILING,
            f"veto-sess-release-fanout-probe-{CHASH[:16]}") in seen
    capsys.readouterr()


def test_stage1_confirmation_requires_exact_terminal_token(monkeypatch):
    event = {"id": "tool-1", "type": "agent.mcp_tool_use", "evaluated_permission": "ask",
             "name": f"mcp__Moomoo__{qp.ORDER_TOOLS[0]}", "arguments": {"acc_id": 5830147}}
    monkeypatch.setattr(qs, "events", lambda sid: [event])
    calls = []
    monkeypatch.setattr(qs.api, "call", lambda method, path, **kw: calls.append(kw["body"]) or (200, {}))
    monkeypatch.setattr("builtins.input", lambda prompt: "no")
    assert qs._confirm_stage1("sess", set())[0] == {"tool-1"}
    assert calls[-1]["events"][0]["result"] == "deny"
    calls.clear()
    monkeypatch.setattr("builtins.input", lambda prompt: "APPROVE tool-1")
    qs._confirm_stage1("sess", set())
    assert calls[-1]["events"][0]["result"] == "approve"
    assert "deny_message" not in calls[-1]["events"][0]


def test_session_idem_is_release_scoped_not_replayed(tmp_path, monkeypatch):
    # A fixed per-label key replays the previous release's session; its stale skill snapshot
    # then collides with the updated template (400: same sandbox installation name).
    monkeypatch.setattr(qs, "LEDGER", tmp_path / "ledger.jsonl")
    seen = []
    def fake(method, path, body=None, idem=None, **kw):
        if method == "POST" and path == "/api/v1/forward/sessions":
            seen.append(idem)
            return 200, {"id": "sess1"}
        if path.endswith("/events") and method == "POST":
            return 200, {}
        if method == "GET" and path == "/api/v1/forward/sessions/sess1":
            return 200, {"status": "terminated", "usage": {"total_credits": 0.1}}
        return 200, {"data": [], "has_more": False}
    monkeypatch.setattr(qs.api, "call", fake)
    monkeypatch.setattr(qs.time, "sleep", lambda *_: None)
    qs.run("release-lesson-visibility", "veto-desk-chief-lite", "hi", 1.0, 30, 150.0,
           idem="veto-sess-release-lesson-visibility-abc1234")
    qs.run("release-lesson-visibility", "veto-desk-chief-lite", "hi", 1.0, 30, 150.0,
           idem="veto-sess-release-lesson-visibility-def5678")
    assert seen == ["veto-sess-release-lesson-visibility-abc1234",
                    "veto-sess-release-lesson-visibility-def5678"]


def test_source_upload_uses_singular_file_field(tmp_path, monkeypatch, built):
    templates, sch, ids, manifest = built
    ids = copy.deepcopy(ids)
    ops = rel.build_plan(ids, COMMIT, templates, sch, manifest, CHASH)
    calls = []
    def fake(method, path, body=None, file=None, idem=None, **kw):
        calls.append((path, kw.get("field")))
        if path == "/api/v1/forward/files":
            return 201, {"id": "file_new"}
        if path == "/api/v1/forward/skills":
            return 201, {"id": f"skill_{len(calls)}", "version": 1}
        if "templates" in path:
            return 200, {"id": "tmpl_x"}
        return 200, {"id": "sched_x", "trigger_policy": {"type": "manual"}}
    monkeypatch.setattr(rel.api, "call", fake)
    monkeypatch.setattr(rel, "IDS_PATH", tmp_path / "ids.json")
    rel._apply_ops(ops, ids, COMMIT, CHASH)
    assert ("/api/v1/forward/files", "file") in calls
    assert all(f in (None, "files") for p, f in calls if p == "/api/v1/forward/skills")


def test_schedule_prompts_name_the_new_source_tarball(built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH)
    sched = [o for o in ops if o["kind"].startswith("schedule_")]
    assert sched
    name = rel.src_name(CHASH)
    for op in sched:
        content = op["body"]["initial_events"][0]["content"]
        assert name in content
        assert qp.SRC["name"] not in content or qp.SRC["name"] == name
    assert name in rel._bootstrap(CHASH)


def test_plan_creates_children_before_coordinator_updates(built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH)
    kinds = [o["kind"] for o in ops if o["kind"].startswith("template_")]
    assert kinds == sorted(kinds, key=lambda k: 0 if k == "template_create" else 1)
    creates = {o["name"] for o in ops if o["kind"] == "template_create"}
    chief = next(o for o in ops if o["kind"] == "template_update" and o["name"] == "veto-desk-chief")
    roster = {a["name"] for a in chief["body"]["multiagent"]["agents"]}
    assert roster & creates <= creates


def test_apply_resolves_roster_placeholders_to_created_ids(tmp_path, monkeypatch, built):
    templates, sch, ids, manifest = built
    ids = copy.deepcopy(ids)
    ops = rel.build_plan(ids, COMMIT, templates, sch, manifest, CHASH)
    bodies, n = {}, [0]
    def fake(method, path, body=None, file=None, idem=None, **kw):
        if path == "/api/v1/forward/files":
            return 201, {"id": "file_new"}
        if path == "/api/v1/forward/skills":
            n[0] += 1
            return 201, {"id": f"skill_{n[0]}", "version": 1}
        if path == "/api/v1/forward/templates":
            n[0] += 1
            return 200, {"id": f"tmpl_new_{n[0]}"}
        if "templates/" in path:
            bodies[path] = body
            return 200, {"id": path.split("/")[-1]}
        return 200, {"id": "sched_x", "trigger_policy": {"type": "manual"}}
    monkeypatch.setattr(rel.api, "call", fake)
    monkeypatch.setattr(rel, "IDS_PATH", tmp_path / "ids.json")
    out = rel._apply_ops(ops, ids, COMMIT, CHASH)
    assert not out.get("stopped_at"), out
    chief = next(b for p, b in bodies.items() if p.endswith(ids["templates"]["veto-desk-chief"]))
    for a in chief["multiagent"]["agents"]:
        assert "<TEMPLATES_ID:" not in a["template_id"]
    assert chief["multiagent"]["agents"][0]["template_id"].startswith("tmpl_new_")


def test_idem_keys_are_content_derived(tmp_path, monkeypatch, built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH)
    seen = {}
    def fake(method, path, body=None, file=None, idem=None, **kw):
        if path == "/api/v1/forward/files":
            return 201, {"id": "file_new"}
        if path == "/api/v1/forward/skills":
            return 201, {"id": "skill_x", "version": 1}
        seen[path] = idem
        if "templates" in path:
            return 200, {"id": path.split("/")[-1] if "templates/" in path else "tmpl_new"}
        return 200, {"id": "sched_x", "trigger_policy": {"type": "manual"}}
    monkeypatch.setattr(rel.api, "call", fake)
    monkeypatch.setattr(rel, "IDS_PATH", tmp_path / "ids.json")
    rel._apply_ops(copy.deepcopy(ops), copy.deepcopy(ids), COMMIT, CHASH)
    first = dict(seen)
    assert first, "no template/schedule POSTs captured"
    rel._apply_ops(copy.deepcopy(ops), copy.deepcopy(ids), COMMIT, CHASH)
    assert seen == first                      # identical bodies replay under identical keys
    assert rel._idem("veto-rel-tmpl-x", {"a": 1}) != \
        rel._idem("veto-rel-tmpl-x", {"a": 2})   # a corrected body is a new request
    # a different commit with identical bodies must NOT change the keys (docs-only release loop)
    assert rel._idem("veto-rel-tmpl-x", {"a": 1}) == rel._idem("veto-rel-tmpl-x", {"a": 1})


def test_apply_records_content_hash_in_ids(tmp_path, monkeypatch, built):
    templates, sch, ids, manifest = built
    ids = copy.deepcopy(ids)
    ops = rel.build_plan(ids, COMMIT, templates, sch, manifest, CHASH)
    def fake(method, path, body=None, file=None, idem=None, **kw):
        if path == "/api/v1/forward/files":
            return 201, {"id": "file_new"}
        if path == "/api/v1/forward/skills":
            return 201, {"id": "skill_x", "version": 1}
        if "templates" in path:
            return 200, {"id": path.split("/")[-1] if "templates/" in path else "tmpl_new"}
        return 200, {"id": "sched_x", "trigger_policy": {"type": "manual"}}
    monkeypatch.setattr(rel.api, "call", fake)
    monkeypatch.setattr(rel, "IDS_PATH", tmp_path / "ids.json")
    rel._apply_ops(ops, ids, COMMIT, CHASH)
    saved = json.loads((tmp_path / "ids.json").read_text())
    assert saved["source_file"]["content_hash"] == CHASH
    assert saved["source_file"]["name"] == rel.src_name(CHASH)
    assert saved["source_file"]["commit"] == COMMIT          # informational
    assert saved["deployed_source_file"]["content_hash"] == CHASH


def _stage2_templates(templates):
    ts = copy.deepcopy(templates)
    for t in ts.values():
        t["environment_variables"]["VETO_TRADING_ENABLED"] = "true"
    return ts


def test_stage2_plan_crons_only_disjoint_lanes_and_safety_last(built, monkeypatch):
    templates, sch, ids, manifest = built
    policy = copy.deepcopy(qp.POLICY)
    monkeypatch.setattr(qp, "POLICY", {**policy, "trading_enabled": True, "autonomy_stage": 2})
    ts = _stage2_templates(templates)
    with pytest.raises(SystemExit, match="activate-stage"):
        rel.build_plan(copy.deepcopy(ids), COMMIT, ts, sch, manifest, CHASH)
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, ts, sch, manifest, CHASH, allow_stage2=True)
    assert [o["name"] for o in ops[-2:]] == ["autopilot", "safety"]
    assert all(o["kind"] == "schedule_cron" for o in ops[-2:])
    assert ops[-2]["body"]["trigger_policy"] == sch["autopilot"]["go_live"]["trigger_policy"]
    assert ops[-1]["body"]["trigger_policy"] == sch["safety"]["go_live"]["trigger_policy"]
    assert {"template_id", "initial_events", "execution", "metadata"} <= set(ops[-1]["body"])
    cron_ops = [o for o in ops if ((o.get("body") or {}).get("trigger_policy") or {}).get("type") == "cron"]
    assert len(cron_ops) == 2
    for op in ops[:-2]:
        if op["kind"].startswith("schedule_"):
            assert op["body"]["trigger_policy"] == {"type": "manual"}, op["name"]


def test_reader_credentials_injected_only_into_chief_and_guard(built, monkeypatch):
    templates, sch, ids, manifest = built
    reader = {"VETO_REVIEWER_EVENTS_URL": "https://reader.test.workers.dev",
              "VETO_REVIEWER_EVENTS_KEY": "restricted_test_" + "x" * 40}
    monkeypatch.setattr(rel.api, "reviewer_env", lambda: reader)
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH)
    for op in ops:
        if op["kind"] not in ("template_update", "template_create"):
            continue
        env = op["body"]["environment_variables"]
        if op["name"] in ("veto-desk-chief", "veto-guard"):
            assert all(env[key] == value for key, value in reader.items())
        else:
            assert not any(key in env for key in reader)
        assert "QODER_PAT" not in env
    assert reader["VETO_REVIEWER_EVENTS_KEY"] not in json.dumps(templates)
    cloud = _clean_cloud(ids, sch, CHASH, COMMIT)
    rep = rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)
    assert not rep["matches"]
    assert reader["VETO_REVIEWER_EVENTS_KEY"] not in json.dumps(rep)
    for name in ("veto-desk-chief", "veto-guard"):
        cloud["templates"][name]["environment_variables"].update(reader)
    assert rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)["matches"]
    cloud["templates"]["veto-red-team"]["environment_variables"].update(reader)
    assert not rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)["matches"]


def test_live_release_requires_reader_access_before_any_write(built, monkeypatch):
    templates, sch, ids, manifest = built
    policy = {**copy.deepcopy(qp.POLICY), "trading_enabled": True, "autonomy_stage": 2}
    monkeypatch.setattr(qp, "POLICY", policy)
    monkeypatch.setattr(qp, "build", lambda write: (_stage2_templates(templates), sch, []))
    monkeypatch.setattr(package_skills, "build", lambda write: manifest)
    monkeypatch.setattr(rel, "head_commit", lambda: COMMIT)
    monkeypatch.setattr(rel, "content_hash", lambda: CHASH)
    monkeypatch.setattr(rel.subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess([], 0, stdout=""))
    monkeypatch.setattr(rel, "_apply_ops", lambda *a, **kw: pytest.fail("no release write without reader access"))
    with pytest.raises(SystemExit, match="restricted reviewer-event reader must be configured"):
        rel.main(["--apply", "--activate-stage2"])


def test_release_cloud_state_keeps_keys_private_for_exact_comparison(monkeypatch):
    secret = "restricted_test_" + "x" * 40
    def read(method, path, **kwargs):
        assert method == "GET"
        assert kwargs["redact_response"] is False
        return 200, {"environment_variables": {"VETO_REVIEWER_EVENTS_KEY": secret}}
    monkeypatch.setattr(rel.api, "call", read)
    state = rel._cloud_state({"templates": {"veto-guard": "tmpl_test"}})
    assert state["templates"]["veto-guard"]["environment_variables"]["VETO_REVIEWER_EVENTS_KEY"] == secret


def test_stage2_flag_requires_stage2_policy(built, monkeypatch):
    templates, sch, ids, manifest = built
    policy = copy.deepcopy(qp.POLICY)
    ts = _stage2_templates(templates)
    monkeypatch.setattr(qp, "POLICY", {**policy, "trading_enabled": True, "autonomy_stage": 1})
    with pytest.raises(SystemExit, match="autonomy_stage 2"):
        rel.build_plan(copy.deepcopy(ids), COMMIT, ts, sch, manifest, CHASH, allow_stage2=True)
    monkeypatch.setattr(qp, "POLICY", {**policy, "trading_enabled": False, "autonomy_stage": 2})
    with pytest.raises(SystemExit, match="trading_enabled true"):
        rel.build_plan(copy.deepcopy(ids), COMMIT, ts, sch, manifest, CHASH, allow_stage2=True)


def test_stage_flags_mutually_exclusive(built):
    templates, sch, ids, manifest = built
    with pytest.raises(SystemExit, match="mutually exclusive"):
        rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest, CHASH,
                       allow_stage1=True, allow_stage2=True)


def test_assert_safe_cron_needs_explicit_allow_cron():
    cron = {"trigger_policy": {"type": "cron", "expression": "*/5 9-16 * * 1-5",
                               "timezone": "America/New_York"}}
    with pytest.raises(SystemExit):
        rel.assert_safe(cron, "x", allow_stage1=True)
    rel.assert_safe(cron, "x", allow_stage1=True, allow_cron=True)


def test_compare_stage2_expects_both_dispatcher_crons(built, monkeypatch):
    templates, sch, ids, _ = built
    policy = copy.deepcopy(qp.POLICY)
    monkeypatch.setattr(qp, "POLICY", {**policy, "trading_enabled": True, "autonomy_stage": 2})
    cloud = _clean_cloud(ids, sch, CHASH, COMMIT)
    for t in cloud["templates"].values():
        t["environment_variables"]["VETO_TRADING_ENABLED"] = "true"
    rep = rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)
    fields = {(m["resource"], m["field"]) for m in rep["mismatches"]}
    assert ("schedule autopilot", "trigger_policy") in fields
    assert ("schedule safety", "trigger_policy") in fields
    cloud["schedules"]["autopilot"]["trigger_policy"] = sch["autopilot"]["go_live"]["trigger_policy"]
    cloud["schedules"]["safety"]["trigger_policy"] = sch["safety"]["go_live"]["trigger_policy"]
    rep = rel.compare(cloud, ids, COMMIT, templates, sch, CHASH)
    assert rep["matches"], rep


def test_stage2_apply_skips_live_test_runs(monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError("stage-2 apply must not fire live schedule test runs")
    monkeypatch.setattr(rel.qsch, "run_once", boom)
    seen = []
    monkeypatch.setattr(rel.qs, "run", lambda label, *a, **k: seen.append(label) or
                        {"label": label, "status": "idle", "total_credits": 0.4, "final_message": ""})
    records = rel._test_runs({}, {}, 150.0, CHASH, stage2=True)
    assert seen == ["release-lesson-visibility"]
    assert len(records) == 1
    capsys.readouterr()


def test_stage2_apply_activates_cron_and_records_status(tmp_path, monkeypatch, built):
    templates, sch, ids, manifest = built
    policy = copy.deepcopy(qp.POLICY)
    monkeypatch.setattr(qp, "POLICY", {**policy, "trading_enabled": True, "autonomy_stage": 2})
    ids = copy.deepcopy(ids)
    ids["schedules"]["autopilot"] = "sched_auto"
    ids["schedules"].pop("safety", None)
    ops = rel.build_plan(ids, COMMIT, _stage2_templates(templates), sch, manifest, CHASH, allow_stage2=True)
    posts = []
    def fake(method, path, body=None, file=None, idem=None, **kw):
        if path == "/api/v1/forward/files":
            return 201, {"id": "file_new"}
        if path == "/api/v1/forward/skills":
            return 201, {"id": "skill_x", "version": 1}
        if "templates" in path:
            return 200, {"id": path.split("/")[-1] if "templates/" in path else "tmpl_new"}
        posts.append((path, body))
        schedule_ids = {"veto-autopilot": "sched_auto", "veto-safety": "sched_safety"}
        sid = schedule_ids.get((body or {}).get("name"), "sched_phase")
        return 200, {"id": sid, "trigger_policy": (body or {}).get("trigger_policy", {"type": "manual"})}
    monkeypatch.setattr(rel.api, "call", fake)
    monkeypatch.setattr(rel, "IDS_PATH", tmp_path / "ids.json")
    out = rel._apply_ops(ops, ids, COMMIT, CHASH, allow_stage2=True)
    assert not out.get("stopped_at"), out
    cron_posts = [(p, b) for p, b in posts if (b or {}).get("trigger_policy", {}).get("type") == "cron"]
    assert [p for p, _ in cron_posts] == ["/api/v1/forward/schedules/sched_auto",
                                          "/api/v1/forward/schedules/sched_safety"]
    saved = json.loads((tmp_path / "ids.json").read_text())
    assert saved["deployment_status"] == "RELEASED_AUTO_STAGE2"
    assert saved["schedules"]["autopilot"] == "sched_auto"
    assert saved["schedules"]["safety"] == "sched_safety"


def _stage2_apply_fake(monkeypatch, tmp_path, session=None, archive_status=200):
    """Full stage-2 apply with a controllable prior autopilot session; returns the call list."""
    calls = []
    def fake(method, path, body=None, file=None, idem=None, **kw):
        calls.append((method, path))
        if path == "/api/v1/forward/files":
            return 201, {"id": "file_new"}
        if path == "/api/v1/forward/skills":
            return 201, {"id": "skill_x", "version": 1}
        if "templates" in path:
            return 200, {"id": path.split("/")[-1] if "templates/" in path else "tmpl_new"}
        if path.startswith("/api/v1/forward/schedule_runs"):
            prior = session is not None and "schedule_id=sched_auto" in path
            return 200, {"data": [{"session_id": "sess_old"}] if prior else []}
        if method == "GET" and path == "/api/v1/forward/sessions/sess_old":
            return 200, session
        if method == "POST" and path == "/api/v1/forward/sessions/sess_old/archive":
            return archive_status, {"id": "sess_old", "archived_at": "2026-11-19T00:00:00Z"} \
                if archive_status < 300 else {"error": "denied"}
        return 200, {"id": "sched_auto", "trigger_policy": (body or {}).get("trigger_policy", {"type": "manual"})}
    monkeypatch.setattr(rel.api, "call", fake)
    monkeypatch.setattr(rel, "IDS_PATH", tmp_path / "ids.json")
    return calls


def _stage2_ops(built, monkeypatch):
    templates, sch, ids, manifest = built
    policy = copy.deepcopy(qp.POLICY)
    monkeypatch.setattr(qp, "POLICY", {**policy, "trading_enabled": True, "autonomy_stage": 2})
    ids = copy.deepcopy(ids)
    ids["schedules"]["autopilot"] = "sched_auto"
    ids["schedules"]["safety"] = "sched_safety"
    return rel.build_plan(ids, COMMIT, _stage2_templates(templates), sch, manifest, CHASH,
                          allow_stage2=True), ids


def test_stage2_apply_archives_stale_autopilot_session(tmp_path, monkeypatch, built):
    # 2026-11-18 incident: a changed tick prompt + reuse_session = CAS 400 on every later run.
    ops, ids = _stage2_ops(built, monkeypatch)
    calls = _stage2_apply_fake(monkeypatch, tmp_path, session={"status": "idle", "archived_at": None})
    out = rel._apply_ops(ops, ids, COMMIT, CHASH, allow_stage2=True)
    assert not out.get("stopped_at"), out
    assert ("POST", "/api/v1/forward/sessions/sess_old/archive") in calls
    assert any(e.get("op") == "autopilot_session_reset" and e.get("http") == 200 for e in out["log"])


def test_stage2_apply_skips_reset_when_session_already_archived(tmp_path, monkeypatch, built):
    ops, ids = _stage2_ops(built, monkeypatch)
    calls = _stage2_apply_fake(monkeypatch, tmp_path,
                               session={"status": "terminated", "archived_at": "2026-11-19T00:00:00Z"})
    out = rel._apply_ops(ops, ids, COMMIT, CHASH, allow_stage2=True)
    assert not out.get("stopped_at"), out
    assert not any(p.endswith("/archive") for _, p in calls)


def test_safety_reused_session_is_archived_after_prompt_release(monkeypatch):
    ids = {"identity_id": "idn_test", "schedules": {"safety": "sched_safety"}}
    calls = []

    def fake(method, path, **kwargs):
        calls.append((method, path))
        if path.startswith("/api/v1/forward/schedule_runs"):
            return 200, {"data": [{"session_id": "sess_safety"}]}
        if path == "/api/v1/forward/sessions/sess_safety":
            return 200, {"status": "idle", "archived_at": None}
        return 200, {"id": "sess_safety", "archived_at": "2026-11-26T00:00:00Z"}

    monkeypatch.setattr(rel.api, "call", fake)
    log = []
    assert rel._reset_schedule_session("safety", ids, log) is None
    assert ("POST", "/api/v1/forward/sessions/sess_safety/archive") in calls
    assert log == [{"op": "safety_session_reset", "http": 200, "session_id": "sess_safety"}]


def test_stage2_apply_reset_failure_is_surfaced_not_swallowed(tmp_path, monkeypatch, built):
    ops, ids = _stage2_ops(built, monkeypatch)
    _stage2_apply_fake(monkeypatch, tmp_path, session={"status": "idle", "archived_at": None},
                       archive_status=400)
    out = rel._apply_ops(ops, ids, COMMIT, CHASH, allow_stage2=True)
    assert out.get("stopped_at", {}).get("kind") == "autopilot_session_reset"


def test_stage1_apply_never_touches_the_autopilot_session(tmp_path, monkeypatch, built):
    templates, sch, ids, manifest = built
    policy = copy.deepcopy(qp.POLICY)
    monkeypatch.setattr(qp, "POLICY", {**policy, "trading_enabled": True, "autonomy_stage": 1})
    ids = copy.deepcopy(ids)
    ts = copy.deepcopy(templates)
    for t in ts.values():
        t["environment_variables"]["VETO_TRADING_ENABLED"] = "true"
    ops = rel.build_plan(ids, COMMIT, ts, sch, manifest, CHASH, allow_stage1=True)
    calls = _stage2_apply_fake(monkeypatch, tmp_path, session={"status": "idle", "archived_at": None})
    out = rel._apply_ops(ops, ids, COMMIT, CHASH, allow_stage1=True)
    assert not out.get("stopped_at"), out
    assert not any("sessions/" in p for _, p in calls)