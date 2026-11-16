"""Validate the real-data cache (data/cache) used by the backtest and the cycle.

Checks: 5-min session count, regular-session ET boundaries (bar opens 09:30..15:55, 78 bars;
half days end 12:55), no missing 5-min slots, no extended-hours bars, daily span ~2y,
5-min sessions present in the daily file, and no unexplained daily jumps (split adjustment).
Bar timestamps are bar-OPEN times; the bar closes at index + 5 min.
"""
import argparse
import datetime as dt
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"
ET = "America/New_York"
FULL_BARS = 78
HALF_BARS = 42
JUMP_LOG = 0.35


def _load(path):
    obj = pickle.loads(path.read_bytes())
    return obj["df"] if isinstance(obj, dict) else obj


def check_5m(df, today):
    idx = df.index.tz_convert(ET)
    sessions, problems = [], []
    for d in sorted(set(idx.date)):
        if d >= today:
            continue
        bars = idx[idx.date == d]
        first, last, n = bars[0].strftime("%H:%M"), bars[-1].strftime("%H:%M"), len(bars)
        expected = pd.date_range(bars[0].normalize() + pd.Timedelta(hours=9, minutes=30),
                                 bars[-1], freq="5min")
        missing = len(expected.difference(bars))
        outside = int(((bars.hour * 60 + bars.minute) < 570).sum() + ((bars.hour * 60 + bars.minute) > 955).sum())
        ok = first == "09:30" and last in ("15:55", "12:55") and n in (FULL_BARS, HALF_BARS) and missing == 0 and outside == 0
        sessions.append(d)
        if not ok:
            problems.append({"date": str(d), "first": first, "last": last, "bars": n,
                             "missing_slots": missing, "outside_rth": outside})
    return sessions, problems


def check_1d(df):
    c = df["close"].dropna()
    jumps = np.abs(np.log(c / c.shift(1))).dropna()
    big = jumps[jumps > JUMP_LOG]
    return {"first": str(c.index[0].date()), "last": str(c.index[-1].date()), "rows": int(len(c)),
            "span_days": int((c.index[-1] - c.index[0]).days),
            "jumps_over_35pct": [str(t.date()) for t in big.index]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    today = pd.Timestamp.now(tz=ET).date()
    out = {"generated_et": pd.Timestamp.now(tz=ET).isoformat(timespec="seconds"),
           "bar_timestamp_convention": "index = bar open (ET); bar close = index + 5 min",
           "adjustment": "yfinance Ticker.history(auto_adjust=True, prepost=False)",
           "symbols": {}}
    for p in sorted(CACHE_DIR.glob("*_5m_*.pkl")):
        sym = p.name.split("_5m_")[0]
        five = _load(p)
        dfiles = sorted(CACHE_DIR.glob(f"{sym}_1d_*.pkl"))
        daily = _load(dfiles[0]) if dfiles else None
        sessions, problems = check_5m(five, today)
        rec = {"sessions_5m": len(sessions),
               "first_5m": str(sessions[0]) if sessions else None,
               "last_5m": str(sessions[-1]) if sessions else None,
               "session_problems": problems}
        if daily is not None and len(daily):
            rec["daily"] = check_1d(daily)
            ddates = set(daily.index.tz_convert(ET).date if daily.index.tz is not None else daily.index.date)
            rec["5m_sessions_missing_in_daily"] = [str(d) for d in sessions if d not in ddates]
        out["symbols"][sym] = rec
    syms = out["symbols"]
    is_index = lambda s: s.endswith("VIX")
    out["summary"] = {
        "symbols": len(syms),
        "min_sessions_5m": min((r["sessions_5m"] for r in syms.values()), default=0),
        "symbols_with_session_problems": sorted(s for s, r in syms.items() if r["session_problems"] and not is_index(s)),
        "min_daily_span_days": min((r["daily"]["span_days"] for r in syms.values() if "daily" in r), default=0),
        "daily_jumps": {s: r["daily"]["jumps_over_35pct"] for s, r in syms.items()
                        if r.get("daily", {}).get("jumps_over_35pct")},
        "5m_not_in_daily": {s: r["5m_sessions_missing_in_daily"] for s, r in syms.items()
                            if r.get("5m_sessions_missing_in_daily")},
    }
    s = out["summary"]
    s["pass"] = (s["min_sessions_5m"] >= 40 and not s["symbols_with_session_problems"]
                 and s["min_daily_span_days"] >= 700 and not s["5m_not_in_daily"])
    text = json.dumps(out, indent=1, default=str)
    if args.json:
        Path(args.json).write_text(text)
    print(json.dumps(s, default=str))
    return 0 if s["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
