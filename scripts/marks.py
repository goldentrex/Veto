#!/usr/bin/env python3
"""Write state/marks.json: latest real 5m bar close and recent daily closes for the dashboard.

Symbols: SPY, QQQ plus every symbol in state/orders.json and runs/*/shadow.jsonl.
Synthetic fallbacks are never written; a symbol without real data is listed under "missing".
"""
from __future__ import annotations
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from veto import data  # noqa: E402


def symbols() -> list:
    out = {"SPY", "QQQ"}
    orders = ROOT / "state" / "orders.json"
    if orders.exists():
        out |= {i["code"] for i in json.loads(orders.read_text()).get("intents", {}).values()}
    for f in (ROOT / "runs").glob("*/shadow.jsonl"):
        for line in f.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if not r.get("synthetic_data"):
                    out.add(r["symbol"].split(".")[-1])
    return sorted(out)


def main():
    marks, missing = {}, []
    for code in symbols():
        sym = f"US.{code}"
        m5, meta5 = data.get_candles(sym, "5m", "60d", allow_synthetic=False)
        d1, meta1 = data.get_candles(sym, "1d", "2y", allow_synthetic=False)
        if meta5["synthetic"] or not len(m5):
            missing.append(code)
            continue
        idx = m5.index.tz_localize("America/New_York") if m5.index.tz is None else m5.index.tz_convert("America/New_York")
        last_day = idx[-1].date()
        today = m5[idx.date == last_day]
        daily = []
        if not meta1["synthetic"] and len(d1):
            daily = [{"date": str(pd.Timestamp(t).date()), "close": round(float(c), 4)}
                     for t, c in zip(d1.index[-15:], d1["close"].iloc[-15:])]
        marks[code] = {"price": round(float(m5["close"].iloc[-1]), 4),
                       "as_of": (idx[-1] + pd.Timedelta(minutes=5)).isoformat(),
                       "session_date": str(last_day),
                       "session_open": round(float(today["open"].iloc[0]), 4),
                       "source": "yahoo 5m bar close", "daily": daily}
    out = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "synthetic": False, "marks": marks, "missing": missing}
    (ROOT / "state" / "marks.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({"symbols": sorted(marks), "missing": missing}))


if __name__ == "__main__":
    main()
