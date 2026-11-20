"""H3: pre-cleared ORB intents (09:36 preclear -> 09:51+ closed-bar trigger checks, no fan-out)."""
import argparse
import copy
import json
from datetime import datetime

import pandas as pd
import pytest
import yaml

import cycle
import risk_gate as rg
from veto import calendar as vcal, ledger, preclear as vp
from test_risk_gate import base_state


def et(s):
    return datetime.fromisoformat(s).replace(tzinfo=vcal.ET)


def frame(today_bars, prior_first_vol=1000.0, date="2026-11-17"):
    """3 prior sessions (first-bar volume baseline) + today's 5-min bars [(o,h,l,c,v), ...] from 09:30."""
    rows, idx = [], []
    for d in ("2026-11-12", "2026-11-13", "2026-11-16"):
        for k in range(3):
            idx.append(pd.Timestamp(f"{d} 09:30", tz=vcal.ET) + pd.Timedelta(minutes=5 * k))
            rows.append((100, 100.5, 99.5, 100, prior_first_vol))
    for k, b in enumerate(today_bars):
        idx.append(pd.Timestamp(f"{date} 09:30", tz=vcal.ET) + pd.Timedelta(minutes=5 * k))
        rows.append(b)
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=pd.DatetimeIndex(idx))


def daily():
    idx = pd.date_range("2026-10-20", periods=20, freq="B", tz=vcal.ET)
    return pd.DataFrame({"open": 100.0, "high": 102.0, "low": 98.0, "close": 100.0, "volume": 1e6}, index=idx)


@pytest.fixture
def policy():
    p = rg.load_policy(session_pnls=[1.0, 1.0])
    p["risk_tier"] = "conservative"
    p = rg.apply_risk_tier(p, 1.0)
    p["accounts"]["competition_id"] = "COMP123"
    return p


def analyst_out(score=2, direction="agree"):
    return {"score": score, "direction": direction,
            "evidence": [{"date": "2026-11-16", "item": f"dated item {i}"} for i in range(3)],
            "invalidation": "close back inside the opening range", "confidence": 0.6}


RED_KEEP = {"decision": "KEEP", "reasons": ["no dated counter-evidence at decision time"]}


def clear_all(doc, intent_id):
    vp.review(doc, intent_id, "chart_analyst", "CLEAR", output=analyst_out())
    vp.review(doc, intent_id, "flow_analyst", "CLEAR", output=analyst_out(score=1))
    vp.review(doc, intent_id, "red_team", "CLEAR", output=RED_KEEP)


def market(df_by_code, now, regime="FULL"):
    state = {"regime": regime, "total_equity": 100000.0, "account_id": "COMP123", "session": "regular",
             "now_ts": now.timestamp(), "positions": []}
    return {"state": state, "intraday": df_by_code, "daily": {c: daily() for c in df_by_code},
            "quotes": {c: {"price": float(d["close"].iloc[-1]), "quote_ts": now.timestamp(), "market_cap": 3e12}
                       for c, d in df_by_code.items()},
            "orb_candidates": list(df_by_code)}


BULL_FIRST = (100.0, 101.0, 99.9, 100.9, 3000.0)          # RVOL 3, bullish opening candle


def armed_doc(policy, now="2026-11-17T09:36", bars=(BULL_FIRST,), clear=True):
    m = market({"NVDA": frame(list(bars))}, et(now))
    props = vp.candidates(m, policy)
    verdicts = [{"proposal_id": p["proposal_id"], "verdict": "APPROVE", "adjusted_qty": p["qty"],
                 "failed_rules": [], "may_send": False} for p in props]
    doc = {"et_date": "2026-11-17", "intents": vp.arm(props, verdicts, "2026-11-17", et(now), policy)}
    if clear:
        for it in doc["intents"]:
            clear_all(doc, it["id"])
    return doc, m


def test_candidates_are_conditional_at_provisional_or_high(policy):
    doc, _ = armed_doc(policy)
    it = doc["intents"][0]
    assert it["id"] == "1117-orb-NVDA" and it["side"] == "BUY" and it["status"] == vp.ARMED
    assert it["trigger"] == 101.0 and it["limit"] == round(101.0 * 1.001, 2) and it["stop"] < 101.0
    assert it["expiry_et"] == "10:15" and it["or_minutes"] == 15 and it["qty"] >= 1


