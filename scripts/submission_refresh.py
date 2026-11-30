#!/usr/bin/env python3.11
"""Refresh submission evidence and artifacts locally; never activate or submit."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--render-video", action="store_true")
    args = parser.parse_args()
    command = [sys.executable, str(ROOT / "scripts/submission_export.py")]
    if args.offline:
        command.append("--offline")
    if args.final:
        command.append("--final")
    subprocess.run(command, cwd=ROOT, check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/submission_render.py")], cwd=ROOT, check=True)
    subprocess.run(["npm", "run", "snapshot"], cwd=ROOT / "video", check=True)
    if args.render_video:
        subprocess.run(["npm", "run", "render"], cwd=ROOT / "video", check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/submission_pack.py")], cwd=ROOT, check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/submission_verify.py")], cwd=ROOT, check=True)
    print("Draft bundle refreshed and isolated local tests passed. Review deck/media against current metrics before submission; nothing uploaded.")


if __name__ == "__main__":
    main()
