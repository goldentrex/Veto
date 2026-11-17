"""T3b: GitHub state sync — logged no-op without a mount; full push tested against a local bare repo."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import cloud_sync as cs  # noqa: E402
from veto import ledger  # noqa: E402

DATE = "2026-11-17"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    root = tmp_path / "veto"
    (root / "runs" / DATE).mkdir(parents=True)
    (root / "state" / "preclear").mkdir(parents=True)
    (root / "runs" / DATE / "decisions.jsonl").write_text('{"action":"NO_ACTION"}\n')
    (root / "runs" / DATE / "notifications.jsonl").write_text('{"kind":"RECONCILE"}\n')
    (root / "state" / "notifications.json").write_text("[]\n")
    (root / "state" / "lessons.md").write_text("# Lessons\n- one\n")
    (root / "state" / "preclear" / f"{DATE}-shadow.json").write_text('{"intents":{}}')
    return tmp_path, root


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)


def test_no_mount_is_a_logged_noop(env):
    tmp, root = env
    rec = cs.sync(root=root, mount=tmp / "absent", et_date=DATE)
    assert rec["status"] == "NO_OP" and "vault token" in rec["reason"]
    rows = [json.loads(l) for p in (tmp / "runs").glob("*/sync.jsonl") for l in p.read_text().splitlines()]
    assert rows[-1]["status"] == "NO_OP"


def test_sync_pushes_ledger_lessons_preclear(env):
    tmp, root = env
    bare = tmp / "origin.git"
    _git(tmp, "init", "--bare", str(bare))
    mount = tmp / "mount"
    _git(tmp, "clone", str(bare), str(mount))
    rec = cs.sync(root=root, mount=mount, et_date=DATE)
    assert rec["status"] == "PUSHED", rec
    assert set(rec["files"]) == {f"runs/{DATE}/decisions.jsonl", f"runs/{DATE}/notifications.jsonl",
                                 "state/notifications.json", "state/lessons.md",
                                 f"state/preclear/{DATE}-shadow.json"}
    listed = _git(bare, "ls-tree", "-r", "--name-only", "HEAD").stdout
    for f in rec["files"]:
        assert f in listed
    again = cs.sync(root=root, mount=mount, et_date=DATE)
    assert again["status"] == "NO_OP" and again["reason"] == "no changes"


def test_push_failure_is_recorded_not_raised(env):
    tmp, root = env
    mount = tmp / "mount"
    mount.mkdir()
    _git(mount, "init")
    _git(mount, "remote", "add", "origin", str(tmp / "does-not-exist.git"))
    rec = cs.sync(root=root, mount=mount, et_date=DATE)
    assert rec["status"] == "PUSH_FAILED" and rec["files"]