def test_low_rvol_or_lockdown_gives_no_candidate(policy):
    m = market({"NVDA": frame([(100, 101, 99.9, 100.9, 1100.0)])}, et("2026-11-17T09:36"))
    assert vp.candidates(m, policy) == []
    m = market({"NVDA": frame([BULL_FIRST])}, et("2026-11-17T09:36"), regime="LOCKDOWN")
    assert vp.candidates(m, policy) == []


def test_rvol_threshold_is_policy_floor(policy):
    # v1.5: rvol_min 1.2. Baseline first-bar volume is 1000, so 1199 -> RVOL 1.199 (below),
    # 1200 -> RVOL 1.2 (at the floor, arms). Pins the lowered threshold without touching gates.
    below = market({"NVDA": frame([(100, 101, 99.9, 100.9, 1199.0)])}, et("2026-11-17T09:36"))
    assert vp.candidates(below, policy) == []
    at = market({"NVDA": frame([(100, 101, 99.9, 100.9, 1200.0)])}, et("2026-11-17T09:36"))
    cands = vp.candidates(at, policy)
    assert len(cands) == 1 and cands[0]["meta"]["rvol"] == 1.2


def test_gate_veto_arms_as_vetoed(policy):
    m = market({"NVDA": frame([BULL_FIRST])}, et("2026-11-17T09:36"))
    props = vp.candidates(m, policy)
    v = [{"proposal_id": props[0]["proposal_id"], "verdict": "VETO", "adjusted_qty": 0, "failed_rules": ["R1"]}]
    it = vp.arm(props, v, "2026-11-17", et("2026-11-17T09:36"), policy)[0]
    assert it["status"] == vp.VETOED and "R1" in it["reason"]


def test_waits_until_first_post_range_bar_has_closed(policy):
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    doc, _ = armed_doc(policy, bars=bars[:1])
    m = market({"NVDA": frame(bars)}, et("2026-11-17T09:48"))
    props, ev = vp.step(doc, m, policy, et("2026-11-17T09:48"), m["state"])
    assert props == [] and ev == [] and doc["intents"][0]["status"] == vp.ARMED
    assert doc["intents"][0]["checks"][-1]["result"] == "waiting"


def test_triggered_on_closed_bar_hands_precleared_proposal(policy):
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    doc, _ = armed_doc(policy, bars=bars[:1])
    m = market({"NVDA": frame(bars)}, et("2026-11-17T09:51"))
    props, ev = vp.step(doc, m, policy, et("2026-11-17T09:51"), m["state"])
    it = doc["intents"][0]
    assert it["status"] == vp.TRIGGERED and it["handed"] and ev[0]["level"] == 101.3
    assert len(props) == 1 and props[0]["precleared"] and props[0]["price"] == 101.9
    assert props[0]["qty"] <= it["qty"] and props[0]["stop_price"] >= it["stop"]
    assert props[0]["meta"]["limit"] == round(101.9 * 1.001, 2)
    again, _ = vp.step(doc, m, policy, et("2026-11-17T09:56"), m["state"])
    assert again == []                                  # one hand-off per intent


def test_no_break_on_first_bar_expires_with_reason(policy):
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 101.3, 100.9, 101.0, 900), (101.0, 103.0, 101.0, 102.9, 900)]
    doc, _ = armed_doc(policy, bars=bars[:1])
    m = market({"NVDA": frame(bars)}, et("2026-11-17T09:56"))
    props, ev = vp.step(doc, m, policy, et("2026-11-17T09:56"), m["state"])
    it = doc["intents"][0]
    assert props == [] and it["status"] == vp.EXPIRED and "09:45" in it["reason"] and "no breakout" in it["reason"]
    assert ev[0]["event"] == "preclear_expired"


def test_unreached_intent_expires_at_1015(policy):
    doc, _ = armed_doc(policy)
    m = market({"NVDA": frame([BULL_FIRST])}, et("2026-11-17T10:15"))
    props, ev = vp.step(doc, m, policy, et("2026-11-17T10:15"), m["state"])
    assert props == [] and doc["intents"][0]["status"] == vp.EXPIRED
    assert doc["intents"][0]["reason"] == "not triggered by 10:15 ET expiry"


