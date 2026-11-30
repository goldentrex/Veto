import argparse
import json
from datetime import datetime

import pandas as pd
import pytest
import yaml

import cycle
import risk_gate
from veto import data, ledger
from test_risk_gate import base_proposal, base_state


def active_policy():
    policy = risk_gate.load_policy()
    policy["accounts"]["competition_id"] = "COMP123"
    policy["trading_enabled"] = True
    return policy


@pytest.mark.parametrize("field,value", [
    ("price", float("nan")), ("price", float("inf")), ("price", 0), ("price", -1),
    ("qty", float("nan")), ("qty", float("inf")), ("qty", 0), ("qty", -1), ("qty", 1.5),
    ("qty", "two"), ("quote_ts", float("nan")), ("quote_ts", float("inf")), ("quote_ts", 1011),
    ("stop_price", float("nan")), ("stop_price", float("inf")),
    ("market_cap", float("nan")), ("market_cap", float("inf")), ("side", "UNKNOWN"),
])
def test_invalid_order_evidence_cannot_send(field, value):
    proposal = base_proposal()
    proposal[field] = value
    result = risk_gate.evaluate(proposal, base_state(), active_policy())
    assert result["may_send"] is False
    assert result["verdict"] == "VETO"


def test_account_state_must_match_pin():
    state = base_state()
    state["account_id"] = "OTHER_ACCOUNT"
    result = risk_gate.evaluate(base_proposal(), state, active_policy())
    assert result["may_send"] is False
    assert not result["rules"][0]["passed"]


def test_synthetic_fresh_quote_still_holds():
    proposal = base_proposal()
    proposal["synthetic_data"] = True
    result = risk_gate.evaluate(proposal, base_state(), active_policy())
    assert result["dominant_action"] == "HOLD"
    assert result["may_send"] is False
    assert result["rules"][14]["value"] == "synthetic"


def test_stale_exit_requires_fresh_quote():
    proposal = base_proposal()
    proposal.update(is_entry=False, side="SELL", quote_ts=900)
    result = risk_gate.evaluate(proposal, base_state(), active_policy())
    assert result["may_send"] is False
    assert not result["rules"][14]["passed"]


def args_for(phase, now, account=None, policy=None):
    return argparse.Namespace(phase=phase, now=now, offline=True, dry_run=True,
                              account_state=str(account or cycle.ROOT / "state" / "account.json"),
                              policy=str(policy or cycle.ROOT / "config" / "policy.yaml"),
                              moomoo_dir=None, reporting=None, day1_end=False)


@pytest.mark.parametrize("now,reason", [
    ("2026-11-26T10:00:00-05:00", "holiday"),
    ("2026-11-28T10:00:00-05:00", "outside competition window"),
    ("2026-11-21T10:00:00-05:00", "market closed"),
    ("2026-11-30T10:00:00-05:00", "outside competition window"),
    ("2026-11-17T02:00:00-05:00", "market closed"),
])
def test_calendar_skip_does_not_load_market(tmp_path, monkeypatch, now, reason):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    def unexpected(*args, **kwargs):
        raise AssertionError("calendar-skipped phase must not load market data")
    monkeypatch.setattr(cycle, "load_market", unexpected)
    result = cycle.run_phase(args_for("orb", now))
    assert result["action"] == "NO_ACTION"
    assert result["skip_reason"] == reason
    assert result["data_sources"] == {"real": 0, "synthetic": 0}
    assert result["n_may_send"] == 0


