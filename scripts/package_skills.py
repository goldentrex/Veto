#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "skill-packages"
CUSTOM = {
    "veto-regime-radar": "cycle",
    "veto-signal-engine": "cycle",
    "veto-red-team-checklist": "judge",
    "veto-risk-gate": "gate",
    "veto-order-guard": "cycle",
    "veto-post-mortem": "cycle",
}
MAX_BYTES = 50 * 1024 * 1024


def sources(kind):
    paths = [ROOT / "config" / "policy.yaml", ROOT / "requirements.txt"]
    if kind == "gate":
        paths.append(ROOT / "scripts" / "risk_gate.py")
        paths += sorted((ROOT / "scripts" / "veto").glob("*.py"))
        paths += [ROOT / "scripts" / "preclear.py", ROOT / "scripts" / "qca_api.py", ROOT / "scripts" / "notify.py",
                  ROOT / "scripts" / "broker_bridge.py", ROOT / "config" / "calendar.yaml"]
    elif kind == "judge":
        paths += [ROOT / "scripts" / "fastjudge.py", ROOT / "scripts" / "veto" / "__init__.py",
                  ROOT / "scripts" / "veto" / "ledger.py"]
    else:
        paths += [ROOT / "scripts" / "cycle.py", ROOT / "scripts" / "risk_gate.py",
                  ROOT / "scripts" / "broker_bridge.py", ROOT / "scripts" / "panic_flatten.py",
                  ROOT / "scripts" / "sentinel.py", ROOT / "scripts" / "fastjudge.py",
                  ROOT / "scripts" / "cloud_sync.py", ROOT / "scripts" / "notify.py",
                  ROOT / "scripts" / "preclear.py", ROOT / "scripts" / "qca_api.py"]
        paths += sorted((ROOT / "scripts" / "veto").glob("*.py"))
        paths += [ROOT / "config" / "calendar.yaml", ROOT / "config" / "universe.yaml",
                  ROOT / "state" / "account.json", ROOT / "state" / "stops.json"]
    return paths


def sanitize_policy(blob):
    # Cloud bundles always ship inert (trading off, unpinned); the released source
    # file carries the live policy and the deploy operator pins the competition id.
    text = re.sub(r'(?m)^  competition_id:.*$',
                  '  competition_id: "PENDING_DISCOVERY"  # sanitized bundle; pin at deploy',
                  blob.decode())
    text = re.sub(r'(?m)^trading_enabled:.*$',
                  'trading_enabled: false  # sanitized bundle; activation ships via the released source',
                  text)
    return text.encode()


def contents(name):
    skill = ROOT / "skills" / name / "SKILL.md"
    entries = {"SKILL.md": skill.read_bytes()}
    for path in sources(CUSTOM[name]):
        entries["runtime/" + path.relative_to(ROOT).as_posix()] = path.read_bytes()
    key = "runtime/config/policy.yaml"
    if key in entries:
        entries[key] = sanitize_policy(entries[key])
    return entries


def validate(name, entries):
    text = entries["SKILL.md"].decode()
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise ValueError(f"{name}: invalid YAML frontmatter")
    meta = yaml.safe_load(parts[1])
    if meta.get("name") != name or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", name):
        raise ValueError(f"{name}: invalid skill name")
    desc = meta.get("description")
    if not isinstance(desc, str) or not desc or len(desc) > 1024 or "\n" in desc:
        raise ValueError(f"{name}: invalid description")
    if len(parts[2].splitlines()) >= 500 or "TODO:" in text:
        raise ValueError(f"{name}: unfinished or excessive instructions")
    policy = yaml.safe_load(entries["runtime/config/policy.yaml"])
    cid = str(policy["accounts"]["competition_id"])
    if policy["trading_enabled"] is not False or not (cid == "PENDING_DISCOVERY" or re.fullmatch(r"\d+", cid)):
        raise ValueError(f"{name}: bundled policy must be disabled; account unpinned or user-pinned numeric id")
    if sum(map(len, entries.values())) > MAX_BYTES:
        raise ValueError(f"{name}: package exceeds 50 MB")
    for entry in entries:
        if Path(entry).is_absolute() or ".." in Path(entry).parts or entry.endswith(".env.local"):
            raise ValueError(f"{name}: unsafe archive member")


def build(write=True):
    records = []
    for name in CUSTOM:
        entries = contents(name)
        validate(name, entries)
        archive = OUT / f"{name}.zip"
        if write:
            for relative, blob in entries.items():
                target = ROOT / "skills" / name / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(blob)
            with ZipFile(archive, "w", compression=ZIP_DEFLATED) as zf:
                for relative, blob in sorted(entries.items()):
                    info = ZipInfo(f"{name}/{relative}", date_time=(2026, 11, 17, 0, 0, 0))
                    info.compress_type = ZIP_DEFLATED
                    info.external_attr = 0o100644 << 16
                    zf.writestr(info, blob)
        else:
            with ZipFile(archive) as zf:
                expected = {f"{name}/{p}": blob for p, blob in entries.items()}
                if set(zf.namelist()) != set(expected) or any(zf.read(p) != b for p, b in expected.items()):
                    raise ValueError(f"{name}: stale ZIP; regenerate packages")
            for relative, blob in entries.items():
                if (ROOT / "skills" / name / relative).read_bytes() != blob:
                    raise ValueError(f"{name}: stale runtime snapshot")
        if archive.stat().st_size > MAX_BYTES:
            raise ValueError(f"{name}: compressed package exceeds 50 MB")
        records.append({"name": name, "file": archive.name, "bytes": archive.stat().st_size,
                        "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
                        "members": len(entries)})
    manifest = {"custom": records, "official_status": "BLOCKED_BY_WORKSPACE_DOWNLOAD_POLICY",
                "official_source_revision": "9e4554621f03f266cb495abec16261b34f565ae1",
                "excluded_official": ["moomoo-trading", "moomoo-crypto"]}
    if write:
        (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    elif json.loads((OUT / "manifest.json").read_text()) != manifest:
        raise ValueError("stale package manifest")
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Package local VETO skills without API calls")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        result = build(write=not args.check)
    except (ValueError, OSError) as error:
        print(json.dumps({"error": str(error)}, separators=(",", ":")))
        return 1
    print(json.dumps(result, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