def test_late_tick_cannot_trigger_after_expiry(policy):
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    doc, _ = armed_doc(policy, bars=bars[:1])
    m = market({"NVDA": frame(bars)}, et("2026-11-17T10:20"))
    props, ev = vp.step(doc, m, policy, et("2026-11-17T10:20"), m["state"])
    it = doc["intents"][0]
    assert props == [] and it["status"] == vp.EXPIRED and "expiry" in it["reason"]
    assert ev[0]["event"] == "preclear_expired"


def test_dotted_ticker_keeps_identity_through_arming_and_trigger(policy):
    m = market({"BRK.B": frame([BULL_FIRST])}, et("2026-11-17T09:36"))
    props = vp.candidates(m, policy)
    assert props and props[0]["symbol"] == "US.BRK.B"
    v = [{"proposal_id": props[0]["proposal_id"], "verdict": "APPROVE", "adjusted_qty": props[0]["qty"]}]
    it = vp.arm(props, v, "2026-11-17", et("2026-11-17T09:36"), policy)[0]
    assert it["symbol"] == "BRK.B" and it["id"] == "1117-orb-BRK.B"
    pol = copy.deepcopy(policy)
    pol["preclear"] = {"require_review": False}
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    m51 = market({"BRK.B": frame(bars)}, et("2026-11-17T09:51"))
    got, _ = vp.step({"intents": [it]}, m51, pol, et("2026-11-17T09:51"), m51["state"])
    assert [p["symbol"] for p in got] == ["US.BRK.B"]


def test_missing_review_blocks_hand_off(policy):
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    doc, _ = armed_doc(policy, bars=bars[:1], clear=False)
    vp.review(doc, "1117-orb-NVDA", "chart_analyst", "CLEAR", output=analyst_out())
    m = market({"NVDA": frame(bars)}, et("2026-11-17T09:51"))
    props, _ = vp.step(doc, m, policy, et("2026-11-17T09:51"), m["state"])
    assert props == [] and doc["intents"][0]["reason"] == "review missing: flow_analyst,red_team"


def test_review_output_validated_on_write(policy):
    doc, _ = armed_doc(policy, clear=False)
    with pytest.raises(ValueError):
        vp.review(doc, "1117-orb-NVDA", "chart_analyst", "CLEAR", output={"score": 9})
    with pytest.raises(ValueError):
        vp.review(doc, "1117-orb-NVDA", "red_team", "CLEAR", output={"decision": "KEEP"})  # no reasons
    assert doc["intents"][0]["review"]["chart_analyst"] is None


def test_review_fanout_cap_enforced_in_code(policy):
    doc, _ = armed_doc(policy, clear=False)
    doc["review_cap"] = 0
    with pytest.raises(ValueError, match="fan-out cap"):
        vp.review(doc, "1117-orb-NVDA", "chart_analyst", "CLEAR", output=analyst_out())
    doc["review_cap"] = 1
    vp.review(doc, "1117-orb-NVDA", "chart_analyst", "CLEAR", output=analyst_out())
    vp.review(doc, "1117-orb-NVDA", "red_team", "CLEAR", output=RED_KEEP)   # same intent: no new fan-out


def test_committee_hold_blocks_hand_off_with_reason(policy):
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    doc, _ = armed_doc(policy, bars=bars[:1], clear=False)
    vp.review(doc, "1117-orb-NVDA", "chart_analyst", "CLEAR", output=analyst_out(score=1))
    vp.review(doc, "1117-orb-NVDA", "flow_analyst", "CLEAR", output=analyst_out(score=2))
    vp.review(doc, "1117-orb-NVDA", "red_team", "CLEAR", output=RED_KEEP)
    m = market({"NVDA": frame(bars)}, et("2026-11-17T09:51"))
    props, ev = vp.step(doc, m, policy, et("2026-11-17T09:51"), m["state"])
    it = doc["intents"][0]
    assert props == [] and it["status"] == vp.TRIGGERED and not it["handed"]
    assert it["reason"].startswith("committee_hold:") and "chart score 1 < 2" in it["reason"]
    assert it["committee"]["action"] == "HOLD" and ev[0]["handed"] is False


