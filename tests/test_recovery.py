"""H2: stateless recovery from broker positions + order history remarks."""
import hashlib
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

import pytest
import yaml

import broker_bridge
import risk_gate as rg
from veto import execution as ex, exits as vx, calendar as vcal
from mock_broker import MockBroker

ROOT = ex.ROOT
ACC = "PRAC456"
CLOCK = lambda: 1794852000.0  # noqa: E731


@pytest.fixture
def env():
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    uni = yaml.safe_load((ROOT / "config" / "universe.yaml").read_text())
    pol = rg.load_policy()
    pol["accounts"]["practice_id"] = ACC
    return cal, uni, pol


def opened(tmp_path, code="SPY", qty=1, stop=495.0, side="BUY"):
    b = MockBroker(ACC)
    book = ex.Ledger(tmp_path / "orders.json", clock=CLOCK)
    key = ex.make_key("2026-11-17", "orb", code, "1")
    book.create_entry(key=key, account_id=ACC, symbol=code, side=side, qty=qty, price=500.0,
                      stop_price=stop, sleeve="A", risk_pct=0.25)
    b.send_outbox(book)
    b.step()
    book.ingest_history(b.history_order_list(ACC, 100)["data"]["orders"])
    book.save()
    return b, book, key


def broker_view(b):
    return b.position_list(ACC, 100)["data"]["positions"], b.history_order_list(ACC, 100)["data"]["orders"]


def test_cold_start_rebuilds_and_enforces_stop(tmp_path, env):
    cal, uni, pol = env
    b, book, key = opened(tmp_path)
    (tmp_path / "orders.json").unlink()                         # state/ deleted
    pos, orders = broker_view(b)
    rebuilt, rep = ex.recover(ACC, pos, orders, path=tmp_path / "orders.json", clock=CLOCK)
    assert rep["cold_start"] is True and rep["entries"] == 1
    assert rep["reconcile"]["status"] == "CLEAN"
    assert rep["stops"] == [{"symbol": "US.SPY", "side": "BUY", "qty": 1, "stop_price": 495.0,
                             "sleeve": "A", "parent_key": key}]
    now = datetime(2026, 11, 17, 11, 0, tzinfo=vcal.ET)
    due = vx.due_exits(rebuilt, now, cal, pol, uni, {"SPY": {"price": 494.0}}, {}, ACC)
    assert due and due[0]["reason"] == "soft_stop" and due[0]["qty"] == 1
    vx.apply_exits(rebuilt, due)
    b.price["SPY"] = 494.0
    b.send_outbox(rebuilt)
    b.step()
    pos, orders = broker_view(b)
    again, rep2 = ex.recover(ACC, pos, orders, path=tmp_path / "orders.json", clock=CLOCK)
    assert again.intents[key]["status"] == ex.CLOSED
    assert rep2["reconcile"]["status"] == "CLEAN" and rep2["stops"] == []
    assert all(p["qty"] == "0" for p in pos)


def test_flatten_after_cold_start(tmp_path, env):
    cal, uni, pol = env
    b, _, key = opened(tmp_path)
    (tmp_path / "orders.json").unlink()
    rebuilt, _ = ex.recover(ACC, *broker_view(b), path=tmp_path / "orders.json", clock=CLOCK)
    now = datetime(2026, 11, 17, 15, 51, tzinfo=vcal.ET)
    due = vx.due_exits(rebuilt, now, cal, pol, uni, {"SPY": {"price": 501.0}}, {}, ACC)
    assert [d["reason"] for d in due] == ["intraday_flatten_1550"]


def test_duplicate_protection_after_cold_start(tmp_path):
    b, _, key = opened(tmp_path)
    (tmp_path / "orders.json").unlink()
    rebuilt, _ = ex.recover(ACC, *broker_view(b), path=tmp_path / "orders.json", clock=CLOCK)
    it, new = rebuilt.create_entry(key=key, account_id=ACC, symbol="SPY", side="BUY", qty=1, price=500.0,
                                   stop_price=495.0, sleeve="A")
    assert new is False and rebuilt.outbox() == []
    assert rebuilt.open_entry_for("SPY", ACC) is not None
    n = b.calls
    b.send_outbox(rebuilt)
    assert b.calls == n


