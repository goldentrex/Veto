import copy
import json
from datetime import datetime

import pytest

import broker_bridge
import risk_gate as rg
from veto import calendar as cal, execution as ex, exits, ledger

ACCOUNT = "5830147"
NOW = datetime(2026, 11, 24, 14, 50, tzinfo=cal.ET)


@pytest.fixture
def seed():
    return json.loads((ex.ROOT / "state" / "account.json").read_text())


@pytest.fixture
def view():
    orders = []
    for oid, symbol, side, qty, price, fill, created, updated, text in (
        ("3397384", "TEAM", 1, "10", "143.43", "143.105", "1795533217000000", "1795533243000000", "P0001 1124-orb-TEAM R1-R20 ok"),
        ("3397386", "BMY", 1, "29", "61.78", "61.635", "1795533252000000", "1795533255000000", "P0002 1124-orb-BMY R1-R20 ok"),
        ("3397446", "BMY", 2, "29", "60.71", "60.88", "1795534068000000", "1795534071000000", "P0001 soft_stop_triggered R8-advisory gate-exit0"),
    ):
        orders.append(dict(order_id=oid, symbol=symbol, side=side, qty=qty, cum_qty=qty, price=price,
                           avg_fill_price=fill, create_time=created, update_time=updated, text=text,
                           status=4, order_type=1))
    positions = [{"symbol": "TEAM", "qty": "10", "cost_price": "143.105", "mv": "1418.65", "cur_price": "141.865"},
                 {"symbol": "BMY", "qty": "0", "cost_price": "61.635", "mv": "0", "cur_price": "60.88"}]
    return positions, orders


def snapshot(equity=99962.725):
    return {"status": "FRESH", "account_id": ACCOUNT, "observed_at": NOW.timestamp(),
            "total_equity": equity, "funds": {"balance": "98544.075"},
            "sha256": {k: "a" * 64 for k in ("funds", "orders", "positions")}}


def recovered(tmp_path, seed, view):
    return ex.recover(ACCOUNT, *view, path=tmp_path / "orders.json", receipts=seed["recovery_receipts"])


def test_existing_legacy_fills_restore_stop_closeout_and_gross_pnl(tmp_path, seed, view):
    book, rep = recovered(tmp_path, seed, view)
    assert rep["entries"] == 2 and rep["exits"] == 1 and rep["reconcile"]["status"] == "CLEAN"
    assert rep["stops"][0]["symbol"] == "US.TEAM" and rep["stops"][0]["stop_price"] == 140.22
    assert book.net_positions(ACCOUNT) == {"TEAM": 10}
    import yaml
    calendar = yaml.safe_load((ex.ROOT / "config" / "calendar.yaml").read_text())
    universe = yaml.safe_load((ex.ROOT / "config" / "universe.yaml").read_text())
    due = exits.due_exits(book, datetime(2026, 11, 24, 15, 51, tzinfo=cal.ET), calendar, rg.load_policy(),
                         universe, {}, {}, ACCOUNT)
    assert due[0]["reason"] == "intraday_flatten_1550" and due[0]["qty"] == 10
    from veto import attribution
    rows = attribution.veto_book(book.path, ACCOUNT, "2026-11-24", {}, NOW)
    assert len(rows) == 2
    bmy = next(p for p in rows if p["code"] == "BMY")
    assert bmy["status"] == "CLOSED" and bmy["pnl"] == pytest.approx(-21.895)


def test_receipts_cannot_adopt_other_account_or_altered_manual_orders(tmp_path, seed, view):
    wrong = copy.deepcopy(seed["recovery_receipts"])
    for receipt in wrong:
        receipt["account_id"] = "OTHER"
    book, rep = ex.recover(ACCOUNT, *view, path=tmp_path / "wrong.json", receipts=wrong)
    assert not book.intents and not rep["stops"]
    wrong = copy.deepcopy(seed["recovery_receipts"])
    wrong[0]["qty"] = "11"
    book, rep = ex.recover(ACCOUNT, *view, path=tmp_path / "altered.json", receipts=wrong)
    assert not book.open_entries(ACCOUNT) and rep["reconcile"]["unmanaged"][0]["symbol"] == "TEAM"


def test_receipt_exit_stop_must_be_finite_when_present(seed, view):
    receipt = copy.deepcopy(seed["recovery_receipts"][2])
    receipt["stop_price"] = float("nan")
    assert ex._receipt_remark(view[1][2], ACCOUNT, [receipt]) is None


