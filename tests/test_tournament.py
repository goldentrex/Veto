"""D4: challenger logging (validated, no decision effect) and tournament comparison with n + noise."""
import json

import pytest

import preclear as pc_cli
import qca_payloads as qp
from veto import ledger, tournament as vt


def red(decision, factor=None):
    out = {"decision": decision, "reasons": ["evidence"]}
    if factor is not None:
        out["downsize_factor"] = factor
    return out


def pos(pid, pnl, r=None):
    return {"proposal_id": pid, "pnl": pnl, "r": r}


def test_log_validates_contract_and_never_decides(tmp_path):
    with pytest.raises(ValueError):
        vt.log(tmp_path, "2026-11-17", "1117-orb-NVDA", "red_team", "veto-red-team-challenger",
               {"decision": "MAYBE"})
    with pytest.raises(ValueError):
        vt.log(tmp_path, "2026-11-17", "1117-orb-NVDA", "red_team", "veto-red-team-challenger",
               {"decision": "KEEP"})  # missing reasons
    with pytest.raises(ValueError):
        vt.log(tmp_path, "2026-11-17", "x", "unknown_role", "c", red("KEEP"))
    row = vt.log(tmp_path, "2026-11-17", "1117-orb-NVDA", "red_team", "veto-red-team-challenger",
                 red("VETO"), note="gap risk")
    assert row["decision_effect"] is False and row["proposal_id"] == "preclear:1117-orb-NVDA"
    lines = (tmp_path / "2026-11-17" / "challenger.jsonl").read_text().splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["output"]["decision"] == "VETO"


def test_log_analyst_role_uses_analyst_contract(tmp_path):
    with pytest.raises(ValueError):
        vt.log(tmp_path, "2026-11-17", "x", "chart_analyst", "c", red("KEEP"))
    out = {"score": 2, "direction": "agree",
           "evidence": [{"date": "2026-11-17", "item": f"e{i}"} for i in range(3)],
           "invalidation": "break of level", "confidence": 0.6}
    row = vt.log(tmp_path, "2026-11-17", "x", "chart_analyst", "c", out)
    assert row["output"]["score"] == 2


def test_challenger_comm_maps_roles(tmp_path):
    vt.log(tmp_path, "2026-11-17", "a", "red_team", "c", red("KEEP"))
    vt.log(tmp_path, "2026-11-17", "b", "red_team", "c", red("VETO"))
    comm = vt.challenger_comm(tmp_path, ["2026-11-17"])
    assert comm["2026-11-17:preclear:a"]["red"]["decision"] == "KEEP"
    assert comm["2026-11-17:preclear:b"]["red"]["decision"] == "VETO"


def test_paired_red_agreement_and_disagreement_pnl():
    marked = [pos("preclear:a", -80, -0.8), pos("preclear:b", 50, 0.5),
              pos("preclear:c", 30, 0.3), pos("preclear:d", -20, -0.2)]
    champ = {"preclear:a": {"red": red("KEEP")}, "preclear:b": {"red": red("KEEP")},
             "preclear:c": {"red": red("VETO")}, "preclear:d": {"red": red("KEEP")}}
    chall = {"preclear:a": {"red": red("VETO")}, "preclear:b": {"red": red("KEEP")},
             "preclear:c": {"red": red("KEEP")}, "preclear:d": {"red": red("VETO")}}
    card = vt.compare_role("red_team", marked, champ, chall)
    p = card["paired"]
    assert p["n_paired"] == 4 and p["n_agree"] == 1 and p["n_disagree"] == 3
    assert p["challenger_veto_champion_keep_pnl"] == -100.0   # a + d avoided losses
    assert p["champion_veto_challenger_keep_pnl"] == 30.0     # c missed gain
    assert card["champion"]["killed"]["pnl"] == 30 and card["challenger"]["killed"]["pnl"] == -100
    assert "insufficient data" in card["noise_statement"] and "noise" in card["noise_statement"]
    assert card["recommendation"] == "keep_champion"


