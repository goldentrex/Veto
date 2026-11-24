"""D1/D5 committee: the combination of chart analyst + flow analyst + red team is CODE.

Not a vote, not an LLM. Proceed to the gate only if chart score >= chart_min_score AND
flow score >= flow_min_score AND neither says "disagree" AND the red team keeps
(KEEP, or DOWNSIZE which is a keep at a smaller size). Flow score 0 with "no view"
downsizes by half instead of blocking. Any missing or malformed output means HOLD.

D5 adaptive mode (policy committee.adaptive, OFF by default): when an analyst's
scorecard shows no relation between score and outcome (rank corr <= 0, n >= 20),
its minimum score tightens by 1 and the flow "no view" half-size exception is
withdrawn if flow is the uncorrelated analyst. It can only make approval harder.

Thresholds live in config/policy.yaml (committee section). Pure functions, no I/O.
"""
from __future__ import annotations
import math
import re

PROCEED, PROCEED_HALF, HOLD = "PROCEED", "PROCEED_HALF", "HOLD"
DIRECTIONS = ("agree", "disagree", "no view")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

DEFAULTS = {"chart_min_score": 2, "flow_min_score": 1, "no_view_half_size": True,
            "applies_to_sleeves": ["A"], "adaptive": False, "adaptive_min_n": 20,
            "adaptive_rank_corr_max": 0.0}


def cfg(policy):
    return {**DEFAULTS, **(policy.get("committee") or {})}


def _num(x, lo, hi):
    if not isinstance(x, (int, float)) or isinstance(x, bool):
        return None
    v = float(x)
    if not math.isfinite(v) or v < lo or v > hi:
        return None
    return v


def parse_analyst(raw):
    """Validate the fixed analyst JSON. Returns the normalized dict or None (malformed).

    {"score": 0-3, "direction": "agree|disagree|no view",
     "evidence": [{"date": "YYYY-MM-DD", "item": "..."} x3],
     "invalidation": "...", "confidence": 0-1}
    """
    if not isinstance(raw, dict):
        return None
    score = _num(raw.get("score"), 0, 3)
    if score is None or score != int(score):
        return None
    direction = raw.get("direction")
    if direction not in DIRECTIONS:
        return None
    ev = raw.get("evidence")
    if not isinstance(ev, list) or len(ev) != 3:
        return None
    for e in ev:
        if not isinstance(e, dict) or not isinstance(e.get("date"), str) \
                or not _DATE.fullmatch(e["date"]) or not isinstance(e.get("item"), str) \
                or not e["item"].strip():
            return None
    inv = raw.get("invalidation")
    if not isinstance(inv, str) or not inv.strip():
        return None
    conf = _num(raw.get("confidence"), 0, 1)
    if conf is None:
        return None
    return {"score": int(score), "direction": direction,
            "evidence": [{"date": str(e["date"]), "item": str(e["item"])} for e in ev],
            "invalidation": inv.strip(), "confidence": conf}


def parse_red(raw):
    """Red-team verdict JSON (existing contract). VETO is the KILL. None if malformed."""
    if not isinstance(raw, dict):
        return None
    decision = raw.get("decision")
    if decision not in ("KEEP", "DOWNSIZE", "VETO"):
        return None
    factor = 1.0
    if decision == "DOWNSIZE":
        factor = _num(raw.get("downsize_factor"), 0, 1)
        if factor is None or factor <= 0:
            return None
    reasons = raw.get("reasons")
    if not isinstance(reasons, list) or not reasons or not all(isinstance(r, str) and r.strip() for r in reasons):
        return None
    return {"decision": decision, "downsize_factor": factor, "reasons": [str(r) for r in reasons]}


