"""Calendar rules bind the shadow book too: NVDA-print semis flat 15:45, half-day flat 12:45;
NOT_REVIEWED shadow rows are their own attribution bucket, never credited to the gate."""
from datetime import datetime

import pandas as pd

from veto import attribution as A, calendar as vcal


def bars(day, start_hm, n, px=100.0):
    idx = pd.date_range(f"{day}T{start_hm}:00", periods=n, freq="5min", tz="America/New_York")
    return pd.DataFrame([{"open": px, "high": px + 0.2, "low": px - 0.2, "close": px} for _ in range(n)], index=idx)


def et(day, hm):
    return datetime.fromisoformat(f"{day}T{hm}:00").replace(tzinfo=vcal.ET)


def pos(code="NVDA", sleeve="A", day="2026-11-17", at="15:30", verdicts=("VETO",)):
    return {"code": code, "side": "BUY", "sleeve": sleeve, "qty": 10, "entry": 100.0, "stop": 90.0,
            "entry_ts": et(day, at).timestamp(), "proposal_id": "P1", "verdicts": list(verdicts),
            "adjusted_qty": None, "duplicates": 0, "exit_ts": None}


def test_flat_overrides_from_the_real_calendar():
    default, per_code = A.flat_overrides("2026-11-17")
    assert default is None and per_code.get("NVDA") == "15:45" and "SPY" not in per_code
    default, per_code = A.flat_overrides("2026-11-27")
    assert default == "12:45"
    default, per_code = A.flat_overrides("2026-11-18")
    assert default is None and per_code == {}


def test_semi_shadow_position_flattens_at_1545_on_nvda_print_day():
    df = bars("2026-11-17", "15:30", 7)
    df.loc[df.index[-2:], "close"] = [105.0, 106.0]      # 15:55 / 16:00 bars must not be used
    p = pos()
    A._exit(p, df, et("2026-11-17", "16:10"), None, "15:45")
    assert p["status"] == "CLOSED" and p["exit_reason"] == "intraday_flatten_1545"
    assert p["exit_ts"] == et("2026-11-17", "15:45").timestamp()


def test_half_day_shadow_position_flattens_at_1245():
    df = bars("2026-11-27", "12:30", 6)
    p = pos(code="SPY", day="2026-11-27", at="12:30")
    A._exit(p, df, et("2026-11-27", "13:10"), "12:45", None)
    assert p["status"] == "CLOSED" and p["exit_reason"] == "intraday_flatten_1245"


def test_not_reviewed_is_its_own_bucket_not_a_gate_veto():
    p = pos(verdicts=("NOT_REVIEWED",))
    p.update(exit=99.0, exit_ts=p["entry_ts"] + 600, exit_reason="soft_stop", status="CLOSED", mark=None)
    attr, unmarked = A.attribute([p], [])
    assert p["gate_bucket"] == "not_reviewed"
    assert attr["not_reviewed"]["n"] == 1 and attr["not_reviewed"]["usd"] == 10.0   # loss avoided is NOT gate credit
    assert attr["vetoed"]["n"] == 0 and attr["vetoed"]["usd"] == 0.0
    assert unmarked == 0