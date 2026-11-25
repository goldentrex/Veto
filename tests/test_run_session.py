"""T1/T2 local session runner: schedule, lock, stop, dry-clock replay, NOT_REVIEWED(shadow),
would-have-armed shadow rows, bridge timeout degrade. cycle.run_phase is mocked: no network, no data.
"""
import json
import sys
from pathlib import Path

import pytest
import yaml

import run_session as RS
from veto import execution, ledger, preclear as vpre


def cal():
    return yaml.safe_load((RS.ROOT / "config" / "calendar.yaml").read_text())


def test_full_day_ticks_match_the_calendar():
    ticks = RS.session_ticks("2026-11-17", cal())
    stops = [t for t in ticks if t[1] == "stops"]
    assert len(stops) == 84 and stops[0][0] == "09:00" and stops[-1][0] == "15:55"
    assert len([t for t in ticks if t[1] == "monitor"]) == 12
    assert ("15:45", "flatten", {}) in ticks          # semis zero before the NVDA print
    assert ticks[-1] == ("16:10", "postmortem", {})
    assert len(ticks) == 104
    plain = RS.session_ticks("2026-11-18", cal())
    assert ("15:45", "flatten", {}) not in plain and len(plain) == 103
    # at a shared minute stops run before monitor / flatten
    at1530 = [t[1] for t in ticks if t[0] == "15:30"]
    assert at1530 == ["stops", "monitor", "swing"]


def test_practice_runner_uses_isolated_preclear_and_ends_flat(tmp_path, monkeypatch):
    monkeypatch.setattr(RS.execution, "ORDERS_PATH", tmp_path / "orders.json")
    runner = RS.Runner(_ns(_dry_args(tmp_path, date="2026-11-17", mode="practice")))
    assert runner.preclear_path.name == "2026-11-17-practice-5297175.json"
    assert ("15:55", "flatten", {"flatten_scope": "all"}) in runner.ticks
    runner.release("EXITED")


def test_half_day_ticks_flatten_all_at_1245():
    ticks = RS.session_ticks("2026-11-27", cal())
    assert ("12:45", "flatten", {"flatten_scope": "all"}) in ticks
    assert not any(t[1] == "swing" for t in ticks)
    assert not any(t[0] > "12:45" and t[1] != "postmortem" for t in ticks)
    assert ticks[-1] == ("16:10", "postmortem", {})


def _dry_args(tmp_path, date="2026-11-13", mode="shadow"):
    return ["--mode", mode, "--dry-clock", date, "--out", str(tmp_path / "replay")]


def test_lock_refuses_a_second_start(tmp_path):
    r1 = RS.Runner(_ns(_dry_args(tmp_path)))
    assert r1.acquire_lock() is None
    r2 = RS.Runner(_ns(_dry_args(tmp_path)))
    busy = r2.acquire_lock()
    assert busy["status"] == "ALREADY_RUNNING" and busy["pid"] == json.loads(r1.lock_path.read_text())["pid"]
    r1.release("EXITED")
    assert not r1.lock_path.exists()


def _ns(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="shadow")
    ap.add_argument("--dry-clock", dest="dry_clock")
    ap.add_argument("--out")
    ap.add_argument("--stop", action="store_true")
    ap.add_argument("--max-minutes", dest="max_minutes", type=int)
    return ap.parse_args(argv)


def test_stale_lock_is_taken_over(tmp_path):
    r = RS.Runner(_ns(_dry_args(tmp_path)))
    r.lock_path.parent.mkdir(parents=True, exist_ok=True)
    import subprocess
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    r.lock_path.write_text(json.dumps({"pid": p.pid, "mode": "shadow"}))
    assert r.acquire_lock() is None
    r.release("EXITED")


def test_do_stop(tmp_path):
    assert RS.do_stop(str(tmp_path))["status"] == "NOT_RUNNING"
    state = tmp_path / "state"
    state.mkdir()
    (state / "session.lock").write_text(json.dumps({"pid": 1}))
    assert RS.do_stop(str(tmp_path))["status"] == "STOP_REQUESTED"
    assert (state / "session.stop").exists()


def _mock_cycle(monkeypatch, handler=None):
    calls = []

    def fake(ns):
        calls.append(ns)
        if handler:
            handler(ns)
        return {"action": "NO_ACTION", "n_proposals": 0, "skip_reason": None, "synthetic_data": False}
    monkeypatch.setattr(RS.cycle, "run_phase", fake)
    return calls


def test_dry_replay_runs_every_tick_and_exits(tmp_path, monkeypatch):
    calls = _mock_cycle(monkeypatch)
    assert RS.main(_dry_args(tmp_path)) == 0
    assert len(calls) == 103                                   # 2026-11-13: no semis event
    assert all(ns.dry_run and ns.label == "SHADOW_REPLAY" for ns in calls)
    root = tmp_path / "replay"
    hb = json.loads((root / "state" / "session_heartbeat.json").read_text())
    assert hb["status"] == "EXITED" and hb["credits"] == 0
    assert not (root / "state" / "session.lock").exists()
    summary = json.loads((root / "session_summary.json").read_text())
    assert summary["status"] == "DONE" and summary["errors"] == 0
    assert ledger.ROOT == RS.ROOT                              # global state restored


def _intent(it_id="1113-orb-TEST", status=vpre.ARMED, **kw):
    return {"id": it_id, "symbol": "TEST", "side": "BUY", "sleeve": "A", "trigger": 100.0, "limit": 100.1,
            "qty": 10, "preclear_qty": 10, "stop": 99.0, "expiry_et": "10:15", "or_minutes": 15,
            "status": status, "reason": None, "review": {r: None for r in vpre.REVIEWERS},
            "checks": [], "would_trigger": None, **kw}


