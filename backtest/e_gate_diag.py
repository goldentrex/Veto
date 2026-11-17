#!/usr/bin/env python3.11
"""Diagnostics for the declared K1 context variants (no change to the primary evaluation):
which gate rules fire on E proposals, in which era, and how far gross drifts above the 45% rank cap."""
from __future__ import annotations
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backtest"))
import protocol_run as pr                            # noqa: E402
import run as bt                                     # noqa: E402
import sleeve_e_run as se                            # noqa: E402
from veto import sleeve_etf_rs as E                   # noqa: E402


def main():
    policy = bt.backtest_policy()
    daily, _, _ = se.load_e()
    spy_dates = [d.date() for d in daily["SPY"].index]
    weeks = {}
    for d in spy_dates:
        weeks.setdefault(pd.Timestamp(d).isocalendar()[:2], []).append(d)
    rank_days = []
    for wk in sorted(weeks):
        d = weeks[wk][-1]
        if d >= pr.END:
            continue
        if E.targets({s: df[df.index <= pd.Timestamp(d)] for s, df in daily.items()},
                     pd.Timestamp(d), 100000.0, se.CFG) is not None:
            rank_days.append(d)
    dates = [d for d in spy_dates if d >= rank_days[0]]
    run = se.run_e(daily, dates, rank_days, fill="open", gate=True, policy=policy)
    plain = se.run_e(daily, dates, rank_days, fill="open")
    by_rule, by_era = {}, {"pre2010": {}, "2010plus": {}}
    # re-evaluate to capture rule ids: rerun with a wrapper is heavy; instead recompute proposals per rank day
    from veto.proposals import build_proposal
    import risk_gate, math
    pos_qty = {}
    for date in rank_days:
        panel = {s: df[df.index <= pd.Timestamp(date)] for s, df in daily.items()}
        eq = plain["equity"][date]
        res = E.targets(panel, pd.Timestamp(date), eq, se.CFG)
        if res is None:
            continue
        now_ts = float(pd.Timestamp(date).timestamp())
        state = pr.base_state(eq, "15:30", now_ts, "FULL")
        for sym in res["top"]:
            r = res["rows"][sym]
            if r["shares"] < 1:
                continue
            p = build_proposal(symbol=sym, side="BUY", qty=r["shares"], price=r["close"],
                               stop_price=r["sma100"], sleeve="E", quote_ts=now_ts, market_cap=1e11,
                               asset_class="etf", expected_edge_usd=r["shares"] * r["close"] * r["sigma"] / math.sqrt(52),
                               account_id="COMP_BT", hold_overnight=True, session="regular")
            v = risk_gate.evaluate(p, state, policy)
            era = "pre2010" if date.year < 2010 else "2010plus"
            for x in v["rules"]:
                if not x["passed"]:
                    by_rule[x["rule"]] = by_rule.get(x["rule"], 0) + 1
                    by_era[era][x["rule"]] = by_era[era].get(x["rule"], 0) + 1
    gross = list(plain["gross"].values())
    out = {"gate_failed_rule_counts": by_rule, "by_era": by_era,
           "gross_pct": {"mean": round(sum(gross) / len(gross) * 100, 2),
                         "max": round(max(gross) * 100, 2),
                         "days_over_45": sum(1 for g in gross if g > 0.45),
                         "days_over_60": sum(1 for g in gross if g > 0.60),
                         "n_days": len(gross)}}
    (ROOT / "backtest" / "e_gate_diag.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