def test_committee_no_view_half_size_at_trigger(policy):
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    doc, _ = armed_doc(policy, bars=bars[:1], clear=False)
    vp.review(doc, "1117-orb-NVDA", "chart_analyst", "CLEAR", output=analyst_out(score=2))
    vp.review(doc, "1117-orb-NVDA", "flow_analyst", "CLEAR", output=analyst_out(score=0, direction="no view"))
    vp.review(doc, "1117-orb-NVDA", "red_team", "CLEAR", output=RED_KEEP)
    m = market({"NVDA": frame(bars)}, et("2026-11-17T09:51"))
    props, _ = vp.step(doc, m, policy, et("2026-11-17T09:51"), m["state"])
    it = doc["intents"][0]
    assert it["committee"]["action"] == "PROCEED_HALF"
    assert len(props) == 1 and props[0]["qty"] == it["entry_qty"] >= 1
    full, _ = armed_doc(policy, bars=bars[:1])
    m2 = market({"NVDA": frame(bars)}, et("2026-11-17T09:51"))
    props_full, _ = vp.step(full, m2, policy, et("2026-11-17T09:51"), m2["state"])
    assert props[0]["qty"] <= props_full[0]["qty"] // 2 + 1   # half of the full-clear size (floor)


def test_reviews_only_veto_or_downsize(policy):
    doc, _ = armed_doc(policy, clear=False)
    q0 = doc["intents"][0]["qty"]
    vp.review(doc, "1117-orb-NVDA", "chart_analyst", "DOWNSIZE", qty=q0 + 50)
    assert doc["intents"][0]["qty"] == q0
    with pytest.raises(ValueError, match="immutable"):
        vp.review(doc, "1117-orb-NVDA", "chart_analyst", "DOWNSIZE", qty=1)
    assert doc["intents"][0]["qty"] == q0
    vp.review(doc, "1117-orb-NVDA", "flow_analyst", "DOWNSIZE", qty=1)
    assert doc["intents"][0]["qty"] == 1
    vp.review(doc, "1117-orb-NVDA", "red_team", "VETO", note="earnings tonight")
    assert doc["intents"][0]["status"] == vp.VETOED and "red_team VETO" in doc["intents"][0]["reason"]
    with pytest.raises(ValueError):
        vp.review(doc, "1117-orb-NVDA", "guard", "CLEAR")


def test_conflicting_challenger_cannot_mutate_champion_or_quantity(policy):
    doc, _ = armed_doc(policy, clear=False)
    vp.review(doc, "1117-orb-NVDA", "red_team", "VETO", note="champion")
    before = copy.deepcopy(doc)
    with pytest.raises(ValueError, match="immutable"):
        vp.review(doc, "1117-orb-NVDA", "red_team", "DOWNSIZE", qty=1, note="challenger")
    assert doc == before
    vp.review(doc, "1117-orb-NVDA", "red_team", "VETO", note="champion")
    assert doc == before


def test_clipped_downsize_replay_is_idempotent(policy):
    doc, _ = armed_doc(policy, clear=False)
    qty = doc["intents"][0]["qty"] + 10
    vp.review(doc, "1117-orb-NVDA", "chart_analyst", "DOWNSIZE", qty=qty)
    before = copy.deepcopy(doc)
    vp.review(doc, "1117-orb-NVDA", "chart_analyst", "DOWNSIZE", qty=qty)
    assert doc == before


def test_vetoed_intent_records_would_trigger_for_shadow(policy):
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    doc, _ = armed_doc(policy, bars=bars[:1], clear=False)
    vp.review(doc, "1117-orb-NVDA", "red_team", "VETO", note="x")
    m = market({"NVDA": frame(bars)}, et("2026-11-17T09:51"))
    props, ev = vp.step(doc, m, policy, et("2026-11-17T09:51"), m["state"])
    assert props == [] and doc["intents"][0]["would_trigger"] is True
    assert ev[0]["event"] == "preclear_would_trigger" and ev[0]["price"] == 101.9


