"""What-if wrapper for the dashboard sandbox: stdin JSON -> risk_gate verdict on stdout. No files, no broker."""
import copy
import json
import sys

import risk_gate as rg

SANDBOX_ACCOUNT = "SANDBOX"


def run(req: dict) -> dict:
    proposal, state = dict(req.get("proposal") or {}), dict(req.get("state") or {})
    policy = rg.load_policy()
    as_if = bool(req.get("as_if_enabled"))
    if as_if:
        policy = copy.deepcopy(policy)
        policy["trading_enabled"] = True
        policy["accounts"]["competition_id"] = SANDBOX_ACCOUNT
        proposal["account_id"] = state["account_id"] = SANDBOX_ACCOUNT
    verdict = rg.evaluate(proposal, state, policy)
    return {"sandbox": True, "as_if_enabled": as_if, "policy_version": policy.get("version"), "verdict": verdict}


if __name__ == "__main__":
    try:
        print(json.dumps(run(json.loads(sys.stdin.read() or "{}")), separators=(",", ":")))
    except Exception as e:  # malformed what-if input is reported, not raised
        print(json.dumps({"sandbox": True, "error": f"{type(e).__name__}: {e}"}))
