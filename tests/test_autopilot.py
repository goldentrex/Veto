"""Cloud autopilot dispatcher: pure due-phase logic, markers and instruction embedding."""
import json
from datetime import datetime
from pathlib import Path

import pytest
import yaml

import autopilot as ap
import qca_payloads as qp

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def cal():
    return yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())


def et(day, hm):
    return datetime.fromisoformat(f"{day}T{hm}:00-05:00")  # Nov 2026 = EST


def keys(due):
    return [k for k, _, _ in due]


def test_regular_day_timeline(cal):
    d = "2026-11-18"
    assert keys(ap.due_phases(et(d, "08:59"), cal, [])) == []
    assert keys(ap.due_phases(et(d, "09:00"), cal, [])) == []
    assert keys(ap.due_phases(et(d, "09:15"), cal, [])) == ["premarket"]
    assert keys(ap.due_phases(et(d, "09:36"), cal, ["premarket"])) == ["preclear"]
    assert keys(ap.due_phases(et(d, "09:51"), cal, ["premarket", "preclear"])) == ["orb"]
    assert keys(ap.due_phases(et(d, "10:00"), cal, ["premarket", "preclear", "orb"])) == ["monitor@10:00"]
    assert keys(ap.due_phases(et(d, "10:05"), cal, ["premarket", "preclear", "orb", "monitor@10:00"])) == []
    assert keys(ap.due_phases(et(d, "10:30"), cal, ["premarket", "preclear", "orb", "monitor@10:00"])) == \
        ["monitor@10:30"]
    done = ["premarket", "preclear", "orb"] + [f"monitor@{h:02d}:{m:02d}" for h in range(10, 15) for m in (0, 30)] + ["monitor@15:00"]
    assert keys(ap.due_phases(et(d, "15:30"), cal, done)) == ["swing", "monitor@15:30"]
    assert keys(ap.due_phases(et(d, "15:50"), cal, done + ["swing"])) == []
    assert keys(ap.due_phases(et(d, "15:55"), cal, done + ["swing", "flatten"])) == []
    assert keys(ap.due_phases(et(d, "16:00"), cal, done + ["swing", "flatten"])) == []
    assert keys(ap.due_phases(et(d, "16:10"), cal, done + ["swing", "flatten"])) == ["postmortem"]
    assert keys(ap.due_phases(et(d, "16:15"), cal, done + ["swing", "flatten", "postmortem"])) == []


def test_overdue_once_phases_do_not_restart_expired_orb(cal):
    d = "2026-11-18"
    assert keys(ap.due_phases(et(d, "10:14"), cal, [])) == \
        ["premarket", "preclear", "orb", "monitor@10:00"]
    assert keys(ap.due_phases(et(d, "10:15"), cal, [])) == ["premarket", "monitor@10:00"]
    due = ap.due_phases(et(d, "10:20"), cal, [])
    assert keys(due) == ["premarket", "monitor@10:00"]
    due = ap.due_phases(et(d, "10:20"), cal, ["premarket", "preclear", "orb", "monitor@10:00"])
    assert keys(due) == []


def test_safety_lane_polls_stops_and_owns_flatten(cal):
    d = "2026-11-18"
    assert keys(ap.due_phases(et(d, "09:00"), cal, [], "safety")) == ["stops"]
    assert keys(ap.due_phases(et(d, "09:01"), cal, [], "safety")) == ["stops"]
    assert keys(ap.due_phases(et(d, "10:05"), cal, [], "safety")) == ["stops"]
    due = ap.due_phases(et(d, "15:51"), cal, [], "safety")
    assert keys(due) == ["stops", "flatten"]
    assert keys(ap.due_phases(et(d, "15:51"), cal, ["flatten"], "safety")) == ["stops"]
    assert keys(ap.due_phases(et(d, "16:00"), cal, [], "safety")) == ["flatten"]
    assert keys(ap.due_phases(et(d, "16:00"), cal, ["flatten"], "safety")) == []
    assert keys(ap.due_phases(et(d, "16:10"), cal, [], "safety")) == ["flatten"]
    assert keys(ap.due_phases(et(d, "16:10"), cal, ["flatten"], "safety")) == []


