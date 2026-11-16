"""Replay one past session through preclear (09:36) -> orb (09:46) -> stops checks (09:51..10:16).

Real bars only (yfinance cache / network; no synthetic fallback accepted). All writes are redirected to
--out (ledger ROOT, preclear doc, order ledger); dry run, nothing is sent. Two variants:
  as_configured  : live policy + state/account.json (competition account PENDING -> R1 fail-closed)
  gate_pinned    : placeholder account pinned and require_review off (no LLM in a replay), to exercise
                   the trigger -> gate path. Labelled REPLAY; not a result of any review.
"""
from __future__ import annotations
import argparse
import copy
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cycle  # noqa: E402
import risk_gate  # noqa: E402
from veto import ledger, preclear as vpre  # noqa: E402

_build_state = cycle.build_state


def _replay_build_state(*a, **k):
    """In-process only: a replay date may precede the competition window; dry run, nothing is sent."""
    state, cs = _build_state(*a, **k)
    cs["outside_window"] = state["outside_window"] = False
    return state, cs


TIMES = ["09:36", "09:46", "09:51", "09:56", "10:01", "10:06", "10:11", "10:16"]


def run_variant(name, date, out, policy_file, account_file):
    vdir = out / name
    vdir.mkdir(parents=True, exist_ok=True)
    ledger.ROOT = vdir
    steps = []
    for t in TIMES:
        phase = "preclear" if t == "09:36" else "orb" if t == "09:46" else "stops"
        ns = argparse.Namespace(phase=phase, now=f"{date}T{t}:00-05:00", offline=False, dry_run=True,
                                account_state=str(account_file), policy=str(policy_file), moomoo_dir=None,
                                reporting=None, day1_end=False, orders=str(vdir / "orders.json"), label="REPLAY")
        assert ns.dry_run
        r = cycle.run_phase(ns)
        steps.append({"now_et": t, "phase": phase, "action": r.get("action"), "synthetic_data": r.get("synthetic_data"),
                      "n_proposals": r.get("n_proposals"), "verdicts": [
                          {k: v.get(k) for k in ("symbol", "side", "verdict", "adjusted_qty", "may_send",
                                                 "no_send_reason", "failed_rules", "precleared", "conditional")}
                          for v in r.get("verdicts", [])],
                      "preclear": r.get("preclear")})
    doc = vpre.load(vpre.path_for(vdir, date))
    return {"variant": name, "steps": steps, "final": vpre.summary(doc), "doc_path": str(vpre.path_for(vdir, date))}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cycle.build_state = _replay_build_state
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    acct_src = cycle.ROOT / "state" / "account.json"
    res = [run_variant("as_configured", a.date, out, cycle.ROOT / "config" / "policy.yaml", acct_src)]
    pol = copy.deepcopy(risk_gate.load_policy())
    pol["accounts"]["competition_id"] = "REPLAY_PLACEHOLDER"
    pol.setdefault("preclear", {})["require_review"] = False
    (out / "gate_pinned_policy.yaml").write_text(yaml.safe_dump(pol))
    acct = json.loads(acct_src.read_text()) if acct_src.exists() else {}
    acct["account_id"] = "REPLAY_PLACEHOLDER"
    (out / "gate_pinned_account.json").write_text(json.dumps(acct))
    res.append(run_variant("gate_pinned", a.date, out, out / "gate_pinned_policy.yaml", out / "gate_pinned_account.json"))
    (out / "replay.json").write_text(json.dumps({"date": a.date, "label": "REPLAY", "variants": res}, indent=1, default=str))
    for r in res:
        print(json.dumps({"variant": r["variant"], "final": r["final"],
                          "synthetic": any(s["synthetic_data"] for s in r["steps"]),
                          "actions": [(s["now_et"], s["phase"], s["action"], s["n_proposals"]) for s in r["steps"]]},
                         separators=(",", ":"), default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