def test_snapshot_is_rechecked_after_slow_market_load(tmp_path, monkeypatch):
    import shutil
    from datetime import timedelta
    start = datetime.fromisoformat("2026-11-18T10:00:00-05:00")
    clock = iter((start, start + timedelta(seconds=61)))
    monkeypatch.setattr(cycle, "_now", lambda args: next(clock))
    shutil.copytree(cycle.ROOT / "config", tmp_path / "config")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    account = tmp_path / "account.json"
    account.write_text(json.dumps({**base_state(), "equity_observations": [
        {"account_id": "COMP123", "equity": 100000, "source": "paper_api",
         "ts": start.replace(hour=9, minute=25).timestamp()}]}))
    args = args_for("monitor", None, account=account)
    args.offline = False
    args.broker = str(tmp_path / "broker")
    args.orders = str(tmp_path / "orders.json")
    checks = []
    def snapshot(directory, account, now_ts):
        checks.append(now_ts)
        if now_ts > start.timestamp() + 60:
            return [], [], {"status": "HOLD", "reason": "broker snapshot is stale or future-dated"}
        return [], [], {"status": "FRESH", "account_id": account, "observed_at": start.timestamp(), "total_equity": 100000,
                        "funds": {"balance": 100000}, "sha256": {k: "a" * 64 for k in ("funds", "orders", "positions")}}
    monkeypatch.setattr(cycle.broker_bridge, "load_snapshot", snapshot)
    monkeypatch.setattr(cycle, "load_market", lambda *a, **kw: {"daily": {}, "intraday": {}, "quotes": {}, "sources": {"real": 1, "synthetic": 0}})
    monkeypatch.setattr(cycle.sleeve_index_momentum, "generate", lambda *a, **kw: [])
    monkeypatch.setattr(cycle, "mark_books", lambda *a, **kw: {})
    result = cycle.run_phase(args)
    assert checks == [start.timestamp(), start.timestamp() + 61]
    assert result["broker_snapshot"]["status"] == "HOLD" and result["n_may_send"] == 0
    assert result["action"] == "HOLD"
    assert any(row["kind"] == "SNAPSHOT" for row in ledger.read(path=ledger.runs_dir("2026-11-18") / "notifications.jsonl"))


def test_market_preparation_is_order_free_and_reused_without_network(tmp_path, monkeypatch):
    import shutil
    start = datetime.fromisoformat("2026-11-18T10:00:00-05:00")
    shutil.copytree(cycle.ROOT / "config", tmp_path / "config")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    monkeypatch.setattr(cycle, "_now", lambda args: start)
    monkeypatch.setattr(cycle, "compute_regime", lambda *a: "FULL")
    monkeypatch.setattr(cycle.sleeve_index_momentum, "generate", lambda *a: [])
    monkeypatch.setattr(cycle, "mark_books", lambda *a, **kw: {})
    frame = pd.DataFrame({"open": [100.], "high": [101.], "low": [99.], "close": [100.], "volume": [1000.]},
                         index=pd.DatetimeIndex([start - pd.Timedelta(minutes=5)]).tz_convert(cycle.vcal.ET))
    def load(symbols, policy, **kwargs):
        return {"daily": {s: frame.iloc[:0] for s in symbols}, "intraday": {s: frame for s in symbols},
                "quotes": {s: {"price": 100., "quote_ts": start.timestamp() - 61} for s in symbols},
                "sources": {"real": len(symbols), "synthetic": 0}}
    monkeypatch.setattr(cycle, "load_market", load)
    args = args_for("monitor", None)
    args.offline = False
    args.prepare_market = str(tmp_path / "market.json")
    args.orders = str(tmp_path / "orders.json")
    result = cycle.run_phase(args)
    assert result["action"] == "MARKET_PREPARED"
    assert not (tmp_path / "runs").exists()
    assert not (tmp_path / "orders.json").exists()
    assert not (tmp_path / "state" / "reconcile.json").exists()
    prepared = json.loads((tmp_path / "market.json").read_text())
    loaded = cycle.load_prepared_market(prepared, ["SPY"], active_policy(), now=start)
    pd.testing.assert_frame_equal(loaded["intraday"]["SPY"], frame, check_dtype=False)
    assert loaded["quotes"]["SPY"]["quote_ts"] == start.timestamp() - 61
    prepared["quotes"]["SPY"]["market_cap"] = 3e12
    quotes_file = tmp_path / "quotes.json"
    quotes_file.write_text(json.dumps({"ret_code": 0, "data": {"quote_list": [
        {"code": "US.SPY", "last_price": 101., "data_time": (start.timestamp() - 1) * 1000}]}}))
    refreshed = cycle.load_prepared_market(prepared, ["SPY"], active_policy(), now=start,
                                            quotes_file=str(quotes_file))
    assert refreshed["quotes"]["SPY"] == {"price": 101., "quote_ts": start.timestamp() - 1,
                                          "quote_source": "moomoo_quote", "market_cap": 3e12}
    monkeypatch.setattr(cycle, "load_market", lambda *a, **k: pytest.fail("prepared phase performed network loading"))
    args.prepare_market = None
    args.prepared_market = str(tmp_path / "market.json")
    assert cycle.run_phase(args)["action"] == "NO_ACTION"
    for field, value in (("prepared_at", start.timestamp() - 121), ("prepared_at", start.timestamp() + 1),
                         ("phase", "swing"), ("et_date", "2026-11-17"), ("policy_sha256", "wrong")):
        broken = {**prepared, field: value}
        (tmp_path / "market.json").write_text(json.dumps(broken))
        held = cycle.run_phase(args)
        assert held["action"] == "HOLD" and held["n_may_send"] == 0
        assert "stale, future-dated or incompatible" in held["reason"]
        assert "new preparation, quotes and broker capture" in held["retry"]


