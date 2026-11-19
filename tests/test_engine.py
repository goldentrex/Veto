import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

import risk_gate
from veto import data, ledger, shadow, sleeve_util as U
from veto import sleeve_orb, sleeve_index_momentum, sleeve_swing, sleeve_event

ROOT = Path(__file__).resolve().parent.parent
POLICY = risk_gate.load_policy(str(ROOT / "config" / "policy.yaml"), session_pnls=[1.0, 1.0])
UNIVERSE = __import__("yaml").safe_load((ROOT / "config" / "universe.yaml").read_text())


def _policy(**over):
    p = json.loads(json.dumps(POLICY))
    p["accounts"]["competition_id"] = "COMP123"
    p["trading_enabled"] = True
    p.update(over)
    return p


# --- data layer -------------------------------------------------------------

def test_adapt_moomoo_candles():
    payload = {"kline_list": [
        {"time_key": 1760227200000, "open_price": 10, "high_price": 11, "low_price": 9, "close_price": 10.5, "volume": 1000},
        {"time_key": 1760227500000, "open_price": 10.5, "high_price": 12, "low_price": 10, "close_price": 11.5, "volume": 1500},
    ]}
    df = data.adapt_moomoo_candles(payload)
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert len(df) == 2
    assert df["close"].iloc[-1] == 11.5
    assert isinstance(df.index, pd.DatetimeIndex)


def test_adapt_empty():
    assert len(data.adapt_moomoo_candles({"kline_list": []})) == 0


def test_synthetic_labelled():
    df = data.synthetic_candles("SPY", days=10, interval="1d")
    assert df.attrs["synthetic"] is True
    assert len(df) == 10


def test_get_candles_offline_synthetic():
    df, meta = data.get_candles("US.SPY", "1d", "2y", allow_network=False, use_cache=False)
    assert meta["synthetic"] is True
    assert meta["source"] == "synthetic"
    assert len(df) > 0


def test_get_candles_moomoo_priority():
    payload = {"kline_list": [{"time_key": 1760227200000, "open_price": 10, "high_price": 11,
                               "low_price": 9, "close_price": 10.5, "volume": 1000}]}
    df, meta = data.get_candles("US.SPY", moomoo_json=payload, allow_network=False)
    assert meta["source"] == "moomoo" and not meta["synthetic"]


# --- ledger / shadow --------------------------------------------------------

def test_ledger_append_only(tmp_path):
    p = tmp_path / "d.jsonl"
    ledger.append({"action": "NO_ACTION", "phase": "orb"}, path=p)
    ledger.append({"action": "VETO", "phase": "orb", "rule_ids": ["R1"]}, path=p)
    rows = ledger.read(path=p)
    assert len(rows) == 2
    assert rows[0]["action"] == "NO_ACTION"
    assert rows[1]["rule_ids"] == ["R1"]
    assert all("ts" in r for r in rows)


def test_shadow_pnl_signed():
    long = {"symbol": "US.SPY", "side": "BUY", "qty": 10, "entry_price": 100}
    short = {"symbol": "US.QQQ", "side": "SELL", "qty": 10, "entry_price": 100}
    assert shadow.position_pnl(long, 105) == pytest.approx(50)
    assert shadow.position_pnl(long, 95) == pytest.approx(-50)
    assert shadow.position_pnl(short, 95) == pytest.approx(50)


def test_shadow_veto_value_signed():
    v = shadow.veto_value(100000, 99000, 100500)
    assert v["gate_vs_shadow"] == pytest.approx(1000)    # gate avoided shadow loss
    assert v["real_vs_spy"] == pytest.approx(-500)
    v2 = shadow.veto_value(100000, 101000, 100000)
    assert v2["gate_vs_shadow"] == pytest.approx(-1000)  # gate cost return (honest, signed)


def test_shadow_equity_marks():
    entries = [{"symbol": "SPY", "side": "BUY", "qty": 10, "entry_price": 100}]
    assert shadow.shadow_equity(entries, {"SPY": 110}, start=100000) == pytest.approx(100100)


# --- sleeve helpers ---------------------------------------------------------

