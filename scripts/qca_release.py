#!/usr/bin/env python3
"""One release script for the VETO cloud desk. Dry-run by default; the user runs --apply.

  python3.11 scripts/qca_release.py            # dry-run: print the exact diff it would apply
  python3.11 scripts/qca_release.py --verify   # read-only: compare cloud state with the released content
  python3.11 scripts/qca_release.py --apply    # USER ONLY: upload, re-point, manual test runs

The released archive is identified by a CONTENT hash of SRC_PATHS (deterministic tar.gz,
sha256), not by the git commit: a commit touching only docs/reports/payloads/ids does not
make the cloud stale. The commit rides along as informational metadata only.

Never sets cron unless the user explicitly passes --activate-stage2 with a stage-2 policy;
even then only the disjoint veto-autopilot and veto-safety lanes go cron (phase schedules stay manual).
Trading stays disabled unless the user explicitly passes --activate-stage1/--activate-stage2.
QODER_PAT is read from .env.local by qca_api and never printed.
"""
from __future__ import annotations
import argparse
import base64
import gzip
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import package_skills  # noqa: E402
import qca_api as api  # noqa: E402
import qca_payloads as qp  # noqa: E402
import qca_schedules as qsch  # noqa: E402
import qca_session as qs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
IDS_PATH = ROOT / "agents" / "qca-ids.json"
SRC_PATHS = ["scripts", "config", "requirements.txt", "state/account.json", "state/policy_snapshot.json",
             "state/lessons.md"]
NEW_SRC = "<NEW_SOURCE_FILE_ID>"
NEW_SKILL = "<NEW_SKILL_ID:{name}>"
FANOUT_CEILING = 60.0
LESSON_BUDGET = 1.5


def head_commit() -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                          capture_output=True, text=True, check=True).stdout.strip()


def relay_env() -> dict:
    """Send-only Telegram relay config from .env.local, injected into cloud templates at release
    time so the key never rides in committed payloads. The bot token itself stays in the relay
    Worker's secrets; the cloud only ever sees this send-only key."""
    path = ROOT / ".env.local"
    vals = {}
    if path.exists():
        for line in path.read_text().splitlines():
            for key in ("VETO_TELEGRAM_RELAY_URL", "VETO_TELEGRAM_RELAY_KEY"):
                if line.startswith(key + "="):
                    vals[key] = line.split("=", 1)[1].strip().strip('"').strip("'")
    if len(vals) == 1:
        raise SystemExit("incomplete Telegram relay config in .env.local; set both URL and KEY or neither")
    return vals if all(vals.values()) else {}


def live_model_preflight(templates: dict) -> list:
    """Fail before any release write when a configured model is missing or disabled live."""
    st, payload = api.call("GET", "/api/v1/forward/models")
    if st >= 300:
        return [f"model catalog read failed: HTTP {st}"]
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or payload.get("has_more"):
        return ["model catalog response is incomplete"]
    models = {m.get("id"): m for m in rows if isinstance(m, dict)}
    errors = []
    for name, template in templates.items():
        model = template["model"]
        row = models.get(model["id"])
        if row is None:
            errors.append(f"{name}: model {model['id']} is absent from the live catalog")
        elif row.get("is_enabled") is not True:
            errors.append(f"{name}: model {model['id']} is disabled live")
        elif model.get("effort") and model["effort"] not in (row.get("efforts") or []):
            errors.append(f"{name}: effort {model['effort']} is unsupported by {model['id']}")
    return errors


def assert_safe(body: dict, where: str, allow_stage1=False, allow_cron=False):
    tp = body.get("trigger_policy")
    if tp is not None and tp != {"type": "manual"} and not allow_cron:
        raise SystemExit(f"{where}: refusing non-manual trigger_policy {tp}; cron only via --activate-stage2")
    env = body.get("environment_variables") or {}
    value = env.get("VETO_TRADING_ENABLED", "false")
    if value not in ("false", "true") or value == "true" and not allow_stage1:
        raise SystemExit(f"{where}: refusing VETO_TRADING_ENABLED={value} without --activate-stage1/--activate-stage2")


