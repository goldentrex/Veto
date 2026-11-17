import json

import pytest

import notify
from veto import ledger


@pytest.fixture
def tmp_root(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    return tmp_path


def test_exception_writes_jsonl_and_rolling(tmp_root):
    entry = notify.exception("VETO", phase="orb", symbol="US.NVDA", proposal_id="A-1",
                             rule_ids=["R8"], reason="heat over cap", date="2026-11-18")
    assert entry["kind"] == "VETO" and entry["severity"] == "warn"
    lines = (tmp_root / "runs" / "2026-11-18" / "notifications.jsonl").read_text().strip().splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["symbol"] == "US.NVDA" and rec["rule_ids"] == ["R8"] and "ts" in rec
    rolling = json.loads((tmp_root / "state" / "notifications.json").read_text())
    assert rolling[0]["proposal_id"] == "A-1"


def test_rolling_newest_first_and_capped(tmp_root):
    for i in range(55):
        notify.exception("DOWNSIZE", proposal_id=f"P-{i}", date="2026-11-18")
    rolling = json.loads((tmp_root / "state" / "notifications.json").read_text())
    assert len(rolling) == notify.MAX_ROLLING
    assert rolling[0]["proposal_id"] == "P-54"
    lines = (tmp_root / "runs" / "2026-11-18" / "notifications.jsonl").read_text().strip().splitlines()
    assert len(lines) == 55  # append-only audit trail is never truncated


def test_fail_soft_never_raises(tmp_root, monkeypatch):
    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(ledger, "append", boom)
    assert notify.exception("VETO", reason="x") is None


def test_corrupt_rolling_file_recovers(tmp_root):
    p = tmp_root / "state" / "notifications.json"
    p.parent.mkdir(parents=True)
    p.write_text("{not json")
    entry = notify.exception("RECONCILE", severity="high")
    assert entry is not None
    assert json.loads(p.read_text())[0]["kind"] == "RECONCILE"


def test_cli(tmp_root, capsys):
    rc = notify.main(["--kind", "VETO", "--symbol", "US.SPY", "--rules", "R8,R9", "--reason", "heat"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["logged"] and out["rule_ids"] == ["R8", "R9"]


def _verdict(verdict, is_entry=True):
    return {"proposal_id": "A-1", "symbol": "US.NVDA", "side": "BUY", "verdict": verdict,
            "dominant_action": verdict, "original_qty": 10, "adjusted_qty": 5 if verdict == "DOWNSIZE" else 10,
            "may_send": verdict != "VETO", "no_send_reason": "test", "is_entry": is_entry,
            "rules": [{"rule": "R8", "passed": verdict == "VETO"}], "advisory_rules": []}


@pytest.fixture
def gate_env(tmp_root, monkeypatch):
    import cycle
    monkeypatch.setattr(cycle.vcommittee, "applies", lambda p, policy: False)
    monkeypatch.setattr(cycle.shadow, "shadow_append", lambda *a, **k: None)
    return cycle


def _run_gate(cycle, monkeypatch, verdict, trading_enabled):
    monkeypatch.setattr(cycle.risk_gate, "evaluate", lambda p, s, pol: verdict)
    policy = {"trading_enabled": trading_enabled}
    cycle.gate_all([{"proposal_id": "A-1", "symbol": "US.NVDA", "side": "BUY", "qty": 10, "price": 100.0}],
                   {}, policy, "orb", "2026-11-18", False)
    path = ledger.runs_dir("2026-11-18") / "notifications.jsonl"
    return [json.loads(l) for l in path.read_text().strip().splitlines()] if path.exists() else []


def test_gate_veto_and_downsize_notify_when_live(gate_env, monkeypatch):
    recs = _run_gate(gate_env, monkeypatch, _verdict("VETO"), True)
    assert len(recs) == 1 and recs[0]["kind"] == "VETO" and recs[0]["severity"] == "warn"
    (ledger.runs_dir("2026-11-18") / "notifications.jsonl").unlink()
    recs = _run_gate(gate_env, monkeypatch, _verdict("DOWNSIZE"), True)
    assert len(recs) == 1 and recs[0]["kind"] == "DOWNSIZE" and recs[0]["adjusted_qty"] == 5


def test_blocked_exit_is_high_severity(gate_env, monkeypatch):
    recs = _run_gate(gate_env, monkeypatch, _verdict("VETO", is_entry=False), True)
    assert recs[0]["severity"] == "high"


def test_approve_and_disabled_trading_are_silent(gate_env, monkeypatch):
    assert _run_gate(gate_env, monkeypatch, _verdict("APPROVE"), True) == []
    assert _run_gate(gate_env, monkeypatch, _verdict("VETO"), False) == []