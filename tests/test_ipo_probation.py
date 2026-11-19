"""IPO probation: ANT-style names are fetched like orb_wide but armable only once real
history exists (min_history_days completed daily sessions + full prior RVOL baseline)."""
import shutil
from datetime import datetime

import pandas as pd
import pytest

import broker_bridge
import cycle
import risk_gate as rg
from veto import calendar as vcal, ledger, preclear as vp, sleeve_orb, sleeve_util as U
from test_preclear import BULL_FIRST, RED_KEEP, analyst_out, args_for, clear_all, et

TODAY = "2026-11-17"
PROBATION_UNIVERSE = {"ipo_probation": [{"symbol": "ANT", "min_history_days": 15}]}
BREAKOUT_BARS = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
                 (101.2, 102.0, 101.1, 101.9, 900)]


def sessions_frame(n_prior, today_bars, first_vol=1000.0):
    rows, idx = [], []
    for d in pd.bdate_range(end=pd.Timestamp("2026-11-16"), periods=n_prior):
        for k in range(3):
            idx.append(pd.Timestamp(d, tz=vcal.ET) + pd.Timedelta(hours=9, minutes=30 + 5 * k))
            rows.append((100, 100.5, 99.5, 100, first_vol))
    for k, b in enumerate(today_bars):
        idx.append(pd.Timestamp(f"{TODAY} 09:30", tz=vcal.ET) + pd.Timedelta(minutes=5 * k))
        rows.append(b)
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=pd.DatetimeIndex(idx))


def daily_n(n):
    idx = pd.bdate_range(end=pd.Timestamp("2026-11-16"), periods=n).tz_localize(vcal.ET)
    return pd.DataFrame({"open": 100.0, "high": 102.0, "low": 98.0, "close": 100.0, "volume": 1e6}, index=idx)


@pytest.fixture
def policy():
    p = rg.load_policy(session_pnls=[1.0, 1.0])
    p["risk_tier"] = "conservative"
    p = rg.apply_risk_tier(p, 1.0)
    p["accounts"]["competition_id"] = "COMP123"
    return p


def market(code, df, ddf, now, universe=None):
    state = {"regime": "FULL", "total_equity": 100000.0, "account_id": "COMP123", "session": "regular",
             "now_ts": now.timestamp(), "positions": []}
    return {"state": state, "intraday": {code: df}, "daily": {code: ddf},
            "quotes": {code: {"price": float(df["close"].iloc[-1]), "quote_ts": now.timestamp(), "market_cap": 3e12}},
            "orb_candidates": [code], "universe": universe or {}}


def test_probation_eligible_fails_closed_on_missing_history():
    now = et(f"{TODAY}T09:36")
    m = market("ANT", sessions_frame(3, [BULL_FIRST]), daily_n(3), now, PROBATION_UNIVERSE)
    assert U.probation_eligible("ANT", m) is False          # short daily AND short RVOL baseline
    m = market("ANT", sessions_frame(3, [BULL_FIRST]), daily_n(15), now, PROBATION_UNIVERSE)
    assert U.probation_eligible("ANT", m) is False          # daily ok, baseline only 3 prior sessions
    m = market("ANT", sessions_frame(14, [BULL_FIRST]), daily_n(14), now, PROBATION_UNIVERSE)
    assert U.probation_eligible("ANT", m) is False          # baseline ok, daily one session short
    m = market("ANT", sessions_frame(14, [BULL_FIRST]), daily_n(15), now, PROBATION_UNIVERSE)
    assert U.probation_eligible("ANT", m) is True
    assert U.probation_eligible("ANT", {"universe": PROBATION_UNIVERSE}) is False
    assert U.probation_eligible("NVDA", m) is True          # non-probation names unaffected


def test_preclear_skips_probation_until_history_exists(policy):
    now = et(f"{TODAY}T09:36")
    short = market("ANT", sessions_frame(3, [BULL_FIRST]), daily_n(3), now, PROBATION_UNIVERSE)
    assert vp.candidates(short, policy) == []               # RVOL 3 on a 3-day baseline must NOT arm
    full = market("ANT", sessions_frame(14, [BULL_FIRST]), daily_n(15), now, PROBATION_UNIVERSE)
    props = vp.candidates(full, policy)
    assert len(props) == 1 and props[0]["symbol"] == "US.ANT"


def test_sleeve_orb_skips_probation_until_history_exists(policy):
    now = et(f"{TODAY}T09:51")
    short = market("ANT", sessions_frame(3, BREAKOUT_BARS), daily_n(3), now, PROBATION_UNIVERSE)
    assert sleeve_orb.generate(short, policy) == []
    full = market("ANT", sessions_frame(14, BREAKOUT_BARS), daily_n(15), now, PROBATION_UNIVERSE)
    props = sleeve_orb.generate(full, policy)
    assert len(props) == 1 and props[0]["symbol"] == "US.ANT" and props[0]["side"] == "BUY"


def test_quote_symbols_fetch_probation_at_preclar_only(tmp_path):
    (tmp_path / "config").mkdir()
    shutil.copy(cycle.ROOT / "config" / "universe.yaml", tmp_path / "config" / "universe.yaml")
    shutil.copy(cycle.ROOT / "config" / "policy.yaml", tmp_path / "config" / "policy.yaml")
    positions = {"ret_code": 0, "data": {"positions": []}}
    now = datetime(2026, 11, 17, 9, 30, tzinfo=vcal.ET)
    assert "US.ANT" in broker_bridge.quote_symbols("preclear", positions, now=now, root=tmp_path)
    assert "US.ANT" not in broker_bridge.quote_symbols("premarket", positions, now=now, root=tmp_path)


def test_cycle_arms_ant_only_with_history_and_orb_loads_its_candles(tmp_path, monkeypatch, policy):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    seen_syms = []

    def fake_market(syms, pol, now=None, **kw):
        seen_syms.append(list(syms))
        n = sum(1 for k in range(len(BREAKOUT_BARS))
                if et(f"{TODAY}T09:{30 + 5 * k:02d}") + pd.Timedelta(minutes=5) <= vcal.to_et(now))
        df = sessions_frame(14, BREAKOUT_BARS[:max(n, 1)])
        return {"daily": {"ANT": daily_n(15)}, "intraday": {"ANT": df},
                "quotes": {"ANT": {"price": float(df["close"].iloc[-1]), "quote_ts": now.timestamp(),
                                   "market_cap": 3e12}}, "sources": {"real": 1, "synthetic": 0}}

    monkeypatch.setattr(cycle, "load_market", fake_market)
    monkeypatch.setattr(cycle, "compute_regime", lambda *a: "FULL")
    monkeypatch.setattr(cycle.U, "stock_codes", lambda u: ["NVDA"])
    r = cycle.run_phase(args_for("preclear", f"{TODAY}T09:36:00-05:00", tmp_path, label="TEST", pinned=True))
    assert r["preclear"]["intents"][0]["id"] == "1117-orb-ANT"
    assert "ANT" in seen_syms[-1]                           # probation fetched at preclear
    path = vp.path_for(tmp_path, TODAY)
    doc = vp.load(path)
    clear_all(doc, "1117-orb-ANT")
    vp.save(path, doc)
    r2 = cycle.run_phase(args_for("orb", f"{TODAY}T09:51:00-05:00", tmp_path, label="TEST", pinned=True))
    assert "ANT" in seen_syms[-1]                           # pc_watch: armed intent gets candles in orb
    assert r2["n_proposals"] == 1 and r2["preclear"]["counts"] == {vp.TRIGGERED: 1}