"""Full-auto launch: local order brake and day plan (no API calls)."""
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import auto_launch as al  # noqa: E402
import qca_session as qs  # noqa: E402

PIN = "5830147"
POLICY = {"accounts": {"competition_id": PIN}}


def order_event(**over):
    args = {"acc_id": PIN, "market": 100, "symbol": "US.SPY", "order_type": 1,
            "order_side": 1, "qty": "10", "price": "500.5"}
    args.update(over.pop("args", {}))
    return {"id": "tool-1", "type": "agent.mcp_tool_use", "evaluated_permission": "ask",
            "name": "mcp__Moomoo__sim_trade_input_order", "arguments": args, **over}


def test_auto_approves_plain_pinned_equity_order():
    assert qs._auto_order_check(order_event(), POLICY, 0)[0] == "approve"
    assert qs._auto_order_check(order_event(args={"order_type": 3, "price": None}), POLICY, 0)[0] == "approve"
    for tool in ("sim_trade_cancel_order", "sim_trade_modify_order"):
        ev = order_event(name=f"mcp__Moomoo__{tool}", args={"order_id": "123"})
        assert qs._auto_order_check(ev, POLICY, 0)[0] == "approve"


@pytest.mark.parametrize("args", [
    {"acc_id": "5297175"}, {"acc_id": None}, {"market": 1}, {"market": "100"},
    {"symbol": "US.AAPL261120C275000"}, {"symbol": "HK.00700"}, {"symbol": "BTC.CRYPTO"},
    {"qty": "0"}, {"qty": "-5"}, {"qty": "1.5"}, {"qty": "ten"},
    {"order_side": 3}, {"order_type": 2}, {"price": "0"}, {"price": None},
])
def test_auto_denies_anything_off_boundary(args):
    assert qs._auto_order_check(order_event(args=args), POLICY, 0)[0] == "deny"


def test_auto_denies_non_order_tool_and_over_cap():
    ev = order_event(name="mcp__Moomoo__trading_order_place")
    assert qs._auto_order_check(ev, POLICY, 0)[0] == "deny"
    ev = order_event(name="Bash")
    assert qs._auto_order_check(ev, POLICY, 0)[0] == "deny"
    assert qs._auto_order_check(order_event(), POLICY, qs.MAX_AUTO_ORDERS)[0] == "deny"


def test_confirm_auto_writes_audit_and_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(qs, "AUDIT", tmp_path / "audit.jsonl")
    monkeypatch.setattr(qs, "events", lambda sid: [order_event()])
    calls = []
    monkeypatch.setattr(qs.api, "call", lambda method, path, **kw: calls.append(kw["body"]) or (200, {}))
    handled, n = qs._confirm_stage1("sess", set(), auto=True, policy=POLICY, n_approved=0)
    assert handled == {"tool-1"} and n == 1
    assert calls[-1]["events"][0]["result"] == "approve"
    rec = json.loads((tmp_path / "audit.jsonl").read_text().strip())
    assert rec["result"] == "approve" and rec["tool"] == "sim_trade_input_order"


def test_confirm_auto_denies_foreign_account(tmp_path, monkeypatch):
    monkeypatch.setattr(qs, "AUDIT", tmp_path / "audit.jsonl")
    monkeypatch.setattr(qs, "events", lambda sid: [order_event(args={"acc_id": "999"})])
    calls = []
    monkeypatch.setattr(qs.api, "call", lambda method, path, **kw: calls.append(kw["body"]) or (200, {}))
    handled, n = qs._confirm_stage1("sess", set(), auto=True, policy=POLICY, n_approved=0)
    assert handled == {"tool-1"} and n == 0
    assert calls[-1]["events"][0]["result"] == "deny"


def test_day_plan_regular_day():
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    plan = al.day_plan(date(2026, 11, 18), cal)
    phases = [p for p, _ in plan]
    assert phases[:3] == ["premarket", "preclear", "orb"]
    assert phases[-3:] == ["swing", "flatten", "postmortem"]
    assert phases.count("monitor") == phases.count("stops") >= 20
    times = [t for _, t in plan]
    assert times == sorted(times)
    assert all(t.tzinfo is not None for t in times)
    assert dict(zip(phases[:3], (t.strftime("%H:%M") for t in times[:3]))) == \
        {"premarket": "09:00", "preclear": "09:36", "orb": "09:51"}
    by_phase = {}
    for p, t in plan:
        by_phase.setdefault(p, t.strftime("%H:%M"))
    assert by_phase["swing"] == "15:40" and by_phase["flatten"] == "15:50" and by_phase["postmortem"] == "16:10"


def test_day_plan_skips_closed_days():
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    assert al.day_plan(date(2026, 11, 21), cal) == []   # Saturday
    assert al.day_plan(date(2026, 11, 26), cal) == []   # Thanksgiving
    assert al.day_plan(date(2026, 11, 30), cal) == []   # outside competition window


def test_day_plan_half_day_flattens_early():
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    plan = al.day_plan(date(2026, 11, 27), cal)
    by_phase = {}
    for p, t in plan:
        by_phase.setdefault(p, t.strftime("%H:%M"))
    assert by_phase["flatten"] == "12:50" and by_phase["postmortem"] == "13:10"