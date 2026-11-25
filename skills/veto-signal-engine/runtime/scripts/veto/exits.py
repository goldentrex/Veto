"""Exit engine. Pure function over the execution ledger: returns the reducing orders that are due.

Every rule here produces EXIT intents only; the gate lets them through unless R1/R20 object.
Data-driven exits (soft stop, trail, +2R partial) are suppressed on synthetic data; time- and
risk-limit exits (flatten times, R10, R11, NVDA semis, Nov 25/27, competition end) are not.
"""
from __future__ import annotations
from datetime import datetime, date, time, timedelta

from veto import calendar as vcal

INTRADAY_SLEEVES = ("A", "B", "D")
SWING_SLEEVES = ("C", "E", "core_beta")


def _hm(s):
    h, m = str(s).split(":")[:2]
    return time(int(h), int(m))


def _ts_et(s):
    dt = datetime.fromisoformat(str(s))
    return vcal.to_et(dt) if dt.tzinfo else dt.replace(tzinfo=vcal.ET)


def _sessions_held(entry_ts, now_et, cal):
    d0 = vcal.to_et(datetime.fromtimestamp(entry_ts, vcal.ET)).date()
    n, d = 0, d0
    while d < now_et.date():
        d += timedelta(days=1)
        if d.weekday() < 5 and not vcal.is_holiday(d, cal):
            n += 1
    return n


def due_exits(ledger, now, cal, policy, universe, quotes, state, account_id=None, synthetic=False):
    """Return [{parent_key, qty, reason, priority}] (largest-priority reason per parent wins)."""
    now_et = vcal.to_et(now)
    today, hm = now_et.date(), now_et.time()
    trading_end = vcal._d(cal["competition_window"]["trading_end"])
    half = vcal.half_day(today, cal)
    semis = set(universe.get("groups", {}).get("semis", []))
    risk = policy["risk"]
    sleeves = policy.get("sleeves", {})
    swing_close = _ts_et(sleeves.get("C", {}).get("close_all_by", cal["flatten_times_et"]["swing_close_all_by"]))
    flat = cal["flatten_times_et"]
    out = {}

    def add(it, qty, reason, prio):
        cur = out.get(it["key"])
        if cur is None or prio > cur["priority"]:
            out[it["key"]] = {"parent_key": it["key"], "code": it["code"], "qty": int(qty), "reason": reason,
                              "priority": prio}

    nvda_print_today = any(e.get("rule") == "semis_zero_by_1545" and vcal._d(e["date"]) == today
                           for e in cal.get("events", []))
    for it in ledger.open_entries(account_id):
        q = ledger.open_qty(it["key"]) - ledger.pending_exit_qty(it["key"])
        if q < 1:
            continue
        code, sleeve, long_ = it["code"], it["sleeve"], it["side"] == "BUY"
        quote = (quotes or {}).get(code) or {}
        px = quote.get("price")
        if today > trading_end or (today == trading_end and half and hm >= _hm(half["flat_by_et"])):
            add(it, q, "competition_end", 100)
        if half and hm >= _hm(half["flat_by_et"]):
            add(it, q, "half_day_flat_1245", 95)
        if state.get("daily_pnl_pct") is not None and float(state["daily_pnl_pct"]) <= risk["R10"]["daily_loss_flatten_pct"]:
            add(it, q, "R10_daily_loss_flatten", 90)
        dd = state.get("current_drawdown_pct")
        if dd is not None and float(dd) <= risk["R11"]["drawdown_cash_pct"]:
            add(it, q, "R11_drawdown_cash", 90)
        if nvda_print_today and code in semis and hm >= _hm(flat.get("semis_on_nvda_print_day", "15:45")):
            add(it, q, "semis_flat_before_nvda", 85)
        if sleeve in INTRADAY_SLEEVES:
            cutoff = flat.get("sleeve_B", "15:55") if sleeve == "B" else flat.get("sleeve_A", "15:50")
            if hm >= _hm(cutoff):
                add(it, q, f"intraday_flatten_{cutoff.replace(':', '')}", 80)
        if sleeve in SWING_SLEEVES:
            sc = _ts_et(sleeves.get(sleeve, {}).get("close_all_by") or swing_close)
            if now_et >= sc:
                add(it, q, "swing_closeout_nov25", 80)
        if synthetic or px is None:
            continue
        stop = it.get("stop_price")
        if sleeve != "E" and stop is not None and ((long_ and px <= stop) or (not long_ and px >= stop)):
            add(it, q, "soft_stop", 70)   # E's stop is the SMA100: close-only, never intraday
        if sleeve == "E":
            sma = quote.get("trail_level")
            if sma is not None and px < sma:
                add(it, q, "E_below_sma100", 60)
        if sleeve == "C":
            cfg = sleeves.get("C", {})
            entry_ts = it.get("created_ts")
            if entry_ts and _sessions_held(entry_ts, now_et, cal) >= cfg.get("hold_days", [2, 5])[1]:
                add(it, q, "max_hold", 60)
            trail = quote.get("trail_level")
            if trail is not None and ((long_ and px < trail) or (not long_ and px > trail)):
                add(it, q, "swing_trail", 60)
            r0 = abs((it.get("avg_fill_price") or it["price"]) - (stop or it["price"]))
            entry_px = it.get("avg_fill_price") or it["price"]
            took_partial = any(str(x.get("reason", "")).startswith("partial") for x in ledger.exits_of(it["key"]))
            gain = (px - entry_px) if long_ else (entry_px - px)
            if r0 > 0 and not took_partial and gain >= cfg.get("partial_take_at_r", 2.0) * r0:
                half_qty = int(ledger.intents[it["key"]]["filled_qty"] * cfg.get("partial_fraction", 0.5))
                if half_qty >= 1:
                    add(it, min(half_qty, q), "partial_2r", 50)
    return sorted(out.values(), key=lambda x: -x["priority"])


def apply_exits(ledger, exits):
    """Create EXIT intents (idempotent). Returns created intents."""
    created = []
    for e in exits:
        it, new = ledger.create_exit(e["parent_key"], e["qty"], e["reason"])
        if new:
            created.append(it)
            if e["reason"] == "partial_2r":
                parent = ledger.intents[e["parent_key"]]
                parent["stop_price"] = parent.get("avg_fill_price") or parent["price"]
    return created
