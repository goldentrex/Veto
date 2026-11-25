"""N3: execution state machine, idempotency, partial fills, reconcile, exit priority, exit engine."""
import copy
from datetime import datetime

import pytest
import yaml

import risk_gate as rg
from veto import execution as ex, exits as vx, calendar as vcal
from mock_broker import MockBroker

ROOT = ex.ROOT
ACC = "PRAC456"


@pytest.fixture
def cal():
    return yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())


@pytest.fixture
def universe():
    return yaml.safe_load((ROOT / "config" / "universe.yaml").read_text())


@pytest.fixture
def policy():
    p = rg.load_policy()
    p["risk_tier"] = "conservative"
    p = rg.apply_risk_tier(p, 1.0)
    p["trading_enabled"] = False
    p["accounts"]["competition_id"] = "COMP123"
    p["accounts"]["practice_id"] = ACC
    return p


@pytest.fixture
def book(tmp_path):
    return ex.Ledger(tmp_path / "orders.json", clock=lambda: 1794852000.0)


def et(s):
    return datetime.fromisoformat(s).replace(tzinfo=vcal.ET)


def entry(book, code="SPY", qty=10, side="BUY", sleeve="A", stop=495.0, key=None):
    key = key or ex.make_key("2026-11-17", "orb", code, "1" + side[0].lower())
    return book.create_entry(key=key, account_id=ACC, symbol=code, side=side, qty=qty, price=500.0,
                             stop_price=stop, sleeve=sleeve)


def filled(book, broker, volume=10**9):
    broker.send_outbox(book)
    broker.step(volume)
    book.ingest_history(broker.history_order_list(ACC, 100)["data"]["orders"])


# --- state machine + idempotency ---------------------------------------------

def test_key_is_readable_slug_under_100():
    k = ex.make_key("2026-11-17", "monitor", "US.SPY", "1030", "p")
    assert k == "veto:1117-monitor-SPY-1030p" and len(k) <= 100
    r = ex.entry_remark(ex.make_key("2026-11-17", "orb", "NVDA"), "A", 742.1, 0.25)
    assert r == "veto:1117-orb-NVDA-1|s=A|stp=742.1|r=0.25" and len(r) <= 100
    assert ex.parse_remark(r) == {"slug": "veto:1117-orb-NVDA-1", "key": "veto:1117-orb-NVDA-1", "sleeve": "A",
                                  "stop": 742.1, "risk": 0.25, "exit": None}
    assert ex.parse_remark("veto:smoke-06:mkt-sell") is None
    assert ex.parse_remark("manual order") is None
    with pytest.raises(ValueError):
        ex.make_key("2026-11-17", "orb", "NV DA!")


@pytest.mark.parametrize("remark", [
    "veto:1117-orb-NVDA-1|s=A|stp=nan",
    "veto:1117-orb-NVDA-1|s=A|stp=inf",
    "veto:1117-orb-NVDA-1|s=A|stp=0",
    "veto:1117-orb-NVDA-1|s=A|r=nan",
    "veto:1117-orb-NVDA-1|s=Z|stp=742.1",
    "veto:1117-orb-NVDA-1|x=bad-reason",
])
def test_malformed_canonical_remarks_are_ignored(remark):
    assert ex.parse_remark(remark) is None
    assert ex.remark_key(remark) is None


@pytest.mark.parametrize("stop", [float("nan"), float("inf"), -1, 0])
def test_entry_and_exit_remarks_reject_nonpositive_or_nonfinite_stops(stop):
    key = ex.make_key("2026-11-17", "orb", "NVDA")
    with pytest.raises(ValueError):
        ex.entry_remark(key, "A", stop)
    with pytest.raises(ValueError):
        ex.exit_remark(key, "soft_stop", stop)


def test_same_key_twice_creates_one_intent_one_order(book):
    b = MockBroker(ACC)
    it1, new1 = entry(book)
    it2, new2 = entry(book)
    assert new1 and not new2 and it1 is it2
    b.send_outbox(book)
    b.send_outbox(book)
    assert b.calls == 1 and book.intents[it1["key"]]["status"] == ex.SUBMITTED


def test_rerun_with_new_slot_blocked_while_entry_open(book):
    entry(book)
    _, new = entry(book, key=ex.make_key("2026-11-17", "monitor", "SPY", "1000"))
    assert not new and len(book.intents) == 1


