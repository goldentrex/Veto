"""D2: scorecards — realised R by score, rank corr, Brier, red killed/kept, gate per rule, guard, n<10."""
import json

import pytest

from veto import ledger, scorecard as sc


def pos(pid, pnl, r, label=None):
    return {"proposal_id": pid, "pnl": pnl, "r": r, "label": label}


def out(score, conf=0.7):
    return {"score": score, "confidence": conf}


def test_analyst_buckets_corr_brier():
    positions = [pos(f"p{i}", pnl, r) for i, (pnl, r) in enumerate(
        [(-100, -1.0), (-50, -0.5), (60, 0.6), (120, 1.2), (200, 2.0)])]
    comm = {f"p{i}": {"chart": out(s), "flow": out(min(s, 1))} for i, s in enumerate([0, 1, 2, 2, 3])}
    card = sc.analyst_card(positions, comm, "chart_analyst")
    assert card["n_scored"] == 5 and card["insufficient_data"] is True
    assert card["by_score"]["0"]["n"] == 1 and card["by_score"]["0"]["mean_r"] == -1.0
    assert card["by_score"]["2"]["n"] == 2 and card["by_score"]["2"]["win_rate"] == 1.0
    assert card["rank_corr"] is not None and card["rank_corr"] > 0.9 and card["rank_corr_n"] == 5
    # confidence 0.7 everywhere; 3/5 profitable -> Brier = (3*0.09 + 2*0.49)/5
    assert card["brier"] == round((3 * 0.09 + 2 * 0.49) / 5, 3) and card["brier_n"] == 5


def test_analyst_unmarked_and_missing_outputs_excluded():
    positions = [pos("p1", None, None), pos("p2", 10, 0.1)]
    comm = {"p1": {"chart": out(3)}, "p2": {}}
    card = sc.analyst_card(positions, comm, "chart_analyst")
    assert card["n_scored"] == 0 and card["rank_corr"] is None and card["brier"] is None


def test_red_killed_vs_kept():
    positions = [pos("preclear:a", -80, -0.8), pos("preclear:b", 50, 0.5), pos("preclear:c", 30, 0.3)]
    comm = {"preclear:a": {"red": {"decision": "VETO"}},
            "preclear:b": {"red": {"decision": "KEEP"}},
            "preclear:c": {"red": {"decision": "DOWNSIZE"}}}
    card = sc.red_card(positions, comm)
    assert card["killed"]["n"] == 1 and card["killed"]["pnl"] == -80
    assert card["kept"]["n"] == 2 and card["kept"]["pnl"] == 80
    assert card["insufficient_data"] is True


def test_gate_card_live_and_labelled_backfill(tmp_path):
    runs = tmp_path / "runs"
    d = runs / "2026-11-16"
    d.mkdir(parents=True)
    (d / "decisions.jsonl").write_text(
        json.dumps({"proposal_id": "p1", "rule_ids": ["R7", "R8"], "synthetic_data": False}) + "\n"
        + json.dumps({"proposal_id": "px", "rule_ids": ["R2"], "synthetic_data": True}) + "\n")
    h3 = runs / "2026-11-16" / "h3" / "2026-11-13"
    h3.mkdir(parents=True)
    (h3 / "replay.json").write_text(json.dumps({"label": "REPLAY", "variants": [
        {"variant": "gate_pinned", "steps": [{"verdicts": [{"failed_rules": ["R7"], "synthetic_data": False}]}]}]}))
    (runs / "2026-11-16" / "rehearsal.jsonl").write_text(
        json.dumps({"verdicts": [{"failed_rules": ["R15"]}]}) + "\n")
    desk2 = runs / "2026-11-13" / "desk2"
    desk2.mkdir(parents=True)
    (desk2 / "replay.json").write_text(json.dumps({"label": "REPLAY", "variants": [
        {"variant": "committee", "steps": [{"verdicts": [{"failed_rules": ["R19"], "synthetic_data": False}]}]}]}))
    positions = [pos("p1", -40, -0.4)]
    card = sc.gate_card(positions, {"p1": ["R7", "R8"]}, runs, ["2026-11-16"])
    assert card["by_rule"]["R7"]["live"] == {"flagged": 1, "shadow_n": 1, "shadow_sum_r": -0.4, "shadow_mean_r": -0.4}
    assert card["by_rule"]["R7"]["REPLAY"]["flagged"] == 1
    assert card["by_rule"]["R19"]["REPLAY"]["flagged"] == 1   # desk2 replay backfill
    assert card["by_rule"]["R15"]["REHEARSAL"]["flagged"] == 1
    assert "R2" not in card["by_rule"]                     # synthetic decision excluded
    assert card["backfill_n"] == {"REPLAY": 2, "REHEARSAL": 1}