def test_short_side_only_in_defense(policy):
    bear = (100.0, 100.1, 99.0, 99.1, 3000.0)
    m = market({"NVDA": frame([bear])}, et("2026-11-17T09:36"))
    assert vp.candidates(m, policy) == []                         # FULL: longs only
    m = market({"NVDA": frame([bear])}, et("2026-11-17T09:36"), regime="DEFENSE")
    props = vp.candidates(m, policy)
    if props:                                                    # policy may disable A shorts in DEFENSE
        assert props[0]["side"] == "SELL" and props[0]["stop_price"] > props[0]["price"]


# --- cycle wiring ------------------------------------------------------------

def args_for(phase, now, tmp_path, label=None, pinned=False):
    pol, acct = cycle.ROOT / "config" / "policy.yaml", cycle.ROOT / "state" / "account.json"
    if pinned:
        pol, acct = tmp_path / "policy.yaml", tmp_path / "account.json"
        p = rg.load_policy(session_pnls=[1.0, 1.0])
        p["risk_tier"] = "conservative"
        p = rg.apply_risk_tier(p, 1.0)
        p["trading_enabled"] = False
        p["accounts"]["competition_id"] = "COMP123"
        pol.write_text(yaml.safe_dump(p))
        acct.write_text(json.dumps(base_state()))
    return argparse.Namespace(phase=phase, now=now, offline=True, dry_run=True,
                              account_state=str(acct), policy=str(pol), moomoo_dir=None,
                              reporting=None, day1_end=False, orders=str(tmp_path / "orders.json"),
                              label=label)


def test_orb_phase_without_doc_proposes_nothing_and_never_calls_sleeve(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    monkeypatch.setattr(cycle.sleeve_orb, "generate", lambda *a: pytest.fail("orb must not originate"))
    r = cycle.run_phase(args_for("orb", "2026-11-17T09:51:00-05:00", tmp_path, pinned=True))
    assert r["n_proposals"] == 0 and r["phase"] == "orb"


def test_preclear_then_orb_through_cycle(tmp_path, monkeypatch, policy):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]

    def fake_market(syms, pol, now=None, **kw):
        n = sum(1 for k in range(len(bars)) if et(f"2026-11-17T09:{30 + 5 * k:02d}") + pd.Timedelta(minutes=5)
                <= vcal.to_et(now))
        df = frame(bars[:max(n, 1)])
        return {"daily": {"NVDA": daily()}, "intraday": {"NVDA": df},
                "quotes": {"NVDA": {"price": float(df["close"].iloc[-1]), "quote_ts": now.timestamp(),
                                    "market_cap": 3e12}}, "sources": {"real": 1, "synthetic": 0}}
    monkeypatch.setattr(cycle, "load_market", fake_market)
    monkeypatch.setattr(cycle, "compute_regime", lambda *a: "FULL")
    monkeypatch.setattr(cycle.U, "stock_codes", lambda u: ["NVDA"])
    r = cycle.run_phase(args_for("preclear", "2026-11-17T09:36:00-05:00", tmp_path, label="TEST", pinned=True))
    assert r["action"] in ("PRECLEARED", "BLOCKED_BY_GATE") and r["preclear"]["intents"][0]["id"] == "1117-orb-NVDA"
    path = vp.path_for(tmp_path, "2026-11-17")
    doc = vp.load(path)
    for by in vp.REVIEWERS:
        vp.review(doc, "1117-orb-NVDA", by, "CLEAR",
                  output=RED_KEEP if by == "red_team" else analyst_out(score=2 if by == "chart_analyst" else 1))
    vp.save(path, doc)
    r2 = cycle.run_phase(args_for("orb", "2026-11-17T09:51:00-05:00", tmp_path, label="TEST", pinned=True))
    assert r2["n_proposals"] == 1 and r2["preclear"]["counts"] == {vp.TRIGGERED: 1}   # 09:45-09:50 bar closed
    r3 = cycle.run_phase(args_for("stops", "2026-11-17T09:56:00-05:00", tmp_path, label="TEST", pinned=True))
    assert r3["n_proposals"] == 0 and r3["preclear"]["counts"] == {vp.TRIGGERED: 1}   # one hand-off per intent
    rows = ledger.read(date="2026-11-17")
    assert any(x["action"] == "PRECLEAR_TRIGGERED" for x in rows)
    assert cycle._fanouts_used("2026-11-17") == 0           # dry-run / disabled: nothing sendable, nothing counted


