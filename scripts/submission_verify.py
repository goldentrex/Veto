#!/usr/bin/env python3.11
"""Verify an isolated extraction with safe local commands and no credentials."""
import hashlib
import csv
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "submission"


def main():
    archive_path = OUT / "veto-submission-draft.zip"
    with tempfile.TemporaryDirectory(prefix="package-check-", dir=OUT) as temporary:
        destination = Path(temporary)
        with zipfile.ZipFile(archive_path) as archive:
            for name in archive.namelist():
                path = destination / name
                if not path.resolve().is_relative_to(destination.resolve()):
                    raise SystemExit("unsafe archive path")
                if Path(name).name.startswith(".env") or "node_modules" in Path(name).parts:
                    raise SystemExit("forbidden archive entry")
            archive.extractall(destination)
        repo = destination / "veto"
        manifest = json.loads((repo / "submission/BUNDLE.sha256.json").read_text())
        for name, digest in manifest.items():
            assert hashlib.sha256((repo / name).read_bytes()).hexdigest() == digest
        policy = yaml.safe_load((repo / "config/policy.yaml").read_text())
        assert policy["trading_enabled"] is False
        assert policy["accounts"]["competition_id"] == "PENDING_DISCOVERY"
        metrics = json.loads((repo / "submission/metrics.json").read_text())
        assert metrics["account_id"] == "5830147"
        assert metrics["submission_status"]["state"] in {"final_verified", "closed_window_unverified", "window_open"}
        if metrics["submission_status"]["state"] == "final_verified":
            assert metrics["submission_status"]["post_close_broker_verified"] is True
            assert metrics["provisional"] is False
        else:
            assert metrics["submission_status"]["post_close_broker_verified"] is False
            assert metrics["provisional"] is True
        compliance = metrics["compliance"]
        assert compliance["actual_distinct_tickers"] == len(metrics["trading"]["distinct_tickers"])
        assert compliance["meets_three_ticker_requirement"] is (compliance["actual_distinct_tickers"] >= 3)
        with (repo / "submission/evidence/fills.csv").open(newline="") as fh:
            fill_rows = list(csv.DictReader(fh))
        assert len(fill_rows) == metrics["trading"]["fills"]
        assert sorted({row["symbol"] for row in fill_rows}) == metrics["trading"]["distinct_tickers"]
        funds = json.loads((repo / "submission/evidence/broker-snapshot/funds.json").read_text())
        assert round(float(funds["data"]["total_asset"]), 3) == metrics["performance"]["final_equity"]
        writeup = (repo / "docs/submission-writeup.md").read_text()
        assert "three-ticker requirement" in writeup.lower()
        assert "post-close" in writeup.lower()
        print("Isolated package: disabled/unpinned policy; file hashes and evidence consistency verified", flush=True)
        config = subprocess.run([sys.executable, "scripts/risk_gate.py", "--print-config"],
                                cwd=repo, capture_output=True, text=True, check=True)
        assert json.loads(config.stdout)["trading_enabled"] is False
        tests = subprocess.run([sys.executable, "-m", "pytest", "tests/test_risk_gate.py",
                                "tests/test_committee.py", "tests/test_submission_export.py", "-q"],
                               cwd=repo, capture_output=True, text=True, check=True)
        print(tests.stdout, flush=True)
        result = {"archive_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
                  "files_verified": len(manifest), "runtime_trading_enabled": False,
                  "runtime_account_unpinned": True, "safe_tests": tests.stdout.strip(),
                  "evidence_status": metrics["submission_status"]["state"],
                  "post_close_broker_verified": metrics["submission_status"]["post_close_broker_verified"],
                  "fills_verified": len(fill_rows),
                  "distinct_tickers_verified": metrics["trading"]["distinct_tickers"],
                  "three_ticker_requirement": compliance["status"],
                  "cloud_or_broker_calls": False}
        (OUT / "bundle-verification.json").write_text(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