def test_same_slug_twice_at_broker_holds(tmp_path):
    b, _, key = opened(tmp_path)
    b.input_order(ACC, 2, "SPY", 1, 1, 1, text=ex.entry_remark(key, "A", 495.0), price=500.0)
    b.step()
    (tmp_path / "orders.json").unlink()
    _, rep = ex.recover(ACC, *broker_view(b), path=tmp_path / "orders.json", clock=CLOCK)
    assert rep["reconcile"]["status"] == "HOLD"
    assert any(m["type"] == "duplicate_remark" for m in rep["reconcile"]["mismatches"])


def test_manual_position_reported_and_left_alone(tmp_path, env):
    cal, uni, pol = env
    b = MockBroker(ACC)
    b.price["QQQ"] = 600.0
    b.input_order(ACC, 2, "QQQ", 1, 1, 1, text="", price=600.0)
    b.step()
    rebuilt, rep = ex.recover(ACC, *broker_view(b), path=tmp_path / "orders.json", clock=CLOCK)
    assert rep["reconcile"]["unmanaged"] == [{"symbol": "QQQ", "qty": 1, "action": "reported, left alone"}]
    assert rep["reconcile"]["status"] == "CLEAN" and rep["stops"] == []
    now = datetime(2026, 11, 17, 15, 59, tzinfo=vcal.ET)
    assert vx.due_exits(rebuilt, now, cal, pol, uni, {"QQQ": {"price": 1.0}}, {}, ACC) == []


def test_legacy_smoke_remark_ignored(tmp_path):
    b = MockBroker(ACC)
    b.input_order(ACC, 2, "SPY", 1, 1, 1, text="veto:smoke-1", price=500.0)
    b.step()
    _, rep = ex.recover(ACC, *broker_view(b), path=tmp_path / "orders.json", clock=CLOCK)
    assert rep["ignored_remarks"] == ["veto:smoke-1"] and rep["entries"] == 0
    assert rep["reconcile"]["unmanaged"][0]["symbol"] == "SPY"


def test_local_ledger_merge_keeps_tighter_stop(tmp_path):
    b, book, key = opened(tmp_path, stop=495.0)
    book.intents[key]["stop_price"] = 498.0                     # trailed locally after entry
    book.save()
    rebuilt, rep = ex.recover(ACC, *broker_view(b), path=tmp_path / "orders.json", clock=CLOCK)
    assert rep["cold_start"] is False
    assert rebuilt.intents[key]["stop_price"] == 498.0
    assert rep["merge"]["stop_tightened"][0]["key"] == key


def test_local_fill_unknown_to_broker_holds(tmp_path):
    b, book, _ = opened(tmp_path)
    ghost = ex.make_key("2026-11-17", "orb", "QQQ", "1")
    book.create_entry(key=ghost, account_id=ACC, symbol="QQQ", side="BUY", qty=1, price=600.0,
                      stop_price=590.0, sleeve="A")
    book.intents[ghost].update(status=ex.FILLED, filled_qty=1, broker_order_id="999")
    book.save()
    _, rep = ex.recover(ACC, *broker_view(b), path=tmp_path / "orders.json", clock=CLOCK)
    assert rep["reconcile"]["status"] == "HOLD"
    assert any(m["type"] == "ledger_only" for m in rep["reconcile"]["mismatches"])


def test_partial_exit_rebuild_moves_stop(tmp_path):
    b, book, key = opened(tmp_path, qty=4)
    book.create_exit(key, 2, "partial_2r")
    b.send_outbox(book)
    b.step()
    (tmp_path / "orders.json").unlink()
    rebuilt, rep = ex.recover(ACC, *broker_view(b), path=tmp_path / "orders.json", clock=CLOCK)
    assert rebuilt.open_qty(key) == 2
    assert rebuilt.intents[key]["stop_price"] == 500.0          # breakeven after the partial
    assert rep["stops"][0]["qty"] == 2