def test_lanes_never_duplicate_safety_or_entry_work(cal):
    due = ap.due_phases(et("2026-11-18", "15:51"), cal, [])
    assert keys(due) == []
    safety = ap.due_phases(et("2026-11-18", "15:51"), cal, [], "safety")
    assert keys(safety) == ["stops", "flatten"]
    assert not {k for k, _, _ in due} & {k for k, _, _ in safety}
    with pytest.raises(ValueError, match="unknown autopilot lane"):
        ap.due_phases(et("2026-11-18", "10:00"), cal, [], "both")


def test_half_day_uses_early_flatten_scope_all(cal):
    d = "2026-11-27"
    assert keys(ap.due_phases(et(d, "12:45"), cal, ["premarket", "preclear", "orb", "swing"])) == []
    due = ap.due_phases(et(d, "12:45"), cal, ["premarket", "preclear", "orb", "swing"], "safety")
    assert keys(due) == ["stops", "flatten"]
    assert due[-1][2] == {"flatten_scope": "all"}
    assert keys(ap.due_phases(et(d, "12:30"), cal, ["premarket", "preclear", "orb"])) == \
        ["swing", "monitor@12:30"]
    assert keys(ap.due_phases(et(d, "13:00"), cal, ["flatten"])) == []
    assert keys(ap.due_phases(et(d, "13:10"), cal, ["flatten"])) == ["postmortem"]


def test_non_trading_days(cal):
    for day in ("2026-11-26", "2026-11-21", "2026-11-22", "2026-11-30", "2026-11-16"):
        assert ap.day_slots(datetime.fromisoformat(day).date(), cal) is None, day
        assert ap.due_phases(et(day, "10:00"), cal, []) == []


def test_mark_done_persists_and_validates(tmp_path, monkeypatch):
    monkeypatch.setattr(ap, "STATE", tmp_path)
    d = datetime.fromisoformat("2026-11-18").date()
    assert ap._load_done(d) == []
    ap.mark_done(d, "premarket")
    ap.mark_done(d, "monitor@10:00")
    ap.mark_done(d, "premarket")  # idempotent
    assert ap._load_done(d) == ["premarket", "monitor@10:00"]
    assert json.loads((tmp_path / "2026-11-18.json").read_text())["date"] == "2026-11-18"
    with pytest.raises(SystemExit):
        ap.mark_done(d, "bogus")


def test_instructions_embed_phase_and_source_name():
    text = ap.instructions("orb", None, "veto-src-test.b64.txt")
    assert "--phase orb" in text
    assert "veto-src-test.b64.txt" in text
    assert qp.SRC["name"] not in text or qp.SRC["name"] == "veto-src-test.b64.txt"
    flat = ap.instructions("flatten", {"flatten_scope": "all"}, None)
    assert "--flatten-scope all" in flat


def test_cli_no_op_and_due_and_done(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ap, "STATE", tmp_path)
    assert ap.main(["--now", "2026-11-26T10:00:00-05:00"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "NO_OP" and out["reason"] == "not_a_trading_day"
    assert ap.main(["--now", "2026-11-18T09:15:00-05:00", "--src-name", "veto-src-x.b64.txt"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["lane"] == "entries" and [p["key"] for p in out["due"]] == ["premarket"]
    assert all("veto-src-x.b64.txt" in p["instructions"] for p in out["due"])
    assert ap.main(["--now", "2026-11-18T09:20:00-05:00", "--done", "premarket"]) == 0
    capsys.readouterr()
    assert ap.main(["--now", "2026-11-18T09:20:00-05:00"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "NO_OP" and out["reason"] == "nothing_due"
    assert ap.main(["--now", "2026-11-18T09:20:00-05:00", "--lane", "safety"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["lane"] == "safety" and [p["key"] for p in out["due"]] == ["stops"]


def test_sandbox_import_without_ids_file(monkeypatch):
    # agents/ is not shipped in the source tarball; phase_prompt must still work.
    # Simulate the sandbox import: SRC and BOOTSTRAP both carry the placeholder name.
    original = qp.SRC["name"]
    monkeypatch.setattr(qp, "IDS", {})
    monkeypatch.setattr(qp, "BOOTSTRAP", qp.BOOTSTRAP.replace(original, "<SOURCE_ARCHIVE>"))
    monkeypatch.setattr(qp, "SRC", {"id": None, "name": "<SOURCE_ARCHIVE>", "commit": None})
    text = ap.instructions("stops", None, "veto-src-real.b64.txt")
    assert "veto-src-real.b64.txt" in text and "<SOURCE_ARCHIVE>" not in text