def test_flatten_preparation_includes_fresh_position_missing_from_account_state(tmp_path, monkeypatch):
    import shutil
    start = datetime.fromisoformat("2026-11-24T15:55:00-05:00")
    shutil.copytree(cycle.ROOT / "config", tmp_path / "config")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    monkeypatch.setattr(cycle, "_now", lambda args: start)
    account = tmp_path / "account.json"
    account.write_text(json.dumps(base_state()))
    symbols_file = tmp_path / "quote-symbols.json"
    symbols_file.write_text(json.dumps({"symbols": ["US.TEAM"]}))
    frame = pd.DataFrame({"open": [140.], "high": [141.], "low": [139.], "close": [140.], "volume": [1000.]},
                         index=pd.DatetimeIndex([start - pd.Timedelta(minutes=5)]).tz_convert(cycle.vcal.ET))
    loaded = []
    def load(symbols, policy, **kwargs):
        loaded.append(symbols)
        return {"daily": {}, "intraday": {s: frame for s in symbols}, "quotes": {},
                "sources": {"real": len(symbols), "synthetic": 0}}
    monkeypatch.setattr(cycle, "load_market", load)
    args = args_for("flatten", None, account=account)
    args.offline = False
    args.prepare_market = str(tmp_path / "market.json")
    args.extra_symbols_file = str(symbols_file)
    args.orders = str(tmp_path / "orders.json")
    result = cycle.run_phase(args)
    assert result["action"] == "MARKET_PREPARED"
    assert loaded == [["SPY", "TEAM"]]
    prepared = json.loads((tmp_path / "market.json").read_text())
    assert "TEAM" in prepared["intraday"]
    market = cycle.load_prepared_market(
        prepared, ["SPY", "TEAM"], active_policy(), want_daily=False, now=start
    )
    pd.testing.assert_frame_equal(market["intraday"]["TEAM"], frame, check_dtype=False)


@pytest.mark.parametrize("payload", [{"symbols": []}, {"symbols": ["US.TEAM;rm"]}, {"symbols": [1]}])
def test_extra_symbol_response_fails_closed(tmp_path, payload):
    path = tmp_path / "symbols.json"
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="extra.symbol"):
        cycle.load_extra_symbols(str(path))


@pytest.mark.parametrize("reason,deferred", [("quote future-dated or stale", True), ("missing required stop", False)])
def test_preclear_defers_only_freshness_failures_without_poisoning_state(tmp_path, monkeypatch, reason, deferred):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(yaml.safe_dump(active_policy()))
    account = tmp_path / "account.json"
    account.write_text(json.dumps(base_state()))
    monkeypatch.setattr(cycle, "compute_regime", lambda *a: "FULL")
    monkeypatch.setattr(cycle, "load_market", lambda *a, **k: {
        "daily": {}, "intraday": {}, "quotes": {}, "sources": {"real": 1, "synthetic": 0}})
    proposal = {**base_proposal(), "meta": {"conditional": True}}
    monkeypatch.setattr(cycle.vpre, "candidates", lambda *a: [proposal])
    monkeypatch.setattr(cycle.shadow, "shadow_append", lambda *a, **k: None)
    monkeypatch.setattr(risk_gate, "evaluate", lambda p, s, pol: {
        "proposal_id": p["proposal_id"], "symbol": p["symbol"], "side": p["side"],
        "verdict": "VETO", "dominant_action": "HOLD", "original_qty": p["qty"], "adjusted_qty": 0,
        "may_send": False, "no_send_reason": "verdict=VETO (HOLD)", "is_entry": True,
        "rules": [{"rule": "R15", "passed": False, "reason": reason}]})
    args = args_for("preclear", "2026-11-18T09:40:00-05:00", account, policy_file)
    result = cycle.run_phase(args)
    path = cycle.vpre.path_for(tmp_path, "2026-11-18")
    if deferred:
        assert result["action"] == "HOLD" and result["preclear_deferred"]
        assert not path.exists()
        monkeypatch.setattr(risk_gate, "evaluate", lambda p, s, pol: {
            "proposal_id": p["proposal_id"], "symbol": p["symbol"], "side": p["side"],
            "verdict": "APPROVE", "dominant_action": "PASS", "original_qty": p["qty"],
            "adjusted_qty": p["qty"], "may_send": True, "no_send_reason": None, "is_entry": True, "rules": []})
        cycle.run_phase(args)
        assert cycle.vpre.load(path)["intents"][0]["status"] == cycle.vpre.ARMED
    else:
        assert cycle.vpre.load(path)["intents"][0]["status"] == cycle.vpre.VETOED
        original = path.read_bytes()
        cycle.run_phase(args)
        assert path.read_bytes() == original


