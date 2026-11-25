#!/usr/bin/env python3.11
"""VETO deterministic risk gate.

Pure function: proposal + account_state + policy -> verdict JSON listing every rule R1-R20
with its value and limit. Verdict APPROVE / DOWNSIZE / VETO. Exit code 0 ONLY when an order
may be sent (verdict APPROVE/DOWNSIZE AND trading_enabled AND account pinned).

Code computes; LLMs judge. This module contains no LLM calls, no network, no I/O in evaluate().
Fail-closed: missing evidence -> HOLD/VETO, never an automatic order.
"""
from __future__ import annotations
import argparse
import json
import math
import sys
import time
from pathlib import Path

import yaml

PASS, DOWNSIZE, VETO, HOLD, SKIP = "PASS", "DOWNSIZE", "VETO", "HOLD", "SKIP"
RULE_IDS = [f"R{i}" for i in range(1, 21)]
DEFAULT_POLICY_PATH = Path(__file__).resolve().parent.parent / "config" / "policy.yaml"


def load_policy(path=None, session_pnls=None):
    p = Path(path) if path else DEFAULT_POLICY_PATH
    with open(p) as fh:
        policy = yaml.safe_load(fh)
    from veto import step as vstep
    if session_pnls is None:
        session_pnls = [v for _, v in vstep.session_pnl_series(account_id=policy["accounts"]["competition_id"])]
    return apply_risk_tier(policy, vstep.earn_multiplier(session_pnls, policy))


def apply_risk_tier(policy, step_mult):
    """D6: resolve risk_tier + earn-the-size step into the effective limits. Pure.

    Only R7 (A/C risk per trade), R8 heat and R10 daily halt/flatten change with the tier.
    Sleeve E, R3 single-symbol, R9 gross, R11 drawdown and R5 order counts never change.
    The step multiplier scales risk per trade only; R11/R12 halving still applies on top.
    The agent never sets risk_tier — it is a user-only switch in policy.yaml.
    """
    tier = policy.get("risk_tier", "conservative")
    tiers = policy.get("risk_tiers") or {}
    if tier not in tiers:
        raise ValueError(f"unknown risk_tier {tier!r}; expected one of {sorted(tiers)}")
    t = tiers[tier]
    p = dict(policy)
    p["risk"] = {k: (dict(v) if isinstance(v, dict) else v) for k, v in policy["risk"].items()}
    p["sleeves"] = {k: (dict(v) if isinstance(v, dict) else v) for k, v in policy.get("sleeves", {}).items()}
    mult = float(step_mult)
    if not 0 < mult <= 1:
        raise ValueError(f"earn-the-size multiplier must be in (0, 1], got {mult}")
    r7 = dict(p["risk"]["R7"])
    r7["risk_per_trade_pct"] = {**r7.get("risk_per_trade_pct", {}),
                                **{s: float(v) * mult for s, v in t["risk_per_trade_pct"].items()}}
    p["risk"]["R7"] = r7
    p["risk"]["R8"] = {**p["risk"]["R8"], "portfolio_heat_max_pct": float(t["portfolio_heat_max_pct"])}
    p["risk"]["R10"] = {**p["risk"]["R10"], "daily_loss_halt_pct": float(t["daily_loss_halt_pct"]),
                        "daily_loss_flatten_pct": float(t["daily_loss_flatten_pct"])}
    for s, v in t["risk_per_trade_pct"].items():
        if s in p["sleeves"]:
            p["sleeves"][s] = {**p["sleeves"][s], "risk_per_trade_pct": float(v) * mult}
    p["risk_tier_active"] = tier
    p["earn_step"] = mult
    return p


def _f(x, default=None):
    try:
        if x is None:
            return default
        value = float(x)
        return value if math.isfinite(value) else default
    except (TypeError, ValueError, OverflowError):
        return default


def _i(x, default=0):
    try:
        return int(x)
    except (TypeError, ValueError, OverflowError):
        return default


def hhmm_to_min(s):
    if not s or ":" not in str(s):
        return None
    h, m = str(s).split(":")[:2]
    return _i(h) * 60 + _i(m)


def split_symbol(sym):
    """Return (market, code). Accepts 'US.SPY' or bare 'SPY' (market defaults to US)."""
    s = str(sym or "").upper()
    if "." in s:
        mkt, code = s.split(".", 1)
        return mkt, code
    return "US", s


def _res(rule, passed, value, limit, action, reason):
    return {"rule": rule, "passed": bool(passed), "value": value, "limit": limit,
            "action": action, "reason": reason}


def build_context(proposal, state, policy):
    equity = _f(state.get("total_equity"))
    price = _f(proposal.get("price"))
    qty = _i(proposal.get("qty"))
    stop = _f(proposal.get("stop_price"))
    market, code = split_symbol(proposal.get("symbol"))
    regime = state.get("regime", "LOCKDOWN")
    postures = policy.get("regime", {}).get("postures", {})
    mult = _f(postures.get(regime, {}).get("risk_multiplier"), 0.0)
    is_entry = proposal["is_entry"]
    side = str(proposal.get("side", "BUY")).upper()
    session = state.get("session", proposal.get("session", "regular"))
    notional = (qty * price) if (qty and price) else 0.0
    risk_per_share = abs(price - stop) if (price is not None and stop is not None) else None
    positions = state.get("positions", []) or []
    open_heat = 0.0
    gross_usd = 0.0
    symbol_notional = 0.0
    heat_missing_stop = False
    for p in positions:
        pq = _f(p.get("qty"), 0.0)
        pc = _f(p.get("cost_price"))
        ps = _f(p.get("stop_price"))
        pmv = _f(p.get("market_val"), (pq * pc) if (pq and pc) else 0.0)
        gross_usd += abs(pmv or 0.0)
        if split_symbol(p.get("symbol"))[1] == code:
            symbol_notional += abs(pmv or 0.0)
        if pc is not None and ps is not None:
            open_heat += abs(pq) * abs(pc - ps)
        else:
            heat_missing_stop = True
    now_ts = _f(state.get("now_ts"))
    quote_ts = _f(proposal.get("quote_ts"), state.get("quote_ts"))
    return {
        "equity": equity, "price": price, "qty": qty, "stop": stop,
        "market": market, "code": code, "regime": regime, "mult": mult,
        "is_entry": is_entry, "side": side, "session": session,
        "notional": notional, "risk_per_share": risk_per_share,
        "positions": positions, "open_heat": open_heat, "gross_usd": gross_usd,
        "symbol_notional": symbol_notional, "heat_missing_stop": heat_missing_stop,
        "now_ts": now_ts, "quote_ts": quote_ts,
        "now_et": state.get("now_et"),
        "rth_open": state.get("rth_open_et", "09:30"),
        "rth_close": state.get("rth_close_et", "16:00"),
    }


