#!/usr/bin/env python3.11
"""K3: the v1.3 combined picture from the committed single evaluations (no re-run of any sleeve).

  python3.11 backtest/combined_run.py

Inputs: backtest/a_wide_results.json (K2, wide universe adopted) and backtest/sleeve_e_series.json
(K1 corrected harness + C gap-adjusted). Weights: A 0.5, B 0, C 0.5, E 1.0. Weight scales each
sleeve's P&L linearly (qty scaling; fixed per-order fees are not rescaled — disclosed approximation).
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backtest"))
import protocol_run as pr                            # noqa: E402

WEIGHTS = {"A": 0.5, "C": 0.5, "E": 1.0}


def d(s):
    return pd.Timestamp(s).date()


def window_report(active, pnl_by, trades_by, dates, daily):
    ds = set(dates)
    pnl = {x: sum(WEIGHTS[k] * pnl_by[k].get(x, 0.0) for k in active) for x in dates}
    tr = [t for k in active for t in trades_by[k] if d(t["date"]) in ds]
    weeks = {}
    for t in tr:
        weeks.setdefault(tuple(pd.Timestamp(t["date"]).isocalendar()[:2]), set()).add(t["symbol"])
    all_weeks = sorted({tuple(pd.Timestamp(x).isocalendar()[:2]) for x in dates})
    dist = [len(weeks.get(w, set())) for w in all_weeks]
    return {"sessions": len(dates), "first": str(dates[0]), "last": str(dates[-1]),
            **pr.curve_stats(pnl, dates), "trades": len(tr),
            "trades_per_day": round(len(tr) / len(dates), 3),
            "distinct_tickers_per_week_mean": round(float(np.mean(dist)), 2),
            "distinct_tickers_per_week_min": int(min(dist)),
            "weeks_with_3plus_tickers": int(sum(1 for x in dist if x >= 3)),
            "weeks": len(dist),
            "held_tickers_weeks_distribution": {str(n): dist.count(n) for n in sorted(set(dist))},
            "spy_buy_hold": pr.curve_stats(pr.spy_bh(daily, dates), dates),
            "pnl_usd": round(sum(pnl.values()), 2)}


def main():
    aw = json.loads((ROOT / "backtest" / "a_wide_results.json").read_text())
    se = json.loads((ROOT / "backtest" / "sleeve_e_series.json").read_text())
    assert aw["decision"]["adopt_wide"] is True
    a = aw["results"]["wide"]
    pnl_by = {"A": {d(k): v for k, v in a["pnl"].items()},
              "C": {d(k): v for k, v in se["c_gap_pnl"].items()},
              "E": {d(k): v for k, v in se["pnl"].items()}}
    trades_by = {"A": a["trades"], "C": se["c_gap_trades"], "E": se["trades"]}
    daily, _, _, _, _ = pr.load()

    common = sorted(d(x) for x in se["a_dates"])
    oos_common = sorted(set(common) & {d(x) for x in a["oos_dates"]}
                        & set(pr.split([d(x) for x in se["c_dates"]])[1]))
    long_dates = sorted(set(d(x) for x in se["c_dates"]) & set(pnl_by["E"]))

    out = {"weights": WEIGHTS, "b_weight": 0.0,
           "sources": {"A": "backtest/a_wide_results.json results.wide (K2, gap fills, 09:51 cutoff)",
                       "C": "backtest/sleeve_e_series.json c_gap_* (gap-adjusted primary)",
                       "E": "backtest/sleeve_e_series.json (K1 corrected harness)"},
           "common_window": window_report(["A", "C", "E"], pnl_by, trades_by, common, daily),
           "common_window_oos_part": window_report(["A", "C", "E"], pnl_by, trades_by, oos_common, daily),
           "long_window_C_E": window_report(["C", "E"], pnl_by, trades_by, long_dates, daily),
           "note": "E backtest has no regime gate (declared live-only difference: LOCKDOWN blocks via R8)."}
    (ROOT / "backtest" / "combined_v13_results.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: out[k] for k in ("common_window", "common_window_oos_part", "long_window_C_E")},
                     indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
