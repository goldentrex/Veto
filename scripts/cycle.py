#!/usr/bin/env python3.11
"""VETO cycle orchestrator. One phase per invocation; deterministic, fail-closed, NO live orders.

  python3.11 scripts/cycle.py --phase {premarket,orb,monitor,swing,flatten,postmortem,stops} \
      --account-state state/account.json [--policy config/policy.yaml] [--now ISO8601] [--dry-run]

Builds calendar + regime context, loads candles (Moomoo JSON / yfinance cache / labelled synthetic),
runs the phase's sleeves, passes EVERY proposal through scripts/risk_gate.py, and appends every
decision (incl. NO_ACTION/SKIP/HOLD/VETO with rule IDs) to runs/<date>/decisions.jsonl. Unfiltered
proposals go to the shadow book. Prints compact JSON only. With the shipped policy
(trading_enabled=false, account PENDING_DISCOVERY) the gate VETOs everything -> action BLOCKED_BY_GATE.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import math
from functools import partial
import time
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import risk_gate                                   # noqa: E402
from risk_gate import moomoo_quotes                # noqa: E402
import sentinel                                    # noqa: E402
import cloud_sync                                  # noqa: E402
import broker_bridge                               # noqa: E402
from veto import calendar as vcal                  # noqa: E402
from veto import data, indicators, regime, ledger, shadow, attribution, sleeve_util as U  # noqa: E402
from veto import sleeve_orb, sleeve_index_momentum, sleeve_swing, sleeve_event  # noqa: E402
from veto.proposals import exit_proposal, build_proposal  # noqa: E402
from veto import execution, exits as vexits         # noqa: E402
from veto import preclear as vpre                   # noqa: E402
from veto import committee as vcommittee            # noqa: E402
import notify                                       # noqa: E402

PHASES = ["premarket", "preclear", "orb", "monitor", "swing", "flatten", "postmortem", "stops"]
ALLOW_NETWORK = True   # set False by --offline for a reproducible synthetic dry run


def _load_yaml(p):
    with open(p) as fh:
        return yaml.safe_load(fh)


def load_extra_symbols(path):
    if not path:
        return []
    payload = json.loads(Path(path).read_text())
    symbols = payload.get("symbols") if isinstance(payload, dict) else None
    if not isinstance(symbols, list) or not symbols:
        raise ValueError("extra-symbol response must contain a non-empty symbols list")
    out = []
    for value in symbols:
        if not isinstance(value, str):
            raise ValueError("extra symbol malformed")
        code = value.upper()
        if code.startswith("US."):
            code = code[3:]
        if not code or any(not (c.isascii() and (c.isalnum() or c in ".-")) for c in code):
            raise ValueError("extra symbol malformed")
        if code not in out:
            out.append(code)
    return out


def market_symbols(symbols, extra):
    return list(dict.fromkeys([*symbols, *extra]))


def _now(args):
    if args.now:
        dt = datetime.fromisoformat(args.now)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def build_state(account_state, cal, dt, day1_end=False):
    cs = vcal.calendar_state(dt, cal, day1_end=day1_end)
    state = dict(account_state or {})
    state.update({
        "now_et": cs["now_et"], "now_ts": cs["now_ts"], "session": cs["session"],
        "rth_open_et": cs["rth_open_et"], "rth_close_et": cs["rth_close_et"],
        "is_holiday": cs["is_holiday"], "outside_window": cs["outside_window"],
        "is_half_day": cs["is_half_day"], "in_event_blackout": cs["in_event_blackout"],
        "after_no_entry_et": cs["after_no_entry_et"], "after_flat_by_et": cs["after_flat_by_et"],
        "is_day1_end": day1_end,
    })
    state.setdefault("regime", "LOCKDOWN")
    state.setdefault("total_equity", 100000.0)
    state.setdefault("positions", [])
    state.setdefault("distinct_tickers_today", [])
    state.setdefault("orders_today", 0)
    state.setdefault("daily_pnl_pct", 0.0)
    state.setdefault("peak_equity", state["total_equity"])
    state.setdefault("losing_streak", 0)
    state.setdefault("winners_since_streak", 0)
    state.setdefault("stopped_out_today", [])
    return state, cs


def compute_regime(daily, universe_meta, policy, state):
    qqq = daily.get("QQQ")
    pnl = state.get("daily_pnl_pct")
    inp = {"daily_loss_stop_hit": pnl is not None and pnl <= policy["risk"]["R10"]["daily_loss_flatten_pct"]}
    if qqq is not None and len(qqq) >= 20:
        c = qqq["close"]
        inp["qqq_close"] = float(c.iloc[-1])
        inp["qqq_ema10"] = float(indicators.ema(c, policy["regime"]["ema_fast"]).iloc[-1])
        inp["qqq_ema20"] = float(indicators.ema(c, policy["regime"]["ema_slow"]).iloc[-1])
    closes = {code: df["close"] for code, df in daily.items() if len(df) >= 20}
    inp["breadth_pct"] = indicators.breadth_pct(closes, policy["regime"]["breadth_ema"])
    vix = daily.get("VIX")
    if vix is None:
        vix = daily.get("^VIX")
    if vix is not None and len(vix) >= 2:
        inp["vix"] = float(vix["close"].iloc[-1])
        prev = float(vix["close"].iloc[-2])
        inp["vix_day_change_pct"] = (inp["vix"] / prev - 1.0) * 100.0 if prev else 0.0
    state["regime_inputs"] = inp
    return regime.determine_posture(inp, policy)


def load_market(symbols, policy, want_intraday=True, want_daily=True, moomoo_dir=None, now=None, quotes_file=None):
    intraday, daily, quotes, sources = {}, {}, {}, {"real": 0, "synthetic": 0}
    for code in symbols:
        sym = f"US.{code}"
        mj = None
        if moomoo_dir:
            f = Path(moomoo_dir) / f"{code}.json"
            if f.exists():
                mj = json.loads(f.read_text())
        if want_daily:
            df, meta = data.get_candles(sym, "1d", "2y", moomoo_json=mj, allow_network=ALLOW_NETWORK, use_cache=ALLOW_NETWORK)
            if now is not None and len(df):
                index = df.index.tz_localize("America/New_York") if df.index.tz is None else df.index.tz_convert("America/New_York")
                df = df.copy()
                df.index = index
                df = df[index.date < now.astimezone(vcal.ET).date()]
            daily[code] = df
            sources["synthetic" if meta["synthetic"] else "real"] += 1
        if want_intraday:
            df, meta = data.get_candles(sym, "5m", "60d", moomoo_json=mj, allow_network=ALLOW_NETWORK, use_cache=ALLOW_NETWORK)
            if now is not None and len(df):
                index = df.index.tz_localize("America/New_York") if df.index.tz is None else df.index.tz_convert("America/New_York")
                df = df.copy()
                df.index = index
                df = df[index + pd.Timedelta(minutes=5) <= now]
            intraday[code] = df
            sources["synthetic" if meta["synthetic"] else "real"] += 1
            if len(df):
                bar_close_ts = float((df.index[-1] + pd.Timedelta(minutes=5)).timestamp())
                quotes[code] = {"price": float(df["close"].iloc[-1]), "quote_ts": bar_close_ts, "quote_source": "bar_close"}
                live = data.QUOTE_META.get(data.yahoo_symbol(sym)) if not meta["synthetic"] else None
                now_ts = now.timestamp() if now is not None else None
                if live and live.get("price") and live.get("quote_ts") and now_ts is not None \
                        and 0 <= now_ts - live["quote_ts"] <= policy["risk"]["R15"]["quote_max_age_seconds"]:
                    quotes[code] = {"price": float(live["price"]), "quote_ts": float(live["quote_ts"]),
                                    "quote_source": "yahoo_regular_market"}
    if not want_intraday and sources["real"] and ALLOW_NETWORK and now is not None:
        quotes.update(data.live_quotes(symbols, now.timestamp(), policy["risk"]["R15"]["quote_max_age_seconds"]))
    if quotes_file:
        quotes.update(moomoo_quotes(quotes_file, vcal.calendar_state(now, _load_yaml(ROOT / "config" / "calendar.yaml"))["session"]))
    if quotes and sources["real"] and ALLOW_NETWORK:
        try:
            caps = data.market_caps(list(quotes.keys()))
        except Exception:
            caps = {}
        for code, cap in caps.items():
            if cap and not quotes[code].get("market_cap"):
                quotes[code]["market_cap"] = cap
    return {"intraday": intraday, "daily": daily, "quotes": quotes, "sources": sources}


def load_prepared_market(prepared, symbols, policy, want_intraday=True, want_daily=True,
                         moomoo_dir=None, now=None, quotes_file=None):
    market = {"sources": prepared["sources"], "quotes": {}, "daily": {}, "intraday": {}}
    for kind, wanted in (("daily", want_daily), ("intraday", want_intraday)):
        if not wanted:
            continue
        for code in symbols:
            if code not in prepared[kind]:
                raise ValueError(f"prepared market is missing {kind} for {code}")
            frame = pd.read_json(io.StringIO(prepared[kind][code]), orient="split")
            if len(frame):
                frame.index = pd.to_datetime(frame.index, utc=True).tz_convert(vcal.ET)
                cutoff = frame.index.date < vcal.to_et(now).date() if kind == "daily" else \
                    frame.index + pd.Timedelta(minutes=5) <= now
                frame = frame[cutoff]
            market[kind][code] = frame
    market["quotes"] = {code: dict(prepared["quotes"][code]) for code in symbols if code in prepared["quotes"]}
    if quotes_file:
        for code, quote in moomoo_quotes(quotes_file, vcal.calendar_state(
                now, _load_yaml(ROOT / "config" / "calendar.yaml"))["session"]).items():
            market["quotes"].setdefault(code, {}).update(quote)
    return market


def reporting_symbols(cal, policy, et_date, explicit=None):
    if explicit is not None:
        return [c.strip().upper() for c in explicit.split(",") if c.strip()]
    return list(dict.fromkeys(e.get("symbol") or policy.get("sleeves", {}).get("D", {}).get("primary_symbol")
                             for e in cal.get("events", [])
                             if str(e.get("date")) == et_date and e.get("rule") == "trade_day_after_print"))


def event_candidates(market, policy, reporting_codes):
    """Derive sleeve-D event inputs from candles for names that printed the prior session."""
    out = []
    for code in reporting_codes:
        t = U.today_session(market["intraday"].get(code))
        d = market["daily"].get(code)
        if len(t) < 1 or d is None or len(d) < 1:
            continue
        atr14 = indicators.atr(d, 14)
        prior_close = float(d["close"].iloc[-1])
        open0 = float(t["open"].iloc[0])
        gap_atr = (open0 - prior_close) / atr14 if atr14 else 0.0
        orc = indicators.opening_range(t, 5)
        last = float(t["close"].iloc[-1])
        hi, lo = float(t["high"].max()), float(t["low"].min())
        rng = hi - lo
        q = U.get_quote(market, code)
        out.append({"code": code, "printed_yesterday": True, "gap_atr": gap_atr,
                    "gap_day_low": lo, "gap_day_high": hi, "last_price": last, "atr14": atr14,
                    "holds_5min_or": bool(orc and last > orc["high"]),
                    "close_top_quartile": bool(rng > 0 and (last - lo) / rng >= 0.75),
                    "quote_ts": q["quote_ts"], "market_cap": q["market_cap"], "asset_class": q["asset_class"]})
    return out


def core_beta_proposals(market, policy, state):
    cfg = policy.get("sleeves", {}).get("core_beta", {})
    if not cfg.get("enabled") or state.get("regime") != cfg.get("only_in_posture", "FULL"):
        return []
    eq = state.get("total_equity")
    out = []
    for code, pct in (("SPY", cfg.get("spy_pct", 15.0)), ("QQQ", cfg.get("qqq_pct", 10.0))):
        q = U.get_quote(market, code)
        price = q["price"]
        if not price or not eq:
            continue
        import math
        qty = math.floor(eq * pct / 100.0 / price)
        if qty < 1:
            continue
        d = market["daily"].get(code)
        atr14 = indicators.atr(d, 14) if d is not None else None
        stop = price - 2 * atr14 if atr14 else price * 0.97
        from veto.proposals import build_proposal
        out.append(build_proposal(symbol=code, side="BUY", qty=qty, price=price, stop_price=stop,
                                  sleeve="core_beta", quote_ts=q["quote_ts"], market_cap=q["market_cap"],
                                  asset_class="etf", expected_edge_usd=U.provisional_edge(qty, 0.5 * atr14 if atr14 else price * 0.01),
                                  account_id=state.get("account_id"), hold_overnight=True,
                                  session=state.get("session", "regular"), meta={"setup": "core_beta_overnight"}))
    return out


def _unwrap(payload, key):
    if isinstance(payload, dict):
        d = payload.get("data", payload)
        if isinstance(d, dict) and key in d:
            return d[key]
        if key in payload:
            return payload[key]
    return payload or []


def rehearsal_overlay(policy, practice_size="one-share"):
    """Practice-account rehearsal: pins R1 to practice_id, never touches trading_enabled.

    one-share: 1 share SPY/QQQ only. competition: policy sizing on a fixed $100,000 notional
    equity (any universe symbol), conservative tier and a fresh 0.5x earn-step regardless of
    the live policy tier or the practice balance. The live config/policy.yaml is never written.
    """
    p = dict(policy)
    p["mode"] = "rehearsal"
    p["rehearsal"] = dict(policy.get("rehearsal", {}) or {})
    p["rehearsal"]["practice_size"] = practice_size
    if practice_size == "competition":
        p["rehearsal"]["notional_equity"] = 100000.0
        p["rehearsal"]["force_qty"] = None
        p["rehearsal"]["symbols"] = None
        p = risk_gate.apply_risk_tier({**p, "risk_tier": "conservative"}, 0.5)
    else:
        p["rehearsal"].setdefault("force_qty", 1)
        p["rehearsal"].setdefault("symbols", ["SPY", "QQQ"])
    return p


def probe_proposal(market, state, code="SPY"):
    """Labelled PROBE entry for rehearsal only (exercises the pipe when no sleeve fires). Not a signal."""
    q = U.get_quote(market, code)
    price = q["price"]
    if not price:
        return None
    stop = round(price * 0.995, 2)
    qty = max(1, int(state["total_equity"] * 0.0025 / (price - stop)))
    return build_proposal(symbol=code, side="BUY", qty=qty, price=price, stop_price=stop, sleeve="A",
                          quote_ts=q["quote_ts"], market_cap=q["market_cap"], asset_class="etf",
                          expected_edge_usd=U.provisional_edge(qty, 0.5 * (price - stop)),
                          account_id=state.get("account_id"), session=state.get("session", "regular"),
                          meta={"setup": "PROBE", "probe": True})


def _fanouts_used(date):
    return sum(1 for r in ledger.read(date=date)
               if r.get("may_send") and not r.get("synthetic_data") and not r.get("precleared")
               and (r.get("risk_verdict") or {}).get("is_entry"))


def accounts_preflight(accounts_file, policy, date=None):
    """Premarket: re-list accounts (file from sim_trade_account_list) and report the competition match."""
    if not accounts_file or not Path(accounts_file).exists():
        report = {"status": "NOT_CHECKED", "competition_id": "PENDING_DISCOVERY",
                  "reason": "no --accounts file (pass the sim_trade_account_list output)"}
    else:
        report = risk_gate.discover_competition(risk_gate.load_account_list(accounts_file), policy)
    report["checked_ts"] = datetime.now(timezone.utc).isoformat()
    report["competition_account_exists"] = report["status"] == "FOUND"
    out = ledger.ROOT / "state" / "accounts_discovery.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))
    ledger.append(ledger.decision("premarket", "ACCOUNTS_PREFLIGHT", reason=report["status"],
                                  extra={"accounts_preflight": report}), date=date)
    return report


def mark_books(et_date, dt, book_path, acct, cal, phase, label=None, final=False, state=None, rehearsal=False):
    """Mark VETO / shadow / baseline at this cycle. Never blocks the cycle: a failure is logged, not raised."""
    try:
        start = str((cal.get("competition_window") or {}).get("trading_start"))
        rep = attribution.report(et_date, dt, book_path, acct, start, allow_network=ALLOW_NETWORK, label=label)
    except Exception as e:                       # marks are reporting only; exits/stops must still run
        return {"attribution_status": "ERROR", "error": str(e)[:200]}
    evidence = (state or {}).get("broker_evidence")
    pt = {**attribution.curve_point(rep), "phase": phase, "account_id": acct,
          "label": label or "LIVE", "synthetic_data": False, "rehearsal": rehearsal,
          "source": "broker_verified" if evidence else "unverified",
          "completed": bool(final and vcal.to_et(dt).strftime("%H:%M") >= vcal.rth_bounds(dt, cal)[1]),
          "broker_evidence": evidence, "equity": (state or {}).get("total_equity"),
          "session_opening": (state or {}).get("session_opening"), "session_pnl": (state or {}).get("session_pnl")}
    ledger.append(pt, path=ledger.ROOT / "runs" / et_date / "marks.jsonl")
    snap = ledger.ROOT / "state" / "attribution.json"
    snap.parent.mkdir(parents=True, exist_ok=True)
    snap.write_text(json.dumps(rep, indent=1, default=str))
    if final:
        (ledger.ROOT / "runs" / et_date).mkdir(parents=True, exist_ok=True)
        (ledger.ROOT / "runs" / et_date / "attribution.json").write_text(json.dumps(rep, indent=1, default=str))
    return {k: rep[k] for k in ("attribution_status", "reasons", "veto_minus_shadow", "attribution",
                                "attributed_to_vetoes_usd", "attributed_to_vetoes_r", "attributed_to_vetoes_n",
                                "residual_execution_usd")} | {
        "veto_pnl": rep["veto_book"]["pnl"], "veto_n": rep["veto_book"]["n"], "veto_r": rep["veto_book"]["r"],
        "shadow_pnl": rep["shadow_book"]["pnl"], "shadow_n": rep["shadow_book"]["n"], "shadow_r": rep["shadow_book"]["r"],
        "baseline_pnl": rep["baseline"].get("pnl"), "baseline_status": rep["baseline"]["status"]}


def postmortem_scorecards(dt, allow_network=True):
    """D2: rebuild scorecards at postmortem. Reporting only; a failure is logged, never raised."""
    try:
        from veto import scorecard as vscore
        card = vscore.build(runs_root=ledger.ROOT / "runs", orders_path=ledger.ROOT / "state" / "orders.json",
                            preclear_dir=ledger.ROOT / "state" / "preclear", now=dt, allow_network=allow_network)
        (ledger.ROOT / "state" / "scorecards.json").write_text(json.dumps(card, indent=1, default=str) + "\n")
        return {"analysts_n": {k: v["n_scored"] for k, v in card["analysts"].items()},
                "red_n": card["red_team"]["n"],
                "guard_n": {k: v["n"] for k, v in card["guard"].items()},
                "backfill_n": card["gate"]["backfill_n"]}
    except Exception as e:
        return {"error": str(e)[:200]}


def postmortem_lessons(et_date, dt, allow_network=True):
    """D3: merge today's ledger evidence into state/lessons.md (tighten-only, <=10, newest first).
    Loosening ideas go to QUESTIONS.md as proposed policy changes for the user. Never raises."""
    try:
        from veto import lessons as vlessons
        lessons, proposals, added = vlessons.postmortem(
            et_date, lessons_path=ledger.ROOT / "state" / "lessons.md",
            runs_root=ledger.ROOT / "runs", orders_path=ledger.ROOT / "state" / "orders.json",
            now=dt, allow_network=allow_network)
        if proposals:
            q = ledger.ROOT / "QUESTIONS.md"
            with open(q, "a") as fh:
                fh.write(f"\n## Proposed policy changes from postmortem {et_date} (user-only)\n")
                for pr in proposals:
                    fh.write(f"- [{pr['tag']}] {pr['text']} ({pr['ref']})\n")
        return {"added": added, "n_lessons": len(lessons), "policy_change_proposals": len(proposals)}
    except Exception as e:
        return {"error": str(e)[:200]}


def postmortem_tournament(dt, allow_network=True):
    """D4: champion vs challenger on scorecard metrics. Logged/scored only; never promotes."""
    try:
        from veto import tournament as vt
        out = vt.compare(runs_root=ledger.ROOT / "runs", orders_path=ledger.ROOT / "state" / "orders.json",
                         preclear_dir=ledger.ROOT / "state" / "preclear", now=dt, allow_network=allow_network)
        (ledger.ROOT / "state" / "tournament.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
        return {role: {"n_paired": r["paired"]["n_paired"], "recommendation": r["recommendation"]}
                for role, r in out["roles"].items()}
    except Exception as e:
        return {"error": str(e)[:200]}


def gate_all(proposals, state, policy, phase, date, dry_run):
    verdicts, decisions = [], []
    cap = (policy.get("fanout") or {}).get("max_per_day")
    used = _fanouts_used(date) if cap is not None else 0
    scorecards = None
    if (policy.get("committee") or {}).get("adaptive"):
        sc_path = ROOT / "state" / "scorecards.json"
        scorecards = json.loads(sc_path.read_text()) if sc_path.exists() else None
    for p in proposals:
        orig = p
        comm = None
        if vcommittee.applies(p, policy) and not p.get("precleared"):
            p, comm = vcommittee.gate_proposal(p, policy, scorecards)
        v = risk_gate.evaluate(p, state, policy)
        failed = [r["rule"] for r in v["rules"] if not r["passed"]]
        if p.get("committee_hold"):
            v = {**v, "verdict": "VETO", "dominant_action": "HOLD", "may_send": False,
                 "no_send_reason": "committee_hold: " + "; ".join(comm["reasons"])[:160]}
            failed.append("committee_hold")
        if policy.get("sentinel", {}).get("enabled", False) and v.get("is_entry") and any(sentinel.affects(f, p["symbol"], state.get("universe_meta", {}))
                                     for f in state.get("sentinel_flags", [])):
            v = {**v, "verdict": "VETO", "dominant_action": "HOLD", "may_send": False,
                 "no_send_reason": "sentinel_block_entries"}
            failed.append("sentinel_block_entries")
        if cap is not None and v.get("is_entry") and v["may_send"] and not p.get("synthetic_data") \
                and not p.get("precleared"):
            if used >= cap:
                v = {**v, "verdict": "VETO", "dominant_action": "HOLD", "may_send": False,
                     "no_send_reason": "fanout_cap"}
                failed.append("fanout_cap")
            else:
                used += 1
        verdicts.append({"proposal_id": v["proposal_id"], "symbol": v["symbol"], "side": v["side"],
                         "verdict": v["verdict"], "dominant_action": v["dominant_action"],
                         "original_qty": v["original_qty"], "adjusted_qty": v["adjusted_qty"],
                         "may_send": v["may_send"], "no_send_reason": v["no_send_reason"],
                         "failed_rules": failed, "advisory_rules": v.get("advisory_rules", []),
                         "freshness_hold": failed == ["R15"] and any(
                             r["rule"] == "R15" and r.get("reason") == "quote future-dated or stale"
                             for r in v.get("rules", [])),
                         "is_entry": v.get("is_entry"), "sleeve": p.get("sleeve"),
                         "setup": (p.get("meta") or {}).get("setup"), "price": p.get("price"),
                         "stop_price": p.get("stop_price"), "exit_reason": p.get("reason") or (p.get("meta") or {}).get("exit_reason"),
                         "parent_key": p.get("parent_key"), "precleared": bool(p.get("precleared")),
                         "conditional": bool((p.get("meta") or {}).get("conditional")),
                         "preclear_id": (p.get("meta") or {}).get("preclear_id")})
        action = v["dominant_action"] if v["verdict"] == "VETO" else v["verdict"]
        decisions.append(ledger.decision(phase, action, proposal_id=v["proposal_id"], symbol=v["symbol"],
                                         side=v["side"], qty=v["adjusted_qty"], rule_ids=failed,
                                         verdict=v["verdict"], dominant_action=v["dominant_action"],
                                         reason=v["no_send_reason"], extra={"sleeve": p.get("sleeve"),
                                                                          "may_send": v["may_send"],
                                                                          "account_id": state.get("account_id"),
                                                                          "label": (p.get("meta") or {}).get("label"),
                                                                          "committee": comm,
                                                                          "synthetic_data": p.get("synthetic_data", False),
                                                                          "precleared": bool(p.get("precleared")),
                                                                          "conditional": bool((p.get("meta") or {}).get("conditional")),
                                                                          "now_ts": state.get("now_ts"),
                                                                          "risk_verdict": v}))
        if policy.get("trading_enabled") and v["verdict"] in ("VETO", "DOWNSIZE"):
            notify.exception(v["verdict"], phase=phase, symbol=v["symbol"], proposal_id=v["proposal_id"],
                             rule_ids=failed, reason=v["no_send_reason"],
                             severity="high" if not v.get("is_entry") else "warn", date=date,
                             extra={"original_qty": v["original_qty"], "adjusted_qty": v["adjusted_qty"],
                                    "sleeve": p.get("sleeve")})
        if (p.get("meta") or {}).get("conditional") or not v.get("is_entry"):
            continue                          # exits are not shadow trades; conditionals shadow on (would-)trigger
        shadow.shadow_append({"proposal_id": p["proposal_id"], "symbol": p["symbol"], "side": p["side"],
                              "qty": orig["qty"], "entry_price": orig["price"], "stop": orig.get("stop_price"),
                              "sleeve": p.get("sleeve"), "unfiltered": True, "is_entry": True,
                              "verdict": v["verdict"], "adjusted_qty": v["adjusted_qty"],
                              "may_send": v["may_send"], "rules": failed, "phase": phase,
                              "account_id": state.get("account_id"), "label": (p.get("meta") or {}).get("label"),
                              "now_ts": state.get("now_ts"),
                              "committee": comm,
                              "synthetic_data": p.get("synthetic_data", False)}, date=date)
    for d in decisions:
        ledger.append(d, date=date)
    return verdicts, decisions


def run_phase(args):
    global ALLOW_NETWORK
    ALLOW_NETWORK = not getattr(args, "offline", False)
    policy = risk_gate.load_policy(args.policy)
    rehearsal = bool(getattr(args, "rehearsal", False))
    practice_size = getattr(args, "practice_size", None) or "one-share"
    if rehearsal:
        policy = rehearsal_overlay(policy, practice_size)
    universe = _load_yaml(ROOT / "config" / "universe.yaml")
    cal = _load_yaml(ROOT / "config" / "calendar.yaml")
    account_state = json.loads(Path(args.account_state).read_text()) if args.account_state and Path(args.account_state).exists() else {}
    dt = _now(args)
    date = dt.astimezone(timezone.utc).strftime("%Y-%m-%d")
    day1_end = args.day1_end
    state, cs = build_state(account_state, cal, dt, day1_end)
    et_date = vcal.to_et(dt).date().isoformat()
    state["audit_hold"] = bool(state.get("audit_hold")) or any(ledger.audit_status(path=ledger.runs_dir(date) / name)["status"] != "CLEAN"
                              for name in ("decisions.jsonl", "notifications.jsonl"))
    preparing = getattr(args, "prepare_market", None)
    prepared_path = getattr(args, "prepared_market", None)
    extra_symbols = load_extra_symbols(getattr(args, "extra_symbols_file", None))
    if preparing and (prepared_path or getattr(args, "broker", None) or getattr(args, "quotes", None) or rehearsal):
        raise ValueError("market preparation must run before broker/quote reads, without rehearsal")
    market_loader = load_market
    if prepared_path:
        prepared = json.loads(Path(prepared_path).read_text())
        age = dt.timestamp() - float(prepared["prepared_at"])
        if not math.isfinite(age) or not 0 <= age <= 120 or prepared["phase"] != args.phase \
                or prepared["et_date"] != et_date \
                or prepared["policy_sha256"] != hashlib.sha256(Path(args.policy).read_bytes()).hexdigest():
            reason = "prepared market is stale, future-dated or incompatible"
            ledger.append(ledger.decision(args.phase, "HOLD", reason=reason,
                                          extra={"now_ts": dt.timestamp()}), date=et_date)
            if policy.get("trading_enabled"):
                notify.exception("SNAPSHOT", phase=args.phase, severity="high", date=et_date, reason=reason)
            return {"phase": args.phase, "date": et_date, "action": "HOLD", "reason": reason,
                    "retry": "next tick with new preparation, quotes and broker capture",
                    "n_proposals": 0, "n_may_send": 0, "verdicts": [],
                    "trading_enabled": policy.get("trading_enabled"),
                    "autonomy_stage": int(policy.get("autonomy_stage", 1)),
                    "human_approval_required": int(policy.get("autonomy_stage", 1)) == 1}
        market_loader = partial(load_prepared_market, prepared)
    book = execution.Ledger(getattr(args, "orders", None) or execution.ORDERS_PATH)
    if rehearsal:
        acct = str(policy["accounts"]["practice_id"])
        state["account_id"] = acct
        if practice_size == "competition":
            state["total_equity"] = float(policy["rehearsal"]["notional_equity"])
            state["peak_equity"] = state["total_equity"]
        if et_date == str(cal["competition_window"].get("day0_rehearsal")):
            cs["outside_window"] = False
            state["outside_window"] = False
    if not rehearsal and str(state.get("account_id")) in ("", "None", "PENDING_DISCOVERY"):
        state["account_id"] = risk_gate.pinned_account(policy) or state.get("account_id")
    acct = str(state.get("account_id"))
    recovery, broker_snapshot = None, None
    recon_path = ROOT / "state" / "reconcile.json"
    if getattr(args, "broker", None):
        b_pos, b_ord, broker_snapshot = broker_bridge.load_snapshot(args.broker, acct, dt.timestamp())
        if broker_snapshot["status"] == "FRESH":
            if not rehearsal or practice_size != "competition":
                state["total_equity"] = broker_snapshot["total_equity"]
                state["peak_equity"] = max(float(state.get("peak_equity") or 0), state["total_equity"])
            book, recovery = execution.recover(acct, b_pos, b_ord, path=book.path, clock=lambda: dt.timestamp(),
                                                receipts=account_state.get("recovery_receipts"))
            if not rehearsal:
                state = broker_bridge.account_from_broker(state, broker_snapshot, book, b_pos, b_ord, dt)
                account_path = Path(args.account_state)
                tmp = account_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(state, indent=1))
                tmp.replace(account_path)
            recon_path.parent.mkdir(parents=True, exist_ok=True)
            recon_path.write_text(json.dumps({**recovery["reconcile"], "ts": broker_snapshot["observed_at"],
                                              "source": "fresh_broker_snapshot"}, indent=1))
        else:
            state["reconcile_hold"] = True
    if book.intents and not (recovery and not rehearsal):
        state["positions"] = book.state_positions(acct)
    if recovery:
        if rehearsal:
            state["positions"] += [{"symbol": f"US.{u['symbol']}", "qty": u["qty"], "sleeve": "manual",
                                    "intraday": False, "unmanaged": True} for u in recovery["reconcile"]["unmanaged"]]
        state["reconcile_hold"] = recovery["reconcile"]["hold_new_entries"]
        if recovery["reconcile"]["hold_new_entries"] and policy.get("trading_enabled"):
            notify.exception("RECONCILE", phase=args.phase, severity="high", date=et_date,
                             reason="hold_new_entries: broker state vs ledger mismatch",
                             extra={"unmanaged": len(recovery["reconcile"]["unmanaged"])})
    else:
        recon = json.loads(recon_path.read_text()) if recon_path.exists() else None
        if recon and recon.get("account_id") == acct and recon.get("hold_new_entries"):
            state["reconcile_hold"] = True
    umeta = U.universe_meta(universe)
    phase = args.phase
    pc_path = Path(getattr(args, "preclear_file", None) or vpre.path_for(ledger.ROOT, et_date))
    pc_doc = vpre.load(pc_path) if phase not in ("premarket", "preclear") else None
    pc_reason = vpre.incompatibility(pc_doc, et_date, acct, rehearsal, getattr(args, "label", None)) if pc_doc else None
    if pc_reason:
        pc_doc = None
        if pc_reason in ("account", "mode"):
            state["reconcile_hold"] = True
    pc_watch = [i["symbol"] for i in (pc_doc or {}).get("intents", []) if i["status"] in (vpre.ARMED, vpre.VETOED)
                and i.get("would_trigger") is None]
    proposals, extra = [], {}
    if pc_reason:
        extra["preclear_rejected"] = pc_reason
    preflight = accounts_preflight(getattr(args, "accounts", None), policy, date) if phase == "premarket" and not preparing else None

    skip_reason = ("holiday" if cs["is_holiday"] else "outside competition window" if cs["outside_window"]
                   else "market closed" if cs["session"] == "closed" else None)
    if skip_reason:
        market = {"sources": {"real": 0, "synthetic": 0}}
        extra = {"skip_reason": skip_reason}
    elif phase == "premarket":
        syms = market_symbols(list(umeta.keys()) + ["VIX"], extra_symbols)
        market = market_loader(syms, policy, want_intraday=True, want_daily=True, moomoo_dir=args.moomoo_dir, now=dt, quotes_file=getattr(args, "quotes", None))
        market["universe_meta"] = umeta
        state["regime"] = compute_regime(market["daily"], umeta, policy, state)
        baselines = {c: U.avg_first5_volume(market["intraday"].get(c), 14) for c in U.stock_codes(universe)}
        extra = {"watchlist": universe.get("watchlist_name"), "rvol_baselines_computed": len([v for v in baselines.values() if v]),
                 "regime_inputs_note": "VIX source UNCONFIRMED live; synthetic/offline labelled"}
    elif phase == "preclear":
        leaders = U.stock_codes(universe)
        wide = universe.get("groups", {}).get("orb_wide") or leaders
        probation = [str(r["symbol"]).upper() for r in universe.get("ipo_probation") or []]
        regime_syms = list(dict.fromkeys(leaders + ["SPY", "QQQ", "VIX"]))
        syms = market_symbols(list(dict.fromkeys(wide + probation + regime_syms)), extra_symbols)
        market = market_loader(syms, policy, want_intraday=True, want_daily=True, moomoo_dir=args.moomoo_dir, now=dt, quotes_file=getattr(args, "quotes", None))
        market.update({"universe": universe, "universe_meta": umeta, "state": state})
        # regime stays on the pre-adoption symbol set so adding ORB candidates cannot move breadth
        state["regime"] = compute_regime({s: market["daily"][s] for s in regime_syms if s in market["daily"]},
                                         umeta, policy, state)
        market["state"] = state
        market["orb_candidates"] = list(dict.fromkeys(wide + probation))
        proposals += vpre.candidates(market, policy)
        reporting = reporting_symbols(cal, policy, et_date, getattr(args, "reporting", None))
        if reporting:
            market["event_candidates"] = event_candidates(market, policy, reporting)
            proposals += sleeve_event.generate(market, policy)
    elif phase in ("orb", "monitor"):
        syms = U.stock_codes(universe) + policy["sleeves"]["B"]["symbols"] + ["QQQ", "VIX"] + pc_watch
        syms = market_symbols(list(dict.fromkeys(syms)), extra_symbols)
        market = market_loader(syms, policy, want_intraday=True, want_daily=True, moomoo_dir=args.moomoo_dir, now=dt, quotes_file=getattr(args, "quotes", None))
        market.update({"universe": universe, "universe_meta": umeta, "state": state})
        state["regime"] = compute_regime(market["daily"], umeta, policy, state)
        market["state"] = state
        if phase == "monitor":
            proposals += sleeve_index_momentum.generate(market, policy)
    elif phase == "swing":
        e_cfg = policy.get("sleeves", {}).get("E", {})
        e_syms = e_cfg.get("symbols", []) if e_cfg.get("enabled") and float(e_cfg.get("weight", 0)) > 0 else []
        syms = U.stock_codes(universe) + ["SPY", "QQQ", "VIX"] + universe.get("groups", {}).get("spdr_sectors", []) + e_syms
        syms = market_symbols(list(dict.fromkeys(syms)), extra_symbols)
        market = market_loader(syms, policy, want_intraday=False, want_daily=True, moomoo_dir=args.moomoo_dir, now=dt, quotes_file=getattr(args, "quotes", None))
        market.update({"universe": universe, "universe_meta": umeta, "state": state})
        # breadth stays on the pre-E symbol set so the core's ETFs cannot move the regime
        base_daily = {s: df for s, df in market["daily"].items() if s not in e_syms or s in ("SPY", "QQQ")}
        state["regime"] = compute_regime(base_daily, umeta, policy, state)
        market["state"] = state
        proposals += sleeve_swing.generate(market, policy)
        proposals += core_beta_proposals(market, policy, state)
        if e_syms:
            from veto import sleeve_etf_rs
            for sym in e_syms:
                sma = sleeve_etf_rs.sma100(market["daily"].get(sym))
                if sma is not None:
                    q = market.setdefault("quotes", {}).setdefault(sym, {})
                    q["trail_level"] = sma          # close-only E exit level for due_exits
            proposals += sleeve_etf_rs.generate(market, policy,
                                                due=sleeve_etf_rs.rebalance_due(book, acct, et_date))
    elif phase == "flatten" and book.intents:
        syms = market_symbols([risk_gate.split_symbol(p.get("symbol"))[1] for p in state["positions"]] or ["SPY"],
                              extra_symbols)
        market = market_loader(syms, policy, want_intraday=True, want_daily=False, moomoo_dir=args.moomoo_dir, now=dt, quotes_file=getattr(args, "quotes", None))
        market["universe_meta"] = umeta
        extra = {"flatten_deadline_et": vcal.flatten_deadline_et(dt, cal, "A")}
    elif phase == "flatten":
        syms = market_symbols([risk_gate.split_symbol(p.get("symbol"))[1] for p in state["positions"]] or ["SPY"],
                              extra_symbols)
        market = market_loader(syms, policy, want_intraday=True, want_daily=False, moomoo_dir=args.moomoo_dir, now=dt, quotes_file=getattr(args, "quotes", None))
        market["universe_meta"] = umeta
        scope_all = getattr(args, "flatten_scope", "intraday") == "all"
        for p in state["positions"]:
            code = risk_gate.split_symbol(p.get("symbol"))[1]
            if scope_all or p.get("sleeve") in ("A", "B", "D") or p.get("intraday"):
                q = U.get_quote(market, code)
                proposals.append(exit_proposal(symbol=code, side="SELL" if float(p.get("qty", 0)) > 0 else "BUY",
                                               qty=abs(int(p.get("qty", 0))), price=q["price"], sleeve=p.get("sleeve", "A"),
                                               quote_ts=q["quote_ts"], account_id=state.get("account_id"),
                                               reason="flat_by_close", session=state["session"]))
        extra = {"flatten_deadline_et": vcal.flatten_deadline_et(dt, cal, "A"),
                 "flatten_scope": getattr(args, "flatten_scope", "intraday")}
    elif phase == "stops" and book.intents:
        codes = list(dict.fromkeys([risk_gate.split_symbol(p.get("symbol"))[1] for p in state["positions"]]
                                   + pc_watch)) or ["SPY"]
        codes = market_symbols(codes, extra_symbols)
        market = market_loader(codes, policy, want_intraday=True, want_daily=False, moomoo_dir=args.moomoo_dir, now=dt, quotes_file=getattr(args, "quotes", None))
        market["universe_meta"] = umeta
        extra = {"stops_checked": len(book.soft_stops(acct)), "soft_stops": book.soft_stops(acct),
                 "note": "soft stops from ledger FILLED qty"}
    elif phase == "stops":
        stops_file = Path(getattr(args, "stops_file", None) or ROOT / "state" / "stops.json")
        stops = json.loads(stops_file.read_text()) if stops_file.exists() else []
        codes = list(dict.fromkeys([risk_gate.split_symbol(s.get("symbol"))[1] for s in stops] + pc_watch)) or ["SPY"]
        codes = market_symbols(codes, extra_symbols)
        market = market_loader(codes, policy, want_intraday=True, want_daily=False, moomoo_dir=args.moomoo_dir, now=dt, quotes_file=getattr(args, "quotes", None))
        market["universe_meta"] = umeta
        triggered = []
        for s in stops:
            code = risk_gate.split_symbol(s.get("symbol"))[1]
            q = U.get_quote(market, code)
            px, sp = q["price"], s.get("stop_price")
            if px is None or sp is None:
                continue
            hit = (s.get("side", "BUY") == "BUY" and px <= sp) or (s.get("side") == "SELL" and px >= sp)
            if hit:
                triggered.append(code)
                proposals.append(exit_proposal(symbol=code, side="SELL" if s.get("side", "BUY") == "BUY" else "BUY",
                                               qty=abs(int(s.get("qty", 0))), price=px, sleeve=s.get("sleeve", "A"),
                                               quote_ts=q["quote_ts"], account_id=state.get("account_id"),
                                               reason="soft_stop_triggered", session=state["session"]))
        extra = {"stops_checked": len(stops), "stops_triggered": triggered,
                 "note": "resting stops unsupported -> soft-stop poll (CONFIRMED)"}
    elif phase == "postmortem":
        market = market_loader(["SPY"], policy, want_intraday=False, want_daily=True, moomoo_dir=args.moomoo_dir, now=dt, quotes_file=getattr(args, "quotes", None))
        extra = {"decisions_today": len(ledger.read(date=date))}
        try:
            npath = ledger.runs_dir(date) / "notifications.jsonl"
            notifs = [json.loads(l) for l in npath.read_text().splitlines()] if npath.exists() else []
            high = [n for n in notifs if n.get("severity") == "high"]
            extra["exceptions"] = {"total": len(notifs), "high": len(high),
                                   "high_subjects": [n.get("symbol") or n.get("kind") for n in high][:10]}
        except Exception:
            pass
    else:
        market = {"sources": {"real": 0, "synthetic": 0}}

    if preparing:
        if skip_reason:
            return {"phase": phase, "action": "NO_ACTION", "skip_reason": skip_reason,
                    "data_sources": market["sources"]}
        prepared = {"phase": phase, "et_date": et_date, "prepared_at": dt.timestamp(),
                    "policy_sha256": hashlib.sha256(Path(args.policy).read_bytes()).hexdigest(),
                    "sources": market["sources"], "quotes": market.get("quotes", {}),
                    **{kind: {code: frame.to_json(orient="split", date_format="iso", date_unit="ns")
                              for code, frame in market.get(kind, {}).items()}
                       for kind in ("daily", "intraday")}}
        Path(preparing).write_text(json.dumps(prepared, separators=(",", ":")))
        return {"phase": phase, "action": "MARKET_PREPARED", "data_sources": market["sources"],
                "prepared_at": dt.timestamp()}

    if not getattr(args, "now", None) and not getattr(args, "offline", False):
        dt = _now(args)
        current_state, cs = build_state(state, cal, dt, day1_end)
        state.update(current_state)
    if getattr(args, "broker", None):
        _, _, broker_snapshot = broker_bridge.load_snapshot(args.broker, acct, dt.timestamp())
        if broker_snapshot["status"] != "FRESH":
            state["reconcile_hold"] = True
            if policy.get("trading_enabled"):
                notify.exception("SNAPSHOT", phase=phase, severity="high", date=et_date,
                                 reason=broker_snapshot["reason"])
    if getattr(args, "quotes", None) and not skip_reason:
        for code, quote in moomoo_quotes(args.quotes, state["session"]).items():
            market.setdefault("quotes", {}).setdefault(code, {}).update(quote)
    synthetic_data = market.get("sources", {}).get("synthetic", 0) > 0
    pc_events, agent_opportunities = [], []
    if pc_doc and not skip_reason:
        market.setdefault("state", state)
        # dry_run defaults True even for live cloud runs, so observation eligibility keys off
        # live evidence (real clock, network, broker snapshot), never the no-order flag.
        live_evidence = (not getattr(args, "offline", False) and not getattr(args, "now", None)
                         and bool(getattr(args, "broker", None)))
        if not synthetic_data and not rehearsal and not pc_doc.get("label") and live_evidence:
            agent_opportunities = vpre.agent_veto_candidates(pc_doc, market, policy, dt, state)
        pc_props, pc_events = vpre.step(pc_doc, market, policy, dt, state)
        proposals += pc_props
        for e in pc_events:
            if e["event"] == "preclear_would_trigger":
                shadow.shadow_append({"proposal_id": f"preclear:{e['id']}", "symbol": f"US.{e['symbol']}",
                                      "side": e["side"], "qty": e["qty"], "entry_price": e["price"],
                                      "stop": e["stop"], "sleeve": e["sleeve"], "unfiltered": True,
                                      "is_entry": True, "verdict": "VETO", "may_send": False,
                                      "now_ts": state.get("now_ts"),
                                      "vetoed_at_preclear": e["reason"], "label": pc_doc.get("label"),
                                      "synthetic_data": synthetic_data}, date=date)
            ledger.append(ledger.decision(phase, e["event"].upper(), reason=e.get("reason"),
                                          extra={**e, "label": pc_doc.get("label")}), date=date)
        vpre.save(pc_path, pc_doc)
        extra["preclear"] = vpre.summary(pc_doc)
    if rehearsal and getattr(args, "probe", None) and phase in ("orb", "monitor") and not skip_reason \
            and not any(p.get("is_entry", True) for p in proposals):
        pp = probe_proposal(market, state, args.probe)
        if pp:
            proposals.append(pp)
    if rehearsal and policy["rehearsal"].get("symbols"):
        allowed = set(policy["rehearsal"]["symbols"])
        dropped = [p["symbol"] for p in proposals if p.get("is_entry", True) and risk_gate.split_symbol(p["symbol"])[1] not in allowed]
        proposals = [p for p in proposals if not p.get("is_entry", True) or risk_gate.split_symbol(p["symbol"])[1] in allowed]
        if dropped:
            extra["rehearsal_dropped_non_spy_qqq"] = dropped
    flags = sentinel.active_flags(policy, dt.timestamp())
    state["sentinel_flags"], state["universe_meta"] = flags, umeta
    if flags:
        extra["sentinel"] = {"active_flags": len(flags), "early_cycle_requested": any(f["early_cycle"] for f in flags)}
        if not synthetic_data and not skip_reason:
            quotes = {c: q for c, q in market.get("quotes", {}).items()
                      if q.get("quote_ts") is not None and 0 <= dt.timestamp() - q["quote_ts"] <= policy["risk"]["R15"]["quote_max_age_seconds"]}
            extra["sentinel"]["stops_tightened"] = sentinel.tighten_stops(book, flags, umeta, quotes, acct)
            if book.intents:
                managed = book.state_positions(acct)
                state["positions"] = managed + [p for p in state["positions"] if p.get("unmanaged")]
    due = []
    if book.intents and not skip_reason:
        due = vexits.due_exits(book, dt, cal, policy, universe, market.get("quotes", {}), state,
                               account_id=acct, synthetic=synthetic_data)
        if phase == "flatten" and getattr(args, "flatten_scope", "intraday") == "all":
            covered = {e["parent_key"] for e in due}
            for it in book.open_entries(acct):
                q = book.open_qty(it["key"]) - book.pending_exit_qty(it["key"])
                if q >= 1 and it["key"] not in covered:
                    due.append({"parent_key": it["key"], "code": it["code"], "qty": int(q),
                                "reason": "flatten_all", "priority": 96})
        for e in due:
            parent = book.intents[e["parent_key"]]
            q = U.get_quote(market, e["code"]) if market.get("quotes") or market.get("intraday") else {}
            xp = exit_proposal(symbol=e["code"], side="SELL" if parent["side"] == "BUY" else "BUY", qty=e["qty"],
                               price=q.get("price") or parent.get("avg_fill_price"), sleeve=parent["sleeve"],
                               quote_ts=q.get("quote_ts"), account_id=acct, reason=e["reason"],
                               session=state["session"])
            xp["parent_key"] = e["parent_key"]
            xp["order_type"] = "market"
            if state["session"] in ("premarket", "afterhours") and xp.get("price"):
                xp["order_type"] = "limit"
                xp["price"] = round(float(xp["price"]) * (0.998 if xp["side"] == "SELL" else 1.002), 2)
            proposals.append(xp)
    for proposal in proposals:
        proposal["synthetic_data"] = synthetic_data
        if getattr(args, "label", None):
            proposal.setdefault("meta", {})["label"] = args.label
    verdicts, decisions = gate_all(proposals, state, policy, phase, date, args.dry_run)
    for candidate in agent_opportunities:
        # Counterfactual risk eligibility excludes the committee veto being measured.
        observation_policy = {**policy, "preclear": {**(policy.get("preclear") or {}), "require_review": False}}
        check = risk_gate.evaluate(candidate, state, observation_policy)
        sentinel_block = policy.get("sentinel", {}).get("enabled", False) and any(
            sentinel.affects(f, candidate["symbol"], umeta) for f in flags)
        eligible = bool(check["may_send"] and not state.get("reconcile_hold") and not sentinel_block)
        ledger.append({"proposal_id": "agent-veto:" + candidate["meta"]["preclear_id"],
                       "account_id": acct, "symbol": candidate["symbol"], "side": candidate["side"],
                       "sleeve": candidate["sleeve"], "qty": check["adjusted_qty"],
                       "entry_price": candidate["price"], "stop": candidate["stop_price"],
                       "now_ts": state["now_ts"], "eligible": eligible, "risk_verdict": check,
                       "reconcile_hold": bool(state.get("reconcile_hold")), "sentinel_block": bool(sentinel_block),
                       "model": "decision_local_agent_veto", "synthetic_data": False},
                      path=ledger.runs_dir(date) / "agent-veto.jsonl", date=date)
    n_may_send = sum(1 for v in verdicts if v["may_send"])
    if state.get("reconcile_hold"):
        for v in verdicts:
            if v["may_send"] and v.get("is_entry"):
                v["may_send"] = False
                v["no_send_reason"] = "reconcile mismatch -> HOLD new entries"
        n_may_send = sum(1 for v in verdicts if v["may_send"])
    new_intents = []
    if phase == "preclear" and not skip_reason:
        cond = [p for p in proposals if (p.get("meta") or {}).get("conditional")]
        prior = vpre.load(pc_path)
        if prior and prior.get("intents") and vpre.compatible(prior, et_date, acct, rehearsal,
                                                               getattr(args, "label", None)):
            extra["preclear"] = {**vpre.summary(prior), "note": "compatible intents already armed today; not re-armed"}
        elif state.get("reconcile_hold") or any(v.get("freshness_hold") for v in verdicts
                                                 if v.get("conditional")):
            extra["preclear_deferred"] = "freshness or reconciliation HOLD; retry with fresh evidence"
        else:
            pc_doc = {"et_date": et_date, "account_id": acct,
                      "mode": "rehearsal" if rehearsal else "competition",
                      "armed_now_et": state["now_et"], "label": getattr(args, "label", None),
                      "regime": state["regime"], "synthetic_data": synthetic_data,
                      "review_cap": (policy.get("fanout") or {}).get("max_per_day"),
                      "intents": vpre.arm(cond, verdicts, et_date, dt, policy, synthetic_data,
                                          getattr(args, "label", None))}
            vpre.save(pc_path, pc_doc)
            extra["preclear"] = vpre.summary(pc_doc)
        extra["preclear_path"] = str(pc_path)
    if rehearsal:
        slot = vcal.to_et(dt).strftime("%H") + ("00" if vcal.to_et(dt).minute < 30 else "30")
        force = policy["rehearsal"].get("force_qty")
        for v in verdicts:
            if not v["may_send"] or v.get("conditional"):
                continue
            if v.get("is_entry"):
                code = risk_gate.split_symbol(v["symbol"])[1]
                key = (execution.make_key(et_date, "orb", code, "1") if v.get("precleared") else
                       execution.make_key(et_date, phase, code, slot, "p" if v.get("setup") == "PROBE" else ""))
                px = round(float(v["price"]) * (1.001 if v["side"] == "BUY" else 0.999), 2)
                it, new = book.create_entry(key=key, account_id=acct, symbol=code, side=v["side"],
                                            qty=v["adjusted_qty"] if force is None else min(int(force), v["adjusted_qty"]),
                                            price=px,
                                            stop_price=v.get("stop_price"), sleeve=v.get("sleeve") or "A",
                                            proposal_id=v["proposal_id"],
                                            meta={"setup": v.get("setup"), "policy_qty": v["adjusted_qty"]},
                                            risk_pct=(policy["sleeves"].get(v.get("sleeve") or "A") or {}).get("risk_per_trade_pct"))
            else:
                ext = state["session"] in ("premarket", "afterhours")
                it, new = book.create_exit(v["parent_key"], min(v["adjusted_qty"], v["original_qty"]),
                                           v.get("exit_reason") or "exit",
                                           price=v.get("price") if ext else None,
                                           order_type="limit" if ext else "market", extended_hours=ext)
            if new and it:
                new_intents.append(it["key"])
        book.save()
    if extra.get("preclear_deferred") or broker_snapshot and broker_snapshot["status"] != "FRESH":
        action = "HOLD"
    elif not proposals:
        action = "NO_ACTION"
    elif phase == "preclear" and all((p.get("meta") or {}).get("conditional") for p in proposals):
        action = "PRECLEARED"
    elif rehearsal and book.outbox():
        action = "OUTBOX_READY"               # rehearsal: practice account (one-share or competition size)
    elif n_may_send:
        action = "READY_FOR_GUARD" if int(policy.get("autonomy_stage", 1)) == 2 else "READY_FOR_HUMAN_APPROVAL"
    else:
        action = "BLOCKED_BY_GATE"
    if rehearsal:
        extra.update({"mode": "REHEARSAL", "account_id": acct, "practice_size": practice_size,
                      "new_intents": new_intents,
                      "outbox": book.outbox(policy["accounts"].get("practice_market_id")),
                      "exits_due": due, "ledger_positions": book.net_positions(acct),
                      "reconcile_hold": bool(state.get("reconcile_hold")),
                      "broker_snapshot": broker_snapshot})
    if not skip_reason and not synthetic_data and not getattr(args, "offline", False):
        extra["attribution"] = mark_books(et_date, dt, book.path, acct, cal, phase,
                                          getattr(args, "label", None), final=phase == "postmortem", state=state, rehearsal=rehearsal)
    if phase == "postmortem" and not skip_reason:
        extra["scorecards"] = postmortem_scorecards(dt, allow_network=ALLOW_NETWORK and not getattr(args, "offline", False))
        extra["lessons"] = postmortem_lessons(et_date, dt, allow_network=ALLOW_NETWORK and not getattr(args, "offline", False))
        extra["tournament"] = postmortem_tournament(dt, allow_network=ALLOW_NETWORK and not getattr(args, "offline", False))
        extra["cloud_sync"] = cloud_sync.sync(root=ROOT, mount=getattr(args, "github_mount", None) or cloud_sync.DEFAULT_MOUNT,
                                              et_date=et_date, now=dt)

    if not decisions:
        ledger.append(ledger.decision(phase, action, reason=skip_reason or "no proposals this cycle",
                                      extra={"regime": state["regime"], "session": state["session"],
                                             "synthetic_data": synthetic_data, "now_ts": state["now_ts"]}), date=date)

    proposals_path = ledger.runs_dir(date) / f"{phase}_proposals.json"
    proposals_path.parent.mkdir(parents=True, exist_ok=True)
    proposals_path.write_text(json.dumps(proposals, separators=(",", ":"), default=str))
    if recovery and not rehearsal:
        account_path = Path(args.account_state)
        tmp = account_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1))
        tmp.replace(account_path)
    extra["audit_checkpoint"] = ledger.audit_status(date=date)
    if args.dry_run:
        ledger.append({"phase": phase, "action": action, "dry_run": True, "n_proposals": len(proposals),
                       "n_may_send": n_may_send, "verdicts": verdicts, "synthetic_data": synthetic_data,
                       "data_sources": market.get("sources", {}), "now_et": state["now_et"],
                       "session": state["session"], "skip_reason": skip_reason},
                      path=ledger.runs_dir(date) / "dryrun.jsonl")

    out = {"phase": phase, "date": date, "action": action, "regime": state["regime"],
           "session": state["session"], "now_et": state["now_et"], "data_sources": market.get("sources", {}),
           "synthetic_data": market.get("sources", {}).get("synthetic", 0) > 0,
           "n_proposals": len(proposals), "n_may_send": n_may_send, "verdicts": verdicts,
           "trading_enabled": policy.get("trading_enabled"), "account_pinned": risk_gate.pinned_account(policy) is not None,
           "autonomy_stage": int(policy.get("autonomy_stage", 1)),
           "human_approval_required": int(policy.get("autonomy_stage", 1)) == 1,
           "ledger": str(ledger.runs_dir(date) / "decisions.jsonl"), "proposals_file": str(proposals_path), **extra}
    if "regime_inputs" in state:
        out["regime_inputs"] = state["regime_inputs"]
    if preflight is not None:
        out["accounts_preflight"] = preflight
    if broker_snapshot is not None:
        out["broker_snapshot"] = broker_snapshot
    if recovery is not None:
        out["recovery"] = {"cold_start": recovery["cold_start"], "entries": recovery["entries"],
                           "exits": recovery["exits"], "stops": recovery["stops"],
                           "ignored_remarks": len(recovery["ignored_remarks"]), "merge": recovery["merge"],
                           "reconcile": {k: recovery["reconcile"][k] for k in
                                         ("status", "broker", "ledger", "mismatches", "unmanaged")}}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="VETO cycle orchestrator (no live orders)")
    ap.add_argument("--phase", required=True, choices=PHASES)
    ap.add_argument("--account-state", default=str(ROOT / "state" / "account.json"))
    ap.add_argument("--policy", default=str(ROOT / "config" / "policy.yaml"))
    ap.add_argument("--now", help="ISO8601 timestamp to fix the clock (reproducible dry run)")
    ap.add_argument("--moomoo-dir", help="dir of Moomoo candle JSON files <CODE>.json")
    ap.add_argument("--reporting", help="comma-separated codes that printed the prior session (sleeve D)")
    ap.add_argument("--day1-end", action="store_true", help="enforce R4 >=3 tickers deadline")
    ap.add_argument("--offline", action="store_true", help="skip yfinance; use labelled synthetic data")
    ap.add_argument("--dry-run", action="store_true", default=True)
    ap.add_argument("--rehearsal", action="store_true", help="practice account, outbox for MCP")
    ap.add_argument("--practice-size", choices=["one-share", "competition"], default="one-share",
                    help="rehearsal sizing: one-share (1 share SPY/QQQ) or competition "
                         "(policy size on fixed $100k notional equity, any universe symbol)")
    ap.add_argument("--probe", help="rehearsal only: labelled PROBE entry on this code if no sleeve fires")
    ap.add_argument("--orders", help="path to orders ledger (default state/orders.json)")
    ap.add_argument("--accounts", help="premarket: sim_trade_account_list JSON for the accounts preflight")
    ap.add_argument("--extra-symbols-file", help="broker_bridge.py symbols JSON to include fresh held symbols")
    ap.add_argument("--broker", help="dir with raw sim_trade_position_list (positions.json) and "
                                     "sim_trade_history_order_list (orders.json): rebuild state from the broker")
    ap.add_argument("--flatten-scope", choices=["intraday", "all"], default="intraday",
                    help="flatten phase: intraday sleeves only (15:50) or every position (Nov 27 12:45)")
    ap.add_argument("--quotes", help="raw quote_stock_quote JSON; overrides bar-close quotes")
    prepared = ap.add_mutually_exclusive_group()
    prepared.add_argument("--prepare-market", help="write historical market inputs before live broker/quote reads; no decisions")
    prepared.add_argument("--prepared-market", help="reuse recent phase-matched historical inputs without network loading")
    ap.add_argument("--label", help="label stored on preclear intents (e.g. REPLAY)")
    ap.add_argument("--preclear-file", help="preclear intents doc (default state/preclear/<et_date>.json)")
    ap.add_argument("--stops-file", help="soft-stop file for the stops phase (default state/stops.json)")
    ap.add_argument("--github-mount", help="postmortem: mounted repo copy for state sync (default /data/workspace/veto-repo; no-op without it)")
    args = ap.parse_args(argv)
    import time
    t0 = time.time()
    out = run_phase(args)
    out["wall_seconds"] = round(time.time() - t0, 2)
    if args.rehearsal:
        from broker_bridge import rehearsal_log
        rehearsal_log({"event": "cycle", "phase": out["phase"], "action": out["action"], "regime": out["regime"],
                       "wall_seconds": out["wall_seconds"], "data_sources": out["data_sources"],
                       "verdicts": [{k: v.get(k) for k in ("symbol", "side", "sleeve", "setup", "verdict",
                                                          "dominant_action", "failed_rules", "advisory_rules",
                                                          "may_send", "no_send_reason", "exit_reason", "price")}
                                    for v in out["verdicts"]],
                       "new_intents": out.get("new_intents"), "exits_due": out.get("exits_due"),
                       "reconcile_hold": out.get("reconcile_hold")})
    print(json.dumps(out, separators=(",", ":"), default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())