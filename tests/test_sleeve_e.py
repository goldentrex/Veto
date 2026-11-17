"""K1: sleeve E (ETF relative-strength core) — targets, rebalance, exits, gate interaction."""
from datetime import datetime

import pandas as pd
import pytest
import yaml

import risk_gate as rg
from veto import execution as ex, exits as vx, calendar as vcal, sleeve_etf_rs as E
from mock_broker import MockBroker
from test_risk_gate import base_proposal, base_state

ACC = "PRAC456"
ASOF = pd.Timestamp("2026-11-13", tz=vcal.ET)     # a Friday


def policy():
    p = rg.load_policy()
    p["accounts"]["competition_id"] = "COMP123"
    p["accounts"]["practice_id"] = ACC
    return p


def cal():
    return yaml.safe_load((ex.ROOT / "config" / "calendar.yaml").read_text())


def universe():
    return yaml.safe_load((ex.ROOT / "config" / "universe.yaml").read_text())


def df(n=300, drift=0.001, noise=0.01, end=ASOF):
    idx = pd.date_range(end=end, periods=n, freq="B", tz=vcal.ET)
    px, closes = 100.0, []
    for i in range(n):
        px *= 1 + drift + noise * (1 if i % 2 else -1)
        closes.append(px)
    return pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes,
                         "volume": [1e6] * n}, index=idx)


CFG = {"symbols": ["AAA", "BBB", "CCC", "DDD"], "top_n": 3, "target_vol_annual": 0.05,
       "max_per_etf_pct": 20.0, "max_total_pct": 45.0}


def daily_set():
    return {"AAA": df(drift=0.003), "BBB": df(drift=0.002), "CCC": df(drift=0.001),
            "DDD": df(drift=-0.002)}