# --- individual rules -------------------------------------------------------

def is_rehearsal(policy):
    return policy.get("mode") == "rehearsal"


def _norm(text):
    return " ".join(str(text or "").casefold().split())


def excluded_reason(account, policy):
    """Reason string if the account (by id or title) is on accounts.excluded, else None."""
    aid, title = str(account.get("account_id") or ""), _norm(account.get("account_title"))
    for ex in policy.get("accounts", {}).get("excluded") or []:
        if ex.get("account_id") and aid and str(ex["account_id"]) == aid:
            return ex.get("reason") or "excluded account id"
        pat = _norm(ex.get("title_contains"))
        if pat and pat in title:
            return ex.get("reason") or "excluded account title"
    return None


def is_competition_title(title, policy):
    words = [_norm(w) for w in (policy.get("accounts", {}).get("competition_match") or {}).get("title_contains_all") or []]
    t = _norm(title)
    return bool(words) and all(w and w in t for w in words)


def discover_competition(accounts, policy):
    """Apply the competition match to a sim_trade_account_list result. Never pins; reports only."""
    acc = policy.get("accounts", {})
    rule = acc.get("competition_match") or {}
    mids = {int(m) for m in rule.get("market_ids") or [100]}
    excluded, matches = [], []
    for a in accounts:
        row = {"account_id": str(a.get("account_id")), "account_title": a.get("account_title"),
               "market_id": a.get("market_id")}
        why = excluded_reason(a, policy)
        if why:
            excluded.append({**row, "reason": why})
            continue
        try:
            us = int(a.get("market_id")) in mids
        except (TypeError, ValueError):
            us = False
        if us and is_competition_title(a.get("account_title"), policy):
            matches.append(row)
    status, cid = "PENDING_DISCOVERY", "PENDING_DISCOVERY"
    if len(matches) == 1 and matches[0]["account_id"] == str(acc.get("practice_id")):
        status = "CONFLICT_PRACTICE"
    elif len(matches) == 1:
        status, cid = "FOUND", matches[0]["account_id"]
    elif len(matches) > 1:
        status = "AMBIGUOUS"
    pinned = acc.get("competition_id")
    return {"status": status, "competition_id": cid, "matches": matches, "excluded": excluded,
            "n_accounts": len(accounts), "pinned": pinned,
            "pin_matches_discovery": status == "FOUND" and str(pinned) == cid}


def pinned_account(policy):
    """Rehearsal pins the PRACTICE account and nothing else; normal mode pins the competition account."""
    acc = policy.get("accounts", {})
    pinned = acc.get("practice_id") if is_rehearsal(policy) else acc.get("competition_id")
    if not pinned or pinned == "PENDING_DISCOVERY":
        return None
    if is_rehearsal(policy) and pinned == acc.get("competition_id"):
        return None
    if excluded_reason({"account_id": pinned}, policy):
        return None
    return str(pinned)


def r1_account(proposal, state, policy, c):
    cfg = policy["risk"]["R1"]
    pinned = pinned_account(policy)
    pid = proposal.get("account_id")
    label = "practice" if is_rehearsal(policy) else "competition"
    if pinned is None:
        raw = policy.get("accounts", {}).get("practice_id" if is_rehearsal(policy) else "competition_id")
        why = excluded_reason({"account_id": raw}, policy) if raw else None
        return _res("R1", False, raw if why else None, f"pinned {label} id", VETO,
                    f"pinned account is excluded ({why}) -> fail-closed" if why
                    else "account not pinned (PENDING_DISCOVERY) -> fail-closed")
    if str(pid) != pinned:
        return _res("R1", False, pid, pinned, VETO, f"proposal account != pinned {label} account")
    if str(state.get("account_id")) != pinned:
        return _res("R1", False, state.get("account_id"), pinned, VETO,
                    f"account state != pinned {label} account")
    title = state.get("account_title")
    if title is not None:
        why = excluded_reason({"account_id": state.get("account_id"), "account_title": title}, policy)
        if why:
            return _res("R1", False, title, "not excluded", VETO, f"excluded account ({why})")
        if not is_rehearsal(policy) and not is_competition_title(title, policy):
            return _res("R1", False, title, "title contains qoder + challenge", VETO,
                        "account title does not match the competition rule")
    if c["market"] not in cfg.get("allowed_markets", ["US"]):
        return _res("R1", False, c["market"], cfg.get("allowed_markets"), VETO, "non-US market")
    ac = proposal.get("asset_class", "stock")
    if ac not in policy.get("allowed_asset_classes", ["stock", "etf"]):
        return _res("R1", False, ac, policy.get("allowed_asset_classes"), VETO, "forbidden asset class")
    if c["market"] in ("CC",) or ac in ("crypto", "future"):
        return _res("R1", False, ac, "stock/etf US", VETO, "crypto/futures forbidden")
    return _res("R1", True, f"{c['market']}.{c['code']}", "US stock/etf, pinned", PASS, "ok")


def r2_eligibility(proposal, state, policy, c):
    cfg = policy["risk"]["R2"]
    if not c["is_entry"]:
        return _res("R2", True, None, None, PASS, "exit: eligibility not re-applied")
    price = c["price"]
    mcap = _f(proposal.get("market_cap"))
    if price is None or mcap is None:
        return _res("R2", False, [price, mcap], "price+mktcap required", HOLD, "missing price/mktcap")
    if price < cfg["price_min_competition"] or mcap < cfg["mktcap_min_competition"]:
        return _res("R2", False, [price, mcap],
                    [cfg["price_min_competition"], cfg["mktcap_min_competition"]], VETO,
                    "below competition eligibility ($1 / $500M)")
    if price < cfg["price_min_internal"] or mcap < cfg["mktcap_min_internal"]:
        return _res("R2", False, [price, mcap],
                    [cfg["price_min_internal"], cfg["mktcap_min_internal"]], VETO,
                    "below internal eligibility ($10 / $5B)")
    return _res("R2", True, [price, mcap],
                [cfg["price_min_internal"], cfg["mktcap_min_internal"]], PASS, "eligible")


def r3_notional(proposal, state, policy, c):
    cfg = policy["risk"]["R3"]
    if not c["is_entry"]:
        return _res("R3", True, None, None, PASS, "exit: notional cap n/a")
    eq = c["equity"]
    if not eq or eq <= 0:
        return _res("R3", False, None, "equity>0", HOLD, "missing equity")
    cap = min(cfg["single_notional_internal_pct"], cfg["single_notional_absolute_pct"],
              cfg["single_notional_competition_cap_pct"])
    projected = c["symbol_notional"] + c["notional"]
    pct = projected / eq * 100.0
    if pct > cap:
        return _res("R3", False, round(pct, 3), cap, DOWNSIZE, "single-symbol notional over cap")
    return _res("R3", True, round(pct, 3), cap, PASS, "within notional cap")


