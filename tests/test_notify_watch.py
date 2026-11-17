import json

import pytest

import notify_watch as nw


@pytest.fixture
def tmp_root(tmp_path, monkeypatch):
    monkeypatch.setattr(nw, "ROOT", tmp_path)
    monkeypatch.setattr(nw, "ROLLING", tmp_path / "state" / "notifications.json")
    monkeypatch.setattr(nw, "SEEN", tmp_path / "state" / "notify_watch_seen.json")
    return tmp_path


def _entry(ts, severity="high", kind="RECONCILE"):
    return {"ts": ts, "kind": kind, "severity": severity, "symbol": "US.SPY", "reason": "test"}


def test_new_high_filters_and_dedups():
    entries = [_entry("t1"), _entry("t2", severity="warn"), _entry("t1")]
    fresh = nw.new_high(entries, {nw.key(entries[0])})
    assert fresh == []
    assert len(nw.new_high(entries, set())) == 1


def test_sweep_pushes_only_new_high(tmp_root, monkeypatch):
    pushed = []
    monkeypatch.setattr(nw, "push", lambda t, m: pushed.append((t, m)) or True)
    nw.ROLLING.parent.mkdir(parents=True)
    nw.ROLLING.write_text(json.dumps([_entry("t1"), _entry("t2", severity="warn")]))
    assert nw.sweep() == 1 and len(pushed) == 1
    assert nw.sweep() == 0  # dedup across sweeps via persisted seen keys
    nw.ROLLING.write_text(json.dumps([_entry("t1"), _entry("t3")]))
    assert nw.sweep() == 1 and len(pushed) == 2


def test_sweep_fail_soft_on_corrupt_file(tmp_root):
    nw.ROLLING.parent.mkdir(parents=True)
    nw.ROLLING.write_text("{corrupt")
    assert nw.sweep() == 0


def test_failed_push_is_not_marked_seen_and_retries(tmp_root, monkeypatch):
    nw.ROLLING.parent.mkdir(parents=True)
    nw.ROLLING.write_text(json.dumps([_entry("t1")]))
    monkeypatch.setattr(nw, "push", lambda *a: False)
    assert nw.sweep() == 0 and nw.sweep() == 0
    assert nw.load_seen() == set()


def test_push_failure_never_raises(tmp_root, monkeypatch):
    def boom(*a, **k):
        raise OSError("no osascript")
    monkeypatch.setattr(nw.subprocess, "run", boom)
    assert nw.push("t", "m") is False