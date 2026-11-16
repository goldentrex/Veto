"""Preclear (09:36 arm -> 09:51 first-bar trigger) vs sleeve_orb at 09:51 (the backtest A rule) on real bars.

Same symbols and sides expected on every session; qty may only be smaller (preclear never upsizes).
Gate and reviews are bypassed on purpose (APPROVE, require_review off): this checks the trigger logic only.
  python backtest/preclear_equivalence.py --from 2026-10-19 --to 2026-11-16 --out runs/2026-11-16/h3/equivalence.json
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import cycle  # noqa: E402
import risk_gate  # noqa: E402
from veto import calendar as vcal, preclear as vp, sleeve_orb, sleeve_util as U  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", required=True)
    ap.add_argument("--to", dest="end", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cycle.ALLOW_NETWORK = True
    pol = risk_gate.load_policy()
    pol_nr = {**pol, "preclear": {**(pol.get("preclear") or {}), "require_review": False}}
    uni = yaml.safe_load((cycle.ROOT / "config" / "universe.yaml").read_text())
    umeta, codes = U.universe_meta(uni), U.stock_codes(uni)
    syms = list(dict.fromkeys(codes + ["SPY", "QQQ", "VIX"]))
    rows, d = [], date.fromisoformat(a.start)
    while d <= date.fromisoformat(a.end):
        if d.weekday() < 5:
            t36 = datetime.combine(d, datetime.min.time().replace(hour=9, minute=36), tzinfo=vcal.ET)
            t51 = t36 + timedelta(minutes=15)
            m = cycle.load_market(syms, pol, now=t36)
            if m["sources"]["synthetic"] or not any(len(U.today_session(m["intraday"].get(c))) and
                                                    U.today_session(m["intraday"][c]).index[0].date() == d
                                                    for c in codes):
                d += timedelta(days=1)
                continue
            st = {"total_equity": 100000.0, "positions": [], "account_id": "X", "session": "regular",
                  "now_ts": t36.timestamp()}
            st["regime"] = cycle.compute_regime(m["daily"], umeta, pol, st)
            m.update(state=st, universe=uni, universe_meta=umeta, orb_candidates=codes)
            props = vp.candidates(m, pol)
            ver = [{"proposal_id": p["proposal_id"], "verdict": "APPROVE", "adjusted_qty": p["qty"]} for p in props]
            doc = {"intents": vp.arm(props, ver, d.isoformat(), t36, pol_nr)}
            m2 = cycle.load_market(syms, pol, now=t51)
            st2 = {**st, "now_ts": t51.timestamp()}
            m2.update(state=st2, universe=uni, universe_meta=umeta, orb_candidates=codes)
            got, _ = vp.step(doc, m2, pol_nr, t51, st2)
            ref = sleeve_orb.generate(m2, pol)
            g = {p["symbol"]: (p["side"], round(p["price"], 2), p["qty"]) for p in got}
            r = {p["symbol"]: (p["side"], round(p["price"], 2), p["qty"]) for p in ref}
            same = {k: v[:2] for k, v in g.items()} == {k: v[:2] for k, v in r.items()}
            rows.append({"date": d.isoformat(), "regime": st["regime"], "armed": len(props), "same_entries": same,
                         "qty_never_larger": all(g[k][2] <= r[k][2] for k in g if k in r),
                         "preclear": g, "sleeve_orb": r})
        d += timedelta(days=1)
    res = {"sessions": len(rows), "same_entries": sum(r["same_entries"] for r in rows),
           "qty_never_larger": all(r["qty_never_larger"] for r in rows),
           "entries": sum(len(r["preclear"]) for r in rows), "rows": rows}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