def test_recovery_preserves_other_account_history_and_positions(tmp_path, seed, view):
    book = ex.Ledger(tmp_path / "orders.json")
    key = ex.make_key("2026-11-17", "monitor", "SPY", "1p")
    practice, _ = book.create_entry(key=key, account_id="5297175", symbol="SPY", side="BUY", qty=1,
                                    price=500, stop_price=495, sleeve="A")
    practice.update(filled_qty=1, avg_fill_price=500, status=ex.FILLED, broker_order_id="practice")
    book.save()
    book, rep = recovered(tmp_path, seed, view)
    assert book.intents[key] == practice and book.net_positions("5297175") == {"SPY": 1}
    assert rep["reconcile"]["status"] == "CLEAN"


def test_broker_risk_replaces_zero_seed_and_ignores_closed_position_rows(tmp_path, seed, view):
    book, _ = recovered(tmp_path, seed, view)
    state = broker_bridge.account_from_broker(seed, snapshot(), book, *view, NOW)
    assert state["daily_pnl_pct"] == pytest.approx(-0.037275)
    assert state["current_drawdown_pct"] == pytest.approx(-0.037275)
    assert state["orders_today"] == 3 and state["distinct_tickers_today"] == ["BMY", "TEAM"]
    assert state["stopped_out_today"] == ["BMY"] and state["losing_streak"] == 1
    assert len(state["positions"]) == 1 and state["positions"][0]["market_val"] == 1418.65
    assert state["positions"][0]["stop_price"] == 140.22
    assert state["session_pnl"] == pytest.approx(-37.275)


def test_missing_opening_equity_holds_entries_not_reducing_exits(tmp_path, seed, view):
    book, _ = recovered(tmp_path, seed, view)
    seed["equity_observations"] = []
    state = broker_bridge.account_from_broker(seed, snapshot(), book, *view, NOW)
    assert state["risk_data_hold"] and state["daily_pnl_pct"] is None
    policy = rg.load_policy()
    assert rg.r10_daily_loss({}, state, policy, {"is_entry": True})["action"] == rg.HOLD
    proposal = {"account_id": ACCOUNT, "symbol": "US.TEAM", "side": "SELL", "qty": 10, "price": 141,
                "is_entry": False, "fill_verification": "history", "order_type": "market", "asset_class": "stock"}
    state.update(audit_hold=True, reconcile_hold=True)
    assert rg.evaluate(proposal, state, policy)["may_send"]


def test_real_drawdown_and_daily_flatten_cannot_be_masked_by_seed(tmp_path, seed, view):
    book, _ = recovered(tmp_path, seed, view)
    state = broker_bridge.account_from_broker(seed, snapshot(94000), book, *view, NOW)
    policy = rg.load_policy()
    assert state["current_drawdown_pct"] == pytest.approx(-6)
    assert rg.r10_daily_loss({}, state, policy, {"is_entry": True})["action"] == rg.VETO
    assert rg.r11_drawdown({}, state, policy, {"is_entry": True, "equity": 94000})["action"] == rg.VETO


@pytest.mark.parametrize("proposal,reason", [
    ({"proposal_id": "P1", "account_id": ACCOUNT, "symbol": "US.TEAM", "side": "SELL", "qty": 10,
      "price": 141, "order_type": "market"}, "explicit Boolean is_entry required"),
    ({"proposal_id": "review-1", "account_id": ACCOUNT, "symbol": "US.TEAM", "side": "BUY", "qty": 1,
      "price": 141, "is_entry": True, "order_type": "limit"}, "entry proposal_id must be ASCII alphanumeric"),
])
def test_prepare_order_rejects_ambiguous_identity_before_broker_reads(tmp_path, monkeypatch, capsys, proposal, reason):
    monkeypatch.setattr(broker_bridge, "load_snapshot", lambda *a, **k: pytest.fail("broker read must not run"))
    state_file, proposal_file = tmp_path / "account.json", tmp_path / "proposal.json"
    state_file.write_text("{}")
    proposal_file.write_text(json.dumps(proposal))
    command = ["--prepare-order", "--proposal", str(proposal_file), "--account-state", str(state_file),
               "--orders", str(tmp_path / "orders.json")]
    assert rg.main(command) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["action"] == rg.HOLD and result["may_send"] is False and result["reason"] == reason