def test_direction_postures():
    assert U.direction("FULL", "A", POLICY)[:2] == (True, False)
    assert U.direction("DEFENSE", "A", POLICY)[:2] == (False, True)
    assert U.direction("LOCKDOWN", "A", POLICY)[:2] == (False, False)
    assert U.direction("FULL", "C", POLICY)[0] is True
    assert U.direction("CAUTIOUS", "C", POLICY)[0] is False


def _orb_market():
    prior = pd.bdate_range("2026-10-20", periods=14)
    rows, idx = [], []
    for d in prior:
        ts = pd.Timestamp(d).tz_localize("UTC") + pd.Timedelta(hours=9, minutes=30)
        idx.append(ts); rows.append({"open": 99, "high": 100, "low": 98, "close": 99, "volume": 1000})
    t0 = pd.Timestamp("2026-11-17 09:30", tz="UTC")
    t1 = pd.Timestamp("2026-11-17 09:40", tz="UTC")
    idx += [t0, t1]
    rows += [{"open": 99, "high": 100, "low": 98, "close": 99.5, "volume": 3000},
             {"open": 100, "high": 101.5, "low": 99.8, "close": 101, "volume": 4000}]
    intraday = pd.DataFrame(rows, index=idx)
    didx = pd.bdate_range("2026-10-20", periods=20)
    dclose = 99 + np.cumsum(np.random.default_rng(0).normal(0, 0.3, 20))
    daily = pd.DataFrame({"open": dclose, "high": dclose + 1, "low": dclose - 1,
                          "close": dclose, "volume": 1e6}, index=pd.DatetimeIndex(didx).tz_localize("UTC"))
    state = {"regime": "FULL", "total_equity": 100000.0, "session": "regular",
             "now_ts": t1.timestamp(), "account_id": "COMP123", "positions": []}
    return {"state": state, "intraday": {"NVDA": intraday}, "daily": {"NVDA": daily},
            "quotes": {"NVDA": {"price": 101, "market_cap": 3e12, "quote_ts": t1.timestamp()}},
            "universe": UNIVERSE, "universe_meta": U.universe_meta(UNIVERSE),
            "orb_candidates": ["NVDA"]}


def test_orb_breakout_long():
    p = _policy(stop_orders_supported=True)   # 5-min OR so the 09:40 bar is a breakout
    props = sleeve_orb.generate(_orb_market(), p)
    assert len(props) == 1
    pr = props[0]
    assert pr["side"] == "BUY" and pr["sleeve"] == "A"
    assert pr["stop_price"] < pr["price"]
    assert pr["qty"] > 0
    assert pr["meta"]["rvol"] >= 1.2
    assert pr["symbol"] == "US.NVDA"


def test_orb_no_proposal_in_lockdown():
    m = _orb_market(); m["state"]["regime"] = "LOCKDOWN"
    assert sleeve_orb.generate(m, _policy(stop_orders_supported=True)) == []


def _band_market():
    prior = pd.bdate_range("2026-10-20", periods=14)
    rows, idx = [], []
    for d in prior:
        base = pd.Timestamp(d).tz_localize("UTC")
        for hm, cl in ((9, 30), (10, 0)):
            ts = base + pd.Timedelta(hours=hm, minutes=(30 if hm == 9 else 0))
            idx.append(ts); rows.append({"open": 100, "high": 101, "low": 99, "close": 100 if hm == 9 else 101, "volume": 1000})
    t0 = pd.Timestamp("2026-11-17 09:30", tz="UTC")
    t1 = pd.Timestamp("2026-11-17 10:00", tz="UTC")
    idx += [t0, t1]
    rows += [{"open": 100, "high": 100.5, "low": 99.5, "close": 100, "volume": 2000},
             {"open": 101, "high": 102.5, "low": 100.8, "close": 102, "volume": 3000}]
    intraday = pd.DataFrame(rows, index=idx)
    didx = pd.bdate_range("2026-10-20", periods=20)
    dclose = 100 + np.cumsum(np.random.default_rng(1).normal(0, 0.5, 20))
    daily = pd.DataFrame({"open": dclose, "high": dclose + 1, "low": dclose - 1,
                          "close": dclose, "volume": 1e6}, index=pd.DatetimeIndex(didx).tz_localize("UTC"))
    state = {"regime": "FULL", "total_equity": 100000.0, "session": "regular", "now_et": "10:00",
             "now_ts": t1.timestamp(), "account_id": "COMP123", "positions": []}
    return {"state": state, "intraday": {"QQQ": intraday}, "daily": {"QQQ": daily},
            "quotes": {"QQQ": {"price": 102, "market_cap": 2e11, "quote_ts": t1.timestamp()}},
            "universe": UNIVERSE, "universe_meta": U.universe_meta(UNIVERSE)}


