import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import pytest


@pytest.fixture(autouse=True)
def no_live_telegram(monkeypatch):
    for key in ("VETO_TELEGRAM_BOT_TOKEN", "VETO_TELEGRAM_CHAT_ID",
                "VETO_TELEGRAM_RELAY_URL", "VETO_TELEGRAM_RELAY_KEY"):
        monkeypatch.delenv(key, raising=False)