def r4_tickers(proposal, state, policy, c):
    cfg = policy["risk"]["R4"]
    tickers = set(state.get("distinct_tickers_today", []) or [])
    tickers.add(c["code"])
    n = len(tickers)
    need = cfg["min_distinct_tickers"]
    day1_end = bool(state.get("is_day1_end", False))
    if day1_end and n < need:
        return _res("R4", False, n, need, VETO, "fewer than 3 distinct tickers by end of day 1")
    return _res("R4", True, n, need, PASS, "ok (deadline not reached)" if n < need else ">=3 tickers")


def r5_orders(proposal, state, policy, c):
    cfg = policy["risk"]["R5"]
    n = _i(state.get("orders_today"), 0)
    if n >= cfg["competition_cap"]:
        return _res("R5", False, n, cfg["competition_cap"], VETO, "competition 200/day cap reached")
    if n >= cfg["orders_hard_stop"]:
        return _res("R5", False, n, cfg["orders_hard_stop"], VETO, "hard order stop (180)")
    if n >= cfg["orders_soft_stop"]:
        return _res("R5", False, n, cfg["orders_soft_stop"], VETO, "soft order stop (60): halt new orders")
    return _res("R5", True, n, cfg["orders_soft_stop"], PASS, "under order limits")


def r6_positions(proposal, state, policy, c):
    cfg = policy["risk"]["R6"]
    if not c["is_entry"]:
        return _res("R6", True, None, None, PASS, "exit: position count n/a")
    syms = {split_symbol(p.get("symbol"))[1] for p in c["positions"]}
    new_symbol = c["code"] not in syms
    projected = len(syms) + (1 if new_symbol else 0)
    if projected > cfg["competition_cap"]:
        return _res("R6", False, projected, cfg["competition_cap"], VETO, "competition 100 position cap")
    if projected > cfg["max_open_positions_internal"]:
        return _res("R6", False, projected, cfg["max_open_positions_internal"], VETO,
                    "internal max 12 open positions")
    return _res("R6", True, projected, cfg["max_open_positions_internal"], PASS, "within position cap")


def r7_risk_per_trade(proposal, state, policy, c):
    cfg = policy["risk"]["R7"]
    if not c["is_entry"]:
        return _res("R7", True, None, None, PASS, "exit: risk-per-trade n/a")
    sleeve = proposal.get("sleeve", "A")
    base = _f(cfg["risk_per_trade_pct"].get(sleeve))
    if base is None:  # sleeve B uses vol targeting; skip fixed-fractional check
        return _res("R7", True, None, None, PASS, f"sleeve {sleeve} uses vol targeting, not fixed fractional")
    eq, rps = c["equity"], c["risk_per_share"]
    if not eq or eq <= 0 or rps is None or rps <= 0:
        return _res("R7", False, [eq, rps], "equity>0, valid stop", HOLD, "missing equity/stop distance")
    limit_pct = base * c["mult"]
    risk_pct = (c["qty"] * rps) / eq * 100.0
    if risk_pct > limit_pct + 1e-9:
        return _res("R7", False, round(risk_pct, 4), round(limit_pct, 4), DOWNSIZE,
                    "risk per trade over sleeve x regime limit")
    return _res("R7", True, round(risk_pct, 4), round(limit_pct, 4), PASS, "within risk budget")


def r8_heat(proposal, state, policy, c):
    cfg = policy["risk"]["R8"]
    eq = c["equity"]
    if not eq or eq <= 0:
        return _res("R8", False, None, "equity>0", HOLD, "missing equity")
    if c["heat_missing_stop"]:
        return _res("R8", False, None, "all positions have stops", HOLD, "open position missing stop")
    rps = c["risk_per_share"]
    new_risk = (c["qty"] * rps) if (c["is_entry"] and rps) else 0.0
    heat_pct = (c["open_heat"] + new_risk) / eq * 100.0
    limit_pct = cfg["portfolio_heat_max_pct"] * c["mult"]
    if heat_pct > limit_pct + 1e-9:
        return _res("R8", False, round(heat_pct, 4), round(limit_pct, 4), DOWNSIZE,
                    "portfolio heat over 3% x regime")
    return _res("R8", True, round(heat_pct, 4), round(limit_pct, 4), PASS, "within heat budget")


def r9_gross(proposal, state, policy, c):
    cfg = policy["risk"]["R9"]
    if not c["is_entry"]:
        return _res("R9", True, None, None, PASS, "exit: gross n/a")
    eq = c["equity"]
    if not eq or eq <= 0:
        return _res("R9", False, None, "equity>0", HOLD, "missing equity")
    overnight = bool(proposal.get("hold_overnight", False)) or c["session"] == "afterhours" \
        or proposal.get("sleeve") in ("C", "E", "core_beta")
    cap = cfg["gross_overnight_max_pct"] if overnight else cfg["gross_intraday_max_pct"]
    projected = (c["gross_usd"] + c["notional"]) / eq * 100.0
    if overnight and projected > 100.0 and not cfg.get("margin_overnight_allowed", False):
        return _res("R9", False, round(projected, 3), 100.0, VETO, "no margin overnight")
    if projected > cap:
        return _res("R9", False, round(projected, 3), cap, DOWNSIZE, "gross exposure over cap")
    return _res("R9", True, round(projected, 3), cap, PASS, "within gross cap")


def r10_daily_loss(proposal, state, policy, c):
    cfg = policy["risk"]["R10"]
    if c["is_entry"] and state.get("risk_data_hold"):
        return _res("R10", False, None, cfg["daily_loss_halt_pct"], HOLD, state["risk_data_hold"])
    pnl = _f(state.get("daily_pnl_pct"), 0.0)
    if pnl <= cfg["daily_loss_flatten_pct"]:
        if c["is_entry"]:
            return _res("R10", False, pnl, cfg["daily_loss_flatten_pct"], VETO,
                        "daily loss <= -1.5%: flatten + LOCKDOWN, no entries")
        return _res("R10", True, pnl, cfg["daily_loss_flatten_pct"], PASS, "flatten exit allowed")
    if pnl <= cfg["daily_loss_halt_pct"]:
        if c["is_entry"]:
            return _res("R10", False, pnl, cfg["daily_loss_halt_pct"], VETO,
                        "daily loss <= -1.0%: halt new entries")
        return _res("R10", True, pnl, cfg["daily_loss_halt_pct"], PASS, "exit allowed")
    return _res("R10", True, pnl, cfg["daily_loss_halt_pct"], PASS, "within daily loss limit")