def test_index_momentum_long_above_band():
    pol = _policy()
    pol["sleeves"]["B"]["weight"] = 1.0
    props = sleeve_index_momentum.generate(_band_market(), pol)
    assert len(props) == 1
    assert props[0]["side"] == "BUY" and props[0]["sleeve"] == "B"
    assert props[0]["stop_price"] < props[0]["price"]
    assert props[0]["meta"]["setup"] == "noise_band"


def test_weight_half_halves_qty():
    full, half = _policy(), _policy()
    full["sleeves"]["B"]["weight"] = 1.0
    half["sleeves"]["B"]["weight"] = 0.5
    q1 = sleeve_index_momentum.generate(_band_market(), full)[0]["qty"]
    q2 = sleeve_index_momentum.generate(_band_market(), half)[0]["qty"]
    assert q2 == math.floor(q1 * 0.5)
    assert U.weighted_qty(1, {"weight": 0.5}) == 0
    assert U.weighted_qty(7, {"weight": 1.0}) == 7


def test_policy_v16_weights():
    s = POLICY["sleeves"]
    assert POLICY["version"] == "v1.6"
    assert (s["A"]["weight"], s["B"]["weight"], s["C"]["weight"], s["D"]["weight"], s["E"]["weight"]) == (0.5, 0.0, 0.5, 1.0, 1.0)
    assert s["A"]["rvol_min"] == 1.2 and s["A"]["top_n"] == 4 and s["A"]["max_concurrent"] == 4
    assert POLICY["regime"]["force_posture"] == "FULL"


def test_force_posture_overrides_gating_but_not_circuit_breakers():
    from veto import regime
    pol = {"regime": {"force_posture": "FULL",
                      "postures": {"LOCKDOWN": {"conditions": {"any_of": {"vix_above": 30.0, "vix_day_change_pct_min": 25.0}}},
                                   "FULL": {"conditions": {"breadth_min_pct": 55.0, "vix_max": 20.0}}}}}
    weak = {"qqq_close": 98.0, "qqq_ema10": 99.0, "qqq_ema20": 100.0, "breadth_pct": 30.0, "vix": 22.0}
    assert regime.determine_posture(weak, pol) == "FULL"          # would be DEFENSE/CAUTIOUS without overlay
    assert regime.determine_posture({**weak, "daily_loss_stop_hit": True}, pol) == "LOCKDOWN"   # R10 still fires
    assert regime.determine_posture({**weak, "vix": 35.0}, pol) == "LOCKDOWN"                   # VIX>30 still fires
    assert regime.determine_posture({**weak, "vix_day_change_pct": 30.0}, pol) == "LOCKDOWN"    # VIX spike still fires
    assert regime.determine_posture({"breadth_pct": 30.0}, pol) == "LOCKDOWN"                   # missing-data fail-closed
    no_force = {"regime": {"postures": pol["regime"]["postures"]}}
    assert regime.determine_posture(weak, no_force) == "DEFENSE"  # overlay off -> normal gating


def test_backtest_policy_strips_force_posture():
    import sys
    sys.path.insert(0, str(ROOT / "backtest"))
    import run as bt
    assert "force_posture" not in bt.backtest_policy().get("regime", {})


def test_swing_phase_loads_vix(tmp_path, monkeypatch):
    import cycle
    from test_cycle_safety import args_for
    seen = []

    class Stop(Exception):
        pass

    def spy(symbols, *a, **k):
        seen.append(list(symbols))
        raise Stop

    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    monkeypatch.setattr(cycle, "load_market", spy)
    with pytest.raises(Stop):
        cycle.run_phase(args_for("swing", "2026-11-17T15:30:00-05:00"))
    assert "VIX" in seen[0]


def test_swing_only_in_full():
    m = {"state": {"regime": "CAUTIOUS", "total_equity": 100000.0}, "daily": {}, "universe": UNIVERSE}
    assert sleeve_swing.generate(m, _policy()) == []