def test_guard_card_slippage_time_rejects_and_labels(tmp_path):
    orders = tmp_path / "orders.json"
    orders.write_text(json.dumps({"intents": {
        "veto:1116-monitor-SPY-1p": {"broker_order_id": "1", "account_id": "5297175", "filled_at": 1060.0, "side": "BUY", "qty": 1, "filled_qty": 1,
                                     "price": 100.0, "avg_fill_price": 100.1, "created_ts": 1000.0,
                                     "history": [{"to": "FILLED", "ts": 1060.0}], "status": "CLOSED"},
        "veto:1116-orb-NVDA": {"broker_order_id": "2", "account_id": "5830147", "filled_at": 2010.0, "side": "SELL", "qty": 5, "filled_qty": 5,
                               "price": 200.0, "avg_fill_price": 199.0, "created_ts": 2000.0,
                               "history": [{"to": "FILLED", "ts": 2010.0}], "status": "CLOSED"},
        "veto:1116-orb-AMD": {"account_id": "5830147", "status": "REJECTED", "side": "BUY", "qty": 5},
    }}))
    card = sc.guard_card(orders)
    assert card["rehearsal"]["n"] == 1 and card["rehearsal"]["mean_slippage_bps"] == 10.0
    assert card["rehearsal"]["mean_time_to_fill_s"] == 60.0
    assert card["live"]["n"] == 1 and card["live"]["mean_slippage_bps"] == 50.0   # SELL fill below decision = worse
    assert card["live"]["rejects"] == 1
    assert card["live"]["insufficient_data"] is True


def test_build_end_to_end_offline(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    runs = tmp_path / "runs" / "2026-11-16"
    runs.mkdir(parents=True)
    (runs / "shadow.jsonl").write_text(json.dumps({
        "ts": "2026-11-16T15:00:00Z", "now_ts": 1794841200.0, "proposal_id": "preclear:1116-orb-NVDA",
        "symbol": "US.NVDA", "side": "BUY", "qty": 10, "entry_price": 100.0, "stop": 99.0,
        "sleeve": "A", "is_entry": True, "synthetic_data": False, "account_id": "5830147",
        "committee": {"chart": out(2), "flow": out(1), "red": {"decision": "KEEP"}}}) + "\n")
    (runs / "decisions.jsonl").write_text(json.dumps({
        "ts": "2026-11-16T15:00:00Z", "proposal_id": "preclear:1116-orb-NVDA", "symbol": "US.NVDA",
        "rule_ids": [], "verdict": "APPROVE", "synthetic_data": False, "account_id": "5830147",
        "risk_verdict": {"is_entry": True}}) + "\n")
    pc = tmp_path / "state" / "preclear"
    pc.mkdir(parents=True)
    (pc / "2026-11-16.json").write_text(json.dumps({"intents": [
        {"id": "1116-orb-NVDA", "review": {"chart_analyst": {"verdict": "CLEAR", "output": out(2)},
                                           "flow_analyst": {"verdict": "CLEAR", "output": out(1)},
                                           "red_team": {"verdict": "CLEAR", "output": {"decision": "KEEP", "reasons": ["x"]}}}}]}))
    orders = tmp_path / "orders.json"
    orders.write_text(json.dumps({"intents": {}}))
    card = sc.build(runs_root=tmp_path / "runs", orders_path=orders, preclear_dir=pc, allow_network=False)
    assert card["dates"] == ["2026-11-16"]
    assert card["shadow_positions"] == 1
    # no cached bars offline -> unmarked, never a fabricated R
    assert card["shadow_marked"] + card["shadow_unmarked"] == 1
    assert card["analysts"]["chart_analyst"]["insufficient_data"] is True
    assert card["min_n"] == 10 and "insufficient" in card["note"]


def test_score_maps_require_native_receipts_authenticated_events_and_date_scope(tmp_path, monkeypatch):
    import risk_gate
    from test_preclear import armed_doc, source_events
    runs, preclear_dir = tmp_path / "runs", tmp_path / "preclear"
    preclear_dir.mkdir()
    dates = ["2026-11-17", "2026-11-18"]
    for date, rule in zip(dates, ["R7", "R8"]):
        day = runs / date
        day.mkdir(parents=True)
        (day / "decisions.jsonl").write_text(json.dumps({"account_id": "5830147", "proposal_id": "same", "rule_ids": [rule]}) + "\n"
                                            + json.dumps({"account_id": "5297175", "proposal_id": "same", "rule_ids": ["R1"]}) + "\n"
                                            + json.dumps({"account_id": "5830147", "label": "REPLAY", "proposal_id": "same", "rule_ids": ["R2"]}) + "\n")
        (day / "shadow.jsonl").write_text(json.dumps({"account_id": "5830147", "proposal_id": "same",
                                                     "committee": {"chart": out(3)}}) + "\n")
    doc, _ = armed_doc(risk_gate.load_policy())
    doc["account_id"] = "5830147"
    source_events(doc)
    path = preclear_dir / "2026-11-17.json"
    path.write_text(json.dumps(doc))
    checked = []
    monkeypatch.setattr(sc.reviewer_events, "verify_review_events", lambda it, date: checked.append(it["id"]))
    comm, rules = sc._maps(runs, preclear_dir, dates, "5830147")
    assert rules == {"2026-11-17:same": ["R7"], "2026-11-18:same": ["R8"]}
    assert len(comm) == 1 and checked == [doc["intents"][0]["id"]]
    checked.clear()
    assert sc._maps(runs, preclear_dir, dates, "5830147", allow_network=False)[0] == {} and not checked
    doc["intents"][0]["review"]["chart_analyst"]["output"]["confidence"] = 1
    path.write_text(json.dumps(doc))
    assert sc._maps(runs, preclear_dir, dates, "5830147")[0] == {} and not checked
