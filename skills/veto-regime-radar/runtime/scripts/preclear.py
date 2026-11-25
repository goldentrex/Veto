"""Record chart-analyst / flow-analyst / red-team verdicts on today's pre-cleared ORB intents.

  python scripts/preclear.py show [--date YYYY-MM-DD]
  python scripts/preclear.py review --id 1117-orb-NVDA --by chart_analyst \
      --session-id <QCA session id> --event-id <original reviewer event id>
  Code fetches the authenticated original response, selects its native row and derives verdict/size.
  Malformed first responses lock the intent. No coordinator-supplied response text is accepted.

  python scripts/preclear.py challenge --id 1117-orb-NVDA --output '<challenger JSON>' --note "..."
  Logs the red-team challenger's verdict on the same intent to runs/<date>/challenger.jsonl
  (D4: logged and scored only, never affects a decision).
"""
from __future__ import annotations
import argparse
import json
import re
import sys
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

import yaml
import notify

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veto import calendar as vcal, ledger, preclear as vpre, tournament as vt  # noqa: E402


def fetch_reviewer_events(session_id, event_ids, armed_ts):
    import qca_api
    if not isinstance(session_id, str) or not re.fullmatch(r"sess_[A-Za-z0-9]+", session_id) or any(
            not isinstance(eid, str) or not re.fullmatch(r"evt_[A-Za-z0-9]+", eid) for eid in event_ids):
        raise ValueError("invalid reviewer session/event id")
    found, after, history = {}, None, []
    for _ in range(60):
        query = "?limit=100&order=asc" + (f"&after_id={after}" if after else "")
        try:
            status, body = qca_api.read_reviewer_events(f"/api/v1/forward/sessions/{session_id}/events{query}", timeout=15)
        except (OSError, SystemExit, urllib.error.URLError):
            raise ValueError("authenticated reviewer event feed unavailable: HOLD") from None
        if status != 200:
            raise ValueError(f"reviewer event feed HTTP {status}: HOLD")
        if not isinstance(body, dict):
            raise ValueError("reviewer event feed malformed: HOLD")
        page = body.get("data", [])
        if not isinstance(page, list) or any(not isinstance(e, dict) or not isinstance(e.get("id"), str)
                                             for e in page):
            raise ValueError("reviewer event feed malformed: HOLD")
        history.extend(page)
        found.update({e["id"]: e for e in page if e.get("id") in event_ids})
        if set(found) == set(event_ids):
            for event in found.values():
                thread = event.get("from_session_thread_id")
                if not isinstance(thread, str) or not thread:
                    continue
                for earlier in history:
                    if earlier["id"] == event["id"]:
                        break
                    if (earlier.get("type") == "agent.thread_message_received" and
                            earlier.get("session_id") == session_id and
                            earlier.get("from_template_name") == event.get("from_template_name") and
                            earlier.get("from_session_thread_id") == thread):
                        stamp = earlier.get("processed_at")
                        try:
                            received = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                            if received.tzinfo is None:
                                raise ValueError("timestamp must include timezone")
                        except (AttributeError, TypeError, ValueError):
                            raise ValueError("original reviewer event timestamp malformed: HOLD") from None
                        if received.timestamp() >= armed_ts:
                            raise ValueError("earlier original reviewer response exists; replacement HOLD")
            return found
        if body.get("has_more") is False:
            break
        cursor = body.get("next_after_id")
        if (body.get("has_more") is not True or not isinstance(cursor, str) or
                not re.fullmatch(r"evt_[A-Za-z0-9]+", cursor) or cursor == after):
            raise ValueError("reviewer event pagination malformed: HOLD")
        after = cursor
    raise ValueError("original reviewer event not found: HOLD")


def event_response(event, session_id, source_template, armed_ts, et_date):
    if (not isinstance(event, dict) or event.get("type") != "agent.thread_message_received" or
            event.get("session_id") != session_id or event.get("from_template_name") != source_template or
            not isinstance(event.get("from_session_thread_id"), str) or not event["from_session_thread_id"] or
            not isinstance(event.get("id"), str)):
        raise ValueError("event is not a response from the delegated champion template")
    try:
        stamp = event["processed_at"]
        if not isinstance(stamp, str):
            raise ValueError("timestamp must be text")
        received = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if received.tzinfo is None:
            raise ValueError("timestamp must include timezone")
    except (KeyError, TypeError, ValueError):
        raise ValueError("review event timestamp missing or malformed") from None
    if (received.timestamp() < armed_ts or received > datetime.now(timezone.utc) or
            vcal.to_et(received).date().isoformat() != et_date):
        raise ValueError("review event is older than intent or outside its session date")
    content = event.get("content")
    if not isinstance(content, list) or not content or any(
            not isinstance(block, dict) or block.get("type") != "text" or not isinstance(block.get("text"), str)
            for block in content):
        raise ValueError("review event text missing or malformed")
    response = "".join(block["text"] for block in content)
    proof = {"session_id": session_id, "event_id": event["id"], "processed_at": event["processed_at"],
             "thread_id": event["from_session_thread_id"]}
    return response, proof