@pytest.mark.parametrize("missing_qqq,vix,loss", [(True, 15., 0.), (False, 40., 0.), (False, 15., -2.)])
def test_regime_exposes_actual_lockdown_inputs_without_loosening_rules(missing_qqq, vix, loss):
    policy = active_policy()
    policy["regime"]["force_posture"] = "FULL"
    daily = {"VIX": pd.DataFrame({"close": [vix, vix]})}
    if not missing_qqq:
        daily["QQQ"] = pd.DataFrame({"close": [500.] * 25})
    state = {"daily_pnl_pct": loss}
    assert cycle.compute_regime(daily, {}, policy, state) == "LOCKDOWN"
    assert state["regime_inputs"]["vix"] == vix
    assert state["regime_inputs"]["daily_loss_stop_hit"] == (loss <= -1.5)
    assert ("qqq_close" not in state["regime_inputs"]) == missing_qqq


def test_market_inputs_exclude_future_and_uncompleted_bars(monkeypatch):
    daily_index = pd.date_range("2026-11-16", periods=3, tz="America/New_York")
    intraday_index = pd.date_range("2026-11-17T09:35:00", periods=4, freq="5min", tz="America/New_York")
    def candles(symbol, interval, *args, **kwargs):
        index = daily_index if interval == "1d" else intraday_index
        frame = pd.DataFrame({"open": 500., "high": 501., "low": 499., "close": 500., "volume": 1000.}, index=index)
        return frame, {"synthetic": False, "source": "test"}
    monkeypatch.setattr(data, "get_candles", candles)
    # 09:48: the 09:45-09:50 bar is still forming -> excluded
    now = datetime.fromisoformat("2026-11-17T09:48:00-05:00")
    market = cycle.load_market(["SPY"], active_policy(), now=now)
    assert list(market["daily"]["SPY"].index) == [daily_index[0]]
    assert list(market["intraday"]["SPY"].index) == list(intraday_index[:2])
    assert market["quotes"]["SPY"]["quote_ts"] <= now.timestamp()
    # 09:51 (the orb run): the 09:45-09:50 bar has closed -> included; 09:50 still forming
    now = datetime.fromisoformat("2026-11-17T09:51:00-05:00")
    market = cycle.load_market(["SPY"], active_policy(), now=now)
    assert list(market["intraday"]["SPY"].index) == list(intraday_index[:3])
    assert market["quotes"]["SPY"]["quote_ts"] <= now.timestamp()


def test_daily_only_market_uses_fresh_quote_and_market_cap(monkeypatch):
    monkeypatch.setattr(cycle, "ALLOW_NETWORK", True)
    index = pd.date_range("2026-10-01", periods=20, tz="America/New_York")
    frame = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0,
                          "volume": 1000.0}, index=index)
    monkeypatch.setattr(data, "get_candles", lambda *a, **k: (frame, {"synthetic": False, "source": "test"}))
    now = datetime.fromisoformat("2026-11-18T15:30:00-05:00")
    monkeypatch.setattr(data, "live_quotes", lambda codes, now_ts, max_age: {
        "SPY": {"price": 600.0, "quote_ts": now_ts - 1, "quote_source": "test"}})
    monkeypatch.setattr(data, "market_caps", lambda codes: {"SPY": 3e12})
    market = cycle.load_market(["SPY"], active_policy(), want_intraday=False, now=now)
    assert market["quotes"]["SPY"]["price"] == 600.0
    assert market["quotes"]["SPY"]["market_cap"] == 3e12