def r11_drawdown(proposal, state, policy, c):
    cfg = policy["risk"]["R11"]
    if not c["is_entry"]:
        return _res("R11", True, None, None, PASS, "exit: drawdown sizing n/a")
    eq = c["equity"]
    peak = _f(state.get("peak_equity"), eq)
    dd = _f(state.get("current_drawdown_pct"))
    if dd is None and eq and peak and peak > 0:
        dd = (eq - peak) / peak * 100.0
    dd = _f(dd, 0.0)
    if dd <= cfg["drawdown_cash_pct"]:
        return _res("R11", False, round(dd, 3), cfg["drawdown_cash_pct"], VETO,
                    "drawdown <= -5%: CASH + human review")
    if dd <= cfg["drawdown_halve_pct"]:
        return _res("R11", False, round(dd, 3), cfg["drawdown_halve_pct"], DOWNSIZE,
                    "drawdown <= -3%: halve all sizes")
    return _res("R11", True, round(dd, 3), cfg["drawdown_halve_pct"], PASS, "within drawdown limit")


def r12_streak(proposal, state, policy, c):
    cfg = policy["risk"]["R12"]
    if not c["is_entry"]:
        return _res("R12", True, None, None, PASS, "exit: streak sizing n/a")
    streak = _i(state.get("losing_streak"), 0)
    winners = _i(state.get("winners_since_streak"), 0)
    if streak >= cfg["losing_streak_trigger"] and winners < cfg["halve_size_until_winners"]:
        return _res("R12", False, streak, cfg["losing_streak_trigger"], DOWNSIZE,
                    "3 consecutive losers: halve size until 2 winners")
    return _res("R12", True, streak, cfg["losing_streak_trigger"], PASS, "no active loser streak")


def r13_session(proposal, state, policy, c):
    cfg = policy["risk"]["R13"]
    sess = c["session"]
    otype = str(proposal.get("order_type", "limit")).lower()
    if sess in ("premarket", "afterhours"):
        if c["is_entry"] and cfg.get("extended_hours_exits_only", True):
            return _res("R13", False, sess, "exits only", VETO, "extended hours: exits only")
        if otype != "limit" and cfg.get("extended_hours_limit_only", True):
            return _res("R13", False, otype, "limit", VETO, "extended hours: limit orders only")
        return _res("R13", True, sess, "limit/exit", PASS, "extended-hours exit ok")
    if sess == "closed":
        return _res("R13", False, sess, "open session", VETO, "market closed")
    if c["is_entry"]:
        now = hhmm_to_min(c["now_et"])
        op = hhmm_to_min(c["rth_open"])
        cl = hhmm_to_min(c["rth_close"])
        if now is not None and op is not None and cl is not None:
            if now < op + cfg["no_new_entries_first_minutes_rth"]:
                return _res("R13", False, c["now_et"], f">= {c['rth_open']}+5min", VETO,
                            "no new entries in first 5 min of RTH")
            if now >= cl - cfg["no_new_entries_last_minutes_rth"]:
                return _res("R13", False, c["now_et"], f"< {c['rth_close']}-10min", VETO,
                            "no new entries in last 10 min of RTH")
    return _res("R13", True, sess, "RTH entry window", PASS, "session ok")


def r14_calendar(proposal, state, policy, c):
    if state.get("is_holiday"):
        return _res("R14", False, "holiday", "no runs", VETO, "Thanksgiving/holiday: market closed")
    if state.get("outside_window"):
        return _res("R14", False, "outside", "within competition window", VETO, "outside competition window")
    if c["is_entry"]:
        if state.get("in_event_blackout"):
            return _res("R14", False, "blackout", "no entries", VETO, "event blackout: no new entries")
        if state.get("after_no_entry_et"):
            return _res("R14", False, "late", "before no-entry cutoff", VETO, "after no-new-entry cutoff")
        if state.get("after_flat_by_et"):
            return _res("R14", False, "late", "before flat-by", VETO, "after flat-by time: no entries")
    return _res("R14", True, "ok", "calendar clear", PASS, "calendar ok")


def r15_freshness(proposal, state, policy, c):
    cfg = policy["risk"]["R15"]
    if proposal.get("synthetic_data"):
        return _res("R15", False, "synthetic", "verified market evidence", HOLD,
                    "synthetic data is not execution evidence")
    quantity = _f(proposal.get("qty"))
    if quantity is None or quantity <= 0 or quantity != c["qty"] or c["side"] not in ("BUY", "SELL"):
        return _res("R15", False, [quantity, c["side"]], "positive whole shares, BUY/SELL", HOLD,
                    "invalid quantity or side")
    if c["price"] is None or c["price"] <= 0:
        return _res("R15", False, c["price"], "finite positive price", HOLD, "invalid price")
    now, qts = c["now_ts"], c["quote_ts"]
    if now is None or qts is None:
        return _res("R15", False, [now, qts], "timestamps required", HOLD, "missing quote/now timestamp")
    age = now - qts
    if age < 0 or age > cfg["quote_max_age_seconds"]:
        return _res("R15", False, round(age, 1), [0, cfg["quote_max_age_seconds"]], HOLD,
                    "quote future-dated or stale")
    if c["is_entry"] and c["stop"] is None:
        return _res("R15", False, "stop_price", "finite stop", HOLD, "missing required stop")
    if c["equity"] is None:
        return _res("R15", False, "equity", "present", HOLD, "missing equity")
    meta = proposal.get("meta") or {}
    if c["is_entry"] and not meta.get("conditional") and (proposal.get("precleared") or
            meta.get("precleared") or meta.get("setup") == "orb_breakout"):
        from veto import preclear
        reason = (state.get("preclear_validation_hold") or
                  preclear.current_signal_hold(proposal, now, proposal.get("quote_price")) or
                  preclear.proposal_review_hold(proposal, policy))
        if reason:
            return _res("R15", False, "ORB entry", "current signal and unchanged reviewer responses", HOLD, reason)
    return _res("R15", True, round(age, 1), cfg["quote_max_age_seconds"], PASS, "quote fresh")