def test_preclear_with_unpinned_account_arms_vetoed_and_shadows_would_trigger(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    shadows = []
    monkeypatch.setattr(cycle.shadow, "shadow_append", lambda rec, **k: shadows.append(rec))
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    monkeypatch.setattr(cycle, "load_market", lambda syms, pol, now=None, **kw: {
        "daily": {"NVDA": daily()}, "intraday": {"NVDA": frame(bars if now.minute > 50 else bars[:1])},
        "quotes": {}, "sources": {"real": 1, "synthetic": 0}})
    monkeypatch.setattr(cycle, "compute_regime", lambda *a: "FULL")
    monkeypatch.setattr(cycle.U, "stock_codes", lambda u: ["NVDA"])
    cycle.run_phase(args_for("preclear", "2026-11-17T09:36:00-05:00", tmp_path))
    r = cycle.run_phase(args_for("stops", "2026-11-17T09:51:00-05:00", tmp_path))
    it = vp.load(vp.path_for(tmp_path, "2026-11-17"))["intents"][0]
    assert it["status"] == vp.VETOED and "R1" in it["reason"] and it["would_trigger"] is True
    assert r["n_proposals"] == 0 and shadows[-1]["proposal_id"] == "preclear:1117-orb-NVDA"


def test_top_n_applies_among_breakouts_not_at_arming(policy):
    pol = copy.deepcopy(policy)
    pol["sleeves"]["A"]["top_n"] = 1
    pol["preclear"] = {"require_review": False}
    bars_hi = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
               (101.2, 101.3, 100.9, 101.0, 900)]                      # highest RVOL, no breakout
    bars_lo = [(100.0, 101.0, 99.9, 100.9, 2000.0)] + bars_hi[1:3] + [(101.2, 102.0, 101.1, 101.9, 900)]
    m36 = market({"NVDA": frame(bars_hi[:1]), "AMD": frame(bars_lo[:1])}, et("2026-11-17T09:36"))
    props = vp.candidates(m36, pol)
    assert [p["symbol"] for p in props] == ["US.NVDA", "US.AMD"]       # both armed despite top_n 1
    v = [{"proposal_id": p["proposal_id"], "verdict": "APPROVE", "adjusted_qty": p["qty"]} for p in props]
    doc = {"intents": vp.arm(props, v, "2026-11-17", et("2026-11-17T09:36"), pol)}
    m51 = market({"NVDA": frame(bars_hi), "AMD": frame(bars_lo)}, et("2026-11-17T09:51"))
    got, _ = vp.step(doc, m51, pol, et("2026-11-17T09:51"), m51["state"])
    assert [p["symbol"] for p in got] == ["US.AMD"]


def test_top_n_cut_among_simultaneous_breakouts(policy):
    pol = copy.deepcopy(policy)
    pol["sleeves"]["A"]["top_n"] = 1
    pol["preclear"] = {"require_review": False}
    up = [(100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800), (101.2, 102.0, 101.1, 101.9, 900)]
    a, b = [BULL_FIRST] + up, [(100.0, 101.0, 99.9, 100.9, 2000.0)] + up
    m36 = market({"NVDA": frame(a[:1]), "AMD": frame(b[:1])}, et("2026-11-17T09:36"))
    props = vp.candidates(m36, pol)
    v = [{"proposal_id": p["proposal_id"], "verdict": "APPROVE", "adjusted_qty": p["qty"]} for p in props]
    doc = {"intents": vp.arm(props, v, "2026-11-17", et("2026-11-17T09:36"), pol)}
    m51 = market({"NVDA": frame(a), "AMD": frame(b)}, et("2026-11-17T09:51"))
    got, ev = vp.step(doc, m51, pol, et("2026-11-17T09:51"), m51["state"])
    assert [p["symbol"] for p in got] == ["US.NVDA"]
    amd = next(i for i in doc["intents"] if i["symbol"] == "AMD")
    assert amd["handed"] is False and amd["reason"].startswith("top_n")


