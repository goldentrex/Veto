#!/usr/bin/env python3
"""Minimal QCA Forward Mode client. Reads QODER_PAT from .env.local; never prints it.

Usage: qca_api.py GET /api/v1/forward/templates
       qca_api.py POST /api/v1/forward/templates --json body.json
       qca_api.py POST /api/v1/forward/skills --file pkg.zip
"""
import argparse
import json
import mimetypes
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://api.qoder.com"
SECRET_KEYS = ("authorization_token", "token", "secret", "password", "access_token", "refresh_token")


def pat():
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


def call(method, path, body=None, file=None, timeout=60, field="files", idem=None, extra_headers=None):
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
    return status, redact(payload)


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