def test_crash_after_submit_adopts_broker_order(book):
    b = MockBroker(ACC)
    it, _ = entry(book)
    b.input_order(**book.outbox()[0]["arguments"])     # sent, response lost
    book.ingest_history(b.history_order_list(ACC, 100)["data"]["orders"])
    assert book.outbox() == [] and it["broker_order_id"] and it["status"] == ex.SUBMITTED


@pytest.mark.parametrize("response", [{}, None, "timeout"])
def test_ambiguous_unprepared_submit_stays_uncertain_and_cannot_replay(book, response):
    b = MockBroker(ACC)
    it, _ = entry(book)
    call = book.outbox()[0]
    sent = b.input_order(**call["arguments"])
    assert sent["ret_code"] == 0
    book.record_submit(it["key"], response)
    assert it["status"] == ex.SUBMITTED and it["submit_uncertain"] is True
    assert not it["broker_order_id"] and book.outbox() == []
    _, new = entry(book, key=ex.make_key("2026-11-17", "monitor", "SPY", "2"))
    assert not new
    book.ingest_history(b.history_order_list(ACC, 100)["data"]["orders"])
    assert it["broker_order_id"] == sent["data"]["order_id"] and "submit_uncertain" not in it


def test_persisted_ledger_survives_reload(tmp_path):
    b1 = ex.Ledger(tmp_path / "o.json")
    entry(b1)
    b1.save()
    b2 = ex.Ledger(tmp_path / "o.json")
    _, new = entry(b2)
    assert not new and len(b2.intents) == 1


def test_full_lifecycle_to_closed(book):
    b = MockBroker(ACC)
    it, _ = entry(book)
    filled(book, b)
    assert it["status"] == ex.FILLED and it["filled_qty"] == 10
    x, new = book.create_exit(it["key"], 10, "flat_by_close")
    assert new and it["status"] == ex.EXIT_PENDING
    filled(book, b)
    assert x["status"] == ex.FILLED and it["status"] == ex.CLOSED
    assert book.net_positions(ACC) == {}
    assert [h["to"] for h in it["history"]] == [ex.SUBMITTED, ex.FILLED, ex.EXIT_PENDING, ex.CLOSED]


def test_reject_recorded(book):
    b = MockBroker(ACC, reject_symbols={"SPY"})
    it, _ = entry(book)
    b.send_outbox(book)
    assert it["status"] == ex.REJECTED and "rejected" in it["history"][-1]["error"]


def test_cancel_recorded(book):
    b = MockBroker(ACC)
    it, _ = entry(book)
    b.send_outbox(book)
    b.cancel_order(ACC, 100, it["broker_order_id"])
    book.ingest_history(b.history_order_list(ACC, 100)["data"]["orders"])
    assert it["status"] == ex.CANCELLED and book.net_positions(ACC) == {}


# --- partial fills: stops and exits only cover FILLED qty ---------------------

def test_partial_fill_volume_x20(book):
    b = MockBroker(ACC)
    it, _ = entry(book, qty=100)
    filled(book, b, volume=2)                       # 2 x 20 = 40 shares
    assert it["status"] == ex.PARTIAL and it["filled_qty"] == 40
    stops = book.soft_stops(ACC)
    assert stops == [{"symbol": "US.SPY", "side": "BUY", "qty": 40, "stop_price": 495.0, "sleeve": "A",
                      "parent_key": it["key"]}]
    pos = book.state_positions(ACC)
    assert pos[0]["qty"] == 40


def test_exit_capped_at_filled_qty(book):
    b = MockBroker(ACC)
    it, _ = entry(book, qty=100)
    filled(book, b, volume=1)                       # 20 filled
    x, new = book.create_exit(it["key"], 100, "soft_stop")
    assert new and x["qty"] == 20


def test_no_exit_when_nothing_filled(book):
    b = MockBroker(ACC)
    it, _ = entry(book)
    b.send_outbox(book)
    x, new = book.create_exit(it["key"], 10, "soft_stop")
    assert x is None and not new and book.soft_stops(ACC) == []