def test_exit_remark_parses_and_fits():
    key = ex.make_key("2026-11-17", "orb", "NVDA")
    r = ex.exit_remark(key, "intraday_flatten_1550")
    p = ex.parse_remark(r)
    assert len(r) <= 100 and p["slug"] == key and p["exit"]
    assert p["key"] == f"{key}-x-{ex._reason_tag('intraday_flatten_1550')}"


def test_closed_legacy_history_does_not_hold(tmp_path):
    b, book, key = opened(tmp_path)
    book.create_exit(key, 1, "intraday_flatten_1550")
    b.send_outbox(book)
    b.step()
    book.ingest_history(b.history_order_list(ACC, 100)["data"]["orders"])
    for o in b.orders:                                           # pre-remark era: broker text unparseable
        o["text"] = "veto:2026-11-16-monitor-1300-SPY-buy"
    book.save()
    _, rep = ex.recover(ACC, *broker_view(b), path=tmp_path / "orders.json", clock=CLOCK)
    assert rep["reconcile"]["status"] == "CLEAN"
    assert len(rep["merge"]["kept_history"]) == 2 and rep["merge"]["ledger_only"] == []


def _snapshot_payloads():
    return ({"ret_code": 0, "data": {"positions": []}},
            {"ret_code": 0, "data": {"orders": []}, "pagination": {"has_more": False}},
            {"ret_code": 0, "data": {"total_asset": 100000.0, "balance": 100000.0}})


def test_broker_snapshot_requires_recent_atomic_account_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1000.0)
    positions, orders, funds = _snapshot_payloads()
    broker_bridge.write_snapshot(tmp_path, ACC, 990.0, positions, orders, funds)
    got_positions, got_orders, info = broker_bridge.load_snapshot(tmp_path, ACC, now_ts=1000.0)
    assert got_positions == [] and got_orders == []
    assert info["status"] == "FRESH" and info["total_equity"] == 100000.0
    assert broker_bridge.load_snapshot(tmp_path, "OTHER", now_ts=1000.0)[2]["status"] == "HOLD"
    assert broker_bridge.load_snapshot(tmp_path, ACC, now_ts=1060.1)[2]["status"] == "HOLD"
    assert broker_bridge.load_snapshot(tmp_path, ACC, now_ts=980.0)[2]["status"] == "HOLD"
    (tmp_path / "positions.json").write_text('{"ret_code":0,"data":{"positions":[{}]}}')
    assert broker_bridge.load_snapshot(tmp_path, ACC, now_ts=1000.0)[2]["status"] == "HOLD"


def test_broker_snapshot_rejects_failed_or_paginated_reads(tmp_path, monkeypatch):
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1000.0)
    positions, orders, funds = _snapshot_payloads()
    bad = dict(orders, pagination={"has_more": True})
    with pytest.raises(ValueError, match="complete broker history"):
        broker_bridge.write_snapshot(tmp_path, ACC, 999.0, positions, bad, funds)
    with pytest.raises(ValueError, match="successful raw"):
        broker_bridge.write_snapshot(tmp_path, ACC, 999.0, {"ret_code": -1}, orders, funds)
    for field in ("account_id", "acc_id"):
        for payload in ({**funds, field: "OTHER"}, {**funds, "data": {**funds["data"], field: "OTHER"}}):
            with pytest.raises(ValueError, match="account mismatch"):
                broker_bridge.write_snapshot(tmp_path, ACC, 999.0, positions, orders, payload)


def _valid_order():
    return {"order_id": "123", "symbol": "SPY", "side": 1, "qty": "10", "cum_qty": "10",
            "price": "500", "avg_fill_price": "500", "status": 4, "order_type": 1,
            "create_time": "1000", "update_time": "1000", "text": "manual"}


