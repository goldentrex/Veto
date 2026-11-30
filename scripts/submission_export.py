#!/usr/bin/env python3.11
"""Build the submission evidence pack and metrics from real repo/broker/cloud data.

Read-only: no broker calls, no cloud runs, no credits. Cloud data comes from the QCA
Forward API (schedule_runs + session.usage events). Before the window closes every
performance number is flagged provisional.

  python3.11 scripts/submission_export.py            # pull cloud + rebuild everything
  python3.11 scripts/submission_export.py --offline  # reuse submission/evidence/cloud-*.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import shutil
import sys
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "submission"
EVID = OUT / "evidence"
ET = ZoneInfo("America/New_York")
START_EQUITY = 100_000.0
ACCOUNT = "5830147"
SESSIONS = ["2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20",
            "2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27"]
WINDOW_CLOSE = datetime(2026, 11, 27, 18, 0, tzinfo=timezone.utc)  # 13:00 ET half-day


def ts(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def session_closed(date: str, now: datetime) -> bool:
    close_et = "13:00" if date == "2026-11-27" else "16:00"
    return now >= datetime.fromisoformat(f"{date}T{close_et}").replace(tzinfo=ET)


def daily_closes(points: list[dict], now: datetime) -> list[tuple[str, float]]:
    last: dict[str, float] = {}
    for p in sorted(points, key=lambda p: ts(p["ts"])):
        observed = ts(p["ts"])
        d = observed.astimezone(ET).date().isoformat()
        if d in SESSIONS and observed <= min(now, WINDOW_CLOSE) and session_closed(d, observed):
            last[d] = float(p["equity"])
    return [(d, last[d]) for d in SESSIONS if d in last and session_closed(d, now)]


def max_drawdown_pct(values: list[float]) -> float:
    peak, dd = -math.inf, 0.0
    for v in values:
        peak = max(peak, v)
        dd = min(dd, v / peak - 1.0)
    return dd * 100.0


def sharpe(closes: list[float], base: float) -> float | None:
    rets, prev = [], base
    for c in closes:
        rets.append(c / prev - 1.0)
        prev = c
    if len(rets) < 2:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    return None if var <= 0 else mean / math.sqrt(var) * math.sqrt(252)


def performance(points: list[dict], now: datetime) -> dict:
    points = [p for p in points if datetime(2026, 11, 17, 14, 30, tzinfo=timezone.utc)
              <= ts(p["ts"]) <= min(now, WINDOW_CLOSE)]
    points.sort(key=lambda p: ts(p["ts"]))
    closes = daily_closes(points, now)
    observed = [float(p["equity"]) for p in points]
    final = observed[-1] if observed else None
    dd = max_drawdown_pct([START_EQUITY] + observed) if observed else None
    ret = (final / START_EQUITY - 1.0) * 100.0 if final is not None else None
    completed = [d for d in SESSIONS if session_closed(d, now)]
    coverage = [d for d, _ in closes] == completed
    s = sharpe([c for _, c in closes], START_EQUITY) if coverage else None
    return {
        "start_equity": START_EQUITY,
        "final_equity": round(final, 3) if final is not None else None,
        "pnl_usd": round(final - START_EQUITY, 3) if final is not None else None,
        "return_pct": round(ret, 4) if ret is not None else None,
        "max_drawdown_pct": round(dd, 4) if dd is not None else None,
        "drawdown_note": "Observed broker polls only; gaps are not interpolated and may hide intraday drawdown.",
        "sharpe_annualized": None if s is None else round(s, 3),
        "sharpe_note": ("unavailable: incomplete session-close observations" if not coverage else
                        "undefined: fewer than 2 daily returns or zero variance") if s is None else None,
        "missing_daily_closes": [d for d in completed if d not in dict(closes)],
        "return_over_dd": None if dd in (None, 0) else round(ret / abs(dd), 3),
        "daily_closes": [{"date": d, "equity": e} for d, e in closes],
        "observed_points": len(observed),
        "first_observation": min((p["ts"] for p in points), default=None),
        "last_observation": max((p["ts"] for p in points), default=None),
    }


def spy_benchmark(now: datetime, offline: bool = False) -> dict:
    path = EVID / "spy-daily-bars.json"
    if offline:
        if not path.exists():
            return {"available": False, "error": "no cached SPY bars"}
        source = json.loads(path.read_text())
    else:
        import yfinance as yf
        df = yf.Ticker("SPY").history(start="2026-11-17", end="2026-11-28", interval="1d", auto_adjust=False)
        if df is None or df.empty:
            return {"available": False, "error": "no SPY bars"}
        source = {"captured_at": now.isoformat(), "source": "Yahoo Finance daily bars (yfinance)",
                  "bars": [{"date": i.date().isoformat(), "open": float(r["Open"]),
                            "close": float(r["Close"])} for i, r in df.iterrows()]}
        path.write_text(json.dumps(source, indent=1))
    rows = [r for r in source["bars"] if r["date"] in SESSIONS and session_closed(r["date"], now)]
    rows.sort(key=lambda r: r["date"])
    if not rows or rows[0]["date"] != SESSIONS[0]:
        return {"available": False, "error": "missing SPY entry-session bar"}
    entry = rows[0]["open"]
    closes = [r["close"] for r in rows]
    return {
        "available": True, "source": source["source"], "captured_at": source.get("captured_at"),
        "last_session": rows[-1]["date"],
        "entry": f"{rows[0]['date']} open {entry:.2f}", "exit": f"{rows[-1]['date']} close {closes[-1]:.2f}",
        "return_pct": round((closes[-1] / entry - 1.0) * 100.0, 4),
        "max_drawdown_pct": round(max_drawdown_pct([entry] + closes), 4),
        "pnl_usd_on_100k": round(START_EQUITY * (closes[-1] / entry - 1.0), 2),
        "note": "Unadjusted open-to-close price return on $100k; fractional shares, no fees or dividends.",
    }


def orders_and_fills() -> tuple[list[dict], list[dict]]:
    payload = json.loads((ROOT / "state/broker_live/orders.json").read_text())
    if payload.get("ret_code") != 0 or (payload.get("pagination") or {}).get("has_more"):
        raise ValueError("broker order history unsuccessful or incomplete")
    orders = payload["data"]["orders"]
    orders = [o for o in orders if datetime.fromtimestamp(int(o["create_time"]) / 1_000_000, ET)
              .date().isoformat() in SESSIONS]
    fills = [o for o in orders if float(o["cum_qty"]) > 0]
    return orders, fills


def closed_trade_summary(fills: list[dict]) -> dict:
    lots: dict[str, deque] = defaultdict(deque)
    round_trips = 0
    price_pnl = 0.0
    for order in sorted(fills, key=lambda o: int(o["update_time"])):
        symbol = str(order["symbol"]).upper()
        qty = int(order["cum_qty"])
        price = float(order["avg_fill_price"])
        if int(order["side"]) == 1:
            lots[symbol].append([qty, price])
            continue
        remaining = qty
        while remaining and lots[symbol]:
            lot = lots[symbol][0]
            matched = min(remaining, lot[0])
            price_pnl += matched * (price - lot[1])
            remaining -= matched
            lot[0] -= matched
            if lot[0] == 0:
                lots[symbol].popleft()
        if remaining < qty:
            round_trips += 1
    return {
        "round_trips": round_trips,
        "closed_trade_price_pnl_usd": round(price_pnl, 3),
        "price_pnl_note": "Filled-price P&L for matched buy/sell quantities; excludes fees and other account accounting effects.",
    }


def submission_status(now: datetime, final: bool, snapshot_observed_at: float) -> dict:
    window_closed = now >= WINDOW_CLOSE
    snapshot = datetime.fromtimestamp(snapshot_observed_at, timezone.utc)
    if final:
        state = "final_verified"
        note = "Window closed Nov 27 13:00 ET; post-close broker evidence verified."
    elif window_closed:
        state = "closed_window_unverified"
        note = (f"Trading window closed Nov 27 13:00 ET; last sealed broker observation is "
                f"{snapshot.isoformat()}. Post-close broker verification is unavailable, so performance remains provisional.")
    else:
        state = "window_open"
        note = "Provisional; the trading window is still open and final post-close evidence is not yet available."
    return {
        "state": state,
        "window_closed": window_closed,
        "post_close_broker_verified": final,
        "window_close_utc": WINDOW_CLOSE.isoformat(),
        "broker_snapshot_observed_at": snapshot.isoformat(),
        "snapshot_predates_close": snapshot < WINDOW_CLOSE,
        "snapshot_lag_hours": round((WINDOW_CLOSE.timestamp() - snapshot_observed_at) / 3600, 2),
        "note": note,
    }


def parse_verdict(payload: str | None):
    if not payload:
        return None
    m = re.search(r"\{.*\}", payload, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def pull_cloud() -> tuple[list[dict], dict]:
    sys.path.insert(0, str(ROOT / "scripts"))
    import qca_api as api
    from poll_broker import fetch_events

    ids = json.loads((ROOT / "agents" / "qca-ids.json").read_text())
    st, template = api.call("GET", "/api/v1/forward/templates/" + ids["templates"]["veto-desk-chief"])
    if st != 200:
        raise SystemExit(f"coordinator metadata: http {st}")
    metadata = template.get("metadata") or {}
    (EVID / "cloud-release.json").write_text(json.dumps({
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "template_id": ids["templates"]["veto-desk-chief"],
        "source_commit": metadata.get("source_commit"),
        "source_content_hash": metadata.get("source_content_hash"),
        "policy_version": metadata.get("policy_version"),
        "autonomy_stage": metadata.get("autonomy_stage"),
        "note": "Read-only coordinator metadata; not a full source or schedule verification.",
    }, indent=1))
    runs = []
    for name, sid in ids["schedules"].items():
        after = None
        while True:
            q = (f"/api/v1/forward/schedule_runs?identity_id={ids['identity_id']}&schedule_id={sid}"
                 f"&limit=100&order=desc" + (f"&after_id={after}" if after else ""))
            st, body = api.call("GET", q)
            if st != 200:
                raise SystemExit(f"schedule_runs {name}: http {st}")
            page = body.get("data", [])
            runs += [dict(r, schedule=name) for r in page]
            if not body.get("has_more") or not page:
                break
            after = page[-1]["id"]
    usage = {}
    for sess in sorted({r["session_id"] for r in runs if r.get("session_id")}):
        evs, after, st = fetch_events(sess, None)
        while st == 200 and len(evs) and len(evs) % 6000 == 0:
            batch, next_after, st = fetch_events(sess, after)
            if not batch or next_after == after:
                break
            evs.extend(batch)
            after = next_after
        if st != 200:
            raise SystemExit(f"events {sess}: http {st}")
        u = [e for e in evs if e.get("type") == "session.usage"]
        if u:
            last = max(u, key=lambda e: e.get("total_credits") or 0)
            usage[sess] = {k: last.get(k) for k in ("total_credits", "model_credits", "sandbox_runtime_credits",
                                                     "processed_at")}
    return runs, usage


def tick_record(r: dict) -> dict:
    v = parse_verdict(r.get("result_payload"))
    v = v if isinstance(v, dict) else None
    rec = {
        "scheduled_at": (r.get("trigger_context") or {}).get("scheduled_at") or r.get("triggered_at"),
        "schedule": r.get("schedule"), "run_id": r.get("id"), "session_id": r.get("session_id"),
        "status": r.get("status"), "duration_ms": r.get("duration_ms"),
        "error": r.get("error_message") or r.get("error"),
    }
    if v:
        for k in ("date", "now_et", "phase", "action", "status", "regime", "session", "n_candidates",
                  "n_proposals", "n_may_send", "orders_sent", "reconcile", "reason"):
            if k in v:
                rec["verdict_" + k if k == "status" else k] = v[k]
        rec["verdict"] = v
    elif r.get("result_payload"):
        rec["raw_payload"] = r["result_payload"][:4000]
    return rec


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="reuse cached cloud and SPY pulls")
    ap.add_argument("--final", action="store_true", help="require post-close broker evidence; never flips by date alone")
    args = ap.parse_args()
    now = datetime.now(timezone.utc)
    snapshot = json.loads((ROOT / "state/broker_live/snapshot.json").read_text())
    if snapshot["account_id"] != ACCOUNT:
        raise SystemExit("refusing evidence for a different account")
    for name, digest in snapshot["sha256"].items():
        if sha(ROOT / "state/broker_live" / f"{name}.json") != digest:
            raise SystemExit(f"broker bundle hash mismatch: {name}")
    if args.final and (now < WINDOW_CLOSE or snapshot["observed_at"] < WINDOW_CLOSE.timestamp()):
        raise SystemExit("final export requires the window to close and a broker snapshot observed after close")
    export_status = submission_status(now, args.final, snapshot["observed_at"])
    EVID.mkdir(parents=True, exist_ok=True)

    runs_path, usage_path = EVID / "cloud-runs.json", EVID / "cloud-usage.json"
    if args.offline:
        runs, usage = json.loads(runs_path.read_text()), json.loads(usage_path.read_text())
    else:
        runs, usage = pull_cloud()
        runs_path.write_text(json.dumps(runs, indent=1))
        usage_path.write_text(json.dumps(usage, indent=1))

    ticks = sorted((tick_record(r) for r in runs), key=lambda t: t["scheduled_at"] or "")
    with (EVID / "decision-log.cloud.jsonl").open("w") as fh:
        for t in ticks:
            fh.write(json.dumps(t, separators=(",", ":")) + "\n")

    local = []
    for f in sorted((ROOT / "runs").glob("2026-11-*/decisions.jsonl")):
        for line in f.read_text().splitlines():
            if line.strip():
                local.append(json.loads(line))
    with (EVID / "decision-log.local.jsonl").open("w") as fh:
        for d in local:
            fh.write(json.dumps(d, separators=(",", ":")) + "\n")

    history_src = ROOT / "state" / "broker_live" / "history.jsonl"
    points = [json.loads(l) for l in history_src.read_text().splitlines() if l.strip()]
    with (EVID / "equity-history.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ts_utc", "equity_usd"])
        for p in points:
            w.writerow([p["ts"], p["equity"]])

    orders, fills = orders_and_fills()
    cols = ["order_id", "symbol", "side", "order_type", "qty", "price", "cum_qty", "avg_fill_price",
            "status", "create_time", "update_time", "text"]
    with (EVID / "fills.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for o in fills:
            w.writerow(o)
    snap_dir = EVID / "broker-snapshot"
    snap_dir.mkdir(exist_ok=True)
    for name in ("snapshot.json", "funds.json", "positions.json", "orders.json"):
        src = ROOT / "state" / "broker_live" / name
        if src.exists():
            shutil.copy2(src, snap_dir / name)

    perf = performance(points, now)
    spy = spy_benchmark(now, args.offline)
    ledger = [json.loads(l) for l in (ROOT / "runs/cloud/ledger.jsonl").read_text().splitlines() if l.strip()]
    ledger_sessions = {}
    for r in ledger:
        sid = r.get("session_id")
        if sid:
            ledger_sessions[sid] = max(ledger_sessions.get(sid, 0), r.get("total_credits") or 0)
    ledger_credits = sum(ledger_sessions.values())
    sched_credits = sum(max(0, (u.get("total_credits") or 0) - ledger_sessions.get(s, 0))
                        for s, u in usage.items())
    if args.final and (not spy.get("available") or spy["last_session"] != SESSIONS[-1]):
        raise SystemExit("final export requires SPY bars through Nov 27")
    positions = json.loads((ROOT / "state/broker_live/positions.json").read_text())["data"]["positions"]
    if args.final:
        if any(float(p["qty"]) != 0 for p in positions):
            raise SystemExit("final export requires a flat competition account")
        if any(int(o["update_time"]) / 1_000_000 > WINDOW_CLOSE.timestamp() for o in fills):
            raise SystemExit("post-close fill updates require manual reconciliation before final export")
        funds = json.loads((ROOT / "state/broker_live/funds.json").read_text())
        final_equity = float(funds["data"]["total_asset"])
        perf.update(final_equity=round(final_equity, 3), pnl_usd=round(final_equity - START_EQUITY, 3),
                    return_pct=round((final_equity / START_EQUITY - 1) * 100, 4))
        perf["final_equity_note"] = "Verified post-close flat-account funds; no post-close fill updates."
        dd = max_drawdown_pct([START_EQUITY] + [float(p["equity"]) for p in points
                              if datetime(2026, 11, 17, 14, 30, tzinfo=timezone.utc) <= ts(p["ts"]) <= WINDOW_CLOSE] + [final_equity])
        perf["max_drawdown_pct"] = round(dd, 4)
        perf["return_over_dd"] = None if dd == 0 else round(perf["return_pct"] / abs(dd), 3)

    perf["equity_basis"] = "post_close_verified" if args.final else "last_sealed_observation"
    perf["final_equity_note"] = ("Verified post-close flat-account funds; no post-close fill updates." if args.final else
                                 "Last sealed broker observation; not a post-close verified final equity.")
    perf["snapshot_observed_at"] = datetime.fromtimestamp(snapshot["observed_at"], timezone.utc).isoformat()
    perf["window_closed"] = export_status["window_closed"]
    perf["post_close_verified"] = args.final
    if spy.get("available"):
        spy["comparison_note"] = ("Matched post-close window; broker and benchmark evidence both verified through Nov 27."
                                  if args.final else
                                  "SPY is marked through the latest completed session in the saved bars; Veto equity is the last sealed broker observation. Timestamps differ, so the difference is indicative, not a verified final alpha estimate.")

    from collections import Counter
    status = Counter(t["status"] for t in ticks)
    actions = Counter(t.get("action") or t.get("verdict_status") or "UNPARSED"
                      for t in ticks if t["status"] == "completed")
    by_date = Counter((t["scheduled_at"] or "")[:10] for t in ticks)
    closed = [d for d in SESSIONS if session_closed(d, now)]
    provisional = not args.final
    trade_summary = closed_trade_summary(fills)
    distinct_tickers = sorted({o["symbol"] for o in fills})
    metrics = {
        "generated_at": now.isoformat(timespec="seconds"),
        "provisional": provisional,
        "as_of_note": export_status["note"],
        "submission_status": export_status,
        "broker_observed_at": datetime.fromtimestamp(snapshot["observed_at"], timezone.utc).isoformat(),
        "account_id": ACCOUNT,
        "window": {"sessions": SESSIONS, "sessions_completed": closed, "n_completed": len(closed),
                   "n_total": len(SESSIONS), "window_closed": export_status["window_closed"],
                   "close_utc": WINDOW_CLOSE.isoformat(),
                   "post_close_broker_verified": args.final},
        "performance": perf,
        "spy_buy_hold": spy,
        "vs_spy_pct_points": (round(perf["return_pct"] - spy["return_pct"], 4)
                              if spy.get("available") and perf["return_pct"] is not None else None),
        "vs_spy_comparison": {
            "comparable": args.final,
            "note": spy.get("comparison_note", "SPY benchmark unavailable."),
        },
        "trading": {
            "orders": len(orders), "fills": len(fills),
            "fills_note": "Count of history orders with cum_qty > 0; not individual deals or closed round trips.",
            "distinct_tickers": distinct_tickers,
            "open_positions": sum(float(p["qty"]) != 0 for p in positions),
            **trade_summary,
        },
        "compliance": {
            "required_distinct_tickers": 3,
            "actual_distinct_tickers": len(distinct_tickers),
            "tickers": distinct_tickers,
            "meets_three_ticker_requirement": len(distinct_tickers) >= 3,
            "status": "met" if len(distinct_tickers) >= 3 else "not_met",
            "note": ("The slides require at least three distinct tickers. The observed account has filled orders in "
                     f"{len(distinct_tickers)} ({', '.join(distinct_tickers) or 'none'}). No trades were manufactured to conceal this limitation."),
        },
        "cloud": {
            "autopilot_and_schedule_runs": len(ticks), "run_status": dict(status),
            "completed_actions": dict(actions), "runs_by_utc_date": dict(sorted(by_date.items())),
            "sessions_metered": len(usage),
            "credits": {
                "ledger_runs": len(ledger), "ledger_credits": round(ledger_credits, 2),
                "scheduled_session_credits": round(sched_credits, 2),
                "total_measured": round(ledger_credits + sched_credits, 2),
                "by_session": usage,
                "note": "Measured lower bound, not account-wide billing: maximum cumulative credits per "
                        "unique session, union of local ledger and scheduled sessions. Delegated sessions "
                        "absent from both sources are not included. Model and sandbox fields can differ "
                        "from total by API rounding.",
            },
        },
        "decision_log": {"cloud_ticks": len(ticks), "local_records": len(local)},
        "git": {"head": _git("rev-parse", "--short", "HEAD"),
                "working_tree_modified": bool(_git("status", "--porcelain"))},
        "deployment": json.loads((EVID / "cloud-release.json").read_text()),
    }
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=1))

    manifest = {p.relative_to(OUT).as_posix(): sha(p) for p in sorted(EVID.rglob("*"))
                if p.is_file() and p.name != "MANIFEST.sha256.json"}
    (EVID / "MANIFEST.sha256.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps({"provisional": provisional, "status": export_status["state"],
                      "final_equity": perf["final_equity"], "return_pct": perf["return_pct"],
                      "spy": spy.get("return_pct"), "fills": len(fills),
                      "distinct_tickers": distinct_tickers, "ticks": len(ticks),
                      "credits_total": metrics["cloud"]["credits"]["total_measured"]}))
    return 0


def _git(*a: str) -> str | None:
    import subprocess
    try:
        return subprocess.check_output(["git", *a], cwd=ROOT, text=True).strip()
    except Exception:
        return None


if __name__ == "__main__":
    raise SystemExit(main())