def test_canonical_exit_dispatch_is_persisted_and_cannot_be_replayed(tmp_path, seed, view, monkeypatch, capsys):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    monkeypatch.setattr(broker_bridge, "load_snapshot", lambda *a, **k: (*view, snapshot()))
    state_file, proposal_file = tmp_path / "account.json", tmp_path / "proposal.json"
    state_file.write_text(json.dumps(seed))
    proposal_file.write_text(json.dumps({"proposal_id": "P1", "account_id": ACCOUNT, "symbol": "US.TEAM",
                                         "side": "SELL", "qty": 10, "price": 141, "is_entry": False,
                                         "order_type": "market", "fill_verification": "history", "asset_class": "stock",
                                         "parent_key": "veto:1124-orb-TEAM-1", "reason": "intraday_flatten_1550"}))
    command = ["--prepare-order", "--proposal", str(proposal_file), "--account-state", str(state_file),
               "--orders", str(tmp_path / "orders.json")]
    assert rg.main(command) == 0
    verdict = json.loads(capsys.readouterr().out)
    assert verdict["broker_call"]["arguments"]["text"].startswith("veto:1124-orb-TEAM-1|x=")
    key = verdict["intent_key"]
    pending = ex.Ledger(tmp_path / "orders.json").intents[key]
    assert pending["status"] == ex.SUBMITTED and pending["broker_order_id"] is None
    assert rg.main(command) == 1
    assert not json.loads(capsys.readouterr().out)["may_send"]
    book = ex.Ledger(tmp_path / "orders.json")
    assert book.intents[key]["status"] == ex.SUBMITTED
    book.record_submit(key, {})
    assert book.intents[key]["status"] == ex.SUBMITTED
    book.record_submit(key, {"ret_code": 0, "data": {"order_id": "new-exit"}})
    assert book.intents[key]["broker_order_id"] == "new-exit"


def test_additive_correction_preserves_original_and_detects_rewrites(tmp_path):
    path = tmp_path / "decisions.jsonl"
    ledger.append({"action": "HOLD", "reason": "original"}, path=path)
    original = path.read_bytes()
    ledger.correction(0, "additional evidence, not a deletion", path=path)
    assert path.read_bytes().startswith(original)
    assert ledger.read(path)[1]["action"] == "CORRECTION"
    path.write_bytes(path.read_bytes()[len(original):])
    assert ledger.audit_status(path)["status"] == "HOLD"
    damaged = path.read_bytes()
    destination = ledger.append({"action": "EXIT"}, path=path)
    assert destination.name == "decisions.integrity-exceptions.jsonl" and path.read_bytes() == damaged
    with pytest.raises(ValueError):
        ledger.correction(0, "cannot relabel a changed original", path=path)


@pytest.mark.parametrize("pnls,streak,winners", [([-1, -2, -3], 3, 0),
                                                  ([-1, -2, -3, 1], 3, 1),
                                                  ([-1, -2, -3, 1, 2], 0, 2)])
def test_broker_loss_streak_retains_halving_until_two_winners(tmp_path, seed, pnls, streak, winners):
    book = ex.Ledger(tmp_path / "orders.json")
    for i, pnl in enumerate(pnls + [-100]):
        key = ex.make_key("2026-11-24", "monitor", "SPY", str(i))
        entry, _ = book.create_entry(key=key, account_id=ACCOUNT, symbol="SPY", side="BUY", qty=1,
                                     price=100, stop_price=95, sleeve="A", meta={"label": "REPLAY"} if i == len(pnls) else {})
        entry.update(filled_qty=1, avg_fill_price=100, broker_order_id=str(i), filled_at=NOW.timestamp() - 100)
        exit_, _ = book.create_exit(key, 1, "exit")
        exit_.update(filled_qty=1, avg_fill_price=100 + pnl, broker_order_id="x" + str(i),
                     filled_at=NOW.timestamp() - 50 + i)
        entry["status"] = ex.CLOSED
    state = broker_bridge.account_from_broker(seed, snapshot(), book, [], [], NOW)
    assert state["losing_streak"] == streak and state["winners_since_streak"] == winners