@pytest.mark.parametrize("field,value", [
    ("order_id", ""), ("qty", "inf"), ("qty", "-1"), ("qty", "1.5"), ("cum_qty", "nan"),
    ("cum_qty", "11"), ("side", 3), ("status", float("nan")), ("order_type", 2),
    ("price", "nan"), ("avg_fill_price", "inf"), ("create_time", "nan"), ("update_time", "1"),
])
def test_broker_snapshot_rejects_malformed_order_records(tmp_path, monkeypatch, field, value):
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1000.0)
    positions, _, funds = _snapshot_payloads()
    bad = _valid_order()
    bad[field] = value
    orders = {"ret_code": 0, "data": {"orders": [bad]}, "pagination": {"has_more": False}}
    with pytest.raises(ValueError):
        broker_bridge.write_snapshot(tmp_path, ACC, 990.0, positions, orders, funds)
    good = {"ret_code": 0, "data": {"orders": [_valid_order()]}, "pagination": {"has_more": False}}
    broker_bridge.write_snapshot(tmp_path, ACC, 990.0, positions, good, funds)
    blob = (json.dumps(orders, separators=(",", ":")) + "\n").encode()
    (tmp_path / "orders.json").write_bytes(blob)
    meta = json.loads((tmp_path / "snapshot.json").read_text())
    meta["sha256"]["orders"] = hashlib.sha256(blob).hexdigest()
    (tmp_path / "snapshot.json").write_text(json.dumps(meta))
    assert broker_bridge.load_snapshot(tmp_path, ACC, now_ts=1000.0)[2]["status"] == "HOLD"


def _fill_capture(capture):
    for name, payload in zip(("positions", "orders", "funds"), _snapshot_payloads()):
        path = Path(capture["files"][name])
        path.write_text(json.dumps(payload))
        os.utime(path, (capture["observed_at"] + 1, capture["observed_at"] + 1))


def test_capture_cli_records_original_fetch_and_rejects_reuse(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1000.0)
    assert broker_bridge.main(["--account", ACC, "snapshot-start", "--directory", str(tmp_path)]) == 0
    capture = json.loads(capsys.readouterr().out)
    _fill_capture(capture)
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1010.0)
    command = ["--account", ACC, "snapshot", "--capture", capture["capture"], "--directory", str(tmp_path)]
    assert broker_bridge.main(command) == 0
    assert json.loads(capsys.readouterr().out)["observed_at"] == 1000.0
    before = (tmp_path / "snapshot.json").read_bytes()
    with pytest.raises(ValueError, match="already consumed"):
        broker_bridge.main(command)
    assert (tmp_path / "snapshot.json").read_bytes() == before
    assert broker_bridge.load_snapshot(tmp_path, ACC, now_ts=1061)[2]["status"] == "HOLD"
    with pytest.raises(SystemExit):
        broker_bridge.main(command + ["--observed-at", "1061"])
    assert (tmp_path / "snapshot.json").read_bytes() == before


def test_capture_refetch_accepts_identical_flat_broker_reads(tmp_path, monkeypatch):
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1000.0)
    first = broker_bridge.start_snapshot(tmp_path, ACC)
    _fill_capture(first)
    broker_bridge.seal_snapshot(tmp_path, ACC, first["capture"])
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1065.0)
    second = broker_bridge.start_snapshot(tmp_path, ACC)
    assert second["capture"] != first["capture"]
    assert not any(Path(p).exists() for p in second["files"].values())
    _fill_capture(second)
    broker_bridge.seal_snapshot(tmp_path, ACC, second["capture"])
    assert broker_bridge.load_snapshot(tmp_path, ACC, now_ts=1070)[2]["observed_at"] == 1065.0


@pytest.mark.parametrize("elapsed", [61.0, -1.0, float("nan"), float("inf")])
def test_capture_expiry_cannot_be_refreshed(tmp_path, monkeypatch, elapsed):
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1000.0)
    capture = broker_bridge.start_snapshot(tmp_path, ACC)
    _fill_capture(capture)
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1000.0 + elapsed)
    with pytest.raises(ValueError, match="capture expired"):
        broker_bridge.seal_snapshot(tmp_path, ACC, capture["capture"])
    assert not (tmp_path / "snapshot.json").exists()