def test_not_reviewed_and_would_have_armed_are_logged_and_separated(tmp_path, monkeypatch):
    def handler(ns):
        pc = Path(ns.preclear_file)
        if ns.phase == "preclear":
            vpre.save(pc, {"et_date": "2026-11-13", "label": ns.label, "review_cap": 6,
                           "synthetic_data": False, "intents": [_intent()]})
        elif ns.phase == "orb":
            doc = vpre.load(pc)
            doc["intents"][0].update(status=vpre.TRIGGERED, handed=False,
                                     reason="review missing: chart_analyst,flow_analyst,red_team",
                                     entry_price=100.5, entry_stop=99.5, entry_qty=10, triggered_et="09:51")
            vpre.save(pc, doc)
    _mock_cycle(monkeypatch, handler)
    RS.main(_dry_args(tmp_path))
    root = tmp_path / "replay"
    dec = ledger.read(path=root / "runs" / "2026-11-13" / "decisions.jsonl")
    actions = [d["action"] for d in dec]
    assert "NOT_REVIEWED" in actions and "WOULD_HAVE_ARMED" in actions
    doc = vpre.load(root / "state" / "preclear" / "2026-11-13-shadow.json")
    assert doc["intents"][0]["shadow_review"] == "NOT_REVIEWED(shadow)"
    assert doc["intents"][0]["review"] == {r: None for r in vpre.REVIEWERS}   # never faked as reviewed
    rows = ledger.read(path=root / "runs" / "2026-11-13" / "shadow.jsonl")
    assert len(rows) == 1 and rows[0]["verdict"] == "NOT_REVIEWED" and rows[0]["label"] == "SHADOW_REPLAY"
    assert rows[0]["entry_price"] == 100.5 and rows[0]["may_send"] is False


def test_cycle_error_is_logged_and_the_session_continues(tmp_path, monkeypatch):
    n = [0]

    def handler(ns):
        n[0] += 1
        if n[0] == 1:
            raise RuntimeError("simulated data error")
    _mock_cycle(monkeypatch, handler)
    RS.main(_dry_args(tmp_path))
    root = tmp_path / "replay"
    dec = ledger.read(path=root / "runs" / "2026-11-13" / "decisions.jsonl")
    assert sum(d["action"] == "CYCLE_ERROR" for d in dec) == 1
    summary = json.loads((root / "session_summary.json").read_text())
    assert summary["status"] == "DONE" and summary["errors"] == 1


def _practice_runner(tmp_path, monkeypatch):
    orders = tmp_path / "orders.json"
    monkeypatch.setattr(RS.execution, "ORDERS_PATH", orders)
    r = RS.Runner(_ns(_dry_args(tmp_path, mode="practice")))
    return r, orders


def test_bridge_timeout_degrades_to_shadow_without_retry(tmp_path, monkeypatch):
    r, orders = _practice_runner(tmp_path, monkeypatch)
    book = execution.Ledger(orders)
    it, _ = book.create_entry(key=execution.make_key("2026-11-13", "orb", "SPY"), account_id="5297175", symbol="SPY",
                              side="BUY", qty=1, price=600.0, stop_price=597.0, sleeve="A")
    book.save()
    monkeypatch.setattr(RS, "BRIDGE_TIMEOUT_S", 0)
    r.bridge_wait("2026-11-13")
    book = execution.Ledger(orders)
    assert book.intents[it["key"]]["status"] == execution.CANCELLED
    assert book.outbox(100) == []                              # no retry storm
    dec = ledger.read(path=r.root / "runs" / "2026-11-13" / "decisions.jsonl")
    assert any(d["action"] == "BRIDGE_REQUEST" for d in dec)
    assert any(d["action"] == "BRIDGE_TIMEOUT" for d in dec)
    rows = ledger.read(path=r.root / "runs" / "2026-11-13" / "shadow.jsonl")
    assert len(rows) == 1 and rows[0]["bridge_timeout"] is True and rows[0]["verdict"] == "APPROVE"
    r.bridge_wait("2026-11-13")                                # second call: nothing re-requested
    dec = ledger.read(path=r.root / "runs" / "2026-11-13" / "decisions.jsonl")
    assert sum(d["action"] == "BRIDGE_REQUEST" for d in dec) == 1
    r.release("EXITED")


def test_bridge_answer_within_60s_is_accepted(tmp_path, monkeypatch):
    r, orders = _practice_runner(tmp_path, monkeypatch)
    book = execution.Ledger(orders)
    it, _ = book.create_entry(key=execution.make_key("2026-11-13", "orb", "SPY"), account_id="5297175", symbol="SPY",
                              side="BUY", qty=1, price=600.0, stop_price=597.0, sleeve="A")
    book.save()

    def fake_sleep(_s):
        b = execution.Ledger(orders)
        b.record_submit(it["key"], {"data": {"order_id": "999"}})
        b.save()
    monkeypatch.setattr(RS.time, "sleep", fake_sleep)
    monkeypatch.setattr(RS, "BRIDGE_TIMEOUT_S", 5)
    r.bridge_wait("2026-11-13")
    book = execution.Ledger(orders)
    assert book.intents[it["key"]]["status"] == execution.SUBMITTED
    dec = ledger.read(path=r.root / "runs" / "2026-11-13" / "decisions.jsonl")
    assert not any(d["action"] == "BRIDGE_TIMEOUT" for d in dec)
    assert ledger.read(path=r.root / "runs" / "2026-11-13" / "shadow.jsonl") == []
    r.release("EXITED")