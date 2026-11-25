"""D3: lessons — tighten-only, <=10 dated one-liners newest first, ledger-tied, release-path persistence."""
import json

import pytest

from veto import lessons as vl, ledger


def test_add_newest_first_dedupe_and_cap():
    ls = []
    for i in range(12):
        ls, new = vl.add(ls, f"2026-11-{i + 1:02d}", "desk", f"check {i}", f"runs/d/decisions.jsonl t{i}")
        assert new
    assert len(ls) == vl.MAX_LESSONS == 10
    assert ls[0]["date"] == "2026-11-12" and ls[-1]["date"] == "2026-11-03"   # newest first, oldest dropped
    ls, new = vl.add(ls, "2026-11-12", "desk", "check 11", "runs/d/decisions.jsonl t11")
    assert not new and len(ls) == 10


@pytest.mark.parametrize("text", [
    "raise the risk limit to 1%", "increase size after wins", "remove the rule R7",
    "loosen the heat cap", "upsize winners", "disable the gate on Fridays", "widen the stop",
])
def test_loosening_is_a_proposal_not_a_lesson(text):
    assert vl.classify(text) == "policy_change_proposal"
    with pytest.raises(ValueError):
        vl.add([], "2026-11-17", "desk", text, "runs/d/decisions.jsonl t0")


def test_tightening_texts_are_lessons():
    for text in ("keep the 5-min soft-stop poll", "add a pre-trade earnings check",
                 "hold entries when heat is at the cap", "never widen the stop"):
        assert vl.classify(text) == "lesson"


def test_add_requires_tag_ref_and_single_line():
    with pytest.raises(ValueError):
        vl.add([], "2026-11-17", "macro", "x", "ref")
    with pytest.raises(ValueError):
        vl.add([], "2026-11-17", "desk", "x", "")
    with pytest.raises(ValueError):
        vl.add([], "2026-11-17", "desk", "", "ref")


def test_parse_render_roundtrip():
    ls, _ = vl.add([], "2026-11-17", "guard", "keep polls", "runs/d/shadow.jsonl p1")
    text = vl.render(ls)
    back = vl.parse(text)
    assert back == ls
    assert "2026-11-17 [guard] keep polls (runs/d/shadow.jsonl p1)" in text


def test_candidates_from_records():
    positions = [
        {"code": "NVDA", "pnl": -80.0, "gate_bucket": "vetoed", "proposal_id": "p1",
         "exit_reason": None, "stop": None, "exit": None},
        {"code": "AMD", "pnl": -30.0, "gate_bucket": "sent", "proposal_id": "p2",
         "exit_reason": "soft_stop", "stop": 99.0, "exit": 98.2},
        {"code": "SPY", "pnl": 50.0, "gate_bucket": "sent", "proposal_id": "p3",
         "exit_reason": "soft_stop", "stop": 99.0, "exit": 99.0},
    ]
    decisions = [{"ts": "2026-11-17T20:00:00Z", "rule_ids": ["R10"], "verdict": "VETO"}]
    cands = vl.candidates("2026-11-17", positions, decisions)
    tags = [c[0] for c in cands]
    assert tags == ["desk", "guard", "desk"]
    assert all(c[2].startswith("runs/2026-11-17/") for c in cands)
    assert all(vl.classify(c[1]) == "lesson" for c in cands)


def test_postmortem_writes_and_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    runs = tmp_path / "runs" / "2026-11-17"
    runs.mkdir(parents=True)
    (runs / "shadow.jsonl").write_text("")
    (runs / "decisions.jsonl").write_text(json.dumps({
        "ts": "2026-11-17T20:00:00Z", "phase": "monitor", "action": "HOLD", "rule_ids": ["R10"],
        "verdict": "VETO", "synthetic_data": False, "account_id": "5830147"}) + "\n")
    (tmp_path / "orders.json").write_text(json.dumps({"intents": {}}))
    path = tmp_path / "state" / "lessons.md"
    ls, proposals, added = vl.postmortem("2026-11-17", lessons_path=path, runs_root=tmp_path / "runs",
                                         orders_path=tmp_path / "orders.json", allow_network=False)
    assert added == 1 and proposals == [] and path.exists()
    assert "R10" not in path.read_text() or "halt" in path.read_text()
    ls2, _, added2 = vl.postmortem("2026-11-17", lessons_path=path, runs_root=tmp_path / "runs",
                                   orders_path=tmp_path / "orders.json", allow_network=False)
    assert added2 == 0 and ls2 == ls


def test_lessons_ride_the_release_source_archive():
    import qca_release as rel
    assert "state/lessons.md" in rel.SRC_PATHS
    assert (rel.ROOT / "state" / "lessons.md").exists()


def test_learning_uses_competition_fills_not_practice_or_replay(tmp_path, monkeypatch):
    calls = []
    def report(*args, **kwargs):
        calls.append(args[3])
        return {"shadow_book": {"positions": []}, "veto_book": {"trades": [
            {"account_id": account, "label": label, "code": code, "key": code, "pnl": -21.895,
             "status": "CLOSED", "source": "broker_fills"}
            for account, label, code in [("5830147", "LIVE", "BMY"), ("5297175", "LIVE", "SPY"),
                                          ("5830147", "REPLAY", "NVDA")]]}}
    monkeypatch.setattr(vl.attribution, "report", report)
    path = tmp_path / "lessons.md"
    lessons, _, added = vl.postmortem("2026-11-24", lessons_path=path, runs_root=tmp_path / "runs", allow_network=False)
    assert calls == ["5830147"] and added == 1
    assert "broker-confirmed closed gross loss $21.89" in lessons[0]["text"]
    assert "state/orders.json BMY" in lessons[0]["text"] and "SPY" not in path.read_text()


def test_better_stop_fill_is_not_labelled_adverse_gap():
    positions = [{"code": "SPY", "proposal_id": "p1", "pnl": -10, "side": "BUY",
                  "exit_reason": "soft_stop", "stop": 99, "exit": 99.1}]
    assert vl.candidates("2026-11-24", positions, []) == []