def test_targets_rank_caps_and_cash_slot():
    res = E.targets(daily_set(), ASOF, 100000.0, CFG)
    assert res["top"] == ["AAA", "BBB", "CCC"]
    assert res["rows"]["DDD"]["score"] < res["rows"]["CCC"]["score"]
    for s in res["top"]:
        r = res["rows"][s]
        assert r["weight"] <= 0.20 + 1e-9
        assert r["shares"] == int(r["weight"] * 100000.0 // r["close"])
    assert res["total_weight"] <= 0.45 + 1e-9


def test_failing_trend_slot_stays_cash_not_passed_to_fourth():
    d = daily_set()
    # crash AAA on the last bar so it ranks high on 12m but closes below its SMA100
    last = d["AAA"].iloc[-1].copy()
    last["close"] = d["AAA"]["close"].iloc[-100:].mean() * 0.9
    d["AAA"].iloc[-1] = last
    res = E.targets(d, ASOF, 100000.0, CFG)
    assert "AAA" in res["top"] and res["rows"]["AAA"]["passes"] is False
    assert res["rows"]["AAA"]["weight"] == 0.0 and res["rows"]["AAA"]["shares"] == 0
    assert "DDD" not in res["top"]


def test_targets_none_until_three_eligible():
    d = daily_set()
    d["CCC"] = df(n=100)
    d["DDD"] = df(n=100)
    assert E.targets(d, ASOF, 100000.0, CFG) is None


def test_rebalance_due_from_book_week(tmp_path):
    book = ex.Ledger(tmp_path / "orders.json", clock=lambda: 1794852000.0)
    assert E.rebalance_due(book, ACC, "2026-11-17") is True          # empty book: first live session
    key = ex.make_key("2026-11-17", "swing", "SPY", "e")
    book.create_entry(key=key, account_id=ACC, symbol="SPY", side="BUY", qty=1, price=100.0,
                      stop_price=95.0, sleeve="E")
    assert E.rebalance_due(book, ACC, "2026-11-18") is False         # same ISO week
    assert E.rebalance_due(book, ACC, "2026-11-23") is True          # next ISO week
    assert E.rebalance_due(book, "OTHER", "2026-11-18") is True      # other account's entry ignored


def market_for(positions=(), quotes=None):
    d = daily_set()
    state = {"total_equity": 100000.0, "account_id": "COMP123", "session": "regular",
             "positions": list(positions)}
    q = {s: {"price": float(f["close"].iloc[-1]), "quote_ts": ASOF.timestamp(), "market_cap": 1e11}
         for s, f in d.items()}
    q.update(quotes or {})
    return {"state": state, "daily": d, "quotes": q}


def test_generate_buys_top_and_exits_dropped_holding():
    pol = policy()
    pol["sleeves"]["E"]["symbols"] = CFG["symbols"]
    m = market_for(positions=[{"symbol": "US.DDD", "qty": 50, "sleeve": "E"}])
    props = E.generate(m, pol, due=True)
    buys = [p for p in props if p["side"] == "BUY"]
    exits = [p for p in props if p["side"] == "SELL"]
    assert {p["symbol"] for p in buys} == {"US.AAA", "US.BBB", "US.CCC"}
    assert all(p["sleeve"] == "E" and p["hold_overnight"] and p["meta"]["stop_mode"] == "close_only"
               for p in buys)
    assert len(exits) == 1 and exits[0]["symbol"] == "US.DDD" and exits[0]["qty"] == 50
    assert exits[0]["meta"]["exit_reason"] == "rebalance_exit"


def test_generate_band_skips_small_resize_but_not_full_exit():
    pol = policy()
    pol["sleeves"]["E"]["symbols"] = CFG["symbols"]
    res = E.targets(daily_set(), ASOF, 100000.0, pol["sleeves"]["E"])
    held = [{"symbol": f"US.{s}", "qty": res["rows"][s]["shares"], "sleeve": "E"} for s in res["top"]]
    held.append({"symbol": "US.DDD", "qty": 1, "sleeve": "E"})
    props = E.generate(market_for(positions=held), pol, due=True)
    assert [p["meta"]["exit_reason"] for p in props if p["side"] == "SELL"] == ["rebalance_exit"]
    assert all(p["qty"] >= 1 for p in props)


def test_generate_off_when_disabled_zero_weight_or_not_due():
    pol = policy()
    m = market_for()
    assert E.generate(m, pol, due=False) == []
    pol["sleeves"]["E"]["weight"] = 0.0
    assert E.generate(m, pol, due=True) == []
    pol["sleeves"]["E"]["weight"] = 1.0
    pol["sleeves"]["E"]["enabled"] = False
    assert E.generate(m, pol, due=True) == []


# --- exit engine / soft stops -------------------------------------------------

@pytest.fixture
def book(tmp_path):
    return ex.Ledger(tmp_path / "orders.json", clock=lambda: 1794852000.0)


def e_entry(book, code="SPY", qty=10, stop=95.0):
    key = ex.make_key("2026-11-17", "swing", code, "e")
    it, _ = book.create_entry(key=key, account_id=ACC, symbol=code, side="BUY", qty=qty,
                              price=100.0, stop_price=stop, sleeve="E")
    b = MockBroker(ACC)
    b.send_outbox(book)
    b.step(10**9)
    book.ingest_history(b.history_order_list(ACC, 100)["data"]["orders"])
    return it


def et(s):
    return datetime.fromisoformat(s).replace(tzinfo=vcal.ET)


def test_e_soft_stop_is_close_only(book):
    e_entry(book, stop=95.0)
    assert book.soft_stops(ACC) == []                     # never polled as an intraday stop
    quotes = {"SPY": {"price": 90.0}}                     # below the stop, no SMA level yet
    out = vx.due_exits(book, et("2026-11-17T15:50"), cal(), policy(), universe(), quotes, {})
    assert out == []                                      # no intraday flatten, no soft stop for E
    quotes["SPY"]["trail_level"] = 96.0
    out = vx.due_exits(book, et("2026-11-17T15:30"), cal(), policy(), universe(), quotes, {})
    assert out[0]["reason"] == "E_below_sma100" and out[0]["qty"] == 10


def test_e_excluded_from_1550_flatten_but_closed_nov25_and_halfday(book):
    e_entry(book)
    q = {"SPY": {"price": 100.0}}
    pol, c, u = policy(), cal(), universe()
    out = vx.due_exits(book, et("2026-11-17T15:50"), c, pol, u, q, {})
    assert out == []
    out = vx.due_exits(book, et("2026-11-25T15:45"), c, pol, u, q, {})
    assert out[0]["reason"] == "swing_closeout_nov25"
    out = vx.due_exits(book, et("2026-11-27T12:45"), c, pol, u, q, {})
    assert out[0]["qty"] == 10
    assert out[0]["reason"] in ("half_day_flat_1245", "competition_end")   # Nov 27 is also the last day


def test_gate_treats_e_as_overnight():
    pol = policy()
    pol["trading_enabled"] = True
    p = base_proposal()
    p.update(sleeve="E", hold_overnight=True, qty=130, price=500.0, stop_price=480.0,
             expected_edge_usd=5000.0)
    v = rg.evaluate(p, base_state(), pol)
    r9 = next(r for r in v["rules"] if r["rule"] == "R9")
    assert r9["limit"] == 60.0 and not r9["passed"]       # 65% gross > overnight cap, not 120%
