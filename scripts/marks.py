#!/usr/bin/env python3
"""Write state/marks.json: latest real 5m bar close and recent daily closes for the dashboard.

Symbols: SPY, QQQ plus every symbol in state/orders.json and runs/*/shadow.jsonl.
Synthetic fallbacks are never written; a symbol without real data is listed under "missing".
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import risk_gate  # noqa: E402
from veto import data, step as vstep  # noqa: E402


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
                    out.add(r["symbol"].split(".", 1)[-1])
    return sorted(out)


def policy_snapshot():
    pol = yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())
    cal = yaml.safe_load((ROOT / "config" / "calendar.yaml").read_text())
    # D6: snapshot the EFFECTIVE limits — tier + earn-step rebuilt from the ledger, never a step file
    eff = risk_gate.apply_risk_tier(pol, vstep.earn_multiplier([v for _, v in vstep.session_pnl_series()], pol))
    r = eff["risk"]
    snap = {"version": pol["version"], "trading_enabled": pol["trading_enabled"], "paper_only": pol["paper_only"],
            "autonomy_stage": pol["autonomy_stage"], "stop_orders_supported": pol["stop_orders_supported"],
            "accounts": pol["accounts"],
            "risk_tier": eff["risk_tier_active"], "earn_step": eff["earn_step"],
            "earn_the_size": pol.get("earn_the_size"),
            "risk_per_trade_pct": r["R7"]["risk_per_trade_pct"],
            "limits": {"orders_competition_cap": r["R5"]["competition_cap"], "orders_soft_stop": r["R5"]["orders_soft_stop"],
                       "single_notional_absolute_pct": r["R3"]["single_notional_absolute_pct"],
                       "single_notional_competition_cap_pct": r["R3"]["single_notional_competition_cap_pct"],
                       "portfolio_heat_max_pct": r["R8"]["portfolio_heat_max_pct"],
                       "daily_loss_halt_pct": r["R10"]["daily_loss_halt_pct"],
                       "daily_loss_flatten_pct": r["R10"]["daily_loss_flatten_pct"]},
            "friction": pol["friction"],
            "sleeves": {k: {"name": v.get("name"), "weight": v.get("weight"), "enabled": v.get("enabled")}
                        for k, v in pol["sleeves"].items() if k in ("A", "B", "C", "D")},
            "changelog": pol.get("changelog", []),
            "calendar": {"competition_window": cal["competition_window"], "holidays_closed": cal["holidays_closed"],
                         "half_days": cal["half_days"], "flatten_times_et": cal["flatten_times_et"],
                         "events": cal.get("events", []),
                         "phases": [{"phase": ph["phase"], "et": ph["et"]} for ph in cal["schedule"]["phases"]]}}
    (ROOT / "state" / "policy_snapshot.json").write_text(json.dumps(snap, indent=1, default=str) + "\n")


def practice_snapshot(cash_file, positions_file):
    cash = json.loads(Path(cash_file).read_text())
    cash = cash.get("data", cash)
    out = {"account_id": yaml.safe_load((ROOT / "config" / "policy.yaml").read_text())["accounts"]["practice_id"],
           "source": "mcp sim_trade_cash_info", "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "total_asset": float(cash["total_asset"]), "cash_balance": float(cash["balance"]),
           "market_value": float(cash["mv"])}
    if positions_file:
        pos = json.loads(Path(positions_file).read_text())
        pos = pos.get("data", pos)
        out["positions"] = [{"symbol": p["symbol"], "qty": float(p["qty"]), "cost_price": float(p.get("cost_price") or 0)}
                            for p in pos.get("positions", pos if isinstance(pos, list) else [])]
    (ROOT / "state" / "practice_account.json").write_text(json.dumps(out, indent=1) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--practice-cash", help="raw sim_trade_cash_info JSON for the practice account")
    ap.add_argument("--practice-positions", help="raw sim_trade_position_list JSON for the practice account")
    a = ap.parse_args()
    policy_snapshot()
    if a.practice_cash:
        practice_snapshot(a.practice_cash, a.practice_positions)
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
