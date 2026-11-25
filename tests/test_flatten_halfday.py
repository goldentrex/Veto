"""K5: the half-day flatten works from broker state alone; dedicated Nov 27 12:45 ET schedule entry."""
import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

import pytest
import yaml

import broker_bridge
import cycle
import risk_gate as rg
import qca_payloads as qp
from veto import execution as ex, ledger
from mock_broker import MockBroker
from test_risk_gate import base_state

ACC = "COMP123"


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "root"
    (root / "config").mkdir(parents=True)
    (root / "state").mkdir()
    for f in ("universe.yaml", "calendar.yaml"):
        shutil.copy(cycle.ROOT / "config" / f, root / "config" / f)
    monkeypatch.setattr(cycle, "ROOT", root)
    monkeypatch.setattr(ledger, "ROOT", root)
    pol = rg.load_policy()
    pol["risk_tier"] = "conservative"
    pol = rg.apply_risk_tier(pol, 1.0)
    pol["trading_enabled"] = False
    pol["accounts"]["competition_id"] = ACC
    pfile = tmp_path / "policy.yaml"
    pfile.write_text(yaml.safe_dump(pol))
    afile = tmp_path / "account.json"
    st = base_state()
    st["account_id"] = ACC
    afile.write_text(json.dumps(st))
    return root, pfile, afile


def broker_dir_with_positions(root, observed_at):
    """Three filled sleeves (A intraday, C and E swing) known only to the broker."""
    b = MockBroker(ACC)
    b.price.update({"SPY": 100.0, "QQQ": 100.0, "XLK": 100.0})
    scratch = ex.Ledger(root / "scratch_orders.json", clock=lambda: 1794852000.0)
    for code, sleeve in (("SPY", "A"), ("QQQ", "C"), ("XLK", "E")):
        key = ex.make_key("2026-11-17", "swing" if sleeve != "A" else "orb", code, "1")
        scratch.create_entry(key=key, account_id=ACC, symbol=code, side="BUY", qty=2, price=100.0,
                             stop_price=95.0, sleeve=sleeve)
    b.send_outbox(scratch)
    b.step(10**9)
    scratch.ingest_history(b.history_order_list(ACC, 100)["data"]["orders"])
    bdir = root / "state" / "broker"
    broker_bridge.write_snapshot(bdir, ACC, observed_at, b.position_list(ACC, 100),
                                 b.history_order_list(ACC, 100),
                                 {"ret_code": 0, "data": {"total_asset": 100000.0, "balance": 100000.0}})
    (root / "scratch_orders.json").unlink(missing_ok=True)   # no local ledger survives
    return bdir


def args_for(phase, now, env, broker=None, scope="intraday"):
    root, pfile, afile = env
    return argparse.Namespace(phase=phase, now=now, offline=True, dry_run=True,
                              account_state=str(afile), policy=str(pfile), moomoo_dir=None,
                              reporting=None, day1_end=False, orders=str(root / "fresh_orders.json"),
                              label=None, broker=str(broker) if broker else None, flatten_scope=scope)


def test_halfday_flatten_from_broker_state_alone(env, monkeypatch):
    root, _, _ = env
    observed_at = datetime.fromisoformat("2026-11-27T12:45:00-05:00").timestamp()
    monkeypatch.setattr(broker_bridge.time, "time", lambda: observed_at)
    bdir = broker_dir_with_positions(root, observed_at)
    assert not (root / "fresh_orders.json").exists()
    r = cycle.run_phase(args_for("flatten", "2026-11-27T12:45:00-05:00", env, broker=bdir, scope="all"))
    assert r["n_proposals"] == 3                       # A + C + E, all from broker remarks
    assert all(v["is_entry"] is False for v in r["verdicts"])
    assert {v["symbol"] for v in r["verdicts"]} == {"US.SPY", "US.QQQ", "US.XLK"}
    assert r["trading_enabled"] is False               # nothing can actually send


def test_normal_day_intraday_flatten_spares_swing_sleeves(env, monkeypatch):
    root, _, _ = env
    observed_at = datetime.fromisoformat("2026-11-17T15:50:00-05:00").timestamp()
    monkeypatch.setattr(broker_bridge.time, "time", lambda: observed_at)
    bdir = broker_dir_with_positions(root, observed_at)
    r = cycle.run_phase(args_for("flatten", "2026-11-17T15:50:00-05:00", env, broker=bdir))
    assert r["n_proposals"] == 1
    assert r["verdicts"][0]["symbol"] == "US.SPY"


def test_nov27_halfday_schedule_entry_is_manual_and_broker_only():
    _, sch, errs = qp.build(write=False)
    assert errs == []
    assert "flatten-halfday" in sch and len(sch) == 10
    s = sch["flatten-halfday"]
    c = s["create"]
    assert c["name"] == "veto-flatten-halfday"
    assert c["trigger_policy"] == {"type": "manual"}
    assert c["metadata"]["live_cron"] == "45 12 27 11 *"
    assert s["go_live"]["trigger_policy"]["expression"] == "45 12 27 11 *"
    assert s["template"] == "veto-desk-chief-lite"
    msg = c["initial_events"][0]["content"]
    assert "--broker state/broker" in msg and "--flatten-scope all" in msg
    assert "sim_trade_position_list" in msg and "sim_trade_history_order_list" in msg
    assert "--phase flatten" in msg


def test_calendar_halfday_matches_schedule():
    cal = yaml.safe_load((cycle.ROOT / "config" / "calendar.yaml").read_text())
    half = next(h for h in cal["half_days"] if h["date"] == "2026-11-27")
    assert half["flat_by_et"] == "12:45"
    entry = next(p for p in cal["schedule"]["phases"] if p.get("name") == "flatten-halfday")
    assert entry["cron"] == "45 12 27 11 *" and entry["flatten_scope"] == "all"