def r16_stop(proposal, state, policy, c):
    cfg = policy["risk"]["R16"]
    if not c["is_entry"]:
        return _res("R16", True, None, None, PASS, "exit: stop n/a")
    if not cfg.get("every_entry_has_stop", True):
        return _res("R16", True, None, None, PASS, "stop requirement disabled")
    stop, price = c["stop"], c["price"]
    if stop is None or stop <= 0 or price is None:
        return _res("R16", False, stop, "valid stop", VETO, "entry has no stop")
    if c["side"] == "BUY" and stop >= price:
        return _res("R16", False, stop, f"< {price}", VETO, "long stop must be below entry")
    if c["side"] == "SELL" and stop <= price:
        return _res("R16", False, stop, f"> {price}", VETO, "short stop must be above entry")
    return _res("R16", True, stop, "valid side", PASS,
                "soft stop required (resting unsupported)" if not policy.get("stop_orders_supported") else "stop ok")


def r17_no_avg_down(proposal, state, policy, c):
    cfg = policy["risk"]["R17"]
    if not c["is_entry"]:
        return _res("R17", True, None, None, PASS, "exit: n/a")
    if cfg.get("no_same_day_reentry_after_stop", True):
        if c["code"] in (state.get("stopped_out_today", []) or []):
            return _res("R17", False, c["code"], "not stopped today", VETO, "same-day re-entry after stop")
    if cfg.get("no_averaging_down", True):
        for p in c["positions"]:
            if split_symbol(p.get("symbol"))[1] == c["code"]:
                cost = _f(p.get("cost_price"))
                if cost is not None and c["price"] is not None and c["side"] == "BUY" and c["price"] < cost:
                    return _res("R17", False, c["price"], f">= {cost}", VETO, "averaging down forbidden")
    return _res("R17", True, None, None, PASS, "no averaging down / re-entry")


def r18_leveraged(proposal, state, policy, c):
    cfg = policy["risk"]["R18"]
    lev = proposal.get("leveraged_inverse") or c["code"] in cfg.get("leveraged_inverse_symbols", [])
    if not lev:
        return _res("R18", True, None, None, PASS, "not leveraged/inverse")
    if not c["is_entry"]:
        return _res("R18", True, None, None, PASS, "exit: leveraged n/a")
    if cfg.get("leveraged_inverse_intraday_only", True):
        if proposal.get("hold_overnight") or proposal.get("sleeve") in ("C", "E", "core_beta") \
                or c["session"] == "afterhours":
            return _res("R18", False, "overnight", "intraday only", VETO, "leveraged/inverse overnight forbidden")
    eq = c["equity"]
    if not eq or eq <= 0:
        return _res("R18", False, None, "equity>0", HOLD, "missing equity")
    pct = c["notional"] / eq * 100.0
    cap = cfg["leveraged_inverse_max_notional_pct"]
    if pct > cap:
        return _res("R18", False, round(pct, 3), cap, DOWNSIZE, "leveraged/inverse over 10% notional")
    return _res("R18", True, round(pct, 3), cap, PASS, "within leveraged cap")


def r19_friction(proposal, state, policy, c):
    cfg = policy["risk"]["R19"]
    if not c["is_entry"]:
        return _res("R19", True, None, None, PASS, "exit: edge check n/a")
    edge = _f(proposal.get("expected_edge_usd"))
    if edge is None:
        return _res("R19", False, None, "expected_edge_usd", SKIP, "missing expected edge -> SKIP")
    fr = policy.get("friction", {})
    notional = c["notional"]
    slip = notional * (_f(fr.get("slippage_bps_per_side"), 2) / 10000.0) * 2
    activity = min(c["qty"] * _f(fr.get("activity_fee_per_share_sold"), 0.000166),
                   _f(fr.get("activity_fee_cap_per_trade"), 8.30))
    cost = _f(fr.get("round_trip_fee_base"), 1.98) + slip + activity
    need = cfg["edge_multiple_of_round_trip_cost"] * cost
    if edge <= need:
        return _res("R19", False, round(edge, 4), round(need, 4), SKIP,
                    "expected edge <= 3x round-trip cost -> SKIP")
    return _res("R19", True, round(edge, 4), round(need, 4), PASS, "edge exceeds 3x cost")


def r20_fill_verification(proposal, state, policy, c):
    cfg = policy["risk"]["R20"]
    if c["is_entry"] and (state.get("reconcile_hold") or state.get("audit_hold")):
        return _res("R20", False, "mismatch", "clean reconciliation", HOLD, "broker reconciliation or audit integrity incomplete")
    if proposal.get("submitted_is_filled", False):
        return _res("R20", False, True, False, VETO, "submitted != filled: cannot assume fill on order ID")
    method = proposal.get("fill_verification")
    allowed = cfg.get("verify_fill_via", ["deals", "history"])
    if method is not None and method not in allowed:
        return _res("R20", False, method, allowed, VETO, "fill must be verified via deals/history")
    if not c["is_entry"]:
        if not c["qty"] or c["qty"] < 1 or c["side"] not in ("BUY", "SELL"):
            return _res("R20", False, [c["qty"], c["side"]], "positive whole shares", VETO, "invalid exit qty/side")
        held = 0.0
        for p in c["positions"]:
            if split_symbol(p.get("symbol"))[1] == c["code"] and not p.get("submitted_unverified", False):
                held += _f(p.get("qty"), 0.0)
        reducing = (c["side"] == "SELL" and held > 0) or (c["side"] == "BUY" and held < 0)
        if not reducing or c["qty"] > abs(held):
            return _res("R20", False, c["qty"], abs(held), VETO,
                        "exit qty exceeds verified FILLED position (or not reducing)")
        return _res("R20", True, c["qty"], abs(held), PASS, "exit within verified filled qty")
    for p in c["positions"]:
        if p.get("submitted_unverified", False):
            return _res("R20", False, p.get("symbol"), "verified fills only", HOLD,
                        "open position counted before fill verification")
    return _res("R20", True, method or "pending", allowed, PASS, "fill verification discipline ok")


EXIT_BINDING_RULES = ("R1", "R20")

RULE_FUNCS = [
    r1_account, r2_eligibility, r3_notional, r4_tickers, r5_orders, r6_positions,
    r7_risk_per_trade, r8_heat, r9_gross, r10_daily_loss, r11_drawdown, r12_streak,
    r13_session, r14_calendar, r15_freshness, r16_stop, r17_no_avg_down, r18_leveraged,
    r19_friction, r20_fill_verification,
]


