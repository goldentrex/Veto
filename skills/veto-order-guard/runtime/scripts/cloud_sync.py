#!/usr/bin/env python3.11
"""GitHub state sync: ledger / lessons / preclear -> the mounted repo copy.

The platform mounts the repo (github_repositories binding, token in a QCA vault) with git
credentials already configured; this module never reads, prints or stores a token. Without
a mount it is a logged no-op, so the same code runs locally and in the cloud today.

  python3.11 scripts/cloud_sync.py --mount /data/workspace/veto-repo [--date YYYY-MM-DD]
"""
from __future__ import annotations
import argparse
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veto import ledger  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MOUNT = "/data/workspace/veto-repo"


def targets(root, et_date):
    runs = root / "runs" / et_date
    out = [runs / "decisions.jsonl", runs / "dryrun.jsonl", runs / "shadow.jsonl",
           runs / "marks.jsonl", runs / "attribution.json", runs / "notifications.jsonl",
           root / "state" / "notifications.json", root / "state" / "lessons.md"]
    pc = root / "state" / "preclear"
    if pc.exists():
        out += sorted(pc.glob(f"{et_date}*.json"))
    return [p.relative_to(root) for p in out if p.exists()]


def _git(mount, *args):
    return subprocess.run(["git", *args], cwd=mount, capture_output=True, text=True)


def sync(root=ROOT, mount=DEFAULT_MOUNT, et_date=None, now=None):
    root, mount = Path(root), Path(mount)
    now = now or datetime.now(timezone.utc)
    et_date = et_date or now.strftime("%Y-%m-%d")
    rec = {"event": "cloud_sync", "et_date": et_date, "mount": str(mount)}
    if not (mount / ".git").is_dir():
        rec.update(status="NO_OP", reason="no github repo mount (vault token not attached)")
        ledger.append(rec, path=ledger.runs_dir() / "sync.jsonl")
        return rec
    try:
        copied = []
        for rel in targets(root, et_date):
            dst = mount / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / rel, dst)
            copied.append(str(rel))
        if not copied:
            rec.update(status="NO_OP", reason="nothing to sync", files=[])
        else:
            _git(mount, "add", *copied)
            if not _git(mount, "status", "--porcelain").stdout.strip():
                rec.update(status="NO_OP", reason="no changes", files=copied)
            else:
                commit = _git(mount, "-c", "user.name=VETO Cloud", "-c", "user.email=veto-cloud@local",
                              "commit", "-m", f"cloud sync {et_date}: ledger, lessons, preclear")
                if commit.returncode != 0:
                    rec.update(status="SYNC_FAILED", reason="commit failed", detail=commit.stderr[-300:])
                else:
                    push = _git(mount, "push", "origin", "HEAD")
                    rec.update(status="PUSHED" if push.returncode == 0 else "PUSH_FAILED",
                               files=copied, detail=push.stderr[-300:] if push.returncode else "")
    except (OSError, subprocess.SubprocessError) as e:
        rec.update(status="SYNC_FAILED", reason=str(e)[:300])
    ledger.append(rec, path=ledger.runs_dir() / "sync.jsonl")
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mount", default=DEFAULT_MOUNT)
    ap.add_argument("--date", help="ET date to sync (default: today UTC)")
    a = ap.parse_args(argv)
    print(__import__("json").dumps(sync(mount=a.mount, et_date=a.date)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())