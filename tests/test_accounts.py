import argparse
import json

import pytest
import yaml

import cycle
import risk_gate
from veto import ledger
from test_risk_gate import base_proposal, base_state

NEW = "Moomoo X Qoder AI Paper Trading Agent Challenge"
OLD = "Qoder AI Trading Agent Challenge Paper Trading Account"
GLOBAL = "The 3rd Global Paper Trading Competition"
PRACTICE = {"account_id": "5297175", "account_title": "US Margin Account [Paper Trading]", "market_id": 100}


def acct(aid, title, market_id=100):
    return {"account_id": aid, "account_title": title, "account_type": 1, "market_id": market_id}


def policy():
    return risk_gate.load_policy()


def competition_policy(cid="COMP123"):
    p = policy()
    p["accounts"]["competition_id"] = cid
    p["trading_enabled"] = True
    return p


@pytest.mark.parametrize("title", [NEW, OLD, NEW.upper(), "moomoo x qoder ai paper trading agent challenge"])
def test_old_and_new_titles_match_case_insensitively(title):
    r = risk_gate.discover_competition([PRACTICE, acct("9001", title)], policy())
    assert r["status"] == "FOUND" and r["competition_id"] == "9001"


def test_global_competition_title_is_excluded_never_matched():
    r = risk_gate.discover_competition([PRACTICE, acct("7777", GLOBAL)], policy())
    assert r["status"] == "PENDING_DISCOVERY" and r["competition_id"] == "PENDING_DISCOVERY"
    assert [e["account_id"] for e in r["excluded"]] == ["7777"]


def test_exclusion_wins_even_if_title_also_says_qoder_challenge():
    r = risk_gate.discover_competition([acct("7778", "Qoder Challenge - " + GLOBAL)], policy())
    assert r["status"] == "PENDING_DISCOVERY" and r["excluded"]


def test_zero_matches_stays_pending():
    live_list = [acct("5297168", "KR Margin Account [Paper Trading]", 102), PRACTICE,
                 acct("5297172", "US Futures Paper Trading", 11)]
    r = risk_gate.discover_competition(live_list, policy())
    assert r["status"] == "PENDING_DISCOVERY" and r["matches"] == []


def test_two_matches_is_ambiguous_and_stays_pending():
    r = risk_gate.discover_competition([acct("9001", NEW), acct("9002", OLD)], policy())
    assert r["status"] == "AMBIGUOUS" and r["competition_id"] == "PENDING_DISCOVERY"
    assert len(r["matches"]) == 2


def test_non_us_match_and_practice_collision_do_not_count():
    assert risk_gate.discover_competition([acct("9003", NEW, market_id=1)], policy())["status"] == "PENDING_DISCOVERY"
    clash = risk_gate.discover_competition([acct("5297175", NEW)], policy())
    assert clash["status"] == "CONFLICT_PRACTICE" and clash["competition_id"] == "PENDING_DISCOVERY"


def test_gate_vetoes_everything_while_pending():
    p = competition_policy("PENDING_DISCOVERY")
    v = risk_gate.evaluate(base_proposal(), base_state(), p)
    assert v["may_send"] is False and not v["rules"][0]["passed"]


def test_gate_vetoes_pinned_excluded_account_id():
    p = competition_policy("7777")
    p["accounts"]["excluded"][0]["account_id"] = "7777"
    state, prop = base_state(), base_proposal()
    state["account_id"] = prop["account_id"] = "7777"
    v = risk_gate.evaluate(prop, state, p)
    assert v["may_send"] is False and "excluded" in v["rules"][0]["reason"]


@pytest.mark.parametrize("title,ok", [(NEW, True), (OLD, True), (GLOBAL, False),
                                      ("US Margin Account [Paper Trading]", False)])
def test_gate_checks_account_title_when_present(title, ok):
    state = base_state()
    state["account_title"] = title
    v = risk_gate.evaluate(base_proposal(), state, competition_policy())
    assert v["rules"][0]["passed"] is ok
    if not ok:
        assert v["may_send"] is False


def test_discover_cli_accepts_raw_envelope(tmp_path, capsys):
    f = tmp_path / "accounts.json"
    f.write_text(json.dumps({"ret_code": 0, "data": {"accounts": [PRACTICE, acct("9001", NEW)]}}))
    assert risk_gate.main(["--discover-accounts", str(f)]) == 0
    assert json.loads(capsys.readouterr().out)["competition_id"] == "9001"


@pytest.mark.parametrize("accounts,status", [(None, "NOT_CHECKED"), ([PRACTICE], "PENDING_DISCOVERY"),
                                             ([PRACTICE, acct("9001", NEW)], "FOUND")])
def test_premarket_reports_accounts_preflight(tmp_path, monkeypatch, accounts, status):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    policy = yaml.safe_load((cycle.ROOT / "config" / "policy.yaml").read_text())
    policy["accounts"]["competition_id"] = "PENDING_DISCOVERY"
    policy_path = tmp_path / "policy.yaml"
    policy_path.write_text(yaml.safe_dump(policy))
    path = None
    if accounts is not None:
        path = tmp_path / "accounts.json"
        path.write_text(json.dumps({"data": {"accounts": accounts}}))
    args = argparse.Namespace(phase="premarket", now="2026-11-28T08:00:00-05:00", offline=True, dry_run=True,
                              account_state=str(cycle.ROOT / "state" / "account.json"),
                              policy=str(policy_path), moomoo_dir=None,
                              reporting=None, day1_end=False, accounts=str(path) if path else None)
    out = cycle.run_phase(args)
    assert out["accounts_preflight"]["status"] == status
    assert out["accounts_preflight"]["competition_account_exists"] is (status == "FOUND")
    saved = json.loads((tmp_path / "state" / "accounts_discovery.json").read_text())
    assert saved["status"] == status
    assert out["account_pinned"] is False   # this test forces an unpinned temp policy
