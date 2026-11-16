"""sandbox_gate: what-if wrapper never relaxes the real policy unless asked, and never writes files."""
import sandbox_gate as sg
from test_risk_gate import base_proposal, base_state


def test_default_uses_real_policy_and_fails_closed():
    out = sg.run({"proposal": base_proposal(), "state": base_state()})
    assert out["sandbox"] is True and out["as_if_enabled"] is False
    assert out["verdict"]["may_send"] is False


def test_as_if_enabled_is_labelled_and_evaluates_rules():
    out = sg.run({"proposal": base_proposal(), "state": base_state(), "as_if_enabled": True})
    assert out["as_if_enabled"] is True
    assert out["verdict"]["may_send"] is True
    stale = base_state() | {"now_ts": 5000.0}
    assert sg.run({"proposal": base_proposal(), "state": stale, "as_if_enabled": True})["verdict"]["may_send"] is False
