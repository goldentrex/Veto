#!/usr/bin/env python3.11
"""D6: two-tier backtest picture from the committed v1.3 sleeve series (no sleeve re-run).

  python3.11 backtest/tiers_run.py

Method (disclosed approximation, same as K3/protocol_rescale): each sleeve's daily $ P&L is
rescaled LINEARLY by the tier's risk-per-trade ratio vs conservative (A 0.25->0.5, C 0.5->1.0;
E, single-symbol, gross, R11 and order counts never change with tier). Same trades, same dates:
- fixed per-order fees are not rescaled;
- returns are computed on running equity (protocol_run.curve_stats), so rescaling $ P&L also
  moves Sharpe and %-drawdown, not just dollar risk;
- tier heat/halt/flatten thresholds could change live trade selection; not modelled here;
- live starts at earn-step 0.5x, so the first sessions size at half the conservative column
  (a labelled earn-start row is included). R11/R12 halving applies on top in the live gate.
Asserts the conservative full-step row reproduces backtest/combined_v13_results.json exactly.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backtest"))
import combined_run as cr                              # noqa: E402
import protocol_run as pr                              # noqa: E402

EQUITY0 = 100000.0


def worst_week_pct(pnl, dates):
    weeks = {}
    for x in dates:
        w = tuple(pd.Timestamp(x).isocalendar()[:2])
        weeks[w] = weeks.get(w, 0.0) + pnl.get(x, 0.0)
    return round(min(weeks.values()) / EQUITY0 * 100, 3) if weeks else None


def tier_report(pnl_by, trades_by, dates, daily, ratios):
    scaled = {k: {x: v * ratios.get(k, 1.0) for x, v in pnl_by[k].items()} for k in pnl_by}
    rep = cr.window_report(["A", "C", "E"], scaled, trades_by, dates, daily)
    pnl = {x: sum(cr.WEIGHTS[k] * scaled[k].get(x, 0.0) for k in ("A", "C", "E")) for x in dates}
    return {**rep, "worst_week_pct": worst_week_pct(pnl, dates)}


def main():
    pol = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
    tiers = pol["risk_tiers"]
    base = tiers["conservative"]["risk_per_trade_pct"]
    aw = json.loads((ROOT / "backtest" / "a_wide_results.json").read_text())
    se = json.loads((ROOT / "backtest" / "sleeve_e_series.json").read_text())
    assert aw["decision"]["adopt_wide"] is True
    a = aw["results"]["wide"]
    pnl_by = {"A": {cr.d(k): v for k, v in a["pnl"].items()},
              "C": {cr.d(k): v for k, v in se["c_gap_pnl"].items()},
              "E": {cr.d(k): v for k, v in se["pnl"].items()}}
    trades_by = {"A": a["trades"], "C": se["c_gap_trades"], "E": se["trades"]}
    daily, _, _, _, _ = pr.load()
    common = sorted(cr.d(x) for x in se["a_dates"])
    oos = sorted(set(common) & {cr.d(x) for x in a["oos_dates"]}
                 & set(pr.split([cr.d(x) for x in se["c_dates"]])[1]))

    rows = {}
    for name in ("conservative", "risk_on"):
        ratios = {s: tiers[name]["risk_per_trade_pct"][s] / base[s] for s in ("A", "C")}
        rows[name] = {"ratios_vs_conservative": ratios,
                      "common_window": tier_report(pnl_by, trades_by, common, daily, ratios),
                      "common_window_oos_part": tier_report(pnl_by, trades_by, oos, daily, ratios)}
    earn0 = float(pol["earn_the_size"]["start_multiplier"])
    rows["conservative_earn_start"] = {
        "ratios_vs_conservative": {"A": earn0, "C": earn0},
        "label": f"live start: earn-step {earn0}x until 2 consecutive profitable sessions",
        "common_window": tier_report(pnl_by, trades_by, common, daily, {"A": earn0, "C": earn0})}

    saved = json.loads((ROOT / "backtest" / "combined_v13_results.json").read_text())["common_window"]
    for k in ("sharpe", "max_dd_pct", "return_pct", "worst_day_pct", "pnl_usd", "sessions"):
        assert rows["conservative"]["common_window"][k] == saved[k], f"conservative != v1.3 combined: {k}"

    out = {"method": "linear rescale of committed sleeve series (K3 methodology); same trades; "
                     "fees not rescaled; returns on running equity so Sharpe moves with the rescale; "
                     "heat/halt/flatten selection effects not modelled; E and all non-tier limits unchanged",
           "equity0": EQUITY0, "weights": cr.WEIGHTS,
           "tiers": {k: pol["risk_tiers"][k] for k in ("conservative", "risk_on")},
           "rows": rows}
    (ROOT / "backtest" / "tiers_results.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: {w: {m: v[w][m] for m in ("sharpe", "max_dd_pct", "worst_day_pct", "worst_week_pct",
                                                   "return_pct", "pnl_usd")}
                          for w in ("common_window",) if w in v}
                      for k, v in rows.items()}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())