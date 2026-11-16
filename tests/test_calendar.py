from datetime import datetime
from pathlib import Path

import pytest
import yaml

from veto import calendar as C

ROOT = Path(__file__).resolve().parent.parent
CAL = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())


def et(month, day, hour, minute=0, year=2026):
    return datetime(year, month, day, hour, minute, tzinfo=C.ET)


def test_offset_est_13h():
    assert C.et_sgt_offset_hours(et(11, 17, 12)) == pytest.approx(13.0)


def test_offset_edt_12h():
    assert C.et_sgt_offset_hours(et(7, 15, 12)) == pytest.approx(12.0)


def test_to_sgt_from_et():
    s = C.to_sgt(et(11, 17, 9, 30))
    assert s.strftime("%H:%M") == "22:30"   # 09:30 ET + 13h


def test_thanksgiving_closed():
    assert C.is_holiday(et(11, 26, 10), CAL)
    assert C.session_for(et(11, 26, 10), CAL) == "closed"


def test_half_day_rth_bounds():
    op, cl = C.rth_bounds(et(11, 27, 10), CAL)
    assert (op, cl) == ("09:30", "13:00")


def test_half_day_session():
    assert C.session_for(et(11, 27, 12, 0), CAL) == "regular"
    assert C.session_for(et(11, 27, 13, 30), CAL) == "afterhours"


def test_half_day_no_entry_and_flat_by():
    cs = C.calendar_state(et(11, 27, 12, 0), CAL)
    assert cs["is_half_day"]
    assert cs["after_no_entry_et"]      # >= 11:30
    assert not cs["after_flat_by_et"]   # < 12:45
    cs2 = C.calendar_state(et(11, 27, 13, 0), CAL)
    assert cs2["after_flat_by_et"]      # >= 12:45


def test_normal_day_bounds():
    assert C.rth_bounds(et(11, 17, 10), CAL) == ("09:30", "16:00")


def test_window_boundaries():
    assert not C.in_window(et(11, 16, 10), CAL)   # day 0 rehearsal, outside
    assert C.in_window(et(11, 17, 10), CAL)
    assert C.in_window(et(11, 27, 10), CAL)
    assert not C.in_window(et(11, 28, 10), CAL)


def test_session_for_normal_day():
    assert C.session_for(et(11, 17, 8, 0), CAL) == "premarket"
    assert C.session_for(et(11, 17, 10, 0), CAL) == "regular"
    assert C.session_for(et(11, 17, 17, 0), CAL) == "afterhours"
    assert C.session_for(et(11, 17, 22, 0), CAL) == "closed"


def test_fomc_blackout():
    assert C.calendar_state(et(11, 18, 14, 0), CAL)["in_event_blackout"]
    assert not C.calendar_state(et(11, 18, 13, 0), CAL)["in_event_blackout"]


def test_retail_sales_premarket_block():
    assert C.calendar_state(et(11, 17, 8, 0), CAL)["in_event_blackout"]
    assert not C.calendar_state(et(11, 17, 10, 0), CAL)["in_event_blackout"]


def test_nov25_stop_new_entries():
    assert C.calendar_state(et(11, 25, 15, 0), CAL)["after_no_entry_et"]
    assert not C.calendar_state(et(11, 25, 14, 0), CAL)["after_no_entry_et"]


def test_calendar_state_keys():
    cs = C.calendar_state(et(11, 17, 10, 0), CAL)
    for k in ("now_et", "now_ts", "session", "rth_open_et", "rth_close_et", "is_holiday",
              "outside_window", "is_half_day", "in_event_blackout", "after_no_entry_et",
              "after_flat_by_et", "et_sgt_offset_hours"):
        assert k in cs
    assert cs["now_et"] == "10:00"
    assert cs["session"] == "regular"
    assert not cs["outside_window"]


def test_flatten_deadline():
    assert C.flatten_deadline_et(et(11, 17, 15, 0), CAL, "A") == "15:50"
    assert C.flatten_deadline_et(et(11, 17, 15, 0), CAL, "B") == "15:55"
    assert C.flatten_deadline_et(et(11, 27, 12, 0), CAL, "A") == "12:45"


def test_day1_end_flag():
    assert C.calendar_state(et(11, 17, 15, 55), CAL, day1_end=True)["is_day1_end"]