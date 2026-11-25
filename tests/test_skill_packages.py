import json
import os
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

import package_skills as packages


@pytest.mark.parametrize("name", packages.CUSTOM)
def test_package_structure_and_snapshot(name):
    entries = packages.contents(name)
    packages.validate(name, entries)
    with ZipFile(packages.OUT / f"{name}.zip") as archive:
        paths = archive.namelist()
        assert len(paths) == len(set(paths))
        assert {p.split("/")[0] for p in paths} == {name}
        assert set(paths) == {f"{name}/{p}" for p in entries}
        for path in paths:
            assert ".." not in Path(path).parts
            assert not any(p in path for p in (".env", "__pycache__", ".DS_Store", "__MACOSX", ".git/"))
            assert archive.read(path) == entries[path.removeprefix(f"{name}/")]


@pytest.mark.parametrize("name", packages.CUSTOM)
def test_extracted_package_runs_without_repo(name, tmp_path):
    with ZipFile(packages.OUT / f"{name}.zip") as archive:
        archive.extractall(tmp_path)
    root = tmp_path / name
    kind = packages.CUSTOM[name]
    if kind == "gate":
        command = [sys.executable, "runtime/scripts/risk_gate.py", "--print-config"]
    elif kind == "judge":
        command = [sys.executable, "runtime/scripts/fastjudge.py", "--self-check",
                   "--policy", "runtime/config/policy.yaml"]
    else:
        command = [sys.executable, "runtime/scripts/cycle.py", "--phase", "premarket",
                   "--offline", "--now", "2026-11-17T09:15:00-05:00"]
    env = {key: value for key, value in os.environ.items()
           if key not in ("PYTHONPATH", "TYPESAFE_API_KEY", "FASTJUDGE_LLM_URL", "FASTJUDGE_LLM_KEY")}
    result = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)
    if kind == "judge":
        assert output["recommendation"]["action"] in ("none", "veto", "downsize")
    elif kind == "gate":
        assert output["competition_id"] == "PENDING_DISCOVERY"  # bundles ship sanitized; pin at deploy
        assert output["trading_enabled"] is False
    else:
        assert output["n_may_send"] == 0
        assert output["trading_enabled"] is False
        assert output["synthetic_data"] is True


def test_guard_skill_follows_live_policy_stage_and_capture_provenance():
    text = packages.contents("veto-order-guard")["SKILL.md"].decode()
    assert "Stage 1 requires explicit human approval" in text
    assert "Stage 2 submits gate-clean orders without asking" in text
    assert "/data/workspace/veto scripts" in text
    assert "never sanitized bundled examples" in text
    assert "snapshot-start before broker reads" in text
    assert "Never edit capture receipts or re-timestamp responses" in text
    assert "Require explicit human approval" not in text
    assert "read-only until a human authorizes stage 1" not in text


def test_gate_package_contains_current_signal_and_authenticated_review_dependencies():
    entries = packages.contents("veto-risk-gate")
    assert {"runtime/scripts/preclear.py", "runtime/scripts/qca_api.py", "runtime/scripts/notify.py",
            "runtime/scripts/veto/preclear.py", "runtime/scripts/veto/committee.py",
            "runtime/scripts/broker_bridge.py", "runtime/config/calendar.yaml"} <= set(entries)
    assert b"verify_review_events(intent" in entries["runtime/scripts/risk_gate.py"]
    assert b"earlier original reviewer response exists; replacement HOLD" in entries["runtime/scripts/preclear.py"]
    assert "--quotes <untouched fresh quote file>" in entries["SKILL.md"].decode()


def test_manifest_matches_and_official_block_is_explicit():
    manifest = packages.build(write=False)
    assert len(manifest["custom"]) == 6
    assert manifest["official_status"] == "BLOCKED_BY_WORKSPACE_DOWNLOAD_POLICY"
    assert not (packages.OUT / "moomoo-trading.zip").exists()
    assert not (packages.OUT / "moomoo-crypto.zip").exists()


def test_archive_is_reproducible(tmp_path, monkeypatch):
    original = (packages.OUT / "veto-risk-gate.zip").read_bytes()
    monkeypatch.setattr(packages, "OUT", tmp_path)
    packages.build(write=True)
    assert (tmp_path / "veto-risk-gate.zip").read_bytes() == original