def test_prepared_order_rechecks_broker_age_after_evidence_lookup(tmp_path, seed, view, monkeypatch, capsys):
    replies = iter([snapshot(), {"status": "HOLD", "reason": "expired"}])
    monkeypatch.setattr(broker_bridge, "load_snapshot", lambda *a, **k: (*view, next(replies)))
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    state_file, proposal_file = tmp_path / "account.json", tmp_path / "proposal.json"
    state_file.write_text(json.dumps(seed))
    proposal_file.write_text(json.dumps({"account_id": ACCOUNT, "symbol": "US.TEAM", "side": "SELL", "qty": 10,
                                         "price": 141, "is_entry": False, "fill_verification": "history",
                                         "order_type": "market", "parent_key": "veto:1124-orb-TEAM-1"}))
    assert rg.main(["--prepare-order", "--proposal", str(proposal_file), "--account-state", str(state_file),
                    "--orders", str(tmp_path / "orders.json")]) == 1
    assert "expired" in json.loads(capsys.readouterr().out)["reason"]
    assert not ex.Ledger(tmp_path / "orders.json").exits_of("veto:1124-orb-TEAM-1")


def test_canonical_entry_preparation_preserves_current_review_and_stop(tmp_path, monkeypatch, capsys):
    from test_preclear import live_entry_setup
    policy = rg.load_policy(session_pnls=[])
    policy["accounts"]["competition_id"] = "COMP123"
    doc, _, proposal, proposal_file, _, argv, _, _ = live_entry_setup(policy, tmp_path, monkeypatch)
    proposal["qty"] = 1
    proposal_file.write_text(json.dumps(proposal))
    state_file = tmp_path / "state.json"
    state = json.loads(state_file.read_text())
    state["equity_observations"] = [{"account_id": "COMP123", "source": "paper_api", "equity": 100000,
                                     "ts": datetime(2026, 11, 17, 9, 25, tzinfo=cal.ET).timestamp()}]
    state_file.write_text(json.dumps(state))
    proof = {**snapshot(100000), "account_id": "COMP123", "observed_at": rg.time.time(),
             "funds": {"balance": 100000}}
    monkeypatch.setattr(broker_bridge, "load_snapshot", lambda *a, **k: ([], [], proof))
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    argv += ["--prepare-order", "--orders", str(tmp_path / "orders.json")]
    assert rg.main(argv) == 0
    result = json.loads(capsys.readouterr().out)
    args = result["broker_call"]["arguments"]
    assert args["acc_id"] == "COMP123" and args["qty"] == "1"
    assert float(args["price"]) == doc["intents"][0]["entry_limit"]
    assert "|s=A|stp=" in args["text"]
    intent = ex.Ledger(tmp_path / "orders.json").intents[result["intent_key"]]
    assert intent["stop_price"] == proposal["stop_price"] and intent["status"] == ex.SUBMITTED
    assert ex.parse_remark(args["text"])["stop"] == proposal["stop_price"]
    assert rg.main(argv) == 1
    assert not json.loads(capsys.readouterr().out)["may_send"]


@pytest.mark.parametrize("checkpoint", ["{", "{}", '{"bytes":-1,"sha256":"bad"}'])
def test_malformed_audit_checkpoint_holds_without_losing_exit_records(tmp_path, checkpoint):
    path = tmp_path / "decisions.jsonl"
    ledger.append({"action": "HOLD"}, path=path)
    path.with_suffix(".checkpoint.json").write_text(checkpoint)
    assert ledger.audit_status(path)["status"] == "HOLD"
    assert ledger.append({"action": "EXIT"}, path=path).name == "decisions.integrity-exceptions.jsonl"


def test_notifications_are_checkpointed_without_rewriting_originals(tmp_path):
    path = tmp_path / "notifications.jsonl"
    ledger.append({"kind": "HOLD"}, path=path)
    original = path.read_bytes()
    path.write_bytes(b"")
    assert ledger.audit_status(path)["status"] == "HOLD"
    assert ledger.append({"kind": "EXIT"}, path=path).name == "notifications.integrity-exceptions.jsonl"
    assert original and path.read_bytes() == b""


def test_actual_scorecard_includes_recovered_competition_fills_without_shadow_rows(tmp_path, seed, view, monkeypatch):
    from veto import scorecard
    book, _ = recovered(tmp_path, seed, view)
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    card = scorecard.build(runs_root=tmp_path / "runs", orders_path=book.path,
                           preclear_dir=tmp_path / "preclear", now=NOW, allow_network=False)
    assert card["actual_book"]["account_id"] == ACCOUNT and card["actual_book"]["n"] == 2
    assert card["actual_book"]["closed_n"] == 1 and card["actual_book"]["closed_gross_pnl"] == -21.89
    assert card["actual_book"]["pnl"] is None
    assert card["guard"]["live"]["n"] == 3 and card["analysts"]["chart_analyst"]["n_scored"] == 0