def verify_review_events(intent, et_date):
    requests = {}
    for role in vpre.REVIEWERS:
        stored = (intent.get("review") or {}).get(role) or {}
        receipt = stored.get("receipt") or {}
        proof = receipt.get("source_event") or {}
        if not isinstance(proof, dict) or not isinstance(proof.get("session_id"), str) or not isinstance(
                proof.get("event_id"), str) or not proof["session_id"] or not proof["event_id"]:
            raise ValueError(f"{role} authenticated original reviewer event missing")
        requests.setdefault(proof["session_id"], []).append((role, receipt, proof))
    for sid, items in requests.items():
        events = fetch_reviewer_events(sid, [proof["event_id"] for _, _, proof in items], intent["armed_ts"])
        for role, receipt, proof in items:
            response, verified = event_response(events[proof["event_id"]], sid,
                                                "veto-" + role.replace("_", "-"), intent["armed_ts"], et_date)
            if response != receipt["response"] or verified != proof:
                raise ValueError(f"{role} receipt differs from authenticated original reviewer event")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["show", "review", "challenge"])
    ap.add_argument("--date", help="ET date (default today ET)")
    ap.add_argument("--file", help="explicit preclear doc path")
    ap.add_argument("--id")
    ap.add_argument("--by", choices=list(vpre.REVIEWERS))
    ap.add_argument("--role", default="red_team", choices=list(vt.ROLE_KEY))
    ap.add_argument("--verdict", choices=["CLEAR", "DOWNSIZE", "VETO"])
    ap.add_argument("--qty", type=int)
    ap.add_argument("--output", help="reviewer's fixed-contract JSON (inline or @file)")
    ap.add_argument("--response", help="untouched delegated reviewer JSON text (inline or @file)")
    ap.add_argument("--source-template", help="actual delegated template, not a role claimed in JSON")
    ap.add_argument("--session-id", help="QCA session containing the original reviewer event")
    ap.add_argument("--event-id", help="original agent.thread_message_received event id")
    ap.add_argument("--note", default="")
    a = ap.parse_args(argv)
    d = a.date or vcal.to_et(datetime.now(vcal.ET)).date().isoformat()
    path = Path(a.file) if a.file else vpre.path_for(ledger.ROOT, d)
    doc = vpre.load(path)
    if not doc:
        print(json.dumps({"error": "no preclear doc", "path": str(path)}))
        return 2
    if a.cmd == "challenge":
        if not (a.id and a.output):
            ap.error("challenge needs --id --output")
        if not any(it["id"] == a.id for it in doc.get("intents", [])):
            print(json.dumps({"error": "unknown intent id", "id": a.id}))
            return 2
        raw = Path(a.output[1:]).read_text() if a.output.startswith("@") else a.output
        pol = yaml.safe_load((ledger.ROOT / "config" / "policy.yaml").read_text())
        challenger = ((pol.get("tournament") or {}).get("challengers") or {}).get(a.role)
        if not challenger:
            print(json.dumps({"error": "no challenger configured for role", "role": a.role}))
            return 2
        try:
            row = vt.log(ledger.ROOT / "runs", d, a.id, a.role, challenger, json.loads(raw), a.note,
                         account_id=doc.get("account_id"), label=doc.get("label"))
        except ValueError as e:
            print(json.dumps({"error": str(e), "id": a.id}))
            return 2
        ledger.append(ledger.decision("preclear", "PRECLEAR_CHALLENGE", reason=a.note[:200],
                                      extra={"id": a.id, "role": a.role, "challenger": challenger,
                                             "decision_effect": False, "label": doc.get("label")}),
                      date=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
        print(json.dumps({"logged": row, "summary": vpre.summary(doc)}, separators=(",", ":")))
        return 0
    if a.cmd == "review":
        if not (a.id and a.by and a.session_id and a.event_id):
            ap.error("review needs --id --by --session-id --event-id")
        if a.response or a.output or a.verdict or a.qty is not None:
            ap.error("review accepts authenticated event ids only; no coordinator-authored response, verdict or quantity")
        if not any(it["id"] == a.id for it in doc.get("intents", [])):
            print(json.dumps({"error": "unknown intent id", "id": a.id, "action": "HOLD"}))
            return 2
        try:
            it = next(it for it in doc["intents"] if it["id"] == a.id)
            source_template = "veto-" + a.by.replace("_", "-")
            if a.source_template and a.source_template != source_template:
                raise ValueError("claimed template differs from champion role")
            events = fetch_reviewer_events(a.session_id, [a.event_id], it["armed_ts"])
            raw, proof = event_response(events[a.event_id], a.session_id, source_template,
                                        it["armed_ts"], doc["et_date"])
            it = vpre.record_response(doc, a.id, a.by, source_template, raw, a.note, source_event=proof)
        except (ValueError, OSError) as error:
            vpre.save(path, doc)
            notify.exception("REVIEW_CONFLICT", phase="preclear", proposal_id=a.id,
                             reason=str(error), severity="high", date=d)
            print(json.dumps({"error": str(error), "id": a.id, "action": "HOLD"}))
            return 2
        vpre.save(path, doc)
        ledger.append(ledger.decision("preclear", "PRECLEAR_REVIEW", reason=a.note[:200],
                                      extra={"id": a.id, "by": a.by, "verdict": it["review"][a.by]["verdict"], "qty": it["qty"],
                                             "response_sha256": it["review"][a.by]["receipt"]["sha256"],
                                             "source_template": source_template, "source_event": proof,
                                             "status": it["status"], "label": doc.get("label")}),
                      date=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    print(json.dumps(vpre.summary(doc), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