def test_partial_then_cancel_keeps_filled_part_protected(book):
    b = MockBroker(ACC)
    it, _ = entry(book, qty=100)
    filled(book, b, volume=1)
    b.cancel_order(ACC, 100, it["broker_order_id"])
    book.ingest_history(b.history_order_list(ACC, 100)["data"]["orders"])
    assert it["status"] == ex.CANCELLED and book.soft_stops(ACC)[0]["qty"] == 20
    _, new = entry(book, key=ex.make_key("2026-11-17", "monitor", "SPY", "1000"))
    assert not new                                   # open filled remainder still blocks a second entry


# --- reconcile ---------------------------------------------------------------

def test_reconcile_clean_and_zero_rows_filtered(book):
    b = MockBroker(ACC)
    it, _ = entry(book)
    filled(book, b)
    rows = b.position_list(ACC, 100)["data"]["positions"] + [{"symbol": "QQQ", "qty": "0"}]
    r = ex.reconcile(book, ACC, rows, b.history_order_list(ACC, 100)["data"]["orders"])
    assert r["status"] == "CLEAN" and r["broker"] == {"SPY": 10}


def test_reconcile_mismatch_holds_with_both_sides(book):
    b = MockBroker(ACC)
    entry(book)
    filled(book, b)
    b.positions["SPY"] = 7
    r = ex.reconcile(book, ACC, b.position_list(ACC, 100)["data"]["positions"],
                     b.history_order_list(ACC, 100)["data"]["orders"])
    assert r["status"] == "HOLD" and r["hold_new_entries"]
    assert r["mismatches"][0] == {"type": "position_qty", "symbol": "SPY", "broker": 7, "ledger": 10}


def test_reconcile_untracked_working_order_holds(book):
    b = MockBroker(ACC)
    b.input_order(ACC, 100, "QQQ", 1, 1, "1", text="manual", price=1.0)
    r = ex.reconcile(book, ACC, [], b.history_order_list(ACC, 100)["data"]["orders"])
    assert r["status"] == "HOLD" and r["mismatches"][0]["type"] == "untracked_working_order"


def test_reconcile_unauthorized_order_list_falls_back_and_holds(book):
    b = MockBroker(ACC, order_list_unauthorized=True)
    entry(book)
    b.send_outbox(book)
    with pytest.raises(PermissionError) as e:
        b.history_order_list(ACC, 100)
    r = ex.reconcile(book, ACC, b.position_list(ACC, 100)["data"]["positions"], None, str(e.value))
    assert r["status"] == "HOLD"
    assert any(m["type"] == "order_list_unavailable" and "Unauthorized" in m["error"] for m in r["mismatches"])


# --- exit priority in the gate -------------------------------------------------

def exit_case(policy, **state_over):
    p = {"proposal_id": "x1", "account_id": "COMP123", "symbol": "US.SPY", "side": "SELL", "qty": 10,
         "price": 500.0, "order_type": "market", "sleeve": "A", "is_entry": False, "quote_ts": 1000.0}
    s = {"account_id": "COMP123", "total_equity": 100000.0, "positions": [
        {"symbol": "US.SPY", "qty": 10, "cost_price": 505.0, "stop_price": 495.0, "market_val": 5000.0}],
        "orders_today": 0, "daily_pnl_pct": 0.0, "regime": "FULL", "session": "regular", "now_ts": 1010.0,
        "now_et": "15:51", "rth_open_et": "09:30", "rth_close_et": "16:00"}
    s.update(state_over)
    return rg.evaluate(p, s, policy)


@pytest.mark.parametrize("label,over,pol", [
    ("R5_order_cap", {"orders_today": 199}, {}),
    ("R8_missing_stop_heat", {"positions": [{"symbol": "US.SPY", "qty": 10, "cost_price": 505.0}]}, {}),
    ("R10_daily_loss", {"daily_pnl_pct": -2.0}, {}),
    ("R11_drawdown", {"current_drawdown_pct": -6.0}, {}),
    ("kill_switch", {}, {"trading_enabled": False}),
    ("regime_lockdown", {"regime": "LOCKDOWN"}, {}),
    ("stale_quote", {"now_ts": 5000.0}, {}),
    ("outside_window", {"outside_window": True}, {}),
    ("closed_session", {"session": "closed"}, {}),
])
def test_exit_never_blocked(policy, label, over, pol):
    policy = copy.deepcopy(policy)
    policy["trading_enabled"] = True
    policy.update(pol)
    v = exit_case(policy, **over)
    assert v["may_send"] is True, (label, v["no_send_reason"])