def test_event_reporting_is_calendar_driven_and_uses_latest_completed_daily_close():
    policy = active_policy()
    cal = yaml.safe_load((cycle.ROOT / "config" / "calendar.yaml").read_text())
    assert cycle.reporting_symbols(cal, policy, "2026-11-18") == ["NVDA"]
    intraday = pd.DataFrame({"open": [110.0], "high": [112.0], "low": [109.0], "close": [111.0],
                             "volume": [1000.0]},
                            index=pd.DatetimeIndex([datetime.fromisoformat("2026-11-18T09:30:00-05:00")]))
    daily = pd.DataFrame({"open": [100.0] * 20, "high": [102.0] * 20, "low": [98.0] * 20,
                          "close": [100.0] * 19 + [105.0], "volume": [1000.0] * 20},
                         index=pd.date_range("2026-10-21", periods=20, tz="America/New_York"))
    market = {"intraday": {"NVDA": intraday}, "daily": {"NVDA": daily},
              "quotes": {"NVDA": {"price": 111.0, "quote_ts": intraday.index[0].timestamp(),
                                    "market_cap": 3e12}}, "universe_meta": {}}
    event = cycle.event_candidates(market, policy, ["NVDA"])[0]
    assert event["gap_atr"] > 0
    assert event["holds_5min_or"] is False


def test_synthetic_cycle_blocks_even_with_active_policy_and_fresh_proposal(tmp_path, monkeypatch):
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(yaml.safe_dump(active_policy()))
    account_file = tmp_path / "account.json"
    account_file.write_text(json.dumps(base_state()))
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    monkeypatch.setattr(cycle, "compute_regime", lambda *args: "FULL")
    monkeypatch.setattr(cycle, "load_market", lambda *args, **kwargs: {
        "daily": {}, "intraday": {}, "quotes": {}, "sources": {"real": 0, "synthetic": 1}})
    proposal = base_proposal()
    proposal["quote_ts"] = datetime.fromisoformat("2026-11-17T09:51:00-05:00").timestamp()
    monkeypatch.setattr(cycle.vpre, "candidates", lambda *args: [proposal])
    result = cycle.run_phase(args_for("preclear", "2026-11-17T09:51:00-05:00", account_file, policy_file))
    assert result["n_proposals"] == 1
    assert result["n_may_send"] == 0
    assert result["action"] == "BLOCKED_BY_GATE"
    assert "R15" in result["verdicts"][0]["failed_rules"]
    decisions = ledger.read(date="2026-11-17")
    assert decisions[0]["synthetic_data"] is True
    assert len(decisions[0]["risk_verdict"]["rules"]) == 20
    dryrun = ledger.read(ledger.runs_dir("2026-11-17") / "dryrun.jsonl")
    assert dryrun[0]["synthetic_data"] is True