def _downsize_targets(proposal, state, policy, c):
    """Compute the binding max qty from each DOWNSIZE-capable rule. Returns (max_qty, reasons)."""
    eq, price, rps = c["equity"], c["price"], c["risk_per_share"]
    targets = []
    if not eq or eq <= 0 or not price or price <= 0:
        return None, []
    cfg = policy["risk"]
    # R7
    sleeve = proposal.get("sleeve", "A")
    base = _f(cfg["R7"]["risk_per_trade_pct"].get(sleeve))
    if base is not None and rps and rps > 0:
        targets.append(math.floor(eq * (base / 100.0) * c["mult"] / rps))
    # R8
    if rps and rps > 0 and not c["heat_missing_stop"]:
        remaining = eq * (cfg["R8"]["portfolio_heat_max_pct"] / 100.0) * c["mult"] - c["open_heat"]
        targets.append(math.floor(max(0.0, remaining) / rps))
    # R3
    cap3 = min(cfg["R3"]["single_notional_internal_pct"], cfg["R3"]["single_notional_absolute_pct"],
               cfg["R3"]["single_notional_competition_cap_pct"])
    avail3 = eq * cap3 / 100.0 - c["symbol_notional"]
    targets.append(math.floor(max(0.0, avail3) / price))
    # R9
    overnight = bool(proposal.get("hold_overnight", False)) or c["session"] == "afterhours" \
        or proposal.get("sleeve") in ("C", "E", "core_beta")
    cap9 = cfg["R9"]["gross_overnight_max_pct"] if overnight else cfg["R9"]["gross_intraday_max_pct"]
    avail9 = eq * cap9 / 100.0 - c["gross_usd"]
    targets.append(math.floor(max(0.0, avail9) / price))
    # R18
    lev = proposal.get("leveraged_inverse") or c["code"] in cfg["R18"].get("leveraged_inverse_symbols", [])
    if lev:
        targets.append(math.floor(eq * cfg["R18"]["leveraged_inverse_max_notional_pct"] / 100.0 / price))
    # R11 halve / R12 halve
    dd = _f(state.get("current_drawdown_pct"))
    if dd is None and eq and _f(state.get("peak_equity"), eq) > 0:
        dd = (eq - _f(state.get("peak_equity"), eq)) / _f(state.get("peak_equity"), eq) * 100.0
    if _f(dd, 0.0) <= cfg["R11"]["drawdown_halve_pct"]:
        targets.append(math.floor(c["qty"] * 0.5))
    if _i(state.get("losing_streak"), 0) >= cfg["R12"]["losing_streak_trigger"] \
            and _i(state.get("winners_since_streak"), 0) < cfg["R12"]["halve_size_until_winners"]:
        targets.append(math.floor(c["qty"] * 0.5))
    return (min(targets) if targets else c["qty"]), targets


def evaluate(proposal, state, policy):
    """Pure function. Returns verdict dict. No I/O."""
    if not isinstance(proposal, dict) or type(proposal.get("is_entry")) is not bool:
        p = proposal if isinstance(proposal, dict) else {}
        market, code = split_symbol(p.get("symbol"))
        return {"proposal_id": p.get("proposal_id"), "symbol": f"{market}.{code}",
                "side": str(p.get("side") or "").upper(), "verdict": HOLD, "dominant_action": HOLD,
                "original_qty": _i(p.get("qty")), "order_price": _f(p.get("price")), "adjusted_qty": 0,
                "may_send": False, "no_send_reason": "explicit Boolean is_entry required",
                "policy_version": policy.get("version"), "trading_enabled": bool(policy.get("trading_enabled", False)),
                "mode": policy.get("mode", "competition"), "is_entry": None, "account_pinned": False,
                "advisory_rules": [], "regime": state.get("regime", "LOCKDOWN"), "regime_multiplier": 0.0,
                "equity": _f(state.get("total_equity")), "notional": 0.0, "risk_usd": None, "rules": []}
    c = build_context(proposal, state, policy)
    results = [fn(proposal, state, policy, c) for fn in RULE_FUNCS]
    if not c["is_entry"]:
        # Exit priority: a reducing order can only be stopped by R1 (account/market) and R20 (fills).
        for r in results:
            if r["rule"] not in EXIT_BINDING_RULES and not r["passed"]:
                r["advisory"] = True
    actions = [r["action"] for r in results if not r.get("advisory")]
    dominant = PASS
    if VETO in actions:
        verdict, dominant = VETO, VETO
    elif HOLD in actions:
        verdict, dominant = VETO, HOLD
    elif SKIP in actions:
        verdict, dominant = VETO, SKIP
    elif DOWNSIZE in actions:
        verdict, dominant = DOWNSIZE, DOWNSIZE
    else:
        verdict, dominant = "APPROVE", PASS

    adjusted_qty = c["qty"]
    if verdict == "DOWNSIZE":
        mq, _ = _downsize_targets(proposal, state, policy, c)
        if mq is None or mq < 1:
            verdict, dominant = VETO, VETO
            adjusted_qty = 0
        else:
            adjusted_qty = min(c["qty"], mq)
            if adjusted_qty >= c["qty"]:
                verdict, dominant = "APPROVE", PASS
            if adjusted_qty < 1:
                verdict, dominant = VETO, VETO
                adjusted_qty = 0

    pinned = pinned_account(policy)
    account_pinned = bool(pinned and str(proposal.get("account_id")) == pinned)
    trading_enabled = bool(policy.get("trading_enabled", False))
    # Kill switch stops entries only; rehearsal mode may enter on the pinned practice account.
    entries_allowed = trading_enabled or is_rehearsal(policy)
    switch_ok = entries_allowed or not c["is_entry"]
    may_send = (verdict in ("APPROVE", "DOWNSIZE")) and switch_ok and account_pinned
    no_send_reason = None
    if not may_send:
        if verdict not in ("APPROVE", "DOWNSIZE"):
            no_send_reason = f"verdict={verdict} ({dominant})"
        elif not switch_ok:
            no_send_reason = "trading_enabled=false (kill switch)"
        elif not account_pinned:
            no_send_reason = "account not pinned / mismatch"

    return {
        "proposal_id": proposal.get("proposal_id"),
        "symbol": f"{c['market']}.{c['code']}",
        "side": c["side"],
        "verdict": verdict,
        "dominant_action": dominant,
        "original_qty": c["qty"],
        "order_price": c["price"],
        "adjusted_qty": adjusted_qty,
        "may_send": may_send,
        "no_send_reason": no_send_reason,
        "policy_version": policy.get("version"),
        "trading_enabled": trading_enabled,
        "mode": policy.get("mode", "competition"),
        "is_entry": c["is_entry"],
        "account_pinned": account_pinned,
        "advisory_rules": [r["rule"] for r in results if r.get("advisory")],
        "regime": c["regime"],
        "regime_multiplier": c["mult"],
        "equity": c["equity"],
        "notional": round(c["notional"], 2),
        "risk_usd": round(c["qty"] * c["risk_per_share"], 2) if c["risk_per_share"] else None,
        "rules": results,
    }


