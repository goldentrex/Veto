"""Live-ops watch: silent-scheduler detection (2026-11-20 unrecorded-run incident)."""
import json
from datetime import datetime, timedelta, timezone

import live_ops_watch as w

ET = w.ET


def utc(day, hm):
    return datetime.fromisoformat(f"{day}T{hm}:00+00:00")


def test_silence_only_inside_weekday_cron_window():
    fri = utc("2026-11-20", "16:30")  # 11:30 ET, inside */5 9-16 window
    assert w.autopilot_silence(fri, "2026-11-20T16:20:00Z") is None  # 10 min: fresh
    assert w.autopilot_silence(fri, "2026-11-20T16:10:00Z") is not None  # 20 min: silent
    assert w.autopilot_silence(fri, None) is not None
    assert w.autopilot_silence(fri, "not-a-date") is None
    assert w.autopilot_silence(utc("2026-11-21", "16:30"), "2026-11-20T16:20:00Z") is None  # Saturday
    assert w.autopilot_silence(utc("2026-11-20", "13:30"), "2026-11-20T13:00:00Z") is None  # 08:30 ET
    assert w.autopilot_silence(utc("2026-11-20", "22:30"), "2026-11-20T21:00:00Z") is None  # 17:30 ET


def test_silence_boundary_is_fifteen_minutes():
    now = utc("2026-11-20", "16:30")
    assert w.autopilot_silence(now, (now - timedelta(minutes=15)).isoformat()) is None
    assert w.autopilot_silence(now, (now - timedelta(minutes=16)).isoformat()) is not None


class FakeDateTime(datetime):
    fixed = utc("2026-11-20", "16:30")

    @classmethod
    def now(cls, tz=None):
        return cls.fixed if tz is None else cls.fixed.astimezone(tz)


def _bundle(tmp_path):
    b = tmp_path / "bundle"
    b.mkdir()
    (b / "orders.json").write_text(json.dumps({"data": {"orders": []}}))
    (b / "positions.json").write_text(json.dumps({"data": {"positions": []}}))
    (b / "funds.json").write_text(json.dumps({"data": {"total_asset": "100000"}}))
    return b


def _wire(monkeypatch, tmp_path, last_run_at, sent):
    monkeypatch.setattr(w, "BUNDLE", _bundle(tmp_path))
    monkeypatch.setattr(w, "STATE", tmp_path / "watch.json")
    monkeypatch.setattr(w, "LOG", tmp_path / "watch.log")
    monkeypatch.setattr(w, "datetime", FakeDateTime)
    monkeypatch.setattr(w.notify, "telegram_delivery", lambda entry: sent.append(entry) or {"status": "succeeded"})
    monkeypatch.setattr("subprocess.run", lambda *a, **k: type("R", (), {"stdout": "AC Power"})())

    def fake_call(method, path, **kw):
        if "schedule_runs" in path:
            return 200, {"data": []}
        if "/schedules/" in path:
            return 200, {"status": "active",
                         "trigger_policy": {"type": "cron", "last_run_at": last_run_at}}
        raise AssertionError(path)

    monkeypatch.setattr(w.api, "call", fake_call)


def test_sweep_alerts_once_on_silent_scheduler_then_resets(monkeypatch, tmp_path):
    sent = []
    _wire(monkeypatch, tmp_path, "2026-11-20T16:00:00Z", sent)  # 30 min silent at 16:30Z
    state = w.sweep({})
    assert [e["kind"] for e in sent] == ["AUTOPILOT_SILENT"]
    assert state["autopilot_silent_alerted"] is True
    w.sweep(state)  # deduped while still silent
    assert len(sent) == 1
    state = w.sweep(state)
    assert len(sent) == 1


def test_sweep_stays_quiet_when_triggers_fresh_or_paused(monkeypatch, tmp_path):
    sent = []
    _wire(monkeypatch, tmp_path, "2026-11-20T16:25:00Z", sent)
    state = w.sweep({})
    assert sent == [] and not state.get("autopilot_silent_alerted")

    def paused_call(method, path, **kw):
        if "schedule_runs" in path:
            return 200, {"data": []}
        return 200, {"status": "paused", "trigger_policy": {"type": "cron", "last_run_at": "2026-11-20T15:00:00Z"}}

    monkeypatch.setattr(w.api, "call", paused_call)
    w.sweep(state)
    assert sent == []  # deliberate kill-switch pause must not alert


def test_identical_tick_failures_alert_once_until_recovery(monkeypatch, tmp_path):
    sent = []
    _wire(monkeypatch, tmp_path, "2026-11-20T16:25:00Z", sent)
    error = {"message": "same failure", "type": "execution_failed"}
    runs = [{"id": "run-1", "status": "failed", "started_at": "2026-11-20T16:20:00Z", "error": error}]

    def fake_call(method, path, **kw):
        if "schedule_runs" in path:
            return 200, {"data": runs}
        if "/schedules/" in path:
            return 200, {"status": "active",
                         "trigger_policy": {"type": "cron", "last_run_at": "2026-11-20T16:25:00Z"}}
        raise AssertionError(path)

    monkeypatch.setattr(w.api, "call", fake_call)
    state = w.sweep({"initialized": True})
    assert [e["kind"] for e in sent] == ["TICK_FAILED"]

    runs = [{"id": "run-2", "status": "failed", "started_at": "2026-11-20T16:21:00Z", "error": error}, *runs]
    state = w.sweep(state)
    assert len(sent) == 1

    runs = [{"id": "run-3", "status": "completed", "started_at": "2026-11-20T16:22:00Z"}, *runs]
    state = w.sweep(state)
    assert state["last_tick_failure"] is None

    runs = [{"id": "run-4", "status": "failed", "started_at": "2026-11-20T16:23:00Z", "error": error}, *runs]
    state = w.sweep(state)
    assert [e["kind"] for e in sent] == ["TICK_FAILED", "TICK_FAILED"]
