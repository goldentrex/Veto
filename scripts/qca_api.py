#!/usr/bin/env python3
"""Minimal QCA Forward Mode client. Reads QODER_PAT from .env.local; never prints it.

Usage: qca_api.py GET /api/v1/forward/templates
       qca_api.py POST /api/v1/forward/templates --json body.json
       qca_api.py POST /api/v1/forward/skills --file pkg.zip
"""
import argparse
import json
import mimetypes
import os
import re
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://api.qoder.com"
SECRET_KEYS = ("authorization_token", "token", "secret", "password", "access_token", "refresh_token", "_key", "qoder_pat")
REVIEWER_CONFIG = Path.home() / ".veto-secrets" / "reviewer_events.json"
REVIEWER_ENV_KEYS = ("VETO_REVIEWER_EVENTS_URL", "VETO_REVIEWER_EVENTS_KEY")


def _reviewer_env(values):
    if not any(values.values()):
        return {}
    url, key = (values.get(name) for name in REVIEWER_ENV_KEYS)
    if not isinstance(url, str) or not isinstance(key, str):
        raise SystemExit("incomplete reviewer-event reader configuration")
    try:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port
    except ValueError:
        raise SystemExit("invalid reviewer-event reader configuration") from None
    if (parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".workers.dev") or
            parsed.username or parsed.password or port is not None or parsed.path not in ("", "/") or
            parsed.query or parsed.fragment or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", key)):
        raise SystemExit("invalid reviewer-event reader configuration")
    return {REVIEWER_ENV_KEYS[0]: url.rstrip("/"), REVIEWER_ENV_KEYS[1]: key}


def reviewer_env():
    values = {name: os.environ.get(name) for name in REVIEWER_ENV_KEYS}
    if any(values.values()):
        return _reviewer_env(values)
    if not REVIEWER_CONFIG.exists():
        return {}
    if REVIEWER_CONFIG.is_symlink() or stat.S_IMODE(REVIEWER_CONFIG.stat().st_mode) & 0o077:
        raise SystemExit("reviewer-event reader config must be private and not a symlink")
    try:
        values = json.loads(REVIEWER_CONFIG.read_text())
        if not isinstance(values, dict):
            raise ValueError("invalid configuration")
    except (OSError, ValueError):
        raise SystemExit("reviewer-event reader configuration unreadable") from None
    return _reviewer_env(values)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_reviewer_events(path, timeout=15):
    if not isinstance(path, str) or not re.fullmatch(
            r"/api/v1/forward/sessions/sess_[A-Za-z0-9]+/events\?limit=100&order=asc(?:&after_id=evt_[A-Za-z0-9]+)?", path):
        raise ValueError("invalid reviewer-event read path")
    values = _reviewer_env({name: os.environ.get(name) for name in REVIEWER_ENV_KEYS})
    if not values:
        raise SystemExit("restricted reviewer-event credentials missing")
    request = urllib.request.Request(values[REVIEWER_ENV_KEYS[0]] + path, method="GET", headers={
        "Authorization": "Bearer " + values[REVIEWER_ENV_KEYS[1]], "Accept": "application/json"})
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(4 * 1024 * 1024 + 1)
            status = response.status
    except urllib.error.HTTPError as error:
        error.close()
        return error.code, {}
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("reviewer-event response exceeds size limit: HOLD")
    try:
        body = json.loads(raw)
    except (UnicodeError, ValueError):
        raise ValueError("reviewer-event response malformed: HOLD") from None
    return status, body


def pat():
    if os.environ.get("QODER_PAT"):
        return os.environ["QODER_PAT"]
    for line in (ROOT / ".env.local").read_text().splitlines():
        if line.startswith("QODER_PAT="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("QODER_PAT missing from .env.local")


def redact(obj):
    if isinstance(obj, dict):
        return {k: ("<redacted>" if any(s in k.lower() for s in SECRET_KEYS) and isinstance(v, str) else redact(v))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(x) for x in obj]
    return obj


def call(method, path, body=None, file=None, timeout=60, field="files", idem=None, extra_headers=None,
         redact_response=True):
    headers = {"Authorization": f"Bearer {pat()}", "Accept": "application/json"}
    if idem:
        headers["Idempotency-Key"] = idem
    headers.update(extra_headers or {})
    data = None
    if file:
        boundary = uuid.uuid4().hex
        p = Path(file)
        ctype = mimetypes.guess_type(p.name)[0] or "application/zip"
        data = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{p.name}\"\r\n"
                f"Content-Type: {ctype}\r\n\r\n").encode() + p.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode() or "{}"
            status = r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read().decode() or "{}", e.code
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        payload = {"raw": raw[:2000]}
    return status, redact(payload) if redact_response else payload


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("method")
    ap.add_argument("path")
    ap.add_argument("--json")
    ap.add_argument("--file")
    ap.add_argument("--field", default="files")
    ap.add_argument("--idem")
    a = ap.parse_args(argv)
    body = json.loads(Path(a.json).read_text()) if a.json else None
    status, payload = call(a.method.upper(), a.path, body, a.file, field=a.field, idem=a.idem)
    print(json.dumps({"status": status, "body": payload}, ensure_ascii=False))
    return 0 if 200 <= status < 300 else 1


if __name__ == "__main__":
    sys.exit(main())