def print_config(policy):
    acc = policy.get("accounts", {})
    return {
        "policy_version": policy.get("version"),
        "trading_enabled": policy.get("trading_enabled"),
        "risk_tier": policy.get("risk_tier_active", policy.get("risk_tier", "conservative")),
        "earn_step": policy.get("earn_step"),
        "stop_orders_supported": policy.get("stop_orders_supported"),
        "competition_id": acc.get("competition_id"),
        "practice_id": acc.get("practice_id"),
        "market": acc.get("market"),
        "competition_match": acc.get("competition_match"),
        "excluded": acc.get("excluded"),
        "autonomy_stage": policy.get("autonomy_stage"),
        "rules": RULE_IDS,
    }


def load_account_list(path):
    """Accept the raw sim_trade_account_list envelope, its data object, or a bare list."""
    raw = json.loads(Path(path).read_text())
    if isinstance(raw, dict):
        raw = raw.get("data", raw)
        raw = raw.get("accounts", []) if isinstance(raw, dict) else raw
    return raw if isinstance(raw, list) else []


def moomoo_quotes(path, session):
    payload = json.loads(Path(path).read_text())
    if not isinstance(payload, dict):
        raise ValueError("quote file must be the raw quote_stock_quote response object")
    if payload.get("ret_code", 0) != 0:
        raise ValueError(f"quote_stock_quote failed: ret_code={payload.get('ret_code')}")
    data = payload.get("data", payload)
    rows = data.get("quote_list", payload.get("quote_list")) if isinstance(data, dict) else payload.get("quote_list")
    if not isinstance(rows, list):
        raise ValueError("quote_list must be a list")
    fetched = payload.get("observed_at")
    sub = {"afterhours": "after_market", "premarket": "pre_market"}.get(session)
    out, seen = {}, set()
    for q in rows:
        if not isinstance(q, dict):
            raise ValueError("quote record must be an object")
        code = str(q.get("code", "")).upper()
        code = code[3:] if code.startswith("US.") else code
        if not code:
            raise ValueError("quote record missing code")
        if code in seen:
            raise ValueError(f"duplicate quote record for {code}")
        seen.add(code)
        ext = (q.get(sub) or {}) if sub else {}
        if ext.get("price") and fetched:
            price, ts, src = float(ext["price"]), float(fetched), f"moomoo_{sub}_fetch_time"
        elif q.get("last_price") and q.get("data_time"):
            price, ts, src = float(q["last_price"]), float(q["data_time"]) / 1000.0, "moomoo_quote"
        else:
            continue
        if not (math.isfinite(price) and price > 0 and math.isfinite(ts) and ts > 0):
            raise ValueError(f"invalid quote values for {code}")
        out[code] = {"price": price, "quote_ts": ts, "quote_source": src}
        if q.get("total_market_val"):
            cap = float(q["total_market_val"])
            if math.isfinite(cap) and cap > 0:
                out[code]["market_cap"] = cap
    return out