@pytest.mark.parametrize("block", ["red", "chart"])
def test_agent_veto_replay_is_observation_only_and_keeps_downsizes(policy, block):
    bars = [BULL_FIRST, (100.9, 101.2, 100.5, 101.1, 900), (101.1, 101.3, 100.8, 101.2, 800),
            (101.2, 102.0, 101.1, 101.9, 900)]
    doc, _ = armed_doc(policy, clear=False)
    vp.review(doc, "1117-orb-NVDA", "chart_analyst", "CLEAR", output=analyst_out(score=1 if block == "chart" else 2))
    vp.review(doc, "1117-orb-NVDA", "flow_analyst", "DOWNSIZE", qty=2, output=analyst_out(score=1))
    flags = {k: 0.0 for k in ("earnings_within_2d", "extended", "crowded", "adverse_flow", "sector_weak", "stale_catalyst")}
    red = {"decision": "VETO" if block == "red" else "KEEP", "reasons": ["dated evidence"],
           "red_flags": {**flags, "flag": False}}
    vp.review(doc, "1117-orb-NVDA", "red_team", "VETO" if block == "red" else "CLEAR", output=red)
    before = copy.deepcopy(doc)
    m = market({"NVDA": frame(bars)}, et("2026-11-17T09:51"))
    got = vp.agent_veto_candidates(doc, m, policy, et("2026-11-17T09:51"), m["state"])
    assert len(got) == 1 and 0 < got[0]["qty"] <= 2
    assert doc == before
    no_break = market({"NVDA": frame(bars[:3] + [(101.2, 101.3, 100.9, 101.0, 900)])}, et("2026-11-17T09:51"))
    assert vp.agent_veto_candidates(doc, no_break, policy, et("2026-11-17T09:51"), no_break["state"]) == []
    for field, value in (("gate_qty", 0), ("synthetic_data", True), ("label", "SHADOW")):
        invalid = copy.deepcopy(doc)
        invalid["intents"][0][field] = value
        assert vp.agent_veto_candidates(invalid, m, policy, et("2026-11-17T09:51"), m["state"]) == []
    doc["intents"][0]["review"]["red_team"]["red_flags"]["flag"] = True
    assert vp.agent_veto_candidates(doc, m, policy, et("2026-11-17T09:51"), m["state"]) == []


def test_preclear_compatibility_rejects_synthetic_wrong_account_and_mode():
    doc = {"et_date": "2026-11-18", "account_id": "5830147", "mode": "competition",
           "synthetic_data": False, "label": None}
    assert vp.compatible(doc, "2026-11-18", "5830147")
    assert not vp.compatible({**doc, "synthetic_data": True}, "2026-11-18", "5830147")
    assert not vp.compatible(doc, "2026-11-18", "5297175")
    assert not vp.compatible(doc, "2026-11-18", "5830147", rehearsal=True)
    shadow = {**doc, "account_id": "SHADOW_PLACEHOLDER", "synthetic_data": True, "label": "SHADOW",
              "mode": "competition"}
    assert vp.compatible(shadow, "2026-11-18", "SHADOW_PLACEHOLDER", label="SHADOW")


def test_preclear_incompatibility_reasons_separate_identity_from_data_quality():
    doc = {"et_date": "2026-11-18", "account_id": "5830147", "mode": "competition",
           "synthetic_data": False, "label": None}
    assert vp.incompatibility(doc, "2026-11-18", "5830147") is None
    assert vp.incompatibility(None, "2026-11-18", "5830147") == "missing"
    assert vp.incompatibility(doc, "2026-11-19", "5830147") == "date"
    assert vp.incompatibility(doc, "2026-11-18", "5297175") == "account"
    assert vp.incompatibility({**doc, "synthetic_data": True}, "2026-11-18", "5830147") == "synthetic"
    assert vp.incompatibility(doc, "2026-11-18", "5830147", rehearsal=True) == "mode"
    assert vp.incompatibility(doc, "2026-11-18", "5830147", label="REPLAY") == "label"
    for bad in ({**doc, "synthetic_data": True}, {**doc, "account_id": "5297175"},
                {**doc, "mode": "rehearsal"}, {**doc, "et_date": "2026-11-19"}):
        assert vp.compatible(bad, "2026-11-18", "5830147") == (vp.incompatibility(bad, "2026-11-18", "5830147") is None)
