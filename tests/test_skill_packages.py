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
