"""Calendar / session logic (ET <-> SGT, holidays, half-days, event blackouts).

Pure functions over aware datetimes + config. Uses stdlib zoneinfo so DST is handled correctly
year-round (Nov 2026 = EST = UTC-5, SGT = ET + 13h; summer EDT = UTC-4, SGT = ET + 12h).
"""
from __future__ import annotations
from datetime import datetime, date, time, timedelta
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
SGT = ZoneInfo("Asia/Singapore")
UTC = ZoneInfo("UTC")


def to_et(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(ET)


def to_sgt(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(SGT)


def et_sgt_offset_hours(dt: datetime) -> float:
    """SGT minus ET in hours at the given instant (13 in EST, 12 in EDT)."""
    e = to_et(dt)
    s = to_sgt(dt)
    return (s.utcoffset() - e.utcoffset()).total_seconds() / 3600.0


def _hm(s: str) -> time:
    h, m = s.split(":")[:2]
    return time(int(h), int(m))


def _d(x) -> date:
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    return date.fromisoformat(str(x))


def is_holiday(d, cal) -> bool:
    return _d(d).isoformat() in (cal.get("holidays_closed") or [])


def half_day(d, cal):
    ds = _d(d).isoformat()
    for hd in cal.get("half_days") or []:
        if hd["date"] == ds:
            return hd
    return None


def in_window(d, cal) -> bool:
    w = cal.get("competition_window", {})
    ds = _d(d)
    start = _d(w["trading_start"]) if w.get("trading_start") else None
    end = _d(w["trading_end"]) if w.get("trading_end") else None
    if start and ds < start:
        return False
    if end and ds > end:
        return False
    return True


def rth_bounds(d, cal):
    hd = half_day(d, cal)
    if hd:
        return "09:30", hd.get("regular_close_et", "13:00")
    return "09:30", "16:00"


def session_for(dt, cal) -> str:
    """premarket / regular / afterhours / closed for an ET instant."""
    e = to_et(dt)
    if e.weekday() >= 5 or is_holiday(e, cal):
        return "closed"
    hm = e.time()
    op, cl = rth_bounds(e, cal)
    if _hm("04:00") <= hm < _hm(op):
        return "premarket"
    if _hm(op) <= hm < _hm(cl):
        return "regular"
    if _hm(cl) <= hm < _hm("20:00"):
        return "afterhours"
    return "closed"


def _in_range(hm: time, rng) -> bool:
    if not rng:
        return False
    a, b = _hm(rng[0]), _hm(rng[1])
    return a <= hm < b


def event_flags(dt, cal):
    """Return blackout / no-entry / flatten flags from the event overlay for this ET instant."""
    e = to_et(dt)
    ds = e.date().isoformat()
    hm = e.time()
    blackout = False
    after_no_entry = False
    after_flat_by = False
    reasons = []
    for ev in cal.get("events") or []:
        if ev.get("date") != ds:
            continue
        if ev.get("rule") == "blackout" and _in_range(hm, ev.get("blackout_et")):
            blackout = True
            reasons.append(f"blackout:{ev.get('name')}")
        if ev.get("rule") == "no_premarket_orders" and ev.get("blackout_premarket"):
            if session_for(e, cal) == "premarket":
                blackout = True
                reasons.append(f"premarket-block:{ev.get('name')}")
        cut = ev.get("no_new_entries_after_et")
        if cut and hm >= _hm(cut):
            after_no_entry = True
            reasons.append(f"no-entry-after:{ev.get('name')}")
        fb = ev.get("flat_by_et")
        if fb and hm >= _hm(fb):
            after_flat_by = True
            reasons.append(f"flat-by:{ev.get('name')}")
    hd = half_day(e, cal)
    if hd:
        if hd.get("no_new_entries_after_et") and hm >= _hm(hd["no_new_entries_after_et"]):
            after_no_entry = True
            reasons.append("half-day-no-entry")
        if hd.get("flat_by_et") and hm >= _hm(hd["flat_by_et"]):
            after_flat_by = True
            reasons.append("half-day-flat-by")
    return {"in_event_blackout": blackout, "after_no_entry_et": after_no_entry,
            "after_flat_by_et": after_flat_by, "reasons": reasons}


def calendar_state(dt, cal, day1_end: bool = False) -> dict:
    """Everything risk_gate R13/R14 needs, derived from the calendar (pure)."""
    e = to_et(dt)
    op, cl = rth_bounds(e, cal)
    ef = event_flags(e, cal)
    return {
        "now_et": e.strftime("%H:%M"),
        "now_ts": e.timestamp(),
        "session": session_for(e, cal),
        "rth_open_et": op,
        "rth_close_et": cl,
        "is_holiday": is_holiday(e, cal),
        "outside_window": not in_window(e, cal),
        "is_half_day": half_day(e, cal) is not None,
        "is_day1_end": day1_end,
        "in_event_blackout": ef["in_event_blackout"],
        "after_no_entry_et": ef["after_no_entry_et"],
        "after_flat_by_et": ef["after_flat_by_et"],
        "calendar_reasons": ef["reasons"],
        "et_sgt_offset_hours": et_sgt_offset_hours(e),
        "sgt": to_sgt(e).strftime("%Y-%m-%d %H:%M"),
    }


def flatten_deadline_et(d, cal, sleeve: str) -> str:
    hd = half_day(d, cal)
    if hd:
        return hd.get("flat_by_et", "12:45")
    ft = cal.get("flatten_times_et", {})
    return {"A": ft.get("sleeve_A", "15:50"), "B": ft.get("sleeve_B", "15:55"),
            "core_beta": ft.get("core_beta_decide", "15:45")}.get(sleeve, ft.get("sleeve_A", "15:50"))