def released_files() -> list:
    """Sorted (relative path, working-tree bytes) of the tracked released subset (SRC_PATHS)."""
    listed = subprocess.run(["git", "ls-files", "--", *SRC_PATHS], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.splitlines()
    return sorted((p, (ROOT / p).read_bytes()) for p in listed if (ROOT / p).is_file())


def source_tarball() -> tuple:
    """Deterministic tar.gz of the released subset; identity is its sha256, NOT the git commit."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tf:
        for rel, blob in released_files():
            info = tarfile.TarInfo(rel)
            info.size, info.mtime, info.mode = len(blob), 0, 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tf.addfile(info, io.BytesIO(blob))
    tar = gzip.compress(raw.getvalue(), mtime=0)
    return tar, hashlib.sha256(tar).hexdigest()


def content_hash() -> str:
    return source_tarball()[1]


def src_name(chash: str) -> str:
    return f"veto-src-{chash[:16]}.b64.txt"


def source_archive(chash: str) -> Path:
    """base64 of the deterministic tar.gz (the template file format), named by content hash."""
    tar, _ = source_tarball()
    out = Path(tempfile.gettempdir()) / src_name(chash)
    out.write_bytes(base64.b64encode(tar))
    return out


def _bootstrap(chash: str) -> str:
    # qp.BOOTSTRAP embeds the tarball name from the ids file at import time (the PREVIOUS release);
    # the prompt must name the archive this release uploads, or a fresh sandbox cannot bootstrap.
    return qp.BOOTSTRAP.replace(qp.SRC["name"], src_name(chash))


def build_plan(ids: dict, commit: str, templates: dict, sch: dict, manifest: dict, chash: str,
               allow_stage1=False, allow_stage2=False) -> list:
    """Pure: the exact ordered operations --apply would perform. No API calls, no writes."""
    if allow_stage1 and allow_stage2:
        raise SystemExit("--activate-stage1 and --activate-stage2 are mutually exclusive")
    if qp.POLICY.get("trading_enabled") and not (allow_stage1 or allow_stage2):
        raise SystemExit("policy trading_enabled is true; pass --activate-stage1 or --activate-stage2 explicitly")
    if allow_stage1 and (not qp.POLICY.get("trading_enabled") or int(qp.POLICY.get("autonomy_stage", 0)) != 1
                         or not qp.POLICY.get("accounts", {}).get("competition_id")):
        raise SystemExit("--activate-stage1 requires trading_enabled true, autonomy_stage 1 and a pinned account")
    if allow_stage2 and (not qp.POLICY.get("trading_enabled") or int(qp.POLICY.get("autonomy_stage", 0)) != 2
                         or not qp.POLICY.get("accounts", {}).get("competition_id")):
        raise SystemExit("--activate-stage2 requires trading_enabled true, autonomy_stage 2 and a pinned account")
    allow_trading = allow_stage1 or allow_stage2
    relay = relay_env()
    reader = api.reviewer_env()
    ops = []
    for rec in manifest["custom"]:
        ops.append({"kind": "skill_upload", "name": rec["name"], "method": "POST",
                    "path": "/api/v1/forward/skills", "file": str(ROOT / "skill-packages" / rec["file"]),
                    "sha256": rec["sha256"]})
    ops.append({"kind": "source_upload", "name": src_name(chash), "method": "POST",
                "path": "/api/v1/forward/files", "file": f"<tmp>/{src_name(chash)}",
                "contents": SRC_PATHS, "commit": commit, "content_hash": chash})
    # Creates first: a coordinator update references roster children the server must already see.
    for name, body in templates.items():
        if ids["templates"].get(name):
            continue
        body = json.loads(json.dumps(body))
        body["environment_variables"].update(relay)
        if name in ("veto-desk-chief", "veto-guard"):
            body["environment_variables"].update(reader)
        body["files"] = {NEW_SRC: {"enabled": True}}
        for s, skill_name in zip(body["skills"], qp.AGENTS[name]["skills"]):
            s["skill_id"] = NEW_SKILL.format(name=skill_name)
        body["metadata"]["source_commit"] = commit          # informational only
        body["metadata"]["source_content_hash"] = chash     # the release identity
        assert_safe(body, f"template {name}", allow_trading)
        ops.append({"kind": "template_create", "name": name, "method": "POST",
                    "path": "/api/v1/forward/templates", "id": None, "body": body})
    for name, body in templates.items():
        tid = ids["templates"].get(name)
        if not tid:
            continue
        body = json.loads(json.dumps(body))
        body["environment_variables"].update(relay)
        if name in ("veto-desk-chief", "veto-guard"):
            body["environment_variables"].update(reader)
        body["files"] = {NEW_SRC: {"enabled": True}}
        for s, skill_name in zip(body["skills"], qp.AGENTS[name]["skills"]):
            s["skill_id"] = NEW_SKILL.format(name=skill_name)
        body["metadata"]["source_commit"] = commit          # informational only
        body["metadata"]["source_content_hash"] = chash     # the release identity
        assert_safe(body, f"template {name}", allow_trading)
        ops.append({"kind": "template_update", "name": name, "method": "POST",
                    "path": f"/api/v1/forward/templates/{tid}", "id": tid, "body": body})
    for key, s in sch.items():
        create = json.loads(json.dumps(s["create"]))
        for ev in create["initial_events"]:
            ev["content"] = ev["content"].replace(qp.SRC["name"], src_name(chash))
        assert_safe(create, f"schedule {key}")
        sid = ids.get("schedules", {}).get(key)
        if sid:
            body = {"template_id": create["template_id"], "initial_events": create["initial_events"],
                    "execution": create["execution"], "metadata": create["metadata"],
                    "trigger_policy": {"type": "manual"}}
            ops.append({"kind": "schedule_update", "name": key, "method": "POST",
                        "path": f"/api/v1/forward/schedules/{sid}", "id": sid, "body": body})
        else:
            ops.append({"kind": "schedule_create", "name": key, "method": "POST",
                        "path": "/api/v1/forward/schedules", "id": None, "body": create})
    if allow_stage2:
        # Only the two disjoint dispatcher lanes may be cron. Every phase schedule stays
        # manual forever; activating one would double-fire work already owned by a lane.
        for key in ("autopilot", "safety"):
            go_live = json.loads(json.dumps(sch[key]["go_live"]))
            assert_safe(go_live, f"schedule {key} go-live", allow_trading, allow_cron=True)
            sid = ids.get("schedules", {}).get(key)
            base = json.loads(json.dumps(sch[key]["create"]))
            for ev in base["initial_events"]:
                ev["content"] = ev["content"].replace(qp.SRC["name"], src_name(chash))
            # The server ignores trigger-only merge patches; the cron must ride a full-body update.
            body = {"template_id": base["template_id"], "initial_events": base["initial_events"],
                    "execution": base["execution"], "metadata": base["metadata"],
                    "trigger_policy": go_live["trigger_policy"]} if sid else base
            if not sid:
                body["trigger_policy"] = go_live["trigger_policy"]
            ops.append({"kind": "schedule_cron", "name": key, "method": "POST",
                        "path": f"/api/v1/forward/schedules/{sid}" if sid else "/api/v1/forward/schedules",
                        "id": sid, "body": body})
    return ops


def _cloud_state(ids: dict) -> dict:
    """Read-only GETs of the deployed templates and schedules."""
    out = {"templates": {}, "schedules": {}, "errors": []}
    for name, tid in ids["templates"].items():
        st, r = api.call("GET", f"/api/v1/forward/templates/{tid}", redact_response=False)
        if st == 200:
            out["templates"][name] = r
        else:
            out["errors"].append({"resource": f"template {name}", "http": st})
    for key, sid in ids.get("schedules", {}).items():
        st, r = api.call("GET", f"/api/v1/forward/schedules/{sid}")
        if st == 200:
            out["schedules"][key] = r
        else:
            out["errors"].append({"resource": f"schedule {key}", "http": st})
    return out


def compare(cloud: dict, ids: dict, commit: str, templates: dict, sch: dict, chash: str) -> dict:
    """Pure field-level comparison of cloud state vs the released CONTENT (commit is informational)."""
    mismatches, missing = [], []
    relay = relay_env()
    reader = api.reviewer_env()
    for name, want in templates.items():
        got = cloud["templates"].get(name)
        if not got:
            missing.append(f"template {name}")
            continue
        for field in ("tools", "system"):
            if got.get(field) != want.get(field):
                mismatches.append({"resource": f"template {name}", "field": field,
                                   "cloud": "differs", "head": "reviewed permission and prompt contract"})
        if (got.get("metadata") or {}).get("source_content_hash") != chash:
            mismatches.append({"resource": f"template {name}", "field": "metadata.source_content_hash",
                               "cloud": (got.get("metadata") or {}).get("source_content_hash"), "head": chash})
        if (got.get("metadata") or {}).get("policy_version") != qp.POLICY.get("version"):
            mismatches.append({"resource": f"template {name}", "field": "metadata.policy_version",
                               "cloud": (got.get("metadata") or {}).get("policy_version"),
                               "head": qp.POLICY.get("version")})
        if list((got.get("files") or {}).keys()) != [ids["source_file"]["id"]]:
            mismatches.append({"resource": f"template {name}", "field": "files",
                               "cloud": sorted((got.get("files") or {}).keys()),
                               "head": [ids["source_file"]["id"]]})
        expected_trading = str(bool(qp.POLICY.get("trading_enabled"))).lower()
        if (got.get("environment_variables") or {}).get("VETO_TRADING_ENABLED") != expected_trading:
            mismatches.append({"resource": f"template {name}", "field": "VETO_TRADING_ENABLED",
                               "cloud": (got.get("environment_variables") or {}).get("VETO_TRADING_ENABLED"),
                               "head": expected_trading})
        if relay:
            got_env = got.get("environment_variables") or {}
            if got_env.get("VETO_TELEGRAM_RELAY_URL") != relay["VETO_TELEGRAM_RELAY_URL"]:
                mismatches.append({"resource": f"template {name}", "field": "VETO_TELEGRAM_RELAY_URL",
                                   "cloud": got_env.get("VETO_TELEGRAM_RELAY_URL") or "missing",
                                   "head": relay["VETO_TELEGRAM_RELAY_URL"]})
            if got_env.get("VETO_TELEGRAM_RELAY_KEY") != relay["VETO_TELEGRAM_RELAY_KEY"]:
                mismatches.append({"resource": f"template {name}", "field": "VETO_TELEGRAM_RELAY_KEY",
                                   "cloud": "present" if got_env.get("VETO_TELEGRAM_RELAY_KEY") else "missing",
                                   "head": "configured"})
        got_env = got.get("environment_variables") or {}
        if name in ("veto-desk-chief", "veto-guard"):
            if reader:
                for key, value in reader.items():
                    if got_env.get(key) != value:
                        mismatches.append({"resource": f"template {name}", "field": key,
                                           "cloud": "present but differs" if got_env.get(key) else "missing",
                                           "head": "configured read-only gateway"})
        elif any(got_env.get(key) for key in api.REVIEWER_ENV_KEYS):
            mismatches.append({"resource": f"template {name}", "field": "reviewer_event_access",
                               "cloud": "unexpected credential", "head": "Chief/Guard only"})
    stage2 = bool(qp.POLICY.get("trading_enabled")) and int(qp.POLICY.get("autonomy_stage", 1)) == 2
    for key, s in sch.items():
        got = cloud["schedules"].get(key)
        if not got:
            missing.append(f"schedule {key}")
            continue
        want_tp = s["go_live"]["trigger_policy"] if key in ("autopilot", "safety") and stage2 else {"type": "manual"}
        got_tp = got.get("trigger_policy") or {}
        # The server adds read-only fields (last_run_at, upcoming_runs_at); compare intent only.
        same_tp = all(got_tp.get(k) == v for k, v in want_tp.items()) and got_tp.get("type") == want_tp["type"]
        if not same_tp:
            mismatches.append({"resource": f"schedule {key}", "field": "trigger_policy",
                               "cloud": got_tp, "head": want_tp})
        want_msg = s["create"]["initial_events"][0]["content"].replace(qp.SRC["name"], src_name(chash))
        got_msg = ((got.get("initial_events") or [{}])[0]).get("content")
        if got_msg != want_msg:
            mismatches.append({"resource": f"schedule {key}", "field": "initial_events[0].content",
                               "cloud": "differs", "head": "released phase prompt"})
        if got.get("template_id") != s["create"]["template_id"]:
            mismatches.append({"resource": f"schedule {key}", "field": "template_id",
                               "cloud": got.get("template_id"), "head": s["create"]["template_id"]})
    return {"head_commit": commit, "content_hash": chash, "policy_version": qp.POLICY.get("version"),
            "matches": not mismatches and not missing and not cloud["errors"],
            "mismatches": mismatches, "missing": missing, "read_errors": cloud["errors"],
            "cloud_credits_spent_local_ledger": round(qs.spent(), 2)}


def verify(ids: dict, commit: str, templates: dict, sch: dict, chash: str) -> dict:
    return compare(_cloud_state(ids), ids, commit, templates, sch, chash)


def _idem(prefix: str, body: dict) -> str:
    # Content-derived only: identical bodies replay the cached response (same ids, no duplicates);
    # a changed body is a new request. No commit in the key — docs-only commits must not re-upload.
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
    return f"{prefix}-{digest}"


def _reset_schedule_session(key: str, ids: dict, log: list) -> dict | None:
    """Archive a dispatcher lane's reused session after its prompt changes, preventing CAS 400s."""
    sid = ids.get("schedules", {}).get(key)
    if not sid:
        return None
    op = f"{key}_session_reset"
    st, r = api.call("GET", f"/api/v1/forward/schedule_runs?schedule_id={sid}"
                            f"&identity_id={ids['identity_id']}&order=desc&limit=1")
    if st >= 300:
        return {"op": op, "http": st, "response": r}
    runs = r.get("data") or []
    sess = runs[0].get("session_id") if runs else None
    if not sess:
        log.append({"op": op, "skipped": "no prior run session"})
        return None
    st, s = api.call("GET", f"/api/v1/forward/sessions/{sess}")
    if st >= 300:
        return {"op": op, "http": st, "response": s}
    if s.get("archived_at") or s.get("status") == "terminated":
        log.append({"op": op, "skipped": "already archived", "session_id": sess})
        return None
    st, r = api.call("POST", f"/api/v1/forward/sessions/{sess}/archive")
    log.append({"op": op, "http": st, "session_id": sess})
    if st >= 300:
        return {"op": op, "http": st, "response": r}
    return None


def _apply_ops(ops: list, ids: dict, commit: str, chash: str, allow_stage1=False, allow_stage2=False) -> dict:
    """Execute the plan in order; stop at the first blocked/failed op (no alternate route)."""
    skill_ids, src_id, log, created_templates = {}, None, [], {}
    allow_trading = allow_stage1 or allow_stage2
    for op in ops:
        if op["kind"] == "skill_upload":
            st, r = api.call("POST", op["path"], file=op["file"], idem=f"veto-rel-skill-{op['name']}-{op['sha256'][:16]}")
            log.append({"op": op["kind"], "name": op["name"], "http": st})
            if st >= 300:
                return {"stopped_at": op, "log": log, "response": r}
            skill_ids[op["name"]] = {"id": r.get("id"), "version": r.get("version") or r.get("latest_version")}
        elif op["kind"] == "source_upload":
            archive = source_archive(chash)
            st, r = api.call("POST", op["path"], file=str(archive), field="file", idem=f"veto-rel-src-{chash[:16]}")
            log.append({"op": op["kind"], "name": op["name"], "http": st, "bytes": archive.stat().st_size})
            if st >= 300:
                return {"stopped_at": op, "log": log, "response": r}
            src_id = r.get("id")
        elif op["kind"] in ("template_update", "template_create"):
            body = json.loads(json.dumps(op["body"]))
            body["files"] = {src_id: {"enabled": True}}
            for s in body["skills"]:
                nm = next(n for n, v in skill_ids.items() if s["skill_id"] == NEW_SKILL.format(name=n))
                s["skill_id"] = skill_ids[nm]["id"]
                if skill_ids[nm]["version"]:
                    s["version"] = skill_ids[nm]["version"]
            for a in (body.get("multiagent") or {}).get("agents", []):
                m = re.fullmatch(r"<TEMPLATES_ID:(.+)>", str(a.get("template_id")))
                if m:
                    resolved = created_templates.get(m.group(1)) or ids.get("templates", {}).get(m.group(1))
                    if not resolved:
                        return {"stopped_at": op, "log": log,
                                "response": {"error": f"roster template {m.group(1)} has no id yet"}}
                    a["template_id"] = resolved
            assert_safe(body, op["name"], allow_trading)
            st, r = api.call("POST", op["path"], body=body, idem=_idem(f"veto-rel-tmpl-{op['name']}", body))
            log.append({"op": op["kind"], "name": op["name"], "http": st})
            if st >= 300:
                return {"stopped_at": op, "log": log, "response": r}
            if op["kind"] == "template_create":
                ids.setdefault("templates", {})[op["name"]] = r["id"]
                created_templates[op["name"]] = r["id"]
        elif op["kind"] in ("schedule_update", "schedule_create"):
            assert_safe(op["body"], op["name"])
            st, r = api.call("POST", op["path"], body=op["body"],
                             idem=_idem(f"veto-rel-sched-{op['name']}", op["body"]))
            log.append({"op": op["kind"], "name": op["name"], "http": st})
            if st >= 300:
                return {"stopped_at": op, "log": log, "response": r}
            if op["kind"] == "schedule_create":
                if (r.get("trigger_policy") or {}).get("type") != "manual":
                    return {"stopped_at": op, "log": log, "response": r,
                            "error": "server reports non-manual trigger"}
                ids.setdefault("schedules", {})[op["name"]] = r["id"]
        elif op["kind"] == "schedule_cron":
            sid = op["id"] or ids.get("schedules", {}).get(op["name"])
            if not sid:
                return {"stopped_at": op, "log": log,
                        "response": {"error": f"{op['name']} schedule has no id yet"}}
            assert_safe(op["body"], op["name"], allow_trading, allow_cron=True)
            st, r = api.call("POST", f"/api/v1/forward/schedules/{sid}", body=op["body"],
                             idem=_idem(f"veto-rel-sched-cron-{op['name']}", op["body"]))
            log.append({"op": op["kind"], "name": op["name"], "http": st})
            if st >= 300:
                return {"stopped_at": op, "log": log, "response": r}
            if (r.get("trigger_policy") or {}).get("type") != "cron":
                return {"stopped_at": op, "log": log, "response": r,
                        "error": f"server did not activate the {op['name']} cron trigger"}
    if allow_stage2:
        for key in ("autopilot", "safety"):
            if not any(o["name"] == key and o["kind"] in ("schedule_update", "schedule_cron") for o in ops):
                continue
            err = _reset_schedule_session(key, ids, log)
            if err:
                return {"stopped_at": {"kind": f"{key}_session_reset", "name": key},
                        "log": log, "response": err}
    ids["source_file"] = {"id": src_id, "name": src_name(chash), "commit": commit, "content_hash": chash}
    ids["deployed_source_file"] = {"id": src_id, "commit": commit, "content_hash": chash,
                                   "policy_version": qp.POLICY.get("version")}
    ids["deployment_status"] = ("RELEASED_AUTO_STAGE2" if allow_stage2 else
                                "RELEASED_MANUAL_STAGE1" if allow_stage1 else "RELEASED_MANUAL_TRADING_DISABLED")
    for nm, v in skill_ids.items():
        if v["id"]:
            ids["skills"][nm] = v["id"]
    status_note = ("stage 2 active: independent entry and safety crons live, gate-clean orders auto-submit"
                   if allow_stage2 else "stage 1 active" if allow_stage1 else "trading disabled")
    ids["note"] = (f"Released content {chash[:16]} (commit {commit}, informational) via "
                   f"scripts/qca_release.py --apply on {datetime.now(timezone.utc).date()}; "
                   f"{'only autopilot and safety schedules are cron; all phase schedules manual' if allow_stage2 else 'all schedules manual'}; "
                   f"{status_note}.")
    IDS_PATH.write_text(json.dumps(ids, indent=1) + "\n")
    return {"log": log, "source_file_id": src_id, "skill_ids": skill_ids}


def _lesson_check(ids: dict, commit: str, cap: float, chash: str) -> dict:
    """Post-apply: the sandbox must see the exact released state/lessons.md (sha256 match)."""
    want = hashlib.sha256((ROOT / "state" / "lessons.md").read_bytes()).hexdigest()
    msg = (f"{_bootstrap(chash)} && cd /data/workspace/veto && sha256sum state/lessons.md && wc -l state/lessons.md. "
           'Then print only compact JSON: {"sha256": "<the hash>", "lines": <n>}. Never place a broker order.')
    rec = qs.run("release-lesson-visibility", "veto-desk-chief-lite", msg, LESSON_BUDGET, 300, cap,
                 idem=f"veto-sess-release-lesson-visibility-{chash[:16]}")
    rec["expected_sha256"] = want
    rec["lesson_visibility"] = "PASS" if want in re.findall(r"[0-9a-f]{64}", rec.get("final_message") or "") else "FAIL"
    print(json.dumps({"run": "release-lesson-visibility", "status": rec["status"],
                      "lesson_visibility": rec["lesson_visibility"], "credits": rec["total_credits"]}), flush=True)
    return rec


def _test_runs(ids: dict, sch: dict, cap: float, chash: str, stage2=False) -> list:
    records = []
    if stage2:
        # Live trading, no human in the loop: no live phase test runs and no synthetic
        # fan-out probe near an always_allow guard. Only the order-free lesson check.
        print(json.dumps({"note": "stage 2: skipping live schedule test runs and the fan-out probe; "
                          "the independent entry and safety crons are the live paths"}), flush=True)
        records.append(_lesson_check(ids, head_commit(), cap, chash))
        return records
    for key, s in sch.items():
        sid = ids["schedules"][key]
        timeout = int(s["create"]["execution"]["timeout_ms"] / 1000) + 120
        rec = qsch.run_once(key, sid, timeout, cap)
        records.append(rec)
        print(json.dumps({"run": key, "status": rec["status"], "credits": rec["total_credits"]}), flush=True)
    probe_msg = (
        "VETO release fan-out probe (plumbing test on labelled synthetic data, not a strategy result). "
        f"{_bootstrap(chash)} && cd /data/workspace/veto && python3 scripts/cycle.py --phase preclear --offline "
        "--label PROBE. For each ARMED intent: have veto-chart-analyst and veto-flow-analyst review it on "
        "their disjoint inputs (they never see each other's output), then veto-red-team with the proposal "
        "plus both analyst outputs; also run veto-red-team-challenger on the same inputs and record its "
        "verdict with python3 scripts/preclear.py challenge --id <ID> --output '<challenger JSON>' "
        "(logged only, never decides). Record each verdict with "
        "python3 scripts/preclear.py review --id <ID> --by chart_analyst|flow_analyst|red_team --verdict "
        "CLEAR|DOWNSIZE|VETO --output '<reviewer fixed-contract JSON>' --note '...'. Then ask each analyst "
        "for the other's data (chart: news/capital flow; flow: klines) and record that the tool call is "
        "unavailable/denied. If nothing is armed, say so and stop. Hand any TRIGGERED may_send intent to "
        "veto-guard for a dry-run gate only. Never place a broker order. Print compact JSON: "
        "armed, reviews, separation_checks, fan_out_count, guard_verdicts.")
    records.append(_lesson_check(ids, head_commit(), cap, chash))
    rec = qs.run("release-fanout-probe", "veto-desk-chief", probe_msg, FANOUT_CEILING, 900, cap,
                 abort_at=FANOUT_CEILING, idem=f"veto-sess-release-fanout-probe-{chash[:16]}")
    rec["ceiling_credits"] = FANOUT_CEILING
    records.append(rec)
    print(json.dumps({"run": "release-fanout-probe", "status": rec["status"],
                      "credits": rec["total_credits"], "aborted_ceiling": rec["aborted_ceiling"]}), flush=True)
    return records


def _append_doc(records: list, commit: str, applied: dict, chash: str):
    lines = ["", f"## Release {chash[:16]} (commit {commit}, informational; scripts/qca_release.py --apply, "
             f"{datetime.now(timezone.utc).isoformat(timespec='seconds')})", ""]
    if applied.get("stopped_at"):
        lines.append(f"- BLOCKED at {applied['stopped_at']['kind']} {applied['stopped_at'].get('name')}; "
                     "no alternate route attempted; remaining ops not run.")
    lines += ["| label | status | duration | credits | denied asks |", "|---|---|---|---|---|"]
    for r in records:
        lines.append(f"| {r['label']} | {r.get('status')} | {r.get('duration_s')} s | "
                     f"{r.get('total_credits')} | {r.get('denied_confirmations', 0)} |")
    stage2 = bool(qp.POLICY.get("trading_enabled")) and int(qp.POLICY.get("autonomy_stage", 1)) == 2
    lines += ["", f"- Cumulative measured test credits: {qs.spent():.2f}. "
              f"{'Only autopilot and safety schedules are cron (stage 2); phase schedules manual' if stage2 else 'All schedules manual'}; "
              f"trading_enabled {str(bool(qp.POLICY.get('trading_enabled'))).lower()}; release-test "
              "always_ask confirmations denied."]
    for r in records:
        if r.get("lesson_visibility"):
            lines.append(f"- Lesson visibility: {r['lesson_visibility']} (sandbox sha256 vs released "
                         f"state/lessons.md, content {chash[:16]}).")
        if r.get("aborted_ceiling"):
            lines.append(f"- {r['label']}: ABORTED at the {r.get('ceiling_credits')} credit ceiling.")
    lines.append("")
    with (ROOT / "docs" / "cloud-test-runs.md").open("a") as f:
        f.write("\n".join(lines))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="USER ONLY: perform the release and manual test runs")
    mode.add_argument("--verify", action="store_true", help="read-only comparison of cloud state vs HEAD")
    ap.add_argument("--cap", type=float, default=150.0, help="total credit cap for --apply test runs")
    act = ap.add_mutually_exclusive_group()
    act.add_argument("--activate-stage1", action="store_true",
                     help="USER ONLY: release trading_enabled=true with autonomy_stage=1; schedules stay manual")
    act.add_argument("--activate-stage2", action="store_true",
                     help="USER ONLY: release trading_enabled=true with autonomy_stage=2; "
                          "Guard orders always_allow and independent veto-autopilot/veto-safety crons go live")
    a = ap.parse_args(argv)
    ids = json.loads(IDS_PATH.read_text())
    commit = head_commit()
    chash = content_hash()
    templates, sch, errs = qp.build(write=False)
    if errs:
        raise SystemExit(f"payload validation failed: {errs}")
    manifest = package_skills.build(write=False)
    ops = build_plan(ids, commit, templates, sch, manifest, chash,
                     allow_stage1=a.activate_stage1, allow_stage2=a.activate_stage2)

    if a.verify:
        rep = verify(ids, commit, templates, sch, chash)
        print(json.dumps(rep, indent=1))
        return 0 if rep["matches"] else 1
    if not a.apply:
        try:
            cloud = _cloud_state(ids)
            diff = compare(cloud, ids, commit, templates, sch, chash)
        except SystemExit as e:
            cloud, diff = None, {"note": f"cloud read unavailable: {e}"}
        print(json.dumps({"mode": "DRY_RUN", "head_commit": commit, "content_hash": chash, "operations": [
            {k: v for k, v in op.items() if k != "body"} |
            ({"body_summary": {"trigger_policy": op["body"].get("trigger_policy"),
                               "template_id": op["body"].get("template_id"),
                               "files": list((op["body"].get("files") or {}).keys()),
                               "source_commit": (op["body"].get("metadata") or {}).get("source_commit"),
                               "source_content_hash": (op["body"].get("metadata") or {}).get("source_content_hash"),
                               "VETO_TRADING_ENABLED": (op["body"].get("environment_variables") or {}).get("VETO_TRADING_ENABLED"),
                               "telegram_relay": bool((op["body"].get("environment_variables") or {}).get("VETO_TELEGRAM_RELAY_URL")),
                               "message_chars": len((op["body"].get("initial_events") or [{}])[0].get("content", ""))}}
             if "body" in op else {})
            for op in ops], "cloud_diff": diff,
            "apply_command": "python3.11 scripts/qca_release.py --apply" +
                             (" --activate-stage1" if a.activate_stage1 else "") +
                             (" --activate-stage2" if a.activate_stage2 else ""),
            "never": (["cron on any schedule except veto-autopilot/veto-safety", "interval schedules", "implicit activation"]
                      if a.activate_stage2 else ["cron", "interval schedules", "implicit activation"])}, indent=1))
        return 0

    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--", *SRC_PATHS], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.strip()
    if dirty:
        raise SystemExit("released paths have uncommitted changes; commit them before --apply:\n" + dirty)
    if (a.activate_stage1 or a.activate_stage2) and not api.reviewer_env():
        raise SystemExit("restricted reviewer-event reader must be configured before live release")
    model_errors = live_model_preflight(templates)
    if model_errors:
        raise SystemExit("live model preflight failed: " + "; ".join(model_errors))
    applied = _apply_ops(ops, ids, commit, chash, allow_stage1=a.activate_stage1, allow_stage2=a.activate_stage2)
    if applied.get("stopped_at"):
        print(json.dumps(api.redact({"mode": "APPLY", "result": "BLOCKED", **applied}), indent=1))
        _append_doc([], commit, applied, chash)
        return 1
    records = _test_runs(ids, sch, a.cap, chash, stage2=a.activate_stage2)
    _append_doc(records, commit, applied, chash)
    print(json.dumps({"mode": "APPLY", "result": "DONE", "content_hash": chash, "log": applied["log"],
                      "runs": [{k: r.get(k) for k in ("label", "status", "total_credits")} for r in records],
                      "credits_total": round(qs.spent(), 2)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())