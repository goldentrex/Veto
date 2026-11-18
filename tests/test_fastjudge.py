"""fastjudge tests — deterministic judgment, veto/downsize-only, abstain on missing evidence."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fastjudge as FJ  # noqa: E402

POLICY = {"fastjudge": {"backend_order": ["deterministic", "cheap_llm", "jev"],
                        "thresholds": {"news_impact_negative_flag": 2, "thesis_intact_exit_below": 0.35,
                                       "confidence_floor": 0.5}}}


def test_news_impact_flag():
    state = {"headlines": [{"text": "guidance cut"}, {"text": "lawsuit probe"}]}
    r = FJ.judge(state, {"news_impact": {"type": "score"}}, POLICY, log=False)
    a = r["answers"]["news_impact"]
    assert a["negative_count"] == 2 and a["red_team_flag"] is True
    assert r["recommendation"]["action"] == "downsize"


def test_thesis_broken_vetoes():
    state = {"positions": [{"symbol": "US.NVDA", "mark": 95.0, "stop": 100.0, "trend_ok": False}]}
    r = FJ.judge(state, {"thesis_intact": {"type": "noul", "symbol": "US.NVDA"}}, POLICY, log=False)
    assert r["answers"]["thesis_intact"]["noul"] == 0.0
    assert r["recommendation"]["action"] == "veto"


def test_thesis_intact_holds():
    state = {"positions": [{"symbol": "US.NVDA", "mark": 110.0, "stop": 100.0, "trend_ok": True}]}
    r = FJ.judge(state, {"thesis_intact": {"type": "noul", "symbol": "US.NVDA"}}, POLICY, log=False)
    assert r["answers"]["thesis_intact"]["noul"] == 1.0
    assert r["recommendation"]["action"] == "none"


def test_thesis_short_is_side_aware():
    q = {"thesis_intact": {"type": "noul", "symbol": "US.SPY"}}
    below = {"positions": [{"symbol": "US.SPY", "qty": -1, "mark": 739.3, "stop": 743.95}]}
    above = {"positions": [{"symbol": "US.SPY", "side": "SELL", "mark": 745.0, "stop": 743.95}]}
    assert FJ.judge(below, q, POLICY, log=False)["answers"]["thesis_intact"]["noul"] == 1.0
    assert FJ.judge(above, q, POLICY, log=False)["answers"]["thesis_intact"]["noul"] == 0.0


def test_regime_tiebreak_more_defensive():
    state = {"regime": "CAUTIOUS", "regime_boundary": True}
    r = FJ.judge(state, {"regime_tiebreak": {"type": "choice"}}, POLICY, log=False)
    assert r["answers"]["regime_tiebreak"]["choice"] == "risk-off"
    assert r["answers"]["regime_tiebreak"]["more_defensive_only"] is True


def test_regime_tiebreak_abstains_off_boundary():
    r = FJ.judge({"regime": "FULL", "regime_boundary": False},
                 {"regime_tiebreak": {"type": "choice"}}, POLICY, log=False)
    assert r["answers"]["regime_tiebreak"]["abstain"] is True


def test_red_flags_count():
    state = {"red_flags_inputs": {"earnings_within_2d": True, "extended": True, "crowded": False,
                                  "adverse_flow": False, "sector_weak": False, "stale_catalyst": False}}
    r = FJ.judge(state, {"red_flags": {"type": "noul"}}, POLICY, log=False)
    assert r["answers"]["red_flags"]["count_true"] == 2
    assert r["answers"]["red_flags"]["flag"] is True


def test_missing_evidence_abstains():
    r = FJ.judge({}, {"thesis_intact": {"type": "noul"}, "news_impact": {"type": "score"}}, POLICY, log=False)
    assert all(a["abstain"] for a in r["answers"].values())
    assert r["recommendation"]["action"] == "none"


def test_never_approves_or_upsizes():
    state = {"positions": [{"symbol": "US.X", "mark": 200.0, "stop": 100.0, "trend_ok": True}]}
    r = FJ.judge(state, {"thesis_intact": {"type": "noul"}}, POLICY, log=False)
    assert r["recommendation"]["action"] in ("none", "veto", "downsize", "tighten", "flag")
    assert "approve" not in r["recommendation"]["action"] and "upsize" not in r["recommendation"]["action"]


def test_jev_abstains_without_key(monkeypatch):
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    assert FJ.jev({}, {"x": {"type": "noul"}}, FJ._thresholds(POLICY)) == {}


def test_load_local_key_is_explicit_and_does_not_expose_value(tmp_path, monkeypatch):
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    env = tmp_path / ".env.local"
    env.write_text("OTHER=value\nTYPESAFE_API_KEY=test-secret\n")
    assert FJ.load_local_key(env) is True
    assert FJ.load_local_key(tmp_path / "missing") is True
    assert __import__("os").environ["TYPESAFE_API_KEY"] == "test-secret"


def test_self_check_runs():
    r = FJ._self_check()
    assert r["recommendation"]["action"] in ("veto", "downsize")
    assert r["answers"]["thesis_intact"]["noul"] == 0.0


def test_logging(tmp_path, monkeypatch):
    from veto import ledger
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    FJ.judge({"headlines": [{"text": "cut"}]}, {"news_impact": {"type": "score"}}, POLICY, log=True)
    recs = ledger.read(ledger.runs_dir() / "fastjudge.jsonl")
    assert recs and recs[0]["event"] == "fastjudge"
    assert str(ledger.runs_dir()).startswith(str(tmp_path))