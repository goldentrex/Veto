"""--practice-size competition: policy sizing on a fixed $100k notional equity on practice 5297175.

one-share stays the default (1 share SPY/QQQ). The live config/policy.yaml is never written.
"""
import argparse
import json
from datetime import datetime

import pytest
import yaml

import cycle
import risk_gate
import run_session as RS
from veto import execution, ledger
from test_risk_gate import base_state

NOW = "2026-11-17T10:00:00-05:00"


def test_overlay_one_share_is_the_default():
    pol = risk_gate.load_policy()
    p = cycle.rehearsal_overlay(pol)
    assert p["mode"] == "rehearsal"
    assert p["rehearsal"]["practice_size"] == "one-share"
    assert p["rehearsal"]["force_qty"] == 1
    assert p["rehearsal"]["symbols"] == ["SPY", "QQQ"]
    assert pol.get("mode") != "rehearsal"          # input policy untouched


def test_overlay_competition_pins_notional_conservative_half_step():
    pol = risk_gate.load_policy()
    other = next(t for t in pol["risk_tiers"] if t != "conservative")
    p = cycle.rehearsal_overlay({**pol, "risk_tier": other}, "competition")
    assert p["rehearsal"]["practice_size"] == "competition"
    assert p["rehearsal"]["notional_equity"] == 100000.0
    assert p["rehearsal"]["force_qty"] is None
    assert p["rehearsal"]["symbols"] is None
    assert p["risk_tier_active"] == "conservative"  # even if the live tier is higher
    assert p["earn_step"] == 0.5
    t = pol["risk_tiers"]["conservative"]
    assert p["risk"]["R7"]["risk_per_trade_pct"]["A"] == pytest.approx(t["risk_per_trade_pct"]["A"] * 0.5)
    assert p["risk"]["R8"]["portfolio_heat_max_pct"] == t["portfolio_heat_max_pct"]
    assert p["risk"]["R10"]["daily_loss_halt_pct"] == t["daily_loss_halt_pct"]


def _env(tmp_path, monkeypatch, equity):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    pol = risk_gate.load_policy(session_pnls=[])
    pol["accounts"]["competition_id"] = "COMP123"
    pol["trading_enabled"] = True
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(yaml.safe_dump(pol))
    acct = base_state()
    acct.update(total_equity=equity, peak_equity=equity, cash=equity)
    account_file = tmp_path / "account.json"
    account_file.write_text(json.dumps(acct))
    ts = datetime.fromisoformat(NOW).timestamp()
    monkeypatch.setattr(cycle, "compute_regime", lambda *a: "FULL")
    monkeypatch.setattr(cycle, "load_market", lambda *a, **k: {
        "daily": {}, "intraday": {},
        "quotes": {c: {"price": 600.0, "quote_ts": ts, "market_cap": 3e12} for c in ("SPY", "NVDA")},
        "sources": {"real": 2, "synthetic": 0}})
    return policy_file, account_file


def _args(tmp_path, policy_file, account_file, size, probe="NVDA"):
    return argparse.Namespace(phase="monitor", now=NOW, offline=True, dry_run=True,
                              account_state=str(account_file), policy=str(policy_file),
                              moomoo_dir=None, reporting=None, day1_end=False,
                              orders=str(tmp_path / "orders.json"), label="TEST",
                              rehearsal=True, practice_size=size, probe=probe)


def _gate_equity(verdict):
    row = next(d for d in ledger.read(date="2026-11-17")
                 if d.get("proposal_id") == verdict["proposal_id"] and d.get("risk_verdict"))
    return row["risk_verdict"]["equity"]


