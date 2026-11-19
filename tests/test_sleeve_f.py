"""K4: sleeve F (VWAP mean reversion) — mechanism, trend filter, check-time and regime guards."""
import pandas as pd

from veto import indicators, calendar as vcal
import sleeve_f_impl as F

ASOF = pd.Timestamp("2026-11-13", tz=vcal.ET)
F_CFG = {"enabled": True, "weight": 1.0, "entry_stretch_atr": 0.75, "stop_atr_mult": 0.75,
         "atr_days": 14, "ema_fast": 10, "ema_slow": 20, "risk_per_trade_pct": 0.25,
         "notional_cap_pct": 15.0, "top_n": 4, "max_concurrent": 4, "min_session_bars": 12,
         "check_times_et": ["10:00", "11:00", "12:00", "13:00", "14:00"]}


def policy(weight=1.0):
    return {"sleeves": {"F": {**F_CFG, "weight": weight}},
            "regime": {"postures": {p: {"risk_multiplier": m} for p, m in
                       {"FULL": 1.0, "CAUTIOUS": 0.5, "DEFENSE": 0.25, "LOCKDOWN": 0.0}.items()}}}


def daily_uptrend(n=60):
    idx = pd.date_range(end=ASOF, periods=n, freq="B", tz=vcal.ET)
    closes = [100.0 + i * 0.2 for i in range(n)]
    return pd.DataFrame({"open": closes, "high": [c + 1 for c in closes],
                         "low": [c - 1 for c in closes], "close": closes,
                         "volume": [1e6] * n}, index=idx)


def session_dip():
    idx = pd.date_range(start=ASOF.normalize() + pd.Timedelta(hours=9, minutes=30),
                        periods=18, freq="5min", tz=vcal.ET)   # 09:30..10:55, all closed by 11:00
    px = [100.0] * 13 + [97.0] * 5
    return pd.DataFrame({"open": px, "high": [p + 0.2 for p in px], "low": [p - 0.2 for p in px],
                         "close": px, "volume": [1e6] * 18}, index=idx)


def market(regime="FULL", now_et="11:00", dip=True, trend=True):
    intraday = session_dip() if dip else session_dip().assign(close=101.0, open=101.0,
                                                             high=101.2, low=100.8)
    d = daily_uptrend()
    if not trend:
        d = d.assign(close=list(reversed(d["close"].tolist())))
    now_ts = float((ASOF.normalize() + pd.Timedelta(hours=int(now_et[:2]), minutes=int(now_et[3:]))).timestamp())
    state = {"regime": regime, "total_equity": 100000.0, "now_et": now_et, "now_ts": now_ts,
             "session": "regular", "account_id": "COMP123", "positions": []}
    return {"state": state, "intraday": {"AAA": intraday}, "daily": {"AAA": d.iloc[:-1]},
            "quotes": {"AAA": {"price": float(intraday["close"].iloc[-1]), "market_cap": 1e10,
                               "quote_ts": now_ts}},
            "universe_meta": {}, "f_candidates": ["AAA"]}


def test_dip_in_uptrend_proposes_long_with_vwap_target():
    m = market()
    out = F.generate(m, policy())
    assert len(out) == 1
    p = out[0]
    assert p["side"] == "BUY" and p["sleeve"] == "F" and p["symbol"].endswith("AAA")
    t = indicators.session_vwap(m["intraday"]["AAA"])
    atr14 = indicators.atr(m["daily"]["AAA"], 14)
    assert p["stop_price"] < p["price"]
    assert abs(p["meta"]["target"] - round(t, 4)) < 1e-6
    assert p["meta"]["stretch_atr"] >= 0.75
    assert abs(p["stop_price"] - (p["price"] - 0.75 * atr14)) < 0.02
    assert p["qty"] >= 1


def test_no_proposal_when_price_above_vwap():
    assert F.generate(market(dip=False), policy()) == []


def test_no_proposal_in_downtrend():
    assert F.generate(market(trend=False), policy()) == []


def test_off_check_time_is_flat():
    assert F.generate(market(now_et="11:30"), policy()) == []


def test_lockdown_and_defense_block_f():
    assert F.generate(market(regime="LOCKDOWN"), policy()) == []
    assert F.generate(market(regime="DEFENSE"), policy()) == []


def test_cautious_reduces_size():
    p = policy()
    p["sleeves"]["F"]["notional_cap_pct"] = 100.0   # remove notional cap so risk fraction shows
    full = F.generate(market(regime="FULL"), p)[0]["qty"]
    half = F.generate(market(regime="CAUTIOUS"), p)[0]["qty"]
    assert half == int(full * 0.25)   # long_half frac 0.5 x posture mult 0.5
    assert 1 <= half < full


def test_zero_weight_disables():
    assert F.generate(market(), policy(weight=0.0)) == []