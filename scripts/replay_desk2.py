#!/usr/bin/env python3.11
"""D7: one full past session replayed through the desk-v2 committee, end to end, dry run.

  python3.11 scripts/replay_desk2.py --date 2026-11-13 --out runs/2026-11-13/desk2

Phases: premarket 08:30 -> preclear 09:36 -> stand-in reviews + challenger logging -> orb 09:51 ->
stops 09:56..10:16 -> flatten 15:50 -> postmortem 16:10 (scorecards + lessons + tournament hooks).
Real bars only (cache/network; no synthetic fallback). Reviewer outputs are DETERMINISTIC STAND-INS
labelled REPLAY — they exercise the committee branches (PROCEED / PROCEED_HALF / HOLD) and are not
results of any LLM review. Nothing is sent: dry_run + trading_enabled false + placeholder account.
After the replay it rebuilds the live scorecards (REPLAY backfill) and appends one labelled lesson
to state/lessons.md citing the replay ledger, proving the release-path persistence locally.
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
from veto import ledger, lessons as vlessons, preclear as vpre, scorecard as vscore, tournament as vt  # noqa: E402

_build_state = cycle.build_state


def _replay_build_state(*a, **k):
    state, cs = _build_state(*a, **k)
    cs["outside_window"] = state["outside_window"] = False
    return state, cs


TIMES = [("premarket", "08:30"), ("preclear", "09:36"), ("orb", "09:51"),
         ("stops", "09:56"), ("stops", "10:01"), ("stops", "10:06"), ("stops", "10:11"),
         ("stops", "10:16"), ("flatten", "15:50"), ("postmortem", "16:10")]


def analyst_out(date, score, direction, why):
    return {"score": score, "direction": direction,
            "evidence": [{"date": date, "item": f"REPLAY stand-in: {why} ({i})"} for i in range(3)],
            "invalidation": "REPLAY stand-in: range break against the entry", "confidence": 0.6}


def red_out(decision, why):
    return {"decision": decision, "reasons": [f"REPLAY stand-in: {why}"]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cycle.build_state = _replay_build_state
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ledger.ROOT = out
    # fresh sandbox: drop only this replay's own artifacts so reruns are reproducible
    for f in (out / "state" / "preclear" / f"{a.date}.json", out / "orders.json", out / "replay.json"):
        f.unlink(missing_ok=True)
    if (out / "runs").exists():
        import shutil
        shutil.rmtree(out / "runs")

    pol = copy.deepcopy(risk_gate.load_policy(session_pnls=[1.0, 1.0]))
    pol["accounts"]["competition_id"] = "REPLAY_PLACEHOLDER"
    pol["trading_enabled"] = False
    assert pol["preclear"]["require_review"] is not False
    (out / "policy.yaml").write_text(yaml.safe_dump(pol))
    acct = json.loads((cycle.ROOT / "state" / "account.json").read_text())
    acct["account_id"] = "REPLAY_PLACEHOLDER"
    (out / "account.json").write_text(json.dumps(acct))

    steps, reviews, challenger_rows = [], [], []
    for phase, t in TIMES:
        if phase == "orb":
            doc = vpre.load(vpre.path_for(out, a.date))
            cap = doc.get("review_cap")
            n_reviewed = 0
            for i, it in enumerate(doc.get("intents", [])):
                if it["status"] != vpre.ARMED:
                    continue
                if cap is not None and n_reviewed >= int(cap):
                    break  # fan-out cap: highest-RVOL intents first, the rest stay unreviewed
                n_reviewed += 1
                kind = i % 3
                chart = analyst_out(a.date, 2, "agree", "chart review")
                flow = analyst_out(a.date, 0 if kind == 1 else 1,
                                   "no view" if kind == 1 else "agree", "flow review")
                red = red_out("VETO" if kind == 2 else "KEEP", "red review")
                for by, verdict, output in (("chart_analyst", "CLEAR", chart),
                                            ("flow_analyst", "CLEAR", flow),
                                            ("red_team", "VETO" if kind == 2 else "CLEAR", red)):
                    vpre.review(doc, it["id"], by, verdict, note="REPLAY stand-in, not an LLM review",
                                output=output)
                    reviews.append({"id": it["id"], "by": by, "verdict": verdict, "stand_in": True})
                vpre.save(vpre.path_for(out, a.date), doc)
                challenger_rows.append(vt.log(out / "runs", a.date, it["id"], "red_team",
                                              "veto-red-team-challenger",
                                              red_out("KEEP" if kind == 2 else "VETO", "challenger stand-in"),
                                              note="REPLAY stand-in, logged only"))
        ns = argparse.Namespace(phase=phase, now=f"{a.date}T{t}:00-05:00", offline=False, dry_run=True,
                                account_state=str(out / "account.json"), policy=str(out / "policy.yaml"),
                                moomoo_dir=None, reporting=None, day1_end=False,
                                orders=str(out / "orders.json"), label="REPLAY", accounts=None,
                                broker=None, flatten_scope="intraday", quotes=None, preclear_file=None,
                                rehearsal=False, probe=None)
        assert ns.dry_run
        r = cycle.run_phase(ns)
        steps.append({"now_et": t, "phase": phase, "action": r.get("action"),
                      "n_proposals": r.get("n_proposals"),
                      "synthetic_data": r.get("synthetic_data"),
                      "verdicts": [{k: v.get(k) for k in ("symbol", "side", "verdict", "adjusted_qty",
                                                          "may_send", "no_send_reason", "failed_rules",
                                                          "precleared", "conditional")}
                                   for v in r.get("verdicts", [])],
                      "preclear": r.get("preclear"),
                      **{k: r[k] for k in ("scorecards", "lessons", "tournament") if k in r}})
    doc = vpre.load(vpre.path_for(out, a.date))
    result = {"date": a.date, "label": "REPLAY", "stand_in_reviews": True,
              "note": "Deterministic labelled stand-in reviewer outputs exercise the committee; "
                      "not LLM judgments and not strategy results. Dry run; nothing sent.",
              "variants": [{"variant": "committee", "steps": steps, "final": vpre.summary(doc)}],
              "reviews": reviews, "challenger_rows": challenger_rows}
    (out / "replay.json").write_text(json.dumps(result, indent=1, default=str))

    # live scorecard rebuild: REPLAY gate flags backfill from */desk2/replay.json (labelled)
    card = vscore.build(allow_network=False)
    (cycle.ROOT / "state" / "scorecards.json").write_text(json.dumps(card, indent=1, default=str) + "\n")

    # one labelled lesson in the real state/lessons.md, tied to the replay ledger (release path)
    held = [r["id"] for r in reviews if r["by"] == "red_team" and r["verdict"] == "VETO"]
    lp = cycle.ROOT / "state" / "lessons.md"
    lessons = vlessons.parse(lp.read_text())
    text = (f"REPLAY {a.date}: red-team VETO at review kept {held[0] if held else 'the vetoed intent'} "
            "out before trigger; keep requiring all three stored reviews before any entry")
    lessons, added = vlessons.add(lessons, a.date, "desk", text, f"{a.out}/replay.json")
    if added:
        lp.write_text(vlessons.render(lessons))

    print(json.dumps({"date": a.date, "label": "REPLAY", "phases": [(s["phase"], s["now_et"], s["action"]) for s in steps],
                      "reviews": len(reviews), "challenger_logged": len(challenger_rows),
                      "final": vpre.summary(doc),
                      "postmortem": {k: steps[-1].get(k) for k in ("scorecards", "lessons", "tournament")},
                      "live_gate_backfill_n": card["gate"]["backfill_n"],
                      "lesson_added": added, "synthetic_bars": any(s["synthetic_data"] for s in steps)},
                     indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())