def test_entry_still_blocked_by_kill_switch(policy):
    policy["trading_enabled"] = False
    p = {"proposal_id": "e1", "account_id": "COMP123", "symbol": "US.SPY", "side": "BUY", "qty": 1,
         "price": 500.0, "stop_price": 495.0, "is_entry": True}
    assert rg.evaluate(p, {"account_id": "COMP123"}, policy)["may_send"] is False


def test_exit_blocked_by_r1_wrong_account(policy):
    policy["trading_enabled"] = True
    v = exit_case(policy, account_id="OTHER")
    assert v["may_send"] is False and "R1" in [r["rule"] for r in v["rules"] if not r["passed"]]


def test_exit_blocked_by_r20_more_than_filled(policy):
    v = exit_case(policy, positions=[{"symbol": "US.SPY", "qty": 4, "cost_price": 505.0, "stop_price": 495.0}])
    assert v["may_send"] is False and not [r for r in v["rules"] if r["rule"] == "R20"][0]["passed"]


def test_exit_blocked_by_r20_unverified_fill(policy):
    v = exit_case(policy, positions=[{"symbol": "US.SPY", "qty": 10, "submitted_unverified": True}])
    assert v["may_send"] is False


def test_rehearsal_pins_practice_only(policy):
    pr = copy.deepcopy(policy)
    pr["mode"] = "rehearsal"
    assert rg.pinned_account(pr) == ACC and pr["trading_enabled"] is False
    p = {"proposal_id": "e1", "account_id": ACC, "symbol": "US.SPY", "side": "BUY", "qty": 1, "price": 500.0,
         "stop_price": 495.0, "is_entry": True}
    assert rg.r1_account(p, {"account_id": ACC}, pr, rg.build_context(p, {}, pr))["passed"]
    p["account_id"] = "COMP123"
    assert rg.r1_account(p, {"account_id": "COMP123"}, pr, rg.build_context(p, {}, pr))["passed"] is False
    pr["accounts"]["practice_id"] = "COMP123"
    assert rg.pinned_account(pr) is None             # practice == competition -> fail closed


# --- exit engine ---------------------------------------------------------------

def open_pos(book, sleeve="A", code="SPY", qty=10, stop=495.0, side="BUY", created=None):
    b = MockBroker(ACC)
    it, _ = entry(book, code=code, qty=qty, sleeve=sleeve, stop=stop, side=side,
                  key=ex.make_key("2026-11-17", "orb", code, "1", sleeve.lower()))
    if created:
        it["created_ts"] = created
    filled(book, b)
    return it


def reasons(book, now, cal, policy, universe, quotes=None, state=None, synthetic=False):
    return [e["reason"] for e in vx.due_exits(book, et(now), cal, policy, universe, quotes or {}, state or {},
                                               ACC, synthetic)]


def test_exit_soft_stop(book, cal, policy, universe):
    open_pos(book)
    assert reasons(book, "2026-11-18T11:00", cal, policy, universe, {"SPY": {"price": 494.0}}) == ["soft_stop"]
    assert reasons(book, "2026-11-18T11:00", cal, policy, universe, {"SPY": {"price": 499.0}}) == []


def test_soft_stop_suppressed_on_synthetic(book, cal, policy, universe):
    open_pos(book)
    assert reasons(book, "2026-11-18T11:00", cal, policy, universe, {"SPY": {"price": 494.0}}, synthetic=True) == []


def test_exit_intraday_flatten_1550_and_b_1555(book, cal, policy, universe):
    open_pos(book, sleeve="A")
    open_pos(book, sleeve="B", code="QQQ")
    assert reasons(book, "2026-11-18T15:50", cal, policy, universe) == ["intraday_flatten_1550"]
    assert sorted(reasons(book, "2026-11-18T15:55", cal, policy, universe)) == \
        ["intraday_flatten_1550", "intraday_flatten_1555"]


def test_exit_r10_and_r11(book, cal, policy, universe):
    open_pos(book, sleeve="C")
    assert reasons(book, "2026-11-18T11:00", cal, policy, universe, state={"daily_pnl_pct": -1.6}) == \
        ["R10_daily_loss_flatten"]
    assert reasons(book, "2026-11-18T11:00", cal, policy, universe, state={"current_drawdown_pct": -5.1}) == \
        ["R11_drawdown_cash"]