def refresh_entry_evidence(proposal, state, policy, quotes_path):
    from datetime import datetime
    from veto import calendar as vcal, preclear
    state["now_ts"] = time.time()
    now = datetime.fromtimestamp(state["now_ts"], vcal.ET)
    state["now_et"] = now.strftime("%H:%M")
    quote = moomoo_quotes(quotes_path, state.get("session", "regular")).get(split_symbol(proposal["symbol"])[1])
    if quote is None:
        raise ValueError("entry quote missing for proposal symbol")
    proposal["quote_price"], proposal["quote_ts"] = quote["price"], quote["quote_ts"]
    meta = proposal.setdefault("meta", {})
    if not (proposal.get("sleeve") == "A" or proposal.get("precleared") or meta.get("precleared") or
            meta.get("preclear_id") or meta.get("setup") == "orb_breakout"):
        return
    proposal["precleared"] = True
    doc = preclear.load(preclear.path_for(DEFAULT_POLICY_PATH.parent.parent, now.date().isoformat()))
    if not doc or not preclear.compatible(doc, now.date().isoformat(), proposal.get("account_id")):
        state["preclear_validation_hold"] = "canonical preclear evidence missing or incompatible"
        return
    intent = next((it for it in doc["intents"] if it["id"] == meta.get("preclear_id")), None)
    if not intent or not intent.get("handed") or intent["status"] != preclear.TRIGGERED:
        state["preclear_validation_hold"] = "canonical intent was not handed to Guard"
        return
    if (split_symbol(proposal["symbol"])[1] != intent["symbol"] or proposal["side"] != intent["side"] or
            proposal.get("sleeve") != intent["sleeve"] or proposal.get("stop_price") != intent["entry_stop"] or
            not 0 < _f(proposal.get("qty"), 0) <= intent["entry_qty"] or
            meta.get("entry_signal") != intent.get("entry_signal") or
            meta.get("review_receipts") != intent["review"] or meta.get("limit") != intent["entry_limit"]):
        state["preclear_validation_hold"] = "proposal differs from canonical reviewed intent or quantity ceiling"
        return
    ok, why = preclear._review_ok(intent, preclear._cfg(policy))
    if not ok:
        state["preclear_validation_hold"] = why
        return
    if preclear._cfg(policy)["require_review"]:
        from preclear import verify_review_events
        verify_review_events(intent, doc["et_date"])
    state["now_ts"] = time.time()
    state["now_et"] = datetime.fromtimestamp(state["now_ts"], vcal.ET).strftime("%H:%M")
    proposal["price"] = intent["entry_limit"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="VETO deterministic risk gate (R1-R20)")
    ap.add_argument("--proposal", help="path to proposal JSON")
    ap.add_argument("--account-state", help="path to account_state JSON")
    ap.add_argument("--quotes", help="untouched fresh quote_stock_quote response for the entry re-gate")
    ap.add_argument("--broker", default=str(DEFAULT_POLICY_PATH.parent.parent / "state" / "broker"))
    ap.add_argument("--orders", default=str(DEFAULT_POLICY_PATH.parent.parent / "state" / "orders.json"))
    ap.add_argument("--prepare-order", action="store_true", help="persist the exact approved intent and print its broker call")
    ap.add_argument("--policy", default=str(DEFAULT_POLICY_PATH))
    ap.add_argument("--print-config", action="store_true")
    ap.add_argument("--discover-accounts", help="sim_trade_account_list JSON; report the competition match")
    args = ap.parse_args(argv)
    policy = load_policy(args.policy)
    if args.print_config:
        print(json.dumps(print_config(policy), separators=(",", ":")))
        return 0
    if args.discover_accounts:
        report = discover_competition(load_account_list(args.discover_accounts), policy)
        print(json.dumps(report, separators=(",", ":")))
        return 0 if report["status"] == "FOUND" else 1
    if not args.proposal or not args.account_state:
        print(json.dumps({"error": "need --proposal and --account-state (or --print-config)"}))
        return 2
    proposal = json.loads(Path(args.proposal).read_text())
    state = json.loads(Path(args.account_state).read_text())
    if not isinstance(proposal, dict) or type(proposal.get("is_entry")) is not bool:
        print(json.dumps({"action": HOLD, "may_send": False, "reason": "explicit Boolean is_entry required"}))
        return 1
    if args.prepare_order and proposal["is_entry"]:
        proposal_id = proposal.get("proposal_id")
        if not isinstance(proposal_id, str) or not proposal_id:
            print(json.dumps({"action": HOLD, "may_send": False, "reason": "entry proposal_id is required"}))
            return 1
        if not proposal.get("precleared") and (not proposal_id.isascii() or not proposal_id.isalnum()):
            print(json.dumps({"action": HOLD, "may_send": False, "reason": "entry proposal_id must be ASCII alphanumeric"}))
            return 1
    book = None
    if args.prepare_order:
        from datetime import datetime, timezone
        import broker_bridge
        from veto import execution
        positions, orders, snapshot = broker_bridge.load_snapshot(args.broker, proposal.get("account_id"))
        if snapshot["status"] != "FRESH" or str(state.get("account_id")) != str(proposal.get("account_id")):
            print(json.dumps({"action": HOLD, "may_send": False, "reason": "fresh matching broker snapshot required"}))
            return 1
        book, recovery = execution.recover(proposal["account_id"], positions, orders, path=args.orders,
                                            receipts=state.get("recovery_receipts"))
        state = broker_bridge.account_from_broker(state, snapshot, book, positions, orders,
                                                datetime.fromtimestamp(time.time(), timezone.utc))
        state["reconcile_hold"] = recovery["reconcile"]["hold_new_entries"]
        from veto import ledger as audit_ledger
        state["audit_hold"] = bool(state.get("audit_hold")) or any(audit_ledger.audit_status(path=audit_ledger.runs_dir() / name)["status"] != "CLEAN"
                                  for name in ("decisions.jsonl", "notifications.jsonl"))
    if proposal["is_entry"]:
        if (proposal.get("meta") or {}).get("conditional"):
            print(json.dumps({"action": HOLD, "may_send": False, "reason": "conditional intent is not executable"}))
            return 1
        if not args.quotes:
            print(json.dumps({"action": HOLD, "may_send": False, "reason": "entry re-gate requires --quotes"}))
            return 1
        try:
            refresh_entry_evidence(proposal, state, policy, args.quotes)
        except (ValueError, OSError) as error:
            print(json.dumps({"action": HOLD, "may_send": False, "reason": str(error)}))
            return 1
    if args.prepare_order:
        _, _, final_snapshot = broker_bridge.load_snapshot(args.broker, proposal.get("account_id"), now_ts=time.time())
        if (final_snapshot["status"] != "FRESH" or final_snapshot.get("sha256") != snapshot["sha256"] or
                final_snapshot.get("observed_at") != snapshot["observed_at"]):
            print(json.dumps({"action": HOLD, "may_send": False, "reason": "broker evidence expired or changed during final re-gate"}))
            return 1
    verdict = evaluate(proposal, state, policy)
    if args.prepare_order and verdict["may_send"]:
        from veto import calendar as vcal
        if verdict["adjusted_qty"] != proposal["qty"]:
            verdict.update(may_send=False, no_send_reason="re-gate the exact adjusted quantity before preparing an order")
        else:
            try:
                if verdict["is_entry"]:
                    day = vcal.to_et(datetime.fromtimestamp(time.time(), timezone.utc)).date().isoformat()
                    code = split_symbol(proposal["symbol"])[1]
                    meta = proposal.get("meta") or {}
                    key = execution.make_key(day, "orb" if proposal.get("precleared") else "monitor", code,
                                             "1" if proposal.get("precleared") else str(proposal["proposal_id"]))
                    it, _ = book.create_entry(key=key, account_id=proposal["account_id"], symbol=code,
                                              side=proposal["side"], qty=verdict["adjusted_qty"], price=verdict["order_price"],
                                              stop_price=proposal.get("stop_price"), sleeve=proposal["sleeve"],
                                              proposal_id=proposal["proposal_id"], meta=meta)
                elif (proposal.get("parent_key") in book.intents and
                      book.intents[proposal["parent_key"]]["purpose"] == "ENTRY" and
                      book.intents[proposal["parent_key"]]["account_id"] == str(proposal["account_id"]) and
                      book.intents[proposal["parent_key"]]["code"] == split_symbol(proposal["symbol"])[1] and
                      book.intents[proposal["parent_key"]]["side"] != proposal["side"]):
                    extended = state["session"] in ("premarket", "afterhours")
                    it, _ = book.create_exit(proposal["parent_key"], verdict["adjusted_qty"],
                                             proposal.get("reason") or (proposal.get("meta") or {}).get("exit_reason") or "exit",
                                             price=verdict["order_price"] if extended else None,
                                             order_type="limit" if extended else "market", extended_hours=extended)
                else:
                    verdict.update(may_send=False, no_send_reason="reducing exit has no recovered owned parent")
            except (KeyError, TypeError, ValueError, OverflowError):
                verdict.update(may_send=False, no_send_reason="order metadata malformed; no order prepared")
        if verdict["may_send"]:
            calls = [c for c in book.outbox() if it and c["key"] == it["key"] and
                     int(c["arguments"]["qty"]) == verdict["adjusted_qty"]]
            if (len(calls) != 1 or it["side"] != proposal["side"] or it["account_id"] != str(proposal["account_id"]) or
                    it["code"] != split_symbol(proposal["symbol"])[1] or
                    it["price"] != (verdict["order_price"] if it["order_type"] == "limit" else None) or
                    (it["order_type"] == "limit" and float(calls[0]["arguments"]["price"]) != verdict["order_price"]) or
                    (verdict["is_entry"] and (it.get("stop_price") != proposal.get("stop_price") or
                                               it.get("sleeve") != proposal.get("sleeve")))):
                verdict.update(may_send=False, no_send_reason="intent already submitted or differs from exact approved order")
            else:
                book._event(it, execution.SUBMITTED, dispatch_prepared=True)
                book.save()
                verdict.update(intent_key=it["key"], broker_call=calls[0])
    print(json.dumps(verdict, separators=(",", ":")))
    return 0 if verdict["may_send"] else 1


if __name__ == "__main__":
    sys.exit(main())