@pytest.mark.parametrize("phase", cycle.PHASES)
def test_all_phases_log_labelled_offline_decisions(phase, tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    pol = yaml.safe_load((cycle.ROOT / "config" / "policy.yaml").read_text())
    pol["trading_enabled"] = False
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(yaml.safe_dump(pol))
    now = "2026-11-17T16:10:00-05:00" if phase == "postmortem" else "2026-11-17T10:00:00-05:00"
    result = cycle.run_phase(args_for(phase, now, policy=policy_file))
    assert result["n_may_send"] == 0
    assert result["trading_enabled"] is False
    assert result["synthetic_data"] is True
    row = ledger.read(ledger.runs_dir("2026-11-17") / "dryrun.jsonl")[-1]
    assert row["phase"] == phase
    assert row["synthetic_data"] is True
    assert row["n_may_send"] == 0


@pytest.mark.parametrize("entries,prices,marks", [
    ([{"symbol": "US.QQQ", "qty": 1, "entry_price": 100}], {"SPY": 110}, [100, 110]),
    ([], {"SPY": 110}, None),
    ([{"symbol": "US.SPY", "qty": 1, "entry_price": 100, "synthetic_data": True}],
     {"US.SPY": 110}, [100, 110]),
])
def test_shadow_incomplete_or_synthetic_evidence_is_unavailable(monkeypatch, entries, prices, marks):
    from veto import shadow
    monkeypatch.setattr(shadow, "read_shadow", lambda **kwargs: entries)
    result = shadow.summary(prices=prices, spy_marks=marks)
    assert result["attribution_status"] == "UNAVAILABLE"
    assert "gate_vs_shadow" not in result
    assert "real_vs_spy" not in result


def test_shadow_complete_marks_produce_signed_attribution(monkeypatch):
    from veto import shadow
    monkeypatch.setattr(shadow, "read_shadow", lambda **kwargs: [
        {"symbol": "US.SPY", "qty": 10, "entry_price": 100}])
    result = shadow.summary(prices={"US.SPY": 110}, spy_marks=[100, 110], real_equity=110000)
    assert result["attribution_status"] == "AVAILABLE"
    assert result["gate_vs_shadow"] == pytest.approx(9900)
    assert result["real_vs_spy"] == pytest.approx(0)


def test_moomoo_quotes_preserves_dotted_ticker(tmp_path):
    ts = datetime.fromisoformat("2026-11-17T10:00:00-05:00").timestamp()
    f = tmp_path / "quotes.json"
    f.write_text(json.dumps({"ret_code": 0, "observed_at": ts, "data": {"quote_list": [
        {"code": "US.BRK.B", "last_price": 500.0, "data_time": ts * 1000, "total_market_val": 1e12}]}}))
    out = cycle.moomoo_quotes(f, "regular")
    assert out["BRK.B"]["price"] == 500.0 and out["BRK.B"]["market_cap"] == 1e12


@pytest.mark.parametrize("payload", [
    {"ret_code": 1, "data": {"quote_list": []}},
    {"ret_code": 0, "data": {"quote_list": "nope"}},
    {"ret_code": 0, "data": {"quote_list": [{"code": "US.SPY", "last_price": 1, "data_time": 1}] * 2}},
    {"ret_code": 0, "data": {"quote_list": [{"last_price": 1, "data_time": 1}]}},
    {"ret_code": 0, "data": {"quote_list": [{"code": "US.SPY", "last_price": -1, "data_time": 1}]}},
])
def test_moomoo_quotes_fails_closed_on_bad_payload(tmp_path, payload):
    f = tmp_path / "quotes.json"
    f.write_text(json.dumps(payload))
    with pytest.raises(ValueError):
        cycle.moomoo_quotes(f, "regular")


@pytest.mark.parametrize("mode", ["live", "fixed_clock", "offline", "no_broker", "labelled"])
def test_agent_veto_audit_requires_live_evidence_not_dry_run_flag(tmp_path, monkeypatch, mode):
    import shutil
    from test_preclear import BULL_FIRST, RED_KEEP, analyst_out, armed_doc, daily, frame
    from veto import preclear as vpre
    start = datetime.fromisoformat("2026-11-17T09:51:00-05:00")
    monkeypatch.setattr(cycle, "_now", lambda args: start)
    shutil.copytree(cycle.ROOT / "config", tmp_path / "config")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(yaml.safe_dump(active_policy()))
    account = tmp_path / "account.json"
    account.write_text(json.dumps({**base_state(), "equity_observations": [
        {"account_id": "COMP123", "equity": 100000, "source": "paper_api",
         "ts": start.replace(hour=9, minute=25).timestamp()}]}))
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    monkeypatch.setattr(cycle, "load_market", lambda *a, **kw: {
        "daily": {"NVDA": daily()}, "intraday": {"NVDA": frame(bars)},
        "quotes": {"NVDA": {"price": 101.9, "quote_ts": start.timestamp(), "market_cap": 3e12}},
        "sources": {"real": 1, "synthetic": 0}})
    monkeypatch.setattr(cycle, "compute_regime", lambda *a: "FULL")
    monkeypatch.setattr(cycle, "mark_books", lambda *a, **kw: {})
    monkeypatch.setattr(cycle.broker_bridge, "load_snapshot",
                        lambda d, a, t: ([], [], {"status": "FRESH", "account_id": a, "observed_at": t, "total_equity": 100000,
                                                 "funds": {"balance": 100000},
                                                 "sha256": {k: "a" * 64 for k in ("funds", "orders", "positions")}}))
    doc, _ = armed_doc(active_policy(), bars=bars[:1], clear=False)
    vpre.review(doc, "1117-orb-NVDA", "chart_analyst", "CLEAR", output=analyst_out(score=1))
    vpre.review(doc, "1117-orb-NVDA", "flow_analyst", "CLEAR", output=analyst_out(score=2))
    flags = {k: 0.0 for k in ("earnings_within_2d", "extended", "crowded", "adverse_flow", "sector_weak", "stale_catalyst")}
    vpre.review(doc, "1117-orb-NVDA", "red_team", "CLEAR",
                output={**RED_KEEP, "red_flags": {**flags, "flag": False}})
    label = "REPLAY" if mode == "labelled" else None
    doc.update(account_id="COMP123", mode="competition", label=label, synthetic_data=False)
    vpre.save(vpre.path_for(tmp_path, "2026-11-17"), doc)
    args = args_for("orb", None, account=account, policy=policy_file)
    args.offline = mode == "offline"
    args.broker = None if mode == "no_broker" else str(tmp_path / "broker")
    args.orders = str(tmp_path / "orders.json")
    args.label = label
    if mode == "fixed_clock":
        args.now = "2026-11-17T09:51:00-05:00"
    assert args.dry_run is True                     # cloud default: observation must still run
    result = cycle.run_phase(args)
    assert result["n_proposals"] == 0 and result["n_may_send"] == 0   # never an executable proposal
    path = ledger.runs_dir("2026-11-17") / "agent-veto.jsonl"
    if mode == "live":
        rows = ledger.read(path)
        assert len(rows) == 1 and rows[0]["proposal_id"] == "agent-veto:1117-orb-NVDA"
        assert rows[0]["synthetic_data"] is False and rows[0]["eligible"] is True
        assert rows[0]["risk_verdict"]["verdict"] in ("APPROVE", "DOWNSIZE")
        assert ledger.read(ledger.runs_dir("2026-11-17") / "dryrun.jsonl")
    else:
        assert not path.exists()


@pytest.mark.parametrize("doc_account,doc_synthetic,expect_send,expect_reason", [
    ("COMP123", True, 1, "synthetic"),   # synthetic preclear doc must NOT block independent sleeve entries
    ("OTHER", False, 0, "account"),      # identity mismatch still fail-closes all entries
    ("COMP123", False, 1, None),         # compatible doc: no rejection
])
def test_preclear_rejection_scopes_hold_to_identity_not_data_quality(tmp_path, monkeypatch,
                                                                    doc_account, doc_synthetic,
                                                                    expect_send, expect_reason):
    import shutil
    from veto import preclear as vpre
    start = datetime.fromisoformat("2026-11-18T10:00:00-05:00")
    monkeypatch.setattr(cycle, "_now", lambda args: start)
    shutil.copytree(cycle.ROOT / "config", tmp_path / "config")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(yaml.safe_dump(active_policy()))
    account = tmp_path / "account.json"
    account.write_text(json.dumps({**base_state(), "equity_observations": [
        {"account_id": "COMP123", "equity": 100000, "source": "paper_api",
         "ts": start.replace(hour=9, minute=25).timestamp()}]}))
    vpre.save(vpre.path_for(tmp_path, "2026-11-18"),
              {"et_date": "2026-11-18", "account_id": doc_account, "mode": "competition",
               "synthetic_data": doc_synthetic, "label": None, "intents": []})
    monkeypatch.setattr(cycle, "compute_regime", lambda *a: "FULL")
    monkeypatch.setattr(cycle, "load_market", lambda *a, **kw: {
        "daily": {}, "intraday": {}, "quotes": {}, "sources": {"real": 1, "synthetic": 0}})
    monkeypatch.setattr(cycle.sleeve_index_momentum, "generate", lambda *a, **kw: [base_proposal()])
    monkeypatch.setattr(cycle.vcommittee, "applies", lambda *a, **kw: False)
    monkeypatch.setattr(cycle.sentinel, "active_flags", lambda *a, **kw: [])
    monkeypatch.setattr(cycle, "mark_books", lambda *a, **kw: {})
    monkeypatch.setattr(cycle.broker_bridge, "load_snapshot",
                        lambda d, a, t: ([], [], {"status": "FRESH", "account_id": a, "observed_at": t, "total_equity": 100000,
                                                 "funds": {"balance": 100000},
                                                 "sha256": {k: "a" * 64 for k in ("funds", "orders", "positions")}}))
    monkeypatch.setattr(risk_gate, "evaluate", lambda p, s, pol: {
        "proposal_id": p["proposal_id"], "symbol": p["symbol"], "side": p["side"], "verdict": "APPROVE",
        "dominant_action": "PASS", "original_qty": p["qty"], "adjusted_qty": p["qty"], "may_send": True,
        "no_send_reason": None, "rules": [], "is_entry": p.get("is_entry", True)})
    args = args_for("monitor", None, account=account, policy=policy_file)
    args.offline = False
    args.broker = str(tmp_path / "broker")
    args.orders = str(tmp_path / "orders.json")
    result = cycle.run_phase(args)
    assert result["n_may_send"] == expect_send
    assert result.get("preclear_rejected") == expect_reason
    if expect_send:
        assert result["verdicts"][0]["may_send"] is True
    else:
        assert result["verdicts"][0]["no_send_reason"] == "reconcile mismatch -> HOLD new entries"


@pytest.mark.parametrize("stage", [1, 2])
@pytest.mark.parametrize("evidence", ["valid", "stale", "wrong_account", "disabled", "synthetic"])
def test_sendable_cycle_action_follows_stage_without_bypassing_gate(tmp_path, monkeypatch, stage, evidence):
    import shutil
    start = datetime.fromisoformat("2026-11-18T10:00:00-05:00")
    shutil.copytree(cycle.ROOT / "config", tmp_path / "config")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    policy = active_policy()
    policy["autonomy_stage"] = stage
    policy["trading_enabled"] = evidence != "disabled"
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(yaml.safe_dump(policy))
    account = tmp_path / "account.json"
    account.write_text(json.dumps(base_state()))
    proposal = {**base_proposal(), "quote_ts": start.timestamp() - (61 if evidence == "stale" else 10)}
    if evidence == "wrong_account":
        proposal["account_id"] = "OTHER_ACCOUNT"
    monkeypatch.setattr(cycle, "compute_regime", lambda *a: "FULL")
    monkeypatch.setattr(cycle, "load_market", lambda *a, **kw: {
        "daily": {}, "intraday": {}, "quotes": {},
        "sources": {"real": int(evidence != "synthetic"), "synthetic": int(evidence == "synthetic")}})
    monkeypatch.setattr(cycle.sleeve_index_momentum, "generate", lambda *a: [proposal])
    monkeypatch.setattr(cycle.vcommittee, "applies", lambda *a: False)
    monkeypatch.setattr(cycle.sentinel, "active_flags", lambda *a: [])
    monkeypatch.setattr(cycle, "mark_books", lambda *a, **kw: {})
    monkeypatch.setattr(cycle.notify, "exception", lambda *a, **kw: None)
    args = args_for("monitor", start.isoformat(), account, policy_file)
    args.orders = str(tmp_path / "orders.json")
    result = cycle.run_phase(args)
    assert result["autonomy_stage"] == stage
    assert result["human_approval_required"] is (stage == 1)
    if evidence == "valid":
        assert result["n_may_send"] == 1
        assert result["action"] == ("READY_FOR_GUARD" if stage == 2 else "READY_FOR_HUMAN_APPROVAL")
    else:
        assert result["n_may_send"] == 0
        assert result["action"] == "BLOCKED_BY_GATE"
    assert "outbox" not in result
    assert not (tmp_path / "orders.json").exists()


def test_fanout_cap_holds_entries_beyond_daily_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    monkeypatch.setattr(cycle.shadow, "shadow_append", lambda *a, **k: None)
    monkeypatch.setattr(risk_gate, "evaluate", lambda p, s, pol: {
        "proposal_id": p["proposal_id"], "symbol": "SPY", "side": "BUY", "verdict": "APPROVE",
        "dominant_action": None, "original_qty": 1, "adjusted_qty": 1, "may_send": True,
        "no_send_reason": None, "rules": [], "is_entry": p.get("is_entry", True)})
    policy = {"fanout": {"max_per_day": 2}}
    props = [{"proposal_id": f"P{i}", "symbol": "SPY", "side": "BUY", "qty": 1, "price": 1} for i in range(2)]
    cycle.gate_all(props, {}, policy, "monitor", "2026-11-17", True)
    more = [{"proposal_id": "P2", "symbol": "SPY", "side": "BUY", "qty": 1, "price": 1},
            {"proposal_id": "X", "symbol": "SPY", "side": "SELL", "qty": 1, "price": 1, "is_entry": False}]
    verdicts, _ = cycle.gate_all(more, {}, policy, "monitor", "2026-11-17", True)
    assert verdicts[0]["may_send"] is False and verdicts[0]["no_send_reason"] == "fanout_cap"
    assert "fanout_cap" in verdicts[0]["failed_rules"]
    assert verdicts[1]["may_send"] is True