def test_event_gap_up_long():
    m = {"state": {"regime": "FULL", "total_equity": 100000.0, "account_id": "COMP123", "session": "regular"},
         "universe": UNIVERSE,
         "event_candidates": [{"code": "NVDA", "printed_yesterday": True, "gap_atr": 1.5,
                               "gap_day_low": 95, "gap_day_high": 105, "last_price": 102, "atr14": 4,
                               "holds_5min_or": True, "close_top_quartile": True, "market_cap": 3e12}]}
    props = sleeve_event.generate(m, _policy())
    assert len(props) == 1
    assert props[0]["side"] == "BUY" and props[0]["stop_price"] == 95
    assert props[0]["meta"]["carry_into_c"] is True


def test_event_gap_down_no_long_in_full():
    m = {"state": {"regime": "FULL", "total_equity": 100000.0, "account_id": "COMP123"},
         "universe": UNIVERSE,
         "event_candidates": [{"code": "NVDA", "printed_yesterday": True, "gap_atr": -1.5,
                               "gap_day_low": 90, "gap_day_high": 100, "last_price": 95, "atr14": 4,
                               "holds_5min_or": False, "close_top_quartile": False}]}
    assert sleeve_event.generate(m, _policy()) == []


def test_event_gap_down_short_in_defense():
    m = {"state": {"regime": "DEFENSE", "total_equity": 100000.0, "account_id": "COMP123"},
         "universe": UNIVERSE,
         "event_candidates": [{"code": "NVDA", "printed_yesterday": True, "gap_atr": -1.5,
                               "gap_day_low": 90, "gap_day_high": 100, "last_price": 95, "atr14": 4,
                               "holds_5min_or": False, "close_top_quartile": False}]}
    props = sleeve_event.generate(m, _policy())
    assert len(props) == 1 and props[0]["side"] == "SELL" and props[0]["stop_price"] == 100


def test_event_never_trades_print_day():
    m = {"state": {"regime": "FULL", "total_equity": 100000.0}, "universe": UNIVERSE,
         "event_candidates": [{"code": "NVDA", "printed_yesterday": False, "gap_atr": 2.0,
                               "gap_day_low": 95, "last_price": 102, "holds_5min_or": True}]}
    assert sleeve_event.generate(m, _policy()) == []


# --- cycle integration (offline, fail-closed) -------------------------------

def test_cycle_premarket_fail_closed(tmp_path, monkeypatch):
    import cycle
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    pol = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
    pol["trading_enabled"] = False
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(yaml.safe_dump(pol))
    args = cycle.argparse.Namespace(phase="premarket", account_state=str(ROOT / "state" / "account.json"),
                                    policy=str(policy_file), now="2026-11-17T10:00:00-05:00",
                                    moomoo_dir=None, reporting=None, day1_end=False, offline=True, dry_run=True)
    out = cycle.run_phase(args)
    assert out["action"] == "NO_ACTION"
    assert out["n_may_send"] == 0
    assert out["trading_enabled"] is False
    assert out["account_pinned"] is True    # user pinned 5830147; trading switch still off
    assert out["synthetic_data"] is True


def test_cycle_orb_blocks_unpinned(tmp_path, monkeypatch):
    import cycle
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    pol = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
    pol["accounts"]["competition_id"] = "PENDING_DISCOVERY"
    policy_path = tmp_path / "policy.yaml"
    policy_path.write_text(yaml.safe_dump(pol))
    args = cycle.argparse.Namespace(phase="orb", account_state=str(ROOT / "state" / "account.json"),
                                    policy=str(policy_path), now="2026-11-17T09:51:00-05:00",
                                    moomoo_dir=None, reporting=None, day1_end=False, offline=True, dry_run=True)
    out = cycle.run_phase(args)
    assert out["n_may_send"] == 0
    for v in out["verdicts"]:
        assert v["may_send"] is False
        assert "R1" in v["failed_rules"]   # unpinned account -> fail-closed

def test_zero_weight_sleeve_generates_nothing():
    pol = _policy()
    pol["sleeves"]["B"]["weight"] = 0.0
    assert sleeve_index_momentum.generate(_band_market(), pol) == []