def test_capture_rejects_old_response_files_and_wrong_account(tmp_path, monkeypatch):
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1000.0)
    capture = broker_bridge.start_snapshot(tmp_path, ACC)
    _fill_capture(capture)
    with pytest.raises(ValueError, match="account does not match"):
        broker_bridge.seal_snapshot(tmp_path, "OTHER", capture["capture"])
    with pytest.raises(ValueError, match="target broker directory"):
        broker_bridge.seal_snapshot(tmp_path / "other", ACC, capture["capture"])
    path = Path(capture["files"]["positions"])
    os.utime(path, (999.0, 999.0))
    with pytest.raises(ValueError, match="after this capture started"):
        broker_bridge.seal_snapshot(tmp_path, ACC, capture["capture"])
    assert not (tmp_path / "snapshot.json").exists()


def test_capture_missing_failed_or_paginated_reads_never_install(tmp_path, monkeypatch):
    monkeypatch.setattr(broker_bridge.time, "time", lambda: 1000.0)
    capture = broker_bridge.start_snapshot(tmp_path, ACC)
    with pytest.raises(FileNotFoundError):
        broker_bridge.seal_snapshot(tmp_path, ACC, capture["capture"])
    for bad in ({"ret_code": -1}, {"ret_code": 0, "data": {"orders": []},
                                      "pagination": {"has_more": True}}):
        capture = broker_bridge.start_snapshot(tmp_path, ACC)
        _fill_capture(capture)
        Path(capture["files"]["orders"]).write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            broker_bridge.seal_snapshot(tmp_path, ACC, capture["capture"])
        assert not (tmp_path / "snapshot.json").exists()


def test_cloud_phase_quote_symbols_are_deterministic(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "state" / "preclear").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "universe.yaml", tmp_path / "config" / "universe.yaml")
    shutil.copy(ROOT / "config" / "policy.yaml", tmp_path / "config" / "policy.yaml")
    (tmp_path / "state" / "preclear" / "2026-11-18.json").write_text(json.dumps({"intents": [
        {"symbol": "INTU", "status": "ARMED", "would_trigger": None},
        {"symbol": "CSCO", "status": "EXPIRED", "would_trigger": None},
    ]}))
    (tmp_path / "state" / "stops.json").write_text(json.dumps([
        {"symbol": "US.XLK", "stop_price": 100.0},
    ]))
    positions = {"ret_code": 0, "data": {"positions": [{"code": "US.ADBE"}]}}
    now = datetime(2026, 11, 18, 10, 0, tzinfo=vcal.ET)

    for phase in ("premarket", "preclear", "monitor", "swing"):
        codes = broker_bridge.quote_symbols(phase, positions, now=now, root=tmp_path)
        assert "US.SPY" in codes and "US.QQQ" in codes and "US.ADBE" in codes
        assert len(codes) == len(set(codes))
    assert "US.BRK.B" in broker_bridge.quote_symbols("preclear", positions, now=now, root=tmp_path)
    for invalid in ({"ret_code": -1}, {"ret_code": 0, "data": {}},
                    {"ret_code": 0, "data": {"positions": []}, "pagination": {"has_more": True}}):
        with pytest.raises(ValueError):
            broker_bridge.quote_symbols("monitor", invalid, now=now, root=tmp_path)
    orb = broker_bridge.quote_symbols("orb", positions, now=now, root=tmp_path)
    assert orb == ["US.ADBE", "US.INTU"]
    assert len(orb) == len(set(orb))
    assert broker_bridge.quote_symbols("stops", positions, now=now, root=tmp_path) == [
        "US.ADBE", "US.INTU", "US.XLK"
    ]
    assert broker_bridge.quote_symbols("orb", {"ret_code": 0, "data": {"positions": []}},
                                       now=datetime(2026, 11, 19, 10, 0, tzinfo=vcal.ET), root=tmp_path) == ["US.SPY"]


def test_symbols_command_writes_validated_response(tmp_path, monkeypatch):
    monkeypatch.setattr(broker_bridge, "ROOT", tmp_path)
    positions = tmp_path / "positions.json"
    positions.write_text(json.dumps({"ret_code": 0, "data": {"positions": [{"code": "US.TEAM"}]}}))
    out = tmp_path / "symbols.json"
    assert broker_bridge.main(["--orders", str(tmp_path / "orders.json"), "symbols", "flatten",
                               f"@{positions}", "--out", str(out)]) == 0
    assert json.loads(out.read_text()) == {"symbols": ["US.TEAM"]}
