"""Backfill one session's VETO / shadow / SPY books from cached bars, labelled REPLAY.

  python3.11 scripts/backfill_attribution.py --date 2026-11-16

Curve points every 5 min over RTH (each point uses only entries, fills and bars known at that time),
then the close report at 16:10 ET. Baseline starts at that session's first 5-min open (REPLAY only; the
live baseline starts at the first competition open). Offline: cache only, no network.
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from veto import attribution, calendar as vcal, ledger  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="ET session date")
    ap.add_argument("--orders", default=str(ledger.ROOT / "state" / "orders.json"))
    ap.add_argument("--account", default="5297175")
    ap.add_argument("--label", default="REPLAY")
    ap.add_argument("--network", action="store_true")
    a = ap.parse_args(argv)
    d = datetime.fromisoformat(a.date).date()
    times = [datetime(d.year, d.month, d.day, h, m, tzinfo=vcal.ET)
             for h in range(9, 16) for m in range(0, 60, 5) if (h, m) >= (9, 35)] + \
            [datetime(d.year, d.month, d.day, 16, 0, tzinfo=vcal.ET)]
    out_dir = ledger.ROOT / "runs" / a.date
    out_dir.mkdir(parents=True, exist_ok=True)
    curve = []
    for t in times:
        rep = attribution.report(a.date, t, a.orders, a.account, a.date, allow_network=a.network, label=a.label)
        curve.append({**attribution.curve_point(rep), "phase": "replay"})
    close = attribution.report(a.date, datetime(d.year, d.month, d.day, 16, 10, tzinfo=vcal.ET), a.orders,
                               a.account, a.date, allow_network=a.network, label=a.label)
    close["note"] = (f"{a.label}: backfilled from cached 5-min bars; baseline starts at the {a.date} open "
                     f"(the live baseline starts at the first competition open)")
    (out_dir / "marks.jsonl").write_text("".join(json.dumps(c, default=str) + "\n" for c in curve))
    (out_dir / "attribution.json").write_text(json.dumps(close, indent=1, default=str))
    print(json.dumps({k: close[k] for k in ("et_date", "label", "attribution_status", "reasons", "veto_minus_shadow",
                                            "attribution", "attributed_to_vetoes_usd", "attributed_to_vetoes_r",
                                            "attributed_to_vetoes_n", "residual_execution_usd")}
                     | {"veto": {k: close["veto_book"][k] for k in ("pnl", "r", "n")},
                        "shadow": {k: close["shadow_book"][k] for k in ("pnl", "r", "n", "duplicates_folded")},
                        "baseline": close["baseline"], "points": len(curve)}, indent=1, default=str))


if __name__ == "__main__":
    main()
