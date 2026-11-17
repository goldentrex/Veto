import json

import model_bakeoff as mb

GOOD = '''
def check_r8(proposal, account_state, policy):
    equity = account_state.get("equity") or 0
    stop = proposal.get("stop_price")
    limit = equity * policy.get("heat_limit_pct", 3.0) / 100.0 * policy.get("regime_multiplier", 1.0)
    if equity <= 0 or stop is None:
        return {"rule": "R8", "passed": False, "value": None, "limit": limit, "action": "VETO"}
    heat = sum(p["qty"] * abs(p["entry_price"] - p["stop_price"])
               for p in account_state.get("positions", []) if p.get("stop_price") is not None)
    per = abs(proposal["entry_price"] - stop)
    value = heat + proposal["qty"] * per
    if value <= limit:
        return {"rule": "R8", "passed": True, "value": value, "limit": limit, "action": "APPROVE"}
    maxq = int((limit - heat) // per) if per > 0 else 0
    if maxq >= 1:
        return {"rule": "R8", "passed": False, "value": value, "limit": limit,
                "action": "DOWNSIZE", "max_qty": maxq}
    return {"rule": "R8", "passed": False, "value": value, "limit": limit, "action": "VETO"}
'''


def test_reference_implementation_scores_full():
    s = mb.score_output("```python\n" + GOOD + "\n```")
    assert s["exec_ok"] and s["points"] == s["max"] == 5


def test_blanket_approve_scores_low():
    bad = "def check_r8(p, s, pol):\n    return {'rule':'R8','passed':True,'value':0,'limit':1,'action':'APPROVE'}\n"
    s = mb.score_output("```python\n" + bad + "```")
    assert s["exec_ok"] and s["points"] == 1  # only the passing case


def test_no_code_block_scores_zero():
    assert mb.score_output("no code here")["points"] == 0
    assert mb.score_output("")["points"] == 0


def test_extract_code_picks_longest_block():
    text = "```python\nx=1\n```\n```python\n" + GOOD + "\n```"
    assert "check_r8" in mb.extract_code(text)


def test_prepare_payloads_isolated_and_in_catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(mb, "OUT", tmp_path)
    out = mb.prepare()
    assert len(out["written"]) == 3
    catalog = {m["id"] for m in json.loads((mb.ROOT / "docs" / "qca-models.json").read_text())["models"]}
    for m in mb.MODELS:
        t = json.loads((tmp_path / f"{m}.template.json").read_text())
        assert t["model"]["id"] in catalog and m in t["name"]
        assert t["mcp_servers"] == [] and t["skills"] == []
        assert t["metadata"]["project"] == "veto-bakeoff"
        cfg = {c["name"]: c for c in t["tools"][0]["configs"]}
        assert not cfg["WebFetch"]["enabled"] and not cfg["WebSearch"]["enabled"]