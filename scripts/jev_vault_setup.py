#!/usr/bin/env python3
"""Create the Qoder static_bearer vault for the deployed Jev MCP Worker and record its ids.

Usage: python3.11 scripts/jev_vault_setup.py https://veto-jev-mcp.<sub>.workers.dev/mcp
Reads the bearer from ~/.veto-secrets/jev_mcp_token; never prints it.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qca_api import ROOT, call  # noqa: E402

TOKEN_FILE = Path.home() / ".veto-secrets" / "jev_mcp_token"
IDS = ROOT / "agents" / "qca-ids.json"


def main(argv):
    if len(argv) != 1 or not re.fullmatch(r"https://[^\s/]+/mcp", argv[0]):
        raise SystemExit("usage: jev_vault_setup.py https://<worker-host>/mcp")
    url = argv[0]
    token = TOKEN_FILE.read_text().strip()
    if len(token) < 32:
        raise SystemExit(f"{TOKEN_FILE} missing or too short")
    ids = json.loads(IDS.read_text())
    if (ids.get("jev_mcp") or {}).get("static_bearer_vault_id"):
        raise SystemExit("jev_mcp vault already recorded in agents/qca-ids.json; refusing to create another")

    status, vault = call("POST", "/api/v1/cloud/vaults", {"display_name": "veto-jev-mcp", "metadata": {}})
    if not 200 <= status < 300 or not vault.get("id"):
        raise SystemExit(f"vault create failed: {status} {json.dumps(vault)[:500]}")
    vid = vault["id"]
    status, cred = call("POST", f"/api/v1/cloud/vaults/{vid}/credentials",
                        {"auth": {"type": "static_bearer", "mcp_server_url": url, "token": token}})
    if not 200 <= status < 300:
        raise SystemExit(f"credential create failed for {vid}: {status} {json.dumps(cred)[:500]}")

    ids["jev_mcp"] = {"url": url, "static_bearer_vault_id": vid}
    IDS.write_text(json.dumps(ids, indent=1) + "\n")
    print(json.dumps({"vault_id": vid, "credential": cred.get("id"), "url": url}))


if __name__ == "__main__":
    main(sys.argv[1:])
