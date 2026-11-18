import json
from datetime import datetime

import pandas as pd
import pytest

import cycle
import risk_gate
from veto import attribution as A, calendar as vcal, data, ledger

DAY = "2026-11-18"


def bars(rows, start=f"{DAY}T09:30:00"):
    idx = pd.date_range(start, periods=len(rows), freq="5min", tz="America/New_York")
    return pd.DataFrame([{"open": o, "high": h, "low": l, "close": c, "volume": 1000.0} for o, h, l, c in rows],
                        index=idx)


def et(hm, day=DAY):
    return datetime.fromisoformat(f"{day}T{hm}:00").replace(tzinfo=vcal.ET)


def pos(side="BUY", sleeve="A", entry=100.0, stop=99.0, at="09:40", qty=10, verdicts=("VETO",), adjusted=None):
    return {"code": "SPY", "side": side, "sleeve": sleeve, "qty": qty, "entry": entry, "stop": stop,
            "entry_ts": et(at).timestamp(), "proposal_id": "P1", "verdicts": list(verdicts),
            "adjusted_qty": adjusted, "duplicates": 0, "exit_ts": None}


def flat_day(n=80, px=100.0):
    return bars([(px, px + 0.2, px - 0.2, px)] * n)


def test_soft_stop_fills_at_stop_on_a_later_bar():
    df = bars([(100, 100.5, 99.5, 100), (100, 100.2, 99.8, 100), (100, 100.1, 98.9, 99.2)] + [(99, 99.2, 98.8, 99)] * 5)
    p = pos(at="09:31")
    A._exit(p, df, et("10:30"))
    assert (p["status"], p["exit_reason"], p["exit"]) == ("CLOSED", "soft_stop", 99.0)


def test_entry_bar_range_does_not_trigger_the_stop():
    df = bars([(100, 100.5, 98.0, 100)] + [(100, 100.2, 99.8, 100.1)] * 3)
    p = pos(at="09:31")
    A._exit(p, df, et("09:50"))
    assert p["status"] == "OPEN" and p["mark"] == 100.1


def test_gap_through_stop_fills_at_open():
    df = bars([(100, 100.2, 99.8, 100), (98.5, 98.7, 98.2, 98.4)])
    p = pos(at="09:31")
    A._exit(p, df, et("09:45"))
    assert p["exit"] == 98.5


@pytest.mark.parametrize("sleeve,cut,reason", [("A", "15:50", "intraday_flatten_1550"),
                                               ("B", "15:55", "intraday_flatten_1555")])
def test_intraday_sleeves_flatten_at_their_deadline(sleeve, cut, reason):
    df = flat_day(78)
    df.loc[df.index[-6:], "close"] = [101, 102, 103, 104, 105, 106]       # 15:30..15:55 bars
    p = pos(sleeve=sleeve, stop=90.0)
    A._exit(p, df, et("16:00"))
    last = df[df.index + pd.Timedelta(minutes=5) <= et(cut)]["close"].iloc[-1]
    assert (p["exit_reason"], p["exit"]) == (reason, float(last))


def test_swing_sleeve_is_marked_not_flattened():
    p = pos(sleeve="C", stop=90.0)
    A._exit(p, flat_day(78), et("16:00"))
    assert p["status"] == "OPEN" and p["mark"] == 100.0


def test_vetoed_loser_is_credited_to_the_gate_in_usd_and_r():
    p = pos(verdicts=("VETO", "VETO"))
    p.update(status="CLOSED", exit=99.0, mark=None)
    attr, unmarked = A.attribute([p], [])
    assert unmarked == 0
    assert attr["vetoed"] == {"usd": 10.0, "r": 1.0, "n": 1}


def test_downsize_credits_only_the_removed_fraction():
    p = pos(verdicts=("DOWNSIZE",), adjusted=4)
    p.update(status="CLOSED", exit=99.0, mark=None)
    attr, _ = A.attribute([p], [{"code": "SPY", "side": "BUY", "qty": 4, "entry_ts": p["entry_ts"]}])
    assert attr["downsized"]["usd"] == pytest.approx(6.0)


def test_approved_but_not_sent_is_not_a_veto_effect():
    p = pos(verdicts=("APPROVE",))
    p.update(status="CLOSED", exit=101.0, mark=None)
    attr, _ = A.attribute([p], [])
    assert attr["vetoed"]["n"] == 0 and attr["approved_not_sent"] == {"usd": -10.0, "r": -1.0, "n": 1}


def test_unmarked_position_makes_the_book_unavailable_not_zero():
    p = pos()
    A._exit(p, None, et("10:00"))
    attr, unmarked = A.attribute([p], [])
    assert unmarked == 1 and p["pnl"] is None


def test_baseline_waits_for_its_start_date():
    df = flat_day(10)
    assert A.baseline(df, "2026-11-19", et("10:00"))["status"] == "UNAVAILABLE"
    b = A.baseline(bars([(100, 101, 99, 100), (100, 103, 99, 102)]), DAY, et("09:45"))
    assert b["status"] == "AVAILABLE" and b["open"] == 100 and b["pnl"] == pytest.approx(2000.0)


def write_rows(root, rows, decisions=()):
    d = root / "runs" / DAY
    d.mkdir(parents=True, exist_ok=True)
    (d / "shadow.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (d / "decisions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in decisions))


def test_report_folds_duplicates_drops_exits_and_attributes(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    t1, t2 = et("09:40").timestamp(), et("09:50").timestamp()
    base = {"symbol": "US.SPY", "side": "BUY", "qty": 10, "entry_price": 100.0, "stop": 99.0, "sleeve": "A",
            "is_entry": True, "verdict": "VETO", "adjusted_qty": 10, "ts": "2026-11-18T14:40:00Z"}
    write_rows(tmp_path, [{**base, "proposal_id": "P1", "now_ts": t1},
                          {**base, "proposal_id": "P2", "now_ts": t2},
                          {**base, "proposal_id": "X", "side": "SELL", "is_entry": False, "now_ts": t2}])
    df = bars([(100, 100.2, 99.8, 100)] * 4 + [(99.5, 99.6, 98.5, 98.8)] * 4)
    monkeypatch.setattr(data, "get_candles", lambda *a, **k: (df, {"synthetic": False}))
    rep = A.report(DAY, et("10:30"), tmp_path / "none.json", "COMP", DAY, allow_network=False)
    assert rep["shadow_rows"] == {"real": 3, "entries": 2, "exits_excluded": 1}
    assert rep["shadow_book"]["n"] == 1 and rep["shadow_book"]["duplicates_folded"] == 1
    assert rep["shadow_book"]["pnl"] == pytest.approx(-10.0)
    assert rep["veto_book"] == {**rep["veto_book"], "pnl": 0, "n": 0}
    assert rep["attributed_to_vetoes_usd"] == pytest.approx(10.0) and rep["attributed_to_vetoes_r"] == 1.0
    assert rep["attributed_to_vetoes_n"] == 1 and rep["residual_execution_usd"] == pytest.approx(0.0)


def test_report_is_unavailable_when_bars_are_synthetic(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    write_rows(tmp_path, [{"symbol": "US.SPY", "side": "BUY", "qty": 1, "entry_price": 100.0, "stop": 99.0,
                           "sleeve": "A", "is_entry": True, "verdict": "VETO", "proposal_id": "P1",
                           "now_ts": et("09:40").timestamp(), "ts": "2026-11-18T14:40:00Z"}])
    monkeypatch.setattr(data, "get_candles", lambda *a, **k: (flat_day(5), {"synthetic": True}))
    rep = A.report(DAY, et("10:30"), tmp_path / "none.json", "COMP", DAY, allow_network=False)
    assert rep["attribution_status"] == "UNAVAILABLE" and rep["veto_minus_shadow"] is None
    assert rep["baseline"]["status"] == "UNAVAILABLE"


def test_future_entries_are_not_in_an_earlier_mark(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    write_rows(tmp_path, [{"symbol": "US.SPY", "side": "BUY", "qty": 1, "entry_price": 100.0, "stop": 99.0,
                           "sleeve": "A", "is_entry": True, "verdict": "VETO", "proposal_id": "P1",
                           "now_ts": et("11:00").timestamp(), "ts": "2026-11-18T16:00:00Z"}])
    monkeypatch.setattr(data, "get_candles", lambda *a, **k: (flat_day(10), {"synthetic": False}))
    assert A.report(DAY, et("10:00"), tmp_path / "x.json", "C", DAY, False)["shadow_book"]["n"] == 0


def test_agent_veto_line_excludes_risk_blocks_wrong_accounts_and_missing_data(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    row = {"proposal_id": "agent-veto:one", "account_id": "COMP", "symbol": "US.SPY", "side": "BUY",
           "qty": 2, "entry_price": 100.0, "stop": 99.0, "sleeve": "A", "eligible": True,
           "risk_verdict": {"may_send": True}, "now_ts": et("09:40").timestamp()}
    path = ledger.runs_dir(DAY) / "agent-veto.jsonl"
    for item in (row, row, {**row, "proposal_id": "risk", "eligible": False},
                 {**row, "proposal_id": "account", "account_id": "OTHER"},
                 {**row, "proposal_id": "synthetic", "synthetic_data": True},
                 {**row, "proposal_id": "future", "now_ts": et("11:00").timestamp()}):
        ledger.append(item, path=path, date=DAY)
    df = bars([(100, 100.2, 99.8, 100)] * 4 + [(100, 101.2, 99.8, 101)] * 8)
    monkeypatch.setattr(data, "get_candles", lambda *a, **k: (df, {"synthetic": False}))
    rep = A.report(DAY, et("10:30"), tmp_path / "none.json", "COMP", DAY, False)
    assert rep["agent_veto"]["n"] == 1 and rep["agent_veto"]["pnl"] == 2
    assert A.curve_point(rep)["agent_veto"] == 2
    monkeypatch.setattr(data, "get_candles", lambda *a, **k: (df, {"synthetic": True}))
    assert A.report(DAY, et("10:30"), tmp_path / "none.json", "COMP", DAY, False)["agent_veto"]["pnl"] is None
    assert A.report(DAY, et("09:35"), tmp_path / "none.json", "COMP", DAY, False)["agent_veto"]["pnl"] is None


def test_veto_book_reads_real_fills_and_skips_probes(tmp_path):
    t = et("10:00").timestamp()
    book = {"intents": {
        "veto:1118-monitor-SPY-1000": {"purpose": "ENTRY", "account_id": "C", "code": "SPY", "side": "SELL",
                                       "filled_qty": 1, "avg_fill_price": 100.0, "stop_price": 101.0,
                                       "created_ts": t, "sleeve": "B"},
        "veto:1118-monitor-SPY-1000-x-exit": {"purpose": "EXIT", "account_id": "C", "parent_key":
                                              "veto:1118-monitor-SPY-1000", "filled_qty": 1,
                                              "avg_fill_price": 98.0, "created_ts": t + 600},
        "veto:1118-monitor-SPY-1030p": {"purpose": "ENTRY", "account_id": "C", "code": "SPY", "side": "BUY",
                                        "filled_qty": 1, "avg_fill_price": 99.0, "created_ts": t, "stop_price": 98}}}
    f = tmp_path / "orders.json"
    f.write_text(json.dumps(book))
    rows = A.veto_book(f, "C", DAY, {}, et("11:00"))
    assert len(rows) == 1 and rows[0]["pnl"] == 2.0 and rows[0]["r"] == 2.0
    assert A.veto_book(f, "C", DAY, {}, et("10:05"))[0]["pnl"] is None     # exit not yet known, no bars


def test_gate_all_shadows_entries_only(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    monkeypatch.setattr(risk_gate, "evaluate", lambda p, s, pol: {
        "proposal_id": p["proposal_id"], "symbol": "US.SPY", "side": p["side"], "verdict": "VETO",
        "dominant_action": "HOLD", "original_qty": 1, "adjusted_qty": 1, "may_send": False,
        "no_send_reason": "x", "rules": [{"rule": "R15", "passed": False}], "is_entry": p.get("is_entry", True)})
    props = [{"proposal_id": "E", "symbol": "US.SPY", "side": "BUY", "qty": 1, "price": 1},
             {"proposal_id": "X", "symbol": "US.SPY", "side": "SELL", "qty": 1, "price": 1, "is_entry": False}]
    cycle.gate_all(props, {"now_ts": 123.0}, {}, "monitor", DAY, True)
    rows = ledger.read(path=ledger.runs_dir(DAY) / "shadow.jsonl")
    assert [r["proposal_id"] for r in rows] == ["E"]
    assert rows[0]["verdict"] == "VETO" and rows[0]["rules"] == ["R15"] and rows[0]["now_ts"] == 123.0
