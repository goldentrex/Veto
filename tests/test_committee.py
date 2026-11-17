"""D1/D5: every branch of the code committee (parse contracts, combine, adaptive, gate wiring)."""
import copy

import pytest

from veto import committee as cm


POLICY = {"committee": {"chart_min_score": 2, "flow_min_score": 1, "no_view_half_size": True,
                        "applies_to_sleeves": ["A"], "adaptive": False, "adaptive_min_n": 20,
                        "adaptive_rank_corr_max": 0.0}}


def analyst(score=2, direction="agree", confidence=0.6):
    return {"score": score, "direction": direction,
            "evidence": [{"date": "2026-11-16", "item": f"item {i}"} for i in range(3)],
            "invalidation": "close back inside the range", "confidence": confidence}


def red(decision="KEEP", factor=None):
    out = {"decision": decision, "reasons": ["checked dated counter-evidence"]}
    if factor is not None:
        out["downsize_factor"] = factor
    return out


# --- parse_analyst -----------------------------------------------------------

def test_parse_analyst_valid():
    a = cm.parse_analyst(analyst())
    assert a["score"] == 2 and a["direction"] == "agree" and len(a["evidence"]) == 3


@pytest.mark.parametrize("mut", [
    lambda a: a.update(score=4), lambda a: a.update(score=-1), lambda a: a.update(score=1.5),
    lambda a: a.update(score=True), lambda a: a.update(score="2"),
    lambda a: a.update(direction="bullish"), lambda a: a.update(direction=None),
    lambda a: a.update(evidence=a["evidence"][:2]),
    lambda a: a.update(evidence=a["evidence"] + [{"date": "2026-11-16", "item": "x"}]),
    lambda a: a["evidence"][0].update(date="16/11/2026"),
    lambda a: a["evidence"][0].update(item="  "),
    lambda a: a.update(invalidation=""), lambda a: a.update(invalidation=None),
    lambda a: a.update(confidence=1.2), lambda a: a.update(confidence=-0.1),
    lambda a: a.pop("confidence"),
])
def test_parse_analyst_malformed(mut):
    a = analyst(); mut(a)
    assert cm.parse_analyst(a) is None


def test_parse_analyst_non_dict():
    assert cm.parse_analyst(None) is None and cm.parse_analyst("KEEP") is None
    assert cm.parse_analyst([analyst()]) is None


def test_parse_analyst_accepts_no_view_and_zero():
    a = cm.parse_analyst(analyst(score=0, direction="no view", confidence=0.0))
    assert a["score"] == 0 and a["direction"] == "no view"


# --- parse_red ---------------------------------------------------------------

def test_parse_red_keep_and_veto():
    assert cm.parse_red(red())["downsize_factor"] == 1.0
    assert cm.parse_red(red("VETO"))["decision"] == "VETO"


def test_parse_red_downsize_factor():
    assert cm.parse_red(red("DOWNSIZE", 0.5))["downsize_factor"] == 0.5
    assert cm.parse_red(red("DOWNSIZE")) is None
    assert cm.parse_red(red("DOWNSIZE", 0)) is None
    assert cm.parse_red(red("DOWNSIZE", 1.5)) is None


def test_parse_red_malformed():
    assert cm.parse_red(None) is None
    assert cm.parse_red({"decision": "KILL", "reasons": ["x"]}) is None
    assert cm.parse_red({"decision": "KEEP", "reasons": []}) is None
    assert cm.parse_red({"decision": "KEEP", "reasons": ["  "]}) is None
    assert cm.parse_red({"decision": "KEEP"}) is None


# --- combine: every branch ---------------------------------------------------

def test_proceed_when_both_mins_met_and_red_keeps():
    r = cm.combine(analyst(2), analyst(1), red(), POLICY)
    assert r["action"] == cm.PROCEED and r["size_factor"] == 1.0 and r["reasons"] == []


def test_proceed_with_red_downsize_factor():
    r = cm.combine(analyst(3), analyst(2), red("DOWNSIZE", 0.5), POLICY)
    assert r["action"] == cm.PROCEED and r["size_factor"] == 0.5


@pytest.mark.parametrize("missing", ["chart", "flow", "red"])
def test_missing_output_holds(missing):
    args = {"chart": analyst(), "flow": analyst(1), "red": red()}
    args[missing] = None
    r = cm.combine(args["chart"], args["flow"], args["red"], POLICY)
    assert r["action"] == cm.HOLD and r["size_factor"] == 0.0
    assert any(missing.split("_")[0] in x or "red team" in x for x in r["reasons"])


def test_malformed_output_holds():
    bad = analyst(); bad["score"] = 9
    r = cm.combine(bad, analyst(1), red(), POLICY)
    assert r["action"] == cm.HOLD and "chart output missing or malformed" in r["reasons"]
    r = cm.combine(analyst(), analyst(1), {"decision": "MAYBE"}, POLICY)
    assert r["action"] == cm.HOLD


def test_chart_disagree_holds_even_with_high_scores():
    r = cm.combine(analyst(3, "disagree"), analyst(3), red(), POLICY)
    assert r["action"] == cm.HOLD and "chart analyst disagrees" in r["reasons"]


def test_flow_disagree_holds():
    r = cm.combine(analyst(3), analyst(3, "disagree"), red(), POLICY)
    assert r["action"] == cm.HOLD and "flow analyst disagrees" in r["reasons"]


def test_red_kill_holds():
    r = cm.combine(analyst(3), analyst(3), red("VETO"), POLICY)
    assert r["action"] == cm.HOLD and any("KILL" in x for x in r["reasons"])


def test_flow_zero_no_view_is_half_size():
    r = cm.combine(analyst(2), analyst(0, "no view"), red(), POLICY)
    assert r["action"] == cm.PROCEED_HALF and r["size_factor"] == 0.5


def test_flow_zero_no_view_stacks_with_red_downsize():
    r = cm.combine(analyst(2), analyst(0, "no view"), red("DOWNSIZE", 0.5), POLICY)
    assert r["action"] == cm.PROCEED_HALF and r["size_factor"] == 0.25


def test_flow_zero_no_view_needs_chart_min():
    r = cm.combine(analyst(1), analyst(0, "no view"), red(), POLICY)
    assert r["action"] == cm.HOLD


def test_flow_zero_agree_is_not_no_view_exception():
    r = cm.combine(analyst(3), analyst(0, "agree"), red(), POLICY)
    assert r["action"] == cm.HOLD and "flow score 0 < 1" in r["reasons"]


def test_chart_below_min_holds():
    r = cm.combine(analyst(1), analyst(2), red(), POLICY)
    assert r["action"] == cm.HOLD and "chart score 1 < 2" in r["reasons"]


def test_no_view_half_disabled_holds():
    pol = copy.deepcopy(POLICY); pol["committee"]["no_view_half_size"] = False
    r = cm.combine(analyst(2), analyst(0, "no view"), red(), pol)
    assert r["action"] == cm.HOLD


def test_thresholds_come_from_policy():
    pol = copy.deepcopy(POLICY); pol["committee"]["chart_min_score"] = 3
    assert cm.combine(analyst(2), analyst(1), red(), pol)["action"] == cm.HOLD
    assert cm.combine(analyst(3), analyst(1), red(), pol)["action"] == cm.PROCEED


def test_defaults_when_policy_has_no_committee_section():
    r = cm.combine(analyst(2), analyst(1), red(), {})
    assert r["action"] == cm.PROCEED


# --- D5 adaptive: only ever tighter ------------------------------------------

def cards(chart=None, flow=None):
    out = {"analysts": {}}
    if chart:
        out["analysts"]["chart_analyst"] = chart
    if flow:
        out["analysts"]["flow_analyst"] = flow
    return out


def adaptive_policy():
    pol = copy.deepcopy(POLICY); pol["committee"]["adaptive"] = True
    return pol


def test_adaptive_off_ignores_scorecards():
    sc = cards(chart={"n_scored": 50, "rank_corr": -0.5})
    assert cm.combine(analyst(2), analyst(1), red(), POLICY, sc)["action"] == cm.PROCEED


def test_adaptive_tightens_uncorrelated_chart():
    pol = adaptive_policy()
    sc = cards(chart={"n_scored": 20, "rank_corr": 0.0})
    assert cm.combine(analyst(2), analyst(1), red(), pol, sc)["action"] == cm.HOLD
    assert cm.combine(analyst(3), analyst(1), red(), pol, sc)["action"] == cm.PROCEED


def test_adaptive_tightens_flow_and_withdraws_half():
    pol = adaptive_policy()
    sc = cards(flow={"n_scored": 25, "rank_corr": -0.2})
    assert cm.combine(analyst(2), analyst(1), red(), pol, sc)["action"] == cm.HOLD
    assert cm.combine(analyst(2), analyst(0, "no view"), red(), pol, sc)["action"] == cm.HOLD
    assert cm.combine(analyst(2), analyst(2), red(), pol, sc)["action"] == cm.PROCEED


def test_adaptive_requires_min_n():
    pol = adaptive_policy()
    sc = cards(chart={"n_scored": 19, "rank_corr": -1.0}, flow={"n_scored": 5, "rank_corr": -1.0})
    assert cm.combine(analyst(2), analyst(1), red(), pol, sc)["action"] == cm.PROCEED


def test_adaptive_ignores_positive_corr_and_missing():
    pol = adaptive_policy()
    sc = cards(chart={"n_scored": 40, "rank_corr": 0.3}, flow={"n_scored": 40, "rank_corr": None})
    assert cm.combine(analyst(2), analyst(1), red(), pol, sc)["action"] == cm.PROCEED
    assert cm.combine(analyst(2), analyst(0, "no view"), red(), pol, sc)["action"] == cm.PROCEED_HALF


def test_adaptive_never_loosens():
    pol = adaptive_policy()
    pol["committee"]["chart_min_score"] = 3
    sc = cards(chart={"n_scored": 100, "rank_corr": 0.9})
    assert cm.combine(analyst(2), analyst(1), red(), pol, sc)["action"] == cm.HOLD


def test_adaptive_min_score_capped_at_three():
    pol = adaptive_policy()
    pol["committee"]["chart_min_score"] = 3
    sc = cards(chart={"n_scored": 30, "rank_corr": -0.1})
    assert cm.combine(analyst(3), analyst(1), red(), pol, sc)["action"] == cm.PROCEED


# --- applies / gate_proposal -------------------------------------------------

def proposal(sleeve="A", is_entry=True, meta=None):
    return {"proposal_id": "p1", "sleeve": sleeve, "is_entry": is_entry, "qty": 10, "meta": meta or {}}


def test_applies_scope():
    assert cm.applies(proposal(), POLICY)
    assert not cm.applies(proposal(sleeve="E"), POLICY)
    assert not cm.applies(proposal(is_entry=False), POLICY)
    assert not cm.applies(proposal(sleeve="E", meta={"committee": {}}), POLICY)   # empty outputs: no review claim
    assert cm.applies(proposal(sleeve="C", meta={"committee": {"chart": analyst()}}), POLICY)
    assert not cm.applies(proposal(), {"mode": "rehearsal", **POLICY})
    assert not cm.applies(proposal(meta={"conditional": True}), POLICY)   # combined at trigger, not arming


def test_gate_proposal_hold_blocks():
    p, res = cm.gate_proposal(proposal(), POLICY)
    assert res["action"] == cm.HOLD and p["committee_hold"] is True and p["qty"] == 10


def test_gate_proposal_half_and_downsize_shrink_only():
    meta = {"committee": {"chart": analyst(2), "flow": analyst(0, "no view"), "red": red()}}
    p, res = cm.gate_proposal(proposal(meta=meta), POLICY)
    assert res["action"] == cm.PROCEED_HALF and p["qty"] == 5 and not p.get("committee_hold")
    meta["committee"]["red"] = red("DOWNSIZE", 0.5)
    p, _ = cm.gate_proposal(proposal(meta=meta), POLICY)
    assert p["qty"] == 2                       # floor(10 * 0.25)
    meta["committee"]["flow"] = analyst(2)
    meta["committee"]["red"] = red()
    p, _ = cm.gate_proposal(proposal(meta=meta), POLICY)
    assert p["qty"] == 10                      # never upsizes


def test_gate_proposal_odd_qty_floors():
    meta = {"committee": {"chart": analyst(2), "flow": analyst(0, "no view"), "red": red()}}
    p, _ = cm.gate_proposal({**proposal(meta=meta), "qty": 1}, POLICY)
    assert p["qty"] == 0                       # floor(0.5); gate R6 blocks qty 0 downstream