def test_exit_semis_before_nvda(book, cal, policy, universe):
    open_pos(book, sleeve="C", code="AMD", stop=90.0)
    assert reasons(book, "2026-11-17T15:44", cal, policy, universe) == []
    assert reasons(book, "2026-11-17T15:45", cal, policy, universe) == ["semis_flat_before_nvda"]
    assert reasons(book, "2026-11-18T15:45", cal, policy, universe) == []


def test_exit_swing_partial_trail_maxhold(book, cal, policy, universe):
    it = open_pos(book, sleeve="C", stop=490.0, created=et("2026-11-17T15:30").timestamp())
    assert reasons(book, "2026-11-18T11:00", cal, policy, universe, {"SPY": {"price": 520.0}}) == ["partial_2r"]
    vx.apply_exits(book, vx.due_exits(book, et("2026-11-18T11:00"), cal, policy, universe,
                                      {"SPY": {"price": 520.0}}, {}, ACC))
    assert book.intents[it["key"]]["stop_price"] == 500.0          # breakeven after partial
    assert [x["qty"] for x in book.exits_of(it["key"])] == [5]
    book2 = ex.Ledger(book.path.parent / "b2.json")
    open_pos(book2, sleeve="C", stop=490.0, created=et("2026-11-17T15:30").timestamp())
    assert reasons(book2, "2026-11-18T11:00", cal, policy, universe,
                   {"SPY": {"price": 505.0, "trail_level": 506.0}}) == ["swing_trail"]
    book3 = ex.Ledger(book.path.parent / "b3.json")
    open_pos(book3, sleeve="C", stop=490.0, created=et("2026-11-17T15:30").timestamp())
    assert reasons(book3, "2026-11-24T11:00", cal, policy, universe, {"SPY": {"price": 505.0}}) == ["max_hold"]


def test_exit_swing_closeout_nov25(book, cal, policy, universe):
    open_pos(book, sleeve="C")
    assert reasons(book, "2026-11-25T15:44", cal, policy, universe) == []
    assert reasons(book, "2026-11-25T15:45", cal, policy, universe) == ["swing_closeout_nov25"]


def test_exit_half_day_and_competition_end(book, cal, policy, universe):
    open_pos(book, sleeve="C")
    assert reasons(book, "2026-11-27T12:44", cal, policy, universe)[0] == "swing_closeout_nov25"
    assert reasons(book, "2026-11-27T12:45", cal, policy, universe)[0] == "competition_end"
    assert reasons(book, "2026-11-28T10:00", cal, policy, universe)[0] == "competition_end"


def test_apply_exits_idempotent(book, cal, policy, universe):
    open_pos(book)
    due = vx.due_exits(book, et("2026-11-18T15:50"), cal, policy, universe, {}, {}, ACC)
    assert len(vx.apply_exits(book, due)) == 1
    due2 = vx.due_exits(book, et("2026-11-18T15:51"), cal, policy, universe, {}, {}, ACC)
    assert due2 == [] and vx.apply_exits(book, due) == []


def test_panic_flatten_plan_dry_run():
    import panic_flatten as pf
    b = MockBroker(ACC)
    b.input_order(ACC, 100, "QQQ", 1, 1, "1", text="manual", price=1.0)
    b.positions = {"SPY": 3, "QQQ": -2}
    b.price["QQQ"] = 400.0
    pos = b.position_list(ACC, 100)["data"]["positions"] + [{"symbol": "IWM", "qty": "0"}]
    p = pf.plan(ACC, pos, b.history_order_list(ACC, 100)["data"]["orders"])
    assert len(p["cancels"]) == 1
    assert [(c["arguments"]["symbol"], c["arguments"]["order_side"], c["arguments"]["qty"], c["arguments"]["order_type"])
            for c in p["closes"]] == [("SPY", 2, "3", 3), ("QQQ", 1, "2", 3)]
    ext = pf.plan(ACC, pos, None, session="afterhours")
    assert ext["closes"][0]["arguments"]["order_type"] == 1 and ext["closes"][0]["arguments"]["price"] == "495.00"
