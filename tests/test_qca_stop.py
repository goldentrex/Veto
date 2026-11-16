import qca_schedules as qs


def ids():
    return {"identity_id": "idn-veto", "templates": {"chief": "tmpl-veto"},
            "schedules": {"orb": "sched-orb", "stops": "sched-stops"}}


def session(sid, status="running", identity="idn-veto", template="tmpl-veto"):
    return {"id": sid, "status": status, "identity_id": identity, "template": {"id": template}}


def test_stop_dry_run_paginates_without_writes(monkeypatch):
    calls = []
    def api(method, path):
        calls.append((method, path))
        assert method == "GET"
        if "after_id" not in path:
            return 200, {"data": [session("sess-veto"), session("sess-other", identity="other")],
                         "has_more": True, "last_id": "sess-other"}
        return 200, {"data": [session("sess-idle", "idle"), session("sess-foreign", template="other")], "has_more": False}
    monkeypatch.setattr(qs.api, "call", api)
    result = qs.stop_all(ids())
    assert result["mode"] == "DRY_RUN" and len(calls) == 2
    assert [r["action"] for r in result["results"]] == ["pause", "pause", "cancel_turn"]
    assert not result["broker_orders_touched"]


def test_stop_apply_reports_partial_failure_and_async_cancel(monkeypatch):
    calls = []
    def api(method, path):
        calls.append((method, path))
        if method == "GET":
            return 200, {"data": [session("sess-veto")], "has_more": False}
        if "sched-stops" in path:
            return 403, {"error": "denied"}
        return (202, {"status": "canceling"}) if path.endswith("cancel") else (200, {"status": "paused"})
    monkeypatch.setattr(qs.api, "call", api)
    result = qs.stop_all(ids(), apply=True)
    assert result["results"][1]["http"] == 403
    assert result["results"][2]["status"] == "canceling"
    assert result["cancellation_requires_verification"]
    assert calls[0] == ("POST", "/api/v1/forward/schedules/sched-orb/pause")
    assert calls[-1] == ("POST", "/api/v1/forward/sessions/sess-veto/cancel")
