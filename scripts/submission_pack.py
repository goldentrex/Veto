#!/usr/bin/env python3.11
"""Package source and submission artifacts without credentials or active runtime policy."""
from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "submission"
BLOCKED = {"node_modules", ".next", ".git", "__pycache__", ".pytest_cache", ".cache", "cache", "cockpit-raw"}
SUFFIXES = {".py", ".ts", ".tsx", ".mjs", ".js", ".json", ".jsonl", ".yaml", ".yml", ".md", ".css", ".html", ".svg", ".png", ".jpg", ".jpeg", ".woff2", ".wav", ".csv", ".xml", ".txt"}


def disabled_policy(data: bytes) -> bytes:
    policy = yaml.safe_load(data)
    policy["trading_enabled"] = False
    policy["autonomy_stage"] = 1
    policy["accounts"]["competition_id"] = "PENDING_DISCOVERY"
    policy["accounts"]["practice_id"] = "PENDING_DISCOVERY"
    return yaml.safe_dump(policy, sort_keys=False).encode()


def secrets() -> list[bytes]:
    values = []
    for p in ROOT.glob(".env*.local"):
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                value = value.strip().strip('"').strip("'")
                if len(value) >= 12 and any(word in key.upper() for word in ("TOKEN", "SECRET", "PASSWORD", "PAT", "KEY")):
                    values.append(value.encode())
    return values


def main() -> int:
    files: dict[str, bytes] = {}
    roots = ("scripts", "src", "config", "tests", "skills", "prompts", "agents", "docs", "public", "backtest")
    for directory in roots:
        for p in sorted((ROOT / directory).rglob("*")):
            rel = p.relative_to(ROOT)
            if not p.is_file() or p.is_symlink() or any(part in BLOCKED for part in rel.parts):
                continue
            if p.suffix.lower() not in SUFFIXES or p.name.startswith(".env"):
                continue
            if directory == "agents" and ("payloads" in rel.parts or p.name == "qca-ids.json"):
                continue
            data = p.read_bytes()
            if p.name == "policy.yaml":
                data = disabled_policy(data)
            files[rel.as_posix()] = data
    for name in ("README.md", "DISCLAIMER.md", "requirements.txt", "package.json", "package-lock.json",
                 "tsconfig.json", "tailwind.config.ts", "postcss.config.mjs", "next.config.mjs"):
        files[name] = (ROOT / name).read_bytes()
    tsconfig = json.loads(files["tsconfig.json"])
    tsconfig["exclude"] = list(dict.fromkeys(tsconfig["exclude"] + ["video", "skills", "workers", "submission/package-check"]))
    files["tsconfig.json"] = json.dumps(tsconfig, indent=2).encode()
    for p in sorted((ROOT / "state").rglob("*")):
        rel = p.relative_to(ROOT)
        if p.is_file() and not p.is_symlink() and p.suffix in {".json", ".jsonl", ".md", ".yaml"}:
            if p.name in {"notifications.json", "telegram-delivery.json", "live_ops_watch.json", "accounts_list.json", "accounts_discovery.json"}:
                continue
            data = p.read_bytes()
            if p.name == "account.json":
                account = json.loads(data)
                account["account_id"] = "PENDING_DISCOVERY"
                data = json.dumps(account, indent=1).encode()
            files[rel.as_posix()] = data
    for p in sorted((ROOT / "runs").glob("2026-11-*/*")):
        if p.is_file() and not p.is_symlink() and p.suffix in {".json", ".jsonl"} and "notification" not in p.name:
            files[p.relative_to(ROOT).as_posix()] = p.read_bytes()
    for p in sorted((ROOT / "video").rglob("*")):
        rel = p.relative_to(ROOT)
        if not p.is_file() or p.is_symlink() or any(part in BLOCKED for part in rel.parts):
            continue
        if "out" in rel.parts:
            if rel.as_posix() != "video/out/explanation.mp4":
                continue
        elif p.suffix.lower() not in SUFFIXES | {".mp4"}:
            continue
        files[rel.as_posix()] = p.read_bytes()
    for p in sorted(OUT.rglob("*")):
        rel = p.relative_to(ROOT)
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in SUFFIXES | {".pptx", ".pdf"}:
            if p.name in {"ARTIFACTS.sha256.json", "bundle-verification.json"} or any(part.startswith("package-check") for part in rel.parts):
                continue
            files[rel.as_posix()] = p.read_bytes()
    required = ("submission/veto-submission-deck.pptx", "video/out/explanation.mp4", "docs/submission-writeup.md", "submission/metrics.json")
    if any(name not in files for name in required):
        raise SystemExit("required submission artifact is missing")
    files["submission/evidence/policy-live.yaml"] = (ROOT / "config/policy.yaml").read_bytes()
    for directory in sorted((ROOT / "skills").iterdir()):
        if not directory.is_dir():
            continue
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as skill:
            for name, data in sorted(files.items()):
                prefix = f"skills/{directory.name}/"
                if name.startswith(prefix):
                    skill.writestr(name[len("skills/"):], data)
        files[f"skill-packages/{directory.name}.zip"] = buffer.getvalue()
    known_secrets = secrets()
    credential_pattern = re.compile(rb"(?:sk-[A-Za-z0-9_-]{24,}|ghp_[A-Za-z0-9]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)")
    for name, data in files.items():
        if any(secret in data for secret in known_secrets) or credential_pattern.search(data):
            raise SystemExit(f"credential scan failed: {name}; no archive written")
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}
    files["submission/BUNDLE.sha256.json"] = json.dumps(manifest, indent=1).encode()
    target = OUT / "veto-submission-draft.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(files.items()):
            entry = zipfile.ZipInfo("veto/" + name, date_time=(2026, 11, 23, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, data)
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise SystemExit("archive CRC check failed")
        policy = yaml.safe_load(archive.read("veto/config/policy.yaml"))
        assert policy["trading_enabled"] is False and policy["autonomy_stage"] == 1
        assert policy["accounts"]["competition_id"] == "PENDING_DISCOVERY"
        for name, digest in manifest.items():
            assert hashlib.sha256(archive.read("veto/" + name)).hexdigest() == digest
    artifact_names = (*required, "submission/veto-submission-deck.pdf")
    artifacts = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in artifact_names if (ROOT / name).is_file()}
    artifacts[target.relative_to(ROOT).as_posix()] = hashlib.sha256(target.read_bytes()).hexdigest()
    (OUT / "ARTIFACTS.sha256.json").write_text(json.dumps(artifacts, indent=1))
    print(json.dumps({"archive": str(target), "files": len(files), "bytes": target.stat().st_size,
                      "credentials_checked": True, "runtime_trading_enabled": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