def _tightened(c, scorecards):
    """D5: (chart_min, flow_min, allow_no_view_half). Only ever tighter than the base."""
    chart_min, flow_min = int(c["chart_min_score"]), int(c["flow_min_score"])
    half = bool(c["no_view_half_size"])
    if not c.get("adaptive") or not scorecards:
        return chart_min, flow_min, half
    for role, mins in (("chart_analyst", "chart"), ("flow_analyst", "flow")):
        sc = (scorecards.get("analysts") or {}).get(role) or {}
        n, corr = sc.get("n_scored", 0), sc.get("rank_corr")
        if corr is None or n < int(c["adaptive_min_n"]) or corr > float(c["adaptive_rank_corr_max"]):
            continue
        if mins == "chart":
            chart_min = min(3, chart_min + 1)
        else:
            flow_min = min(3, flow_min + 1)
            half = False        # uncorrelated flow: withdraw the half-size exception
    return chart_min, flow_min, half


def combine(chart_raw, flow_raw, red_raw, policy, scorecards=None):
    """Pure combination. Returns {"action", "size_factor", "reasons", "chart", "flow", "red"}."""
    c = cfg(policy)
    chart, flow, red = parse_analyst(chart_raw), parse_analyst(flow_raw), parse_red(red_raw)
    reasons = []
    if chart is None:
        reasons.append("chart output missing or malformed")
    if flow is None:
        reasons.append("flow output missing or malformed")
    if red is None:
        reasons.append("red team output missing or malformed")
    if reasons:
        return {"action": HOLD, "size_factor": 0.0, "reasons": reasons,
                "chart": chart, "flow": flow, "red": red}
    chart_min, flow_min, half = _tightened(c, scorecards)
    if chart["direction"] == "disagree":
        reasons.append("chart analyst disagrees")
    if flow["direction"] == "disagree":
        reasons.append("flow analyst disagrees")
    if red["decision"] == "VETO":
        reasons.append("red team KILL: " + "; ".join(red["reasons"])[:200])
    if reasons:
        return {"action": HOLD, "size_factor": 0.0, "reasons": reasons,
                "chart": chart, "flow": flow, "red": red}
    factor = red["downsize_factor"]
    if chart["score"] >= chart_min and flow["score"] >= flow_min:
        return {"action": PROCEED, "size_factor": factor, "reasons": [],
                "chart": chart, "flow": flow, "red": red}
    if half and flow["score"] == 0 and flow["direction"] == "no view" and chart["score"] >= chart_min:
        return {"action": PROCEED_HALF, "size_factor": 0.5 * factor,
                "reasons": ["flow score 0 with no view: half size"],
                "chart": chart, "flow": flow, "red": red}
    if chart["score"] < chart_min:
        reasons.append(f"chart score {chart['score']} < {chart_min}")
    if flow["score"] < flow_min:
        reasons.append(f"flow score {flow['score']} < {flow_min}")
    return {"action": HOLD, "size_factor": 0.0, "reasons": reasons,
            "chart": chart, "flow": flow, "red": red}


def applies(proposal, policy):
    """Committee review is required for LLM-reviewed sleeves and any proposal carrying outputs.
    Rehearsal probes (labelled plumbing tests on the practice account) are exempt."""
    if policy.get("mode") == "rehearsal":
        return False
    if (proposal.get("meta") or {}).get("conditional"):
        return False    # preclear arming: reviews come later; committee combines at trigger
    if (proposal.get("meta") or {}).get("committee"):
        return True
    return proposal.get("sleeve") in cfg(policy)["applies_to_sleeves"] and proposal.get("is_entry", True)


def gate_proposal(proposal, policy, scorecards=None):
    """Apply the committee to one entry proposal. Returns (proposal, verdict_extra).

    HOLD -> may-send blocked with rule committee_hold; PROCEED_HALF -> qty halved (floor, >=0).
    The deterministic gate still runs afterwards; the committee can only shrink or block.
    """
    outputs = (proposal.get("meta") or {}).get("committee") or {}
    res = combine(outputs.get("chart"), outputs.get("flow"), outputs.get("red"), policy, scorecards)
    p = dict(proposal)
    if res["action"] == HOLD:
        p["committee_hold"] = True
    elif res["action"] == PROCEED_HALF or res["size_factor"] < 1.0:
        p["qty"] = int(math.floor(int(p.get("qty", 0)) * res["size_factor"]))
    return p, res