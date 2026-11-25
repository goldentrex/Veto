import json

import pytest

import notify
from veto import ledger


@pytest.fixture
def tmp_root(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    return tmp_path


def test_exception_writes_jsonl_and_rolling(tmp_root):
    entry = notify.exception("VETO", phase="orb", symbol="US.NVDA", proposal_id="A-1",
                             rule_ids=["R8"], reason="heat over cap", date="2026-11-18")
    assert entry["kind"] == "VETO" and entry["severity"] == "warn"
    lines = (tmp_root / "runs" / "2026-11-18" / "notifications.jsonl").read_text().strip().splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["symbol"] == "US.NVDA" and rec["rule_ids"] == ["R8"] and "ts" in rec
    rolling = json.loads((tmp_root / "state" / "notifications.json").read_text())
    assert rolling[0]["proposal_id"] == "A-1"


def test_rolling_newest_first_and_capped(tmp_root):
    for i in range(55):
        notify.exception("DOWNSIZE", proposal_id=f"P-{i}", date="2026-11-18")
    rolling = json.loads((tmp_root / "state" / "notifications.json").read_text())
    assert len(rolling) == notify.MAX_ROLLING
    assert rolling[0]["proposal_id"] == "P-54"
    lines = (tmp_root / "runs" / "2026-11-18" / "notifications.jsonl").read_text().strip().splitlines()
    assert len(lines) == 55  # append-only audit trail is never truncated


def test_fail_soft_never_raises(tmp_root, monkeypatch):
    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(ledger, "append", boom)
    assert notify.exception("VETO", reason="x") is None


def test_corrupt_rolling_file_recovers(tmp_root):
    p = tmp_root / "state" / "notifications.json"
    p.parent.mkdir(parents=True)
    p.write_text("{not json")
    entry = notify.exception("RECONCILE", severity="high")
    assert entry is not None
    assert json.loads(p.read_text())[0]["kind"] == "RECONCILE"


def test_telegram_missing_config_and_username_are_not_delivery(tmp_root, monkeypatch):
    assert notify.telegram_delivery({"kind": "HALT"})["status"] == "unconfigured"
    monkeypatch.setenv("VETO_TELEGRAM_BOT_TOKEN", "123:test")
    monkeypatch.setenv("VETO_TELEGRAM_CHAT_ID", "@g_vico1")
    assert notify.telegram_delivery({"kind": "HALT"})["status"] == "failed"


def test_high_delivery_is_confirmed_and_durable(tmp_root, monkeypatch):
    import io
    monkeypatch.setenv("VETO_TELEGRAM_BOT_TOKEN", "123:test")
    monkeypatch.setenv("VETO_TELEGRAM_CHAT_ID", "456")
    def send(request, timeout):
        assert timeout == 5
        payload = json.loads(request.data)
        assert payload["chat_id"] == "456" and "HALT" in payload["text"]
        return io.BytesIO(b'{"ok":true,"result":{"message_id":7,"chat":{"id":456}}}')
    monkeypatch.setattr(notify.urllib.request, "urlopen", send)
    entry = notify.exception("HALT", severity="high", reason="test", date="2026-11-18")
    assert entry["delivery"] == {"status": "succeeded", "message_id": 7}
    assert json.loads((tmp_root / "state" / "telegram-delivery.json").read_text())["status"] == "succeeded"
    assert "succeeded" in (tmp_root / "runs" / "2026-11-18" / "notification-delivery.jsonl").read_text()


def test_telegram_error_never_leaks_token(tmp_root, monkeypatch):
    monkeypatch.setenv("VETO_TELEGRAM_BOT_TOKEN", "123:test")
    monkeypatch.setenv("VETO_TELEGRAM_CHAT_ID", "456")
    def fail(*a, **kw):
        raise TimeoutError("https://api.telegram.org/bot123:test/sendMessage")
    monkeypatch.setattr(notify.urllib.request, "urlopen", fail)
    entry = notify.exception("HALT", severity="high")
    assert entry["delivery"]["status"] == "unknown"
    assert "123:test" not in json.dumps(entry)


RELAY_URL = "https://veto-telegram-relay.example.workers.dev/send"
RELAY_KEY = "k" * 64


def _relay_env(monkeypatch, chat=None):
    monkeypatch.setenv("VETO_TELEGRAM_RELAY_URL", RELAY_URL)
    monkeypatch.setenv("VETO_TELEGRAM_RELAY_KEY", RELAY_KEY)
    if chat:
        monkeypatch.setenv("VETO_TELEGRAM_CHAT_ID", chat)


def test_relay_delivery_confirmed_without_local_chat(tmp_root, monkeypatch):
    import io
    _relay_env(monkeypatch)  # cloud shape: relay only, no bot token or chat id
    def send(request, timeout):
        assert request.full_url == RELAY_URL
        assert request.get_header("Authorization") == f"Bearer {RELAY_KEY}"
        assert request.get_header("User-agent") == "veto-notify/1.0"
        payload = json.loads(request.data)
        assert set(payload) == {"text"} and "HALT" in payload["text"]
        return io.BytesIO(b'{"ok":true,"result":{"message_id":9,"chat":{"id":456}}}')
    monkeypatch.setattr(notify.urllib.request, "urlopen", send)
    entry = notify.exception("HALT", severity="high", reason="test", date="2026-11-18")
    assert entry["delivery"] == {"status": "succeeded", "message_id": 9, "via": "relay"}


def test_relay_checks_chat_when_known(tmp_root, monkeypatch):
    import io
    _relay_env(monkeypatch, chat="456")
    monkeypatch.setattr(notify.urllib.request, "urlopen",
                        lambda *a, **k: io.BytesIO(b'{"ok":true,"result":{"message_id":9,"chat":{"id":999}}}'))
    assert notify.telegram_delivery({"kind": "HALT"})["status"] == "failed"


def test_relay_rejects_unconfirmed_and_bad_config(tmp_root, monkeypatch):
    import io
    _relay_env(monkeypatch)
    monkeypatch.setattr(notify.urllib.request, "urlopen",
                        lambda *a, **k: io.BytesIO(b'{"ok":false,"description":"Bad Request"}'))
    assert notify.telegram_delivery({"kind": "HALT"})["status"] == "failed"
    monkeypatch.setenv("VETO_TELEGRAM_RELAY_URL", "http://insecure.example/send")
    assert notify.telegram_delivery({"kind": "HALT"})["status"] == "failed"
    monkeypatch.setenv("VETO_TELEGRAM_RELAY_URL", RELAY_URL)
    monkeypatch.setenv("VETO_TELEGRAM_RELAY_KEY", "short")
    assert notify.telegram_delivery({"kind": "HALT"})["status"] == "failed"


def test_relay_http_error_and_network_error_are_safe(tmp_root, monkeypatch):
    _relay_env(monkeypatch)
    def http_error(*a, **k):
        raise notify.urllib.error.HTTPError(RELAY_URL, 401, "unauthorized", {}, None)
    monkeypatch.setattr(notify.urllib.request, "urlopen", http_error)
    assert notify.telegram_delivery({"kind": "HALT"}) == {"status": "failed", "reason": "relay_http_401"}
    def timeout(*a, **k):
        raise TimeoutError(f"Bearer {RELAY_KEY}")
    monkeypatch.setattr(notify.urllib.request, "urlopen", timeout)
    out = notify.telegram_delivery({"kind": "HALT"})
    assert out["status"] == "unknown" and RELAY_KEY not in json.dumps(out)


def test_relay_takes_precedence_over_direct_token(tmp_root, monkeypatch):
    import io
    _relay_env(monkeypatch)
    monkeypatch.setenv("VETO_TELEGRAM_BOT_TOKEN", "123:test")
    monkeypatch.setenv("VETO_TELEGRAM_CHAT_ID", "456")
    def send(request, timeout):
        assert request.full_url == RELAY_URL  # never the token-bearing Telegram URL
        return io.BytesIO(b'{"ok":true,"result":{"message_id":11,"chat":{"id":456}}}')
    monkeypatch.setattr(notify.urllib.request, "urlopen", send)
    assert notify.telegram_delivery({"kind": "HALT"})["via"] == "relay"


def test_cli(tmp_root, capsys):
    rc = notify.main(["--kind", "VETO", "--symbol", "US.SPY", "--rules", "R8,R9", "--reason", "heat"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["logged"] and out["rule_ids"] == ["R8", "R9"]


def _verdict(verdict, is_entry=True):
    return {"proposal_id": "A-1", "symbol": "US.NVDA", "side": "BUY", "verdict": verdict,
            "dominant_action": verdict, "original_qty": 10, "adjusted_qty": 5 if verdict == "DOWNSIZE" else 10,
            "may_send": verdict != "VETO", "no_send_reason": "test", "is_entry": is_entry,
            "rules": [{"rule": "R8", "passed": verdict == "VETO"}], "advisory_rules": []}


@pytest.fixture
def gate_env(tmp_root, monkeypatch):
    import cycle
    monkeypatch.setattr(cycle.vcommittee, "applies", lambda p, policy: False)
    monkeypatch.setattr(cycle.shadow, "shadow_append", lambda *a, **k: None)
    return cycle


def _run_gate(cycle, monkeypatch, verdict, trading_enabled):
    monkeypatch.setattr(cycle.risk_gate, "evaluate", lambda p, s, pol: verdict)
    policy = {"trading_enabled": trading_enabled}
    cycle.gate_all([{"proposal_id": "A-1", "symbol": "US.NVDA", "side": "BUY", "qty": 10, "price": 100.0}],
                   {}, policy, "orb", "2026-11-18", False)
    path = ledger.runs_dir("2026-11-18") / "notifications.jsonl"
    return [json.loads(l) for l in path.read_text().strip().splitlines()] if path.exists() else []


def test_gate_veto_and_downsize_notify_when_live(gate_env, monkeypatch):
    recs = _run_gate(gate_env, monkeypatch, _verdict("VETO"), True)
    assert len(recs) == 1 and recs[0]["kind"] == "VETO" and recs[0]["severity"] == "warn"
    recs = _run_gate(gate_env, monkeypatch, _verdict("DOWNSIZE"), True)
    assert len(recs) == 2 and recs[0]["kind"] == "VETO"
    assert recs[1]["kind"] == "DOWNSIZE" and recs[1]["adjusted_qty"] == 5
    assert ledger.audit_status(ledger.runs_dir("2026-11-18") / "notifications.jsonl")["status"] == "CLEAN"


def test_blocked_exit_is_high_severity(gate_env, monkeypatch):
    recs = _run_gate(gate_env, monkeypatch, _verdict("VETO", is_entry=False), True)
    assert recs[0]["severity"] == "high"


def test_approve_and_disabled_trading_are_silent(gate_env, monkeypatch):
    assert _run_gate(gate_env, monkeypatch, _verdict("APPROVE"), True) == []
    assert _run_gate(gate_env, monkeypatch, _verdict("VETO"), False) == []