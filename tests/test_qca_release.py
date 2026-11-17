"""K4: unit tests for scripts/qca_release.py plan building and comparison (no API calls)."""
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import package_skills  # noqa: E402
import qca_payloads as qp  # noqa: E402
import qca_release as rel  # noqa: E402

COMMIT = "abc1234"


@pytest.fixture(scope="module")
def built():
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
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest)
    kinds = [op["kind"] for op in ops]
    assert kinds.count("skill_upload") == 6
    assert kinds.count("source_upload") == 1
    assert kinds.count("template_update") == 4
    assert kinds.count("template_create") == 3
    assert {op["name"] for op in ops if op["kind"] == "template_create"} == \
        {"veto-chart-analyst", "veto-flow-analyst", "veto-red-team-challenger"}
    assert all(op["id"] is None for op in ops if op["kind"] == "template_create")
    assert kinds.count("schedule_update") + kinds.count("schedule_create") == 9
    assert kinds.index("source_upload") < kinds.index("template_update")
    assert kinds[-1].startswith("schedule_")
    assert all(op["method"] == "POST" for op in ops)


def test_plan_schedules_all_manual_including_new_entries(built):
    templates, sch, ids, manifest = built
    ids = copy.deepcopy(ids)
    ids["schedules"].pop("preclear", None)
    ids["schedules"].pop("flatten-halfday", None)
    ops = rel.build_plan(ids, COMMIT, templates, sch, manifest)
    sched = {op["name"]: op for op in ops if op["kind"].startswith("schedule_")}
    assert set(sched) == {"premarket", "preclear", "orb", "monitor", "stops", "swing",
                          "flatten", "flatten-halfday", "postmortem"}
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
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest)
    for op in ops:
        if op["kind"] != "template_update":
            continue
        b = op["body"]
        assert list(b["files"]) == [rel.NEW_SRC]
        assert b["metadata"]["source_commit"] == COMMIT
        assert b["metadata"]["policy_version"] == qp.POLICY["version"]
        assert b["environment_variables"]["VETO_TRADING_ENABLED"] == "false"
        assert all(s["skill_id"].startswith("<NEW_SKILL_ID:") for s in b["skills"])
        assert op["path"] == f"/api/v1/forward/templates/{ids['templates'][op['name']]}"


def test_source_upload_contents(built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest)
    src = next(op for op in ops if op["kind"] == "source_upload")
    assert src["path"] == "/api/v1/forward/files"
    assert src["name"] == f"veto-src-{COMMIT}.b64.txt"
    assert {"scripts", "config", "requirements.txt", "state/account.json"} <= set(src["contents"])


def test_refuses_cron_and_trading(built):
    templates, sch, ids, manifest = built
    with pytest.raises(SystemExit):
        rel.assert_safe({"trigger_policy": {"type": "cron", "expression": "* * * * *",
                                            "timezone": "America/New_York"}}, "x")
    with pytest.raises(SystemExit):
        rel.assert_safe({"environment_variables": {"VETO_TRADING_ENABLED": "true"}}, "x")
    rel.assert_safe({"trigger_policy": {"type": "manual"}}, "x")
    rel.assert_safe({}, "x")
    bad = copy.deepcopy(sch)
    bad["orb"]["create"]["trigger_policy"] = {"type": "cron", "expression": "51 9 * * 1-5",
                                              "timezone": "America/New_York"}
    with pytest.raises(SystemExit):
        rel.build_plan(copy.deepcopy(ids), COMMIT, templates, bad, manifest)


def test_compare_flags_stale_cloud(built):
    templates, sch, ids, _ = built
    ids = copy.deepcopy(ids)
    # simulate the pre-release cloud: old source file, new schedules not created yet
    ids["schedules"].pop("preclear", None)
    ids["schedules"].pop("flatten-halfday", None)
    cloud = {"templates": {}, "schedules": {}, "errors": []}
    for name, tid in ids["templates"].items():
        cloud["templates"][name] = {
            "metadata": {"source_commit": "1e95765", "policy_version": "v1.1"},
            "files": {"file_old_deployed": {"enabled": True}},
            "environment_variables": {"VETO_TRADING_ENABLED": "false"}}
    for key, sid in ids["schedules"].items():
        cloud["schedules"][key] = {"trigger_policy": {"type": "manual"},
                                   "initial_events": [{"content": "old prompt"}],
                                   "template_id": sch[key]["create"]["template_id"]}
    rep = rel.compare(cloud, ids, COMMIT, templates, sch)
    assert not rep["matches"]
    fields = {(m["resource"], m["field"]) for m in rep["mismatches"]}
    assert ("template veto-desk-chief", "metadata.source_commit") in fields
    assert ("schedule orb", "initial_events[0].content") in fields
    assert "schedule preclear" in rep["missing"] and "schedule flatten-halfday" in rep["missing"]


def test_compare_clean_cloud_matches(built):
    templates, sch, ids, _ = built
    cloud = {"templates": {}, "schedules": {}, "errors": []}
    for name in ids["templates"]:
        cloud["templates"][name] = {
            "metadata": {"source_commit": COMMIT, "policy_version": qp.POLICY["version"]},
            "files": {ids["source_file"]["id"]: {"enabled": True}},
            "environment_variables": {"VETO_TRADING_ENABLED": "false"}}
    for key in sch:
        cloud["schedules"][key] = {"trigger_policy": {"type": "manual"},
                                   "initial_events": [{"content": sch[key]["create"]["initial_events"][0]["content"]}],
                                   "template_id": sch[key]["create"]["template_id"]}
    rep = rel.compare(cloud, ids, COMMIT, templates, sch)
    assert rep["matches"], rep

import hashlib  # noqa: E402
import subprocess  # noqa: E402
import qca_session as qs  # noqa: E402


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
    commit = rel.head_commit()
    want = hashlib.sha256(subprocess.run(["git", "show", f"{commit}:state/lessons.md"], cwd=rel.ROOT,
                                         capture_output=True, check=True).stdout).hexdigest()
    recs = iter([{"status": "idle", "total_credits": 0.4, "final_message": f'{{"sha256": "{want}", "lines": 12}}'},
                 {"status": "idle", "total_credits": 0.4, "final_message": '{"sha256": "' + "0" * 64 + '"}'}])
    monkeypatch.setattr(rel.qs, "run", lambda *a, **k: next(recs))
    assert rel._lesson_check({}, commit, 150.0)["lesson_visibility"] == "PASS"
    assert rel._lesson_check({}, commit, 150.0)["lesson_visibility"] == "FAIL"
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
    rel._test_runs(ids, sch, 150.0)
    commit = rel.head_commit()
    assert ("release-lesson-visibility", rel.LESSON_BUDGET, None,
            f"veto-sess-release-lesson-visibility-{commit}") in seen
    assert ("release-fanout-probe", rel.FANOUT_CEILING, rel.FANOUT_CEILING,
            f"veto-sess-release-fanout-probe-{commit}") in seen
    capsys.readouterr()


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
    ops = rel.build_plan(ids, COMMIT, templates, sch, manifest)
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
    rel._apply_ops(ops, ids, COMMIT)
    assert ("/api/v1/forward/files", "file") in calls
    assert all(f in (None, "files") for p, f in calls if p == "/api/v1/forward/skills")


def test_schedule_prompts_name_the_new_source_tarball(built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest)
    sched = [o for o in ops if o["kind"].startswith("schedule_")]
    assert sched
    for op in sched:
        content = op["body"]["initial_events"][0]["content"]
        assert f"veto-src-{COMMIT}.b64.txt" in content
        assert qp.SRC["name"] not in content or qp.SRC["name"] == f"veto-src-{COMMIT}.b64.txt"
    assert f"veto-src-{COMMIT}.b64.txt" in rel._bootstrap(COMMIT)


def test_plan_creates_children_before_coordinator_updates(built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest)
    kinds = [o["kind"] for o in ops if o["kind"].startswith("template_")]
    assert kinds == sorted(kinds, key=lambda k: 0 if k == "template_create" else 1)
    creates = {o["name"] for o in ops if o["kind"] == "template_create"}
    chief = next(o for o in ops if o["kind"] == "template_update" and o["name"] == "veto-desk-chief")
    roster = {a["name"] for a in chief["body"]["multiagent"]["agents"]}
    assert roster & creates <= creates


def test_apply_resolves_roster_placeholders_to_created_ids(tmp_path, monkeypatch, built):
    templates, sch, ids, manifest = built
    ids = copy.deepcopy(ids)
    ops = rel.build_plan(ids, COMMIT, templates, sch, manifest)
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
    out = rel._apply_ops(ops, ids, COMMIT)
    assert not out.get("stopped_at"), out
    chief = next(b for p, b in bodies.items() if p.endswith(ids["templates"]["veto-desk-chief"]))
    for a in chief["multiagent"]["agents"]:
        assert "<TEMPLATES_ID:" not in a["template_id"]
    assert chief["multiagent"]["agents"][0]["template_id"].startswith("tmpl_new_")


def test_idem_keys_are_content_derived(tmp_path, monkeypatch, built):
    templates, sch, ids, manifest = built
    ops = rel.build_plan(copy.deepcopy(ids), COMMIT, templates, sch, manifest)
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
    rel._apply_ops(copy.deepcopy(ops), copy.deepcopy(ids), COMMIT)
    first = dict(seen)
    assert first, "no template/schedule POSTs captured"
    rel._apply_ops(copy.deepcopy(ops), copy.deepcopy(ids), COMMIT)
    assert seen == first                      # identical bodies replay under identical keys
    assert rel._idem("veto-rel-tmpl-x", COMMIT, {"a": 1}) != \
        rel._idem("veto-rel-tmpl-x", COMMIT, {"a": 2})   # a corrected body is a new request