def test_noise_statement_and_recommendation_scale_with_n():
    marked = [pos(f"preclear:p{i}", 10.0, 0.1) for i in range(35)]
    champ = {f"preclear:p{i}": {"red": red("KEEP")} for i in range(35)}
    chall = {f"preclear:p{i}": {"red": red("KEEP" if i % 2 else "VETO")} for i in range(35)}
    card = vt.compare_role("red_team", marked, champ, chall)
    assert card["paired"]["n_paired"] == 35
    assert "could still be noise" in card["noise_statement"]
    assert card["recommendation"] == "review_for_promotion_user_only"  # never an automatic promotion
    mid = vt.compare_role("red_team", marked[:15], champ, chall)
    assert mid["recommendation"] == "keep_champion" and "keep collecting" in mid["noise_statement"]


def test_compare_end_to_end_offline(tmp_path):
    runs = tmp_path / "runs" / "2026-11-17"
    runs.mkdir(parents=True)
    (runs / "shadow.jsonl").write_text(json.dumps({
        "proposal_id": "preclear:1117-orb-NVDA", "symbol": "US.NVDA", "side": "BUY", "qty": 10,
        "entry_price": 100.0, "stop": 99.0, "sleeve": "A", "is_entry": True, "synthetic_data": False,
        "committee": {"red": red("KEEP")}}) + "\n")
    vt.log(tmp_path / "runs", "2026-11-17", "1117-orb-NVDA", "red_team", "veto-red-team-challenger", red("VETO"))
    orders = tmp_path / "orders.json"
    orders.write_text(json.dumps({"intents": {}}))
    pol = {"tournament": {"enabled": True, "challengers": {"red_team": "veto-red-team-challenger"},
                          "promoted": None}}
    out = vt.compare(runs_root=tmp_path / "runs", orders_path=orders,
                     preclear_dir=tmp_path / "none", policy=pol, allow_network=False)
    r = out["roles"]["red_team"]
    assert r["challenger_template"] == "veto-red-team-challenger"
    assert out["promoted"] is None and "USER-ONLY" in out["promotion"]
    assert r["recommendation"] == "keep_champion"


def test_cli_challenge_logs_without_touching_reviews(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "policy.yaml").write_text(
        "tournament:\n  enabled: true\n  challengers: {red_team: veto-red-team-challenger}\n  promoted: null\n")
    pc = tmp_path / "state" / "preclear"
    pc.mkdir(parents=True)
    doc = {"date": "2026-11-17", "intents": [{"id": "1117-orb-NVDA", "status": "ARMED", "qty": 10,
                                              "review": {}}]}
    f = pc / "2026-11-17.json"
    f.write_text(json.dumps(doc))
    before = f.read_text()
    rc = pc_cli.main(["challenge", "--date", "2026-11-17", "--id", "1117-orb-NVDA",
                      "--output", json.dumps(red("VETO")), "--note", "challenger sees gap risk"])
    assert rc == 0
    assert f.read_text() == before                       # no decision effect: reviews untouched
    rows = (tmp_path / "runs" / "2026-11-17" / "challenger.jsonl").read_text().splitlines()
    assert len(rows) == 1 and json.loads(rows[0])["decision_effect"] is False
    assert pc_cli.main(["challenge", "--date", "2026-11-17", "--id", "nope",
                        "--output", json.dumps(red("KEEP"))]) == 2
    assert pc_cli.main(["challenge", "--date", "2026-11-17", "--id", "1117-orb-NVDA",
                        "--output", '{"decision":"MAYBE"}']) == 2


def test_promotion_is_a_user_only_model_swap(monkeypatch):
    templates, _, errs = qp.build(write=False)
    assert not errs
    assert templates["veto-red-team"]["model"]["id"] == "dfmodel"
    assert templates["veto-red-team-challenger"]["model"]["id"] == "gfmodel"
    pol = dict(qp.POLICY)
    pol["tournament"] = {**(qp.POLICY.get("tournament") or {}), "promoted": "red_team"}
    monkeypatch.setattr(qp, "POLICY", pol)
    templates, _, errs = qp.build(write=False)
    assert not errs                                       # families stay distinct after the swap
    assert templates["veto-red-team"]["model"]["id"] == "gfmodel"
    assert templates["veto-red-team-challenger"]["model"]["id"] == "dfmodel"


def test_policy_promoted_null_and_challenger_configured():
    import yaml
    pol = yaml.safe_load((qp.ROOT / "config" / "policy.yaml").read_text())
    assert pol["tournament"]["promoted"] is None          # code never promotes; user-only line
    assert pol["tournament"]["challengers"] == {"red_team": "veto-red-team-challenger"}