def test_competition_size_uses_notional_100k_and_policy_qty(tmp_path, monkeypatch):
    policy_file, account_file = _env(tmp_path, monkeypatch, equity=5000.0)
    out = cycle.run_phase(_args(tmp_path, policy_file, account_file, "competition"))
    assert out["practice_size"] == "competition" and out["mode"] == "REHEARSAL"
    assert out["account_id"] == "5297175"
    assert out["n_proposals"] == 1                  # NVDA is not dropped
    v = out["verdicts"][0]
    assert _gate_equity(v) == 100000.0              # R1-R20 evaluated on the notional, not the $5k balance
    assert v["may_send"] is True
    book = execution.Ledger(tmp_path / "orders.json")
    it = next(iter(book.intents.values()))
    assert it["code"] == "NVDA"
    assert it["qty"] == v["adjusted_qty"] > 1       # policy size, not forced to 1
    assert it["meta"]["policy_qty"] == v["adjusted_qty"]


def test_one_share_still_forces_qty_1_on_the_real_balance(tmp_path, monkeypatch):
    policy_file, account_file = _env(tmp_path, monkeypatch, equity=100000.0)
    out = cycle.run_phase(_args(tmp_path, policy_file, account_file, "one-share", probe="SPY"))
    v = out["verdicts"][0]
    assert _gate_equity(v) == 100000.0              # the account balance, not a notional override
    assert v["may_send"] is True and v["adjusted_qty"] > 1
    book = execution.Ledger(tmp_path / "orders.json")
    it = next(iter(book.intents.values()))
    assert it["qty"] == 1


def test_one_share_drops_non_spy_qqq_competition_keeps_them(tmp_path, monkeypatch):
    policy_file, account_file = _env(tmp_path, monkeypatch, equity=100000.0)
    out = cycle.run_phase(_args(tmp_path, policy_file, account_file, "one-share", probe="NVDA"))
    assert out["n_proposals"] == 0
    assert out["rehearsal_dropped_non_spy_qqq"] == ["US.NVDA"]
    out2 = cycle.run_phase(_args(tmp_path, policy_file, account_file, "competition", probe="NVDA"))
    assert out2["n_proposals"] == 1
    assert "rehearsal_dropped_non_spy_qqq" not in out2


def _mock_runner_cycle(monkeypatch):
    calls = []

    def fake(ns):
        calls.append(ns)
        return {"action": "NO_ACTION", "n_proposals": 0, "skip_reason": None, "synthetic_data": False}
    monkeypatch.setattr(RS.cycle, "run_phase", fake)
    return calls


def test_runner_passes_practice_size_and_shows_it_in_the_heartbeat(tmp_path, monkeypatch):
    calls = _mock_runner_cycle(monkeypatch)
    monkeypatch.setattr(RS.execution, "ORDERS_PATH", tmp_path / "orders.json")
    argv = ["--mode", "practice", "--practice-size", "competition",
            "--dry-clock", "2026-11-13", "--out", str(tmp_path / "replay")]
    assert RS.main(argv) == 0
    assert calls and all(ns.rehearsal and ns.practice_size == "competition" for ns in calls)
    hb = json.loads((tmp_path / "replay" / "state" / "session_heartbeat.json").read_text())
    assert hb["practice_size"] == "competition"


def test_runner_practice_size_defaults_to_one_share(tmp_path, monkeypatch):
    calls = _mock_runner_cycle(monkeypatch)
    monkeypatch.setattr(RS.execution, "ORDERS_PATH", tmp_path / "orders.json")
    argv = ["--mode", "practice", "--dry-clock", "2026-11-13", "--out", str(tmp_path / "replay")]
    assert RS.main(argv) == 0
    assert all(ns.practice_size == "one-share" for ns in calls)
    hb = json.loads((tmp_path / "replay" / "state" / "session_heartbeat.json").read_text())
    assert hb["practice_size"] == "one-share"
    shadow = ["--mode", "shadow", "--dry-clock", "2026-11-13", "--out", str(tmp_path / "replay2")]
    assert RS.main(shadow) == 0
    hb2 = json.loads((tmp_path / "replay2" / "state" / "session_heartbeat.json").read_text())
    assert hb2["practice_size"] is None