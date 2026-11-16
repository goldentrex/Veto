#!/usr/bin/env python3.11
"""Reporting-only: combined portfolio with C's dollar P&L rescaled to a $100k book at the span start.

Deterministic re-run of the frozen harness; asserts the out-of-sample stats equal the saved ones,
then appends `combined_rescaled` to backtest/protocol_results.json. Changes no decision.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import protocol_run as P   # noqa: E402

res = json.loads(P.OUT.read_text())
policy = P.bt.backtest_policy()
daily, m5, h1, _, _ = P.load()
a_dates = [d for d, g in m5["QQQ"].groupby(m5["QQQ"].index.date) if len(g) >= 70]
c_dates = [d.date() for d in daily["SPY"].index if P.pd.Timestamp("2010-01-04").date() <= d.date() <= P.END]
a_tr, _, a_pnl, _ = P.run_a(m5, daily, a_dates, policy)
post = P.daily_postures(daily, c_dates, policy)
c_tr, c_pnl, _ = P.run_c(daily, c_dates, policy, regime_gate=True, postures=post)
for k, tr, dates in (("A", a_tr, a_dates), ("C", c_tr, c_dates)):
    oos = set(P.split(dates)[1])
    assert P.r_stats([t for t in tr if t["date_obj"] in oos]) == \
        {x: res["sleeves"][k]["segments"]["oos"]["shadow"][x] for x in ("n", "expectancy_R", "t_stat", "sd_R", "win_rate", "net_pnl")}, k
span = a_dates
c_eq0 = 100000.0 + sum(v for d, v in c_pnl.items() if d < span[0])
scale = 100000.0 / c_eq0
results = {"A": {"pnl": a_pnl, "trades": a_tr, "oos_dates": P.split(a_dates)[1]},
           "C": {"pnl": {d: v * scale for d, v in c_pnl.items()}, "trades": c_tr, "oos_dates": P.split(c_dates)[1]}}
comb = P.combined(results, res["weights"], daily, {"A": a_dates, "C": c_dates})
res["combined_rescaled"] = {"c_equity_at_span_start": round(c_eq0, 2), "c_scale": round(scale, 4), **comb}
P.OUT.write_text(json.dumps(res, indent=1, default=str))
print(json.dumps(res["combined_rescaled"], default=str))
