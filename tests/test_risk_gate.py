"""Tests for the deterministic risk gate. One passing + one failing case per R1-R20."""
import copy
import json

import pytest

import risk_gate as rg


@pytest.fixture
def policy():
    # two winning sessions -> full earn step, so R3/R7 expectations are deterministic;
    # tier pinned to conservative so live operator switches never move these expectations
    p = rg.load_policy(session_pnls=[1.0, 1.0])
    p["risk_tier"] = "conservative"
    p = rg.apply_risk_tier(p, 1.0)
    p["accounts"]["competition_id"] = "COMP123"
    p["accounts"]["practice_id"] = "PRAC456"
    p["trading_enabled"] = True
    return p


def base_proposal():
    return {
        "proposal_id": "p1", "account_id": "COMP123", "symbol": "US.SPY", "side": "BUY",
        "qty": 10, "price": 500.0, "order_type": "limit", "stop_price": 495.0,
        "sleeve": "A", "asset_class": "etf", "market_cap": 4e11, "quote_ts": 1000.0,
        "expected_edge_usd": 100.0, "is_entry": True, "fill_verification": "history",
        "submitted_is_filled": False, "hold_overnight": False, "leveraged_inverse": False,
    }


def base_state():
    return {
        "account_id": "COMP123", "total_equity": 100000.0, "cash": 100000.0,
        "positions": [], "open_orders": [], "orders_today": 0,
        "distinct_tickers_today": ["SPY", "QQQ", "NVDA"], "daily_pnl_pct": 0.0,
        "peak_equity": 100000.0, "current_drawdown_pct": 0.0, "losing_streak": 0,
        "winners_since_streak": 0, "stopped_out_today": [], "regime": "FULL",
        "session": "regular", "now_ts": 1010.0, "now_et": "10:00",
        "rth_open_et": "09:30", "rth_close_et": "16:00", "is_holiday": False,
        "outside_window": False, "in_event_blackout": False, "after_no_entry_et": False,
        "after_flat_by_et": False, "is_day1_end": False,
    }


def pos(symbol, qty, cost, stop, mv=None):
    return {"symbol": symbol, "qty": qty, "cost_price": cost, "stop_price": stop,
            "market_val": mv if mv is not None else qty * cost}


def rule(v, rid):
    return next(r for r in v["rules"] if r["rule"] == rid)


def test_baseline_all_pass(policy):
    v = rg.evaluate(base_proposal(), base_state(), policy)
    assert v["verdict"] == "APPROVE"
    assert len(v["rules"]) == 20
    assert all(r["passed"] and r["action"] == rg.PASS for r in v["rules"])
    assert v["may_send"] is True
    assert v["adjusted_qty"] == 10
    assert v["no_send_reason"] is None


def test_missing_entry_classification_fails_closed(policy):
    proposal = base_proposal()
    proposal["side"] = "SELL"
    del proposal["is_entry"]
    verdict = rg.evaluate(proposal, base_state(), policy)
    assert verdict["verdict"] == rg.HOLD and verdict["may_send"] is False
    assert verdict["is_entry"] is None and verdict["adjusted_qty"] == 0
    assert verdict["no_send_reason"] == "explicit Boolean is_entry required"


@pytest.mark.parametrize("rid", rg.RULE_IDS)
def test_each_rule_passes_in_baseline(policy, rid):
    v = rg.evaluate(base_proposal(), base_state(), policy)
    assert rule(v, rid)["passed"] is True
    assert rule(v, rid)["action"] == rg.PASS


# --- failing cases (one per rule) ------------------------------------------

def test_r1_fail_wrong_account(policy):
    p = base_proposal(); p["account_id"] = "OTHER"
    v = rg.evaluate(p, base_state(), policy)
    assert rule(v, "R1")["passed"] is False and rule(v, "R1")["action"] == rg.VETO
    assert v["verdict"] == "VETO" and v["may_send"] is False


def test_r1_fail_crypto(policy):
    p = base_proposal(); p["symbol"] = "CC.BTCUSD"; p["asset_class"] = "crypto"
    v = rg.evaluate(p, base_state(), policy)
    assert rule(v, "R1")["action"] == rg.VETO


def test_r1_fail_unpinned(policy):
    policy["accounts"]["competition_id"] = "PENDING_DISCOVERY"
    v = rg.evaluate(base_proposal(), base_state(), policy)
    assert rule(v, "R1")["action"] == rg.VETO and v["may_send"] is False


def test_r2_fail_price(policy):
    p = base_proposal(); p["price"] = 0.5
    v = rg.evaluate(p, base_state(), policy)
    assert rule(v, "R2")["passed"] is False and rule(v, "R2")["action"] == rg.VETO


def test_r2_fail_mktcap(policy):
    p = base_proposal(); p["market_cap"] = 1e8
    v = rg.evaluate(p, base_state(), policy)
    assert rule(v, "R2")["action"] == rg.VETO


def test_r3_fail_notional(policy):
    p = base_proposal(); p["qty"] = 50          # 25% > 20% internal cap
    v = rg.evaluate(p, base_state(), policy)
    assert rule(v, "R3")["passed"] is False and rule(v, "R3")["action"] == rg.DOWNSIZE
    assert v["verdict"] == "DOWNSIZE"
    assert 1 <= v["adjusted_qty"] < 50
    assert v["adjusted_qty"] == 40             # floor(20% * 100k / 500)


def test_r4_fail_tickers(policy):
    s = base_state(); s["is_day1_end"] = True; s["distinct_tickers_today"] = ["SPY"]
    v = rg.evaluate(base_proposal(), s, policy)
    assert rule(v, "R4")["passed"] is False and rule(v, "R4")["action"] == rg.VETO


def test_r5_fail_soft(policy):
    s = base_state(); s["orders_today"] = 60
    v = rg.evaluate(base_proposal(), s, policy)
    assert rule(v, "R5")["action"] == rg.VETO


def test_r5_fail_hard(policy):
    s = base_state(); s["orders_today"] = 180
    assert rule(rg.evaluate(base_proposal(), s, policy), "R5")["action"] == rg.VETO


def test_r5_fail_cap(policy):
    s = base_state(); s["orders_today"] = 200
    assert rule(rg.evaluate(base_proposal(), s, policy), "R5")["action"] == rg.VETO


def test_r6_fail_positions(policy):
    s = base_state()
    s["positions"] = [pos(f"US.S{i}", 1, 100, 99) for i in range(12)]
    v = rg.evaluate(base_proposal(), s, policy)   # SPY is a 13th symbol
    assert rule(v, "R6")["passed"] is False and rule(v, "R6")["action"] == rg.VETO


def test_r7_fail_risk(policy):
    p = base_proposal(); p["stop_price"] = 400.0   # risk 10*100 = 1% > 0.25%
    v = rg.evaluate(p, base_state(), policy)
    assert rule(v, "R7")["passed"] is False and rule(v, "R7")["action"] == rg.DOWNSIZE


def test_r7_regime_multiplier(policy):
    s = base_state(); s["regime"] = "CAUTIOUS"      # mult 0.5 -> limit 0.125%
    p = base_proposal(); p["stop_price"] = 480.0    # risk 10*20=200=0.2% > 0.125%
    v = rg.evaluate(p, s, policy)
    assert rule(v, "R7")["action"] == rg.DOWNSIZE
    assert v["regime_multiplier"] == 0.5


def test_r7_lockdown_veto(policy):
    s = base_state(); s["regime"] = "LOCKDOWN"      # mult 0 -> no risk budget
    v = rg.evaluate(base_proposal(), s, policy)
    assert v["verdict"] == "VETO" and v["adjusted_qty"] == 0


def test_r8_fail_heat(policy):
    s = base_state()
    s["positions"] = [pos("US.QQQ", 100, 500, 470, 50000)]   # open heat 3000 = 3%
    v = rg.evaluate(base_proposal(), s, policy)              # +50 -> 3.05% > 3%
    assert rule(v, "R8")["passed"] is False and rule(v, "R8")["action"] == rg.DOWNSIZE


def test_r9_fail_gross(policy):
    s = base_state()
    s["positions"] = [pos("US.QQQ", 2400, 500, 499, 1_200_000)]  # gross 1200%
    v = rg.evaluate(base_proposal(), s, policy)
    assert rule(v, "R9")["passed"] is False and rule(v, "R9")["action"] == rg.DOWNSIZE


def test_r9_fail_overnight_margin(policy):
    p = base_proposal(); p["hold_overnight"] = True; p["sleeve"] = "core_beta"
    s = base_state()
    s["positions"] = [pos(f"US.X{i}", 33, 500, 499, 16500) for i in range(6)]  # 99% gross
    v = rg.evaluate(p, s, policy)
    assert rule(v, "R9")["action"] == rg.VETO      # >100% overnight, no margin


def test_r10_fail_halt(policy):
    s = base_state(); s["daily_pnl_pct"] = -1.2
    v = rg.evaluate(base_proposal(), s, policy)
    assert rule(v, "R10")["passed"] is False and rule(v, "R10")["action"] == rg.VETO


def test_r10_fail_flatten(policy):
    s = base_state(); s["daily_pnl_pct"] = -1.6
    assert rule(rg.evaluate(base_proposal(), s, policy), "R10")["action"] == rg.VETO


def test_r10_exit_allowed(policy):
    s = base_state(); s["daily_pnl_pct"] = -1.6
    p = base_proposal(); p["is_entry"] = False; p["side"] = "SELL"
    v = rg.evaluate(p, s, policy)
    assert rule(v, "R10")["passed"] is True       # flatten exit must be allowed


def test_r11_fail_halve(policy):
    s = base_state(); s["current_drawdown_pct"] = -3.5
    v = rg.evaluate(base_proposal(), s, policy)
    assert rule(v, "R11")["action"] == rg.DOWNSIZE
    assert v["adjusted_qty"] == 5


def test_r11_fail_cash(policy):
    s = base_state(); s["current_drawdown_pct"] = -5.5
    v = rg.evaluate(base_proposal(), s, policy)
    assert rule(v, "R11")["action"] == rg.VETO


def test_r12_fail_streak(policy):
    s = base_state(); s["losing_streak"] = 3; s["winners_since_streak"] = 0
    v = rg.evaluate(base_proposal(), s, policy)
    assert rule(v, "R12")["action"] == rg.DOWNSIZE
    assert v["adjusted_qty"] == 5


def test_r12_recovered(policy):
    s = base_state(); s["losing_streak"] = 3; s["winners_since_streak"] = 2
    assert rule(rg.evaluate(base_proposal(), s, policy), "R12")["passed"] is True


def test_r13_fail_first5(policy):
    s = base_state(); s["now_et"] = "09:31"
    v = rg.evaluate(base_proposal(), s, policy)
    assert rule(v, "R13")["action"] == rg.VETO


def test_r13_fail_last10(policy):
    s = base_state(); s["now_et"] = "15:55"
    assert rule(rg.evaluate(base_proposal(), s, policy), "R13")["action"] == rg.VETO


def test_r13_fail_premarket_entry(policy):
    s = base_state(); s["session"] = "premarket"
    assert rule(rg.evaluate(base_proposal(), s, policy), "R13")["action"] == rg.VETO


def test_r13_fail_extended_market_order(policy):
    s = base_state(); s["session"] = "afterhours"
    p = base_proposal(); p["is_entry"] = False; p["side"] = "SELL"; p["order_type"] = "market"
    assert rule(rg.evaluate(p, s, policy), "R13")["action"] == rg.VETO


def test_r14_fail_holiday(policy):
    s = base_state(); s["is_holiday"] = True
    assert rule(rg.evaluate(base_proposal(), s, policy), "R14")["action"] == rg.VETO


def test_r14_fail_blackout(policy):
    s = base_state(); s["in_event_blackout"] = True
    assert rule(rg.evaluate(base_proposal(), s, policy), "R14")["action"] == rg.VETO


def test_r14_fail_outside_window(policy):
    s = base_state(); s["outside_window"] = True
    assert rule(rg.evaluate(base_proposal(), s, policy), "R14")["action"] == rg.VETO


def test_r15_fail_stale(policy):
    p = base_proposal(); p["quote_ts"] = 900.0    # age 110s > 60
    v = rg.evaluate(p, base_state(), policy)
    assert rule(v, "R15")["action"] == rg.HOLD
    assert v["verdict"] == "VETO" and v["dominant_action"] == rg.HOLD


def test_r15_fail_missing_ts(policy):
    p = base_proposal(); del p["quote_ts"]
    s = base_state(); s.pop("quote_ts", None)
    assert rule(rg.evaluate(p, s, policy), "R15")["action"] == rg.HOLD


def test_r16_fail_no_stop(policy):
    p = base_proposal(); p["stop_price"] = None
    assert rule(rg.evaluate(p, base_state(), policy), "R16")["action"] == rg.VETO


def test_r16_fail_wrong_side(policy):
    p = base_proposal(); p["stop_price"] = 505.0   # long stop above entry
    assert rule(rg.evaluate(p, base_state(), policy), "R16")["action"] == rg.VETO


def test_r17_fail_reentry(policy):
    s = base_state(); s["stopped_out_today"] = ["SPY"]
    assert rule(rg.evaluate(base_proposal(), s, policy), "R17")["action"] == rg.VETO


def test_r17_fail_averaging_down(policy):
    s = base_state(); s["positions"] = [pos("US.SPY", 10, 510, 500, 5100)]
    v = rg.evaluate(base_proposal(), s, policy)    # buy at 500 < cost 510
    assert rule(v, "R17")["action"] == rg.VETO


def test_r18_fail_overnight(policy):
    p = base_proposal(); p["symbol"] = "US.SQQQ"; p["leveraged_inverse"] = True
    p["hold_overnight"] = True; p["market_cap"] = 6e9
    assert rule(rg.evaluate(p, base_state(), policy), "R18")["action"] == rg.VETO


def test_r18_fail_notional(policy):
    p = base_proposal(); p["symbol"] = "US.SQQQ"; p["leveraged_inverse"] = True
    p["qty"] = 30; p["market_cap"] = 6e9           # 15% > 10%
    v = rg.evaluate(p, base_state(), policy)
    assert rule(v, "R18")["action"] == rg.DOWNSIZE


def test_r19_fail_edge(policy):
    p = base_proposal(); p["expected_edge_usd"] = 1.0
    v = rg.evaluate(p, base_state(), policy)
    assert rule(v, "R19")["action"] == rg.SKIP
    assert v["dominant_action"] == rg.SKIP and v["verdict"] == "VETO"


def test_r19_activity_fee_cap(policy):
    p = base_proposal(); p["qty"] = 100000; p["expected_edge_usd"] = 1e9
    p["stop_price"] = 499.99                        # tiny risk so R7/R8 pass
    v = rg.evaluate(p, base_state(), policy)
    r19 = rule(v, "R19")
    # activity fee capped at 8.30 even for 100k shares (0.000166*100000 = 16.6 -> 8.30)
    assert r19["passed"] is True


def test_r20_fail_submitted_is_filled(policy):
    p = base_proposal(); p["submitted_is_filled"] = True
    assert rule(rg.evaluate(p, base_state(), policy), "R20")["action"] == rg.VETO


def test_r20_fail_unverified_position(policy):
    s = base_state()
    s["positions"] = [dict(pos("US.QQQ", 1, 100, 99), submitted_unverified=True)]
    assert rule(rg.evaluate(base_proposal(), s, policy), "R20")["action"] == rg.HOLD


# --- aggregate / kill-switch / CLI behaviour --------------------------------

def test_kill_switch_blocks_send(policy):
    policy["trading_enabled"] = False
    v = rg.evaluate(base_proposal(), base_state(), policy)
    assert v["verdict"] == "APPROVE"          # rules pass...
    assert v["may_send"] is False             # ...but kill switch blocks sending
    assert "trading_enabled" in v["no_send_reason"]


def test_determinism(policy):
    p, s = base_proposal(), base_state()
    a = rg.evaluate(copy.deepcopy(p), copy.deepcopy(s), policy)
    b = rg.evaluate(copy.deepcopy(p), copy.deepcopy(s), policy)
    assert a == b


def test_all_20_rules_listed(policy):
    v = rg.evaluate(base_proposal(), base_state(), policy)
    assert [r["rule"] for r in v["rules"]] == rg.RULE_IDS


def test_print_config(policy):
    cfg = rg.print_config(policy)
    assert cfg["policy_version"] == "v1.6"
    assert cfg["competition_id"] == "COMP123"
    assert cfg["stop_orders_supported"] is False
    assert len(cfg["rules"]) == 20


def test_main_exit_zero_when_may_send(policy, tmp_path, capsys, monkeypatch):
    from datetime import datetime
    now = datetime.fromisoformat("2026-11-17T10:00:00-05:00").timestamp()
    monkeypatch.setattr(rg.time, "time", lambda: now)
    pf = tmp_path / "policy.yaml"
    pf.write_text(__import__("yaml").safe_dump(policy))
    prop = tmp_path / "p.json"; prop.write_text(json.dumps({**base_proposal(), "sleeve": "B"}))
    st = tmp_path / "s.json"; st.write_text(json.dumps(base_state()))
    quotes = tmp_path / "quotes.json"
    quotes.write_text(json.dumps({"ret_code": 0, "data": {"quote_list": [
        {"code": "US.SPY", "last_price": 500, "data_time": (now - 10) * 1000}]}}))
    code = rg.main(["--proposal", str(prop), "--account-state", str(st), "--policy", str(pf),
                    "--quotes", str(quotes)])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["may_send"] is True


def test_main_exit_nonzero_when_veto(policy, tmp_path, capsys):
    pf = tmp_path / "policy.yaml"
    policy["trading_enabled"] = False
    pf.write_text(__import__("yaml").safe_dump(policy))
    prop = tmp_path / "p.json"; prop.write_text(json.dumps(base_proposal()))
    st = tmp_path / "s.json"; st.write_text(json.dumps(base_state()))
    code = rg.main(["--proposal", str(prop), "--account-state", str(st), "--policy", str(pf)])
    assert code == 1


def test_main_print_config(capsys):
    code = rg.main(["--print-config"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["policy_version"] == "v1.6"