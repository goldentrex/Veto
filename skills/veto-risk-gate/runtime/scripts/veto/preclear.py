"""Pre-cleared ORB entries.

09:36 `preclear`: candidates, trigger levels, size and stop are fixed while the chart analyst,
flow analyst and red team review them (disjoint inputs, fixed JSON outputs); the gate rules on
each conditional proposal. 09:51 `orb` and the 5-min checks until the expiry only test closed
bars against those levels: no LLM call. The code committee (veto/committee.py) combines the
stored review outputs at trigger time; missing/malformed output or a HOLD means no hand-off.
Untriggered intents expire with a reason.

With soft stops the first breakout bar is 09:45-09:50 after the completed 15-min opening range.
Live entries must still be beyond that range, within the fixed limit, and before the next bar closes.
Size may only shrink and the stop may only tighten. The historical backtest has no live-delay filter.
"""
from __future__ import annotations
import copy
import hashlib
import json
import math
from datetime import datetime, time
from pathlib import Path

import pandas as pd

from . import calendar as vcal, committee, indicators, regime, sizing, sleeve_util as U
from .proposals import build_proposal

ARMED, TRIGGERED, EXPIRED, VETOED = "ARMED", "TRIGGERED", "EXPIRED", "VETOED"
REVIEWERS = ("chart_analyst", "flow_analyst", "red_team")


def path_for(root, et_date):
    return Path(root) / "state" / "preclear" / f"{et_date}.json"


def incompatibility(doc, et_date, account_id, rehearsal=False, label=None):
    # account/mode = identity fail-closed; date/synthetic/label = stored ORB intents unusable only
    if not doc:
        return "missing"
    if doc.get("et_date") != et_date:
        return "date"
    if str(doc.get("account_id")) != str(account_id):
        return "account"
    shadow = str(label or "").startswith("SHADOW") and str(doc.get("label") or "").startswith("SHADOW")
    if bool(doc.get("synthetic_data")) and not shadow:
        return "synthetic"
    if doc.get("mode") != ("rehearsal" if rehearsal else "competition"):
        return "mode"
    if doc.get("label") != label:
        return "label"
    return None


def compatible(doc, et_date, account_id, rehearsal=False, label=None):
    return incompatibility(doc, et_date, account_id, rehearsal, label) is None


def load(path):
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else None


def save(path, doc):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, default=str))


def _cfg(policy):
    return {"expiry_et": "10:15", "require_review": True, "trigger_mode": "first_bar", "max_armed": 10,
            **(policy.get("preclear") or {})}


def _or_minutes(policy):
    a = policy.get("sleeves", {}).get("A", {})
    if policy.get("stop_orders_supported", False):
        return int(a.get("opening_range_minutes", 5))
    return int(a.get("fallback_when_no_stops", {}).get("opening_range_minutes", 15))


def _sized(equity, cfg, mult, price, stop):
    qty = sizing.fixed_fractional(equity, cfg.get("risk_per_trade_pct", 0.25), mult, price, stop)
    qty = U.cap_qty_notional(qty, equity, price, cfg.get("notional_per_name_max_pct", 15.0))
    return U.weighted_qty(qty, cfg)


def _stop(side, level, mid, atr14, frac):
    dist = max(frac * atr14 if atr14 else 0.0, abs(level - mid))
    return (level - dist) if side == "BUY" else (level + dist), dist


def candidates(market, policy):
    """Conditional ORB proposals at preclear time (price = trigger level). Mirrors sleeve_orb filters."""
    cfg = policy.get("sleeves", {}).get("A", {})
    if not cfg.get("enabled", True) or float(cfg.get("weight", 1.0)) <= 0:
        return []
    state = market.get("state", {})
    posture = state.get("regime", "LOCKDOWN")
    long_ok, short_ok, frac = U.direction(posture, "A", policy)
    if not long_ok and not short_ok:
        return []
    mult = regime.risk_multiplier(posture, policy) * frac
    equity = state.get("total_equity")
    or_min = _or_minutes(policy)
    beyond = float(cfg.get("entry_limit_beyond_pct", 0.1)) / 100.0
    scored = []
    for code in market.get("orb_candidates") or U.stock_codes(market.get("universe", {})):
        if not U.probation_eligible(code, market, cfg.get("rvol_baseline_days", 14)):
            continue
        df = (market.get("intraday") or {}).get(code)
        t = U.today_session(df)
        if len(t) < 1:
            continue
        first = t.iloc[0]
        rv = indicators.rvol(float(first["volume"]), U.avg_first5_volume(df, cfg.get("rvol_baseline_days", 14)))
        if rv is None or rv < cfg.get("rvol_min", 1.2):
            continue
        ddf = (market.get("daily") or {}).get(code)
        atr14 = indicators.atr(ddf, cfg.get("atr_period", 14)) if ddf is not None and len(ddf) >= 2 else None
        orc = indicators.opening_range(t, or_min)
        side = "BUY" if long_ok and float(first["close"]) >= float(first["open"]) else \
            "SELL" if short_ok and float(first["close"]) < float(first["open"]) else None
        if side is None or orc is None:
            continue
        trigger = orc["high"] if side == "BUY" else orc["low"]
        stop, dist = _stop(side, trigger, orc["mid"], atr14, cfg.get("stop_atr_fraction", 0.10))
        if dist <= 0:
            continue
        qty = _sized(equity, cfg, mult, trigger, stop)
        if qty < 1:
            continue
        q = U.get_quote(market, code)
        limit = round(trigger * (1 + beyond) if side == "BUY" else trigger * (1 - beyond), 2)
        p = build_proposal(symbol=code, side=side, qty=qty, price=round(trigger, 2), stop_price=round(stop, 2),
                           sleeve="A", quote_ts=q["quote_ts"], market_cap=q["market_cap"],
                           asset_class=q["asset_class"], expected_edge_usd=U.provisional_edge(qty, 0.5 * (atr14 or dist)),
                           account_id=state.get("account_id"), leveraged_inverse=q["leveraged_inverse"],
                           session=state.get("session", "regular"),
                           meta={"setup": "orb_preclear", "rvol": round(rv, 3), "or_minutes": or_min,
                                 "provisional_or_high": orc["high"], "provisional_or_low": orc["low"],
                                 "atr14": atr14, "limit": limit, "risk_mult": mult, "conditional": True})
        scored.append((rv, p))
    scored.sort(key=lambda x: x[0], reverse=True)
    # top_n applies among names that actually break out (sleeve_orb / backtest), so arm all, bounded
    return [p for _, p in scored[:int(_cfg(policy)["max_armed"])]]


def arm(proposals, verdicts, et_date, now, policy, synthetic=False, label=None):
    """Conditional intents from gated preclear proposals."""
    cfg = _cfg(policy)
    by_id = {v["proposal_id"]: v for v in verdicts}
    out = []
    for p in proposals:
        v = by_id.get(p["proposal_id"], {})
        code = p["symbol"].split(".", 1)[-1]
        ok = v.get("verdict") in ("APPROVE", "DOWNSIZE") and int(v.get("adjusted_qty") or 0) >= 1
        m = p.get("meta") or {}
        out.append({
            "id": f"{et_date[5:7]}{et_date[8:10]}-orb-{code}", "symbol": code, "side": p["side"],
            "sleeve": p.get("sleeve", "A"), "trigger": p["price"], "limit": m.get("limit"),
            "qty": int(v.get("adjusted_qty") or 0) if ok else 0, "preclear_qty": int(p["qty"]),
            "gate_qty": int(v.get("adjusted_qty") or 0) if ok else 0,
            "stop": p["stop_price"], "expiry_et": cfg["expiry_et"], "or_minutes": m.get("or_minutes"),
            "atr14": m.get("atr14"), "rvol": m.get("rvol"), "risk_mult": m.get("risk_mult"),
            "status": ARMED if ok else VETOED,
            "reason": None if ok else f"gate {v.get('verdict')}: {','.join(v.get('failed_rules') or [])}",
            "gate": {"verdict": v.get("verdict"), "failed_rules": v.get("failed_rules"),
                     "may_send": v.get("may_send"), "no_send_reason": v.get("no_send_reason")},
            "review": {r: None for r in REVIEWERS}, "proposal_id": p["proposal_id"],
            "armed_ts": now.timestamp(), "synthetic_data": bool(synthetic), "label": label,
            "checks": [], "would_trigger": None,
        })
    return out


def review(doc, intent_id, by, verdict, qty=None, note="", output=None):
    """Record a chart-analyst / flow-analyst / red-team verdict. Reviews may only veto or downsize.

    `output` is the reviewer's full fixed-contract JSON (analyst score/direction/evidence/
    invalidation/confidence, or red-team decision/reasons). It is validated on write; the
    committee combines the stored outputs at trigger time. A review without a valid output
    cannot clear the committee (missing output => HOLD).
    """
    if by not in REVIEWERS:
        raise ValueError(f"reviewer must be one of {REVIEWERS}")
    verdict = verdict.upper()
    if verdict not in ("CLEAR", "DOWNSIZE", "VETO"):
        raise ValueError("verdict must be CLEAR, DOWNSIZE or VETO")
    it = next(i for i in doc["intents"] if i["id"] == intent_id)
    if it.get("review_errors"):
        raise ValueError("malformed reviewer response already recorded; intent remains HOLD")
    parsed = None
    if output is not None:
        parsed = committee.parse_red(output) if by == "red_team" else committee.parse_analyst(output)
        if parsed is None:
            reason = f"{by} output is malformed against the fixed JSON contract"
            it.setdefault("review_errors", {})[by] = {"reason": reason, "output": copy.deepcopy(output)}
            raise ValueError(reason)
    if doc.get("review_cap") is not None and not any(it["review"].values()):
        reviewed = sum(1 for i in doc["intents"] if any(i["review"].values()))
        if reviewed >= int(doc["review_cap"]):
            raise ValueError(f"fan-out cap: {doc['review_cap']} intents already reviewed today")
    if verdict == "DOWNSIZE" and (qty is None or int(qty) < 0):
        raise ValueError("DOWNSIZE needs --qty")
    existing = it["review"].get(by)
    if existing is not None:
        same = (existing["verdict"] == verdict and existing.get("output") == output
                and existing.get("note") == str(note)[:300]
                and (verdict != "DOWNSIZE" or int(qty) == existing.get("requested_qty", existing["qty"])))
        if same:
            return it
        raise ValueError(f"{by} review is immutable; conflicting replacement rejected")
    if verdict == "DOWNSIZE":
        it["qty"] = min(it["qty"], int(qty))
    it["review"][by] = {"verdict": verdict, "qty": it["qty"], "note": str(note)[:300], "output": copy.deepcopy(output)}
    if verdict == "DOWNSIZE":
        it["review"][by]["requested_qty"] = int(qty)
    if by == "red_team" and isinstance(output, dict) and "red_flags" in output:
        it["review"][by]["red_flags"] = copy.deepcopy(output["red_flags"])
    if verdict == "VETO" and it["status"] == ARMED:
        it["status"], it["reason"] = VETOED, f"{by} VETO: {str(note)[:120]}"
    return it


def _response_output(response, intent_id):
    raw = json.loads(response)
    rows = raw if isinstance(raw, list) else [raw]
    matches = [row for row in rows if isinstance(row, dict) and row.get("id") == intent_id]
    if len(matches) != 1:
        raise ValueError("reviewer response needs exactly one native JSON row for this intent id")
    return matches[0]


def record_response(doc, intent_id, by, source_template, response, note="", source_event=None):
    it = next(i for i in doc["intents"] if i["id"] == intent_id)
    if by not in REVIEWERS:
        raise ValueError("unknown reviewer")
    if it.get("review_errors"):
        raise ValueError("malformed reviewer response already recorded; intent remains HOLD")
    receipt = {"source_template": source_template, "response": response,
               "sha256": hashlib.sha256(response.encode()).hexdigest(), "source_event": copy.deepcopy(source_event)}
    existing = it["review"].get(by)
    if existing is not None and existing.get("receipt") != receipt:
        raise ValueError(f"{by} raw response is immutable; conflicting replacement rejected")
    try:
        if source_template != "veto-" + by.replace("_", "-"):
            raise ValueError("response source does not match the delegated champion template")
        output = _response_output(response, intent_id)
        parsed = committee.parse_red(output) if by == "red_team" else committee.parse_analyst(output)
        if parsed is None:
            raise ValueError(f"{by} output is malformed against the fixed JSON contract")
    except ValueError as error:
        it.setdefault("review_errors", {})[by] = {"reason": str(error), **receipt}
        raise
    qty = None
    if by == "red_team":
        verdict = {"KEEP": "CLEAR", "DOWNSIZE": "DOWNSIZE", "VETO": "VETO"}[parsed["decision"]]
        if verdict == "DOWNSIZE":
            qty = math.floor(it["preclear_qty"] * parsed["downsize_factor"])
    else:
        verdict = "VETO" if parsed["direction"] == "disagree" else "CLEAR"
    review(doc, intent_id, by, verdict, qty, note, output)
    it["review"][by]["receipt"] = receipt
    return it


def _review_ok(it, cfg):
    if not cfg["require_review"]:
        return True, None
    if it.get("review_errors"):
        return False, "malformed reviewer response recorded: intent HOLD; no coordinator repair"
    missing = [r for r in REVIEWERS if not it["review"].get(r)]
    if missing:
        return False, f"review missing: {','.join(missing)}"
    for role in REVIEWERS:
        stored = it["review"][role]
        receipt = stored.get("receipt") or {}
        response = receipt.get("response")
        if not isinstance(response, str) or receipt.get("source_template") != "veto-" + role.replace("_", "-"):
            return False, f"{role} original reviewer response missing"
        if hashlib.sha256(response.encode()).hexdigest() != receipt.get("sha256"):
            return False, f"{role} raw reviewer response changed"
        try:
            output = _response_output(response, it["id"])
        except ValueError:
            return False, f"{role} original reviewer response malformed"
        if output != stored.get("output"):
            return False, f"{role} output differs from original reviewer response"
        parsed = committee.parse_red(output) if role == "red_team" else committee.parse_analyst(output)
        if parsed is None:
            return False, f"{role} original reviewer response malformed"
        expected = ({"KEEP": "CLEAR", "DOWNSIZE": "DOWNSIZE", "VETO": "VETO"}[parsed["decision"]]
                    if role == "red_team" else "VETO" if parsed["direction"] == "disagree" else "CLEAR")
        if stored.get("verdict") != expected:
            return False, f"{role} verdict differs from original reviewer response"
    return True, None


def _closed_today(df, now):
    t = U.today_session(df)
    if len(t) == 0:
        return t
    idx = t.index.tz_convert(vcal.ET) if t.index.tz is not None else t.index.tz_localize(vcal.ET)
    t = t.copy()
    t.index = idx
    return t[(t.index + pd.Timedelta(minutes=5) <= now) & (t.index.date == now.date())]


def _evaluate(it, df, now):
    """(state, info): state in waiting | triggered | no_break."""
    t = _closed_today(df, now)
    if len(t) == 0:
        return "waiting", {"bars": 0}
    or_end = t.index[0] + pd.Timedelta(minutes=int(it.get("or_minutes") or 15))
    rng, after = t[t.index < or_end], t[t.index >= or_end]
    if len(after) == 0:
        return "waiting", {"bars": len(t), "or_complete": False}
    hi, lo = float(rng["high"].max()), float(rng["low"].min())
    long_ = it["side"] == "BUY"
    level = max(it["trigger"], hi) if long_ else min(it["trigger"], lo)
    bar = after.iloc[0]
    close = float(bar["close"])
    info = {"bar_et": after.index[0].strftime("%H:%M"), "bar_close": close, "level": level,
            "bar_closed_ts": (after.index[0] + pd.Timedelta(minutes=5)).timestamp(),
            "or_high": hi, "or_low": lo, "or_mid": (hi + lo) / 2.0}
    broke = close > level if long_ else close < level
    return ("triggered" if broke else "no_break"), info


def proposal_review_hold(proposal, policy):
    if not _cfg(policy)["require_review"]:
        return None
    meta = proposal.get("meta") or {}
    reviews = meta.get("review_receipts")
    if not isinstance(reviews, dict):
        return "original reviewer responses missing from entry proposal"
    ok, why = _review_ok({"id": meta.get("preclear_id"), "review": reviews}, _cfg(policy))
    if not ok:
        return why
    outputs = [reviews[role]["output"] for role in REVIEWERS]
    result = committee.combine(*outputs, policy)
    if result["action"] == committee.HOLD:
        return "committee_hold: " + "; ".join(result["reasons"])
    return None


def current_signal_hold(proposal, now_ts, quote_price):
    signal = (proposal.get("meta") or {}).get("entry_signal") or {}
    values = [now_ts, quote_price, signal.get("level"), signal.get("bar_closed_ts"),
              signal.get("expires_at"), signal.get("limit")]
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
        return "ORB current signal evidence missing or malformed"
    now, price, level, closed, expiry, limit = values
    if price <= 0 or level <= 0 or limit <= 0 or closed <= 0:
        return "ORB current signal evidence invalid"
    if now < closed or now >= closed + 300 or now >= expiry:
        return "ORB breakout signal expired or future-dated"
    long_ = proposal.get("side") == "BUY"
    if not (price > level if long_ else price < level):
        return "ORB current price no longer beyond the breakout level"
    if not (price <= limit if long_ else price >= limit):
        return "ORB current price beyond the approved limit: no chase"
    return None


def step(doc, market, policy, now, state):
    """Check ARMED (and, for the record, VETOED) intents on closed bars. Returns (proposals, events)."""
    cfg = _cfg(policy)
    a_cfg = policy.get("sleeves", {}).get("A", {})
    now_et = vcal.to_et(now)
    expiry = datetime.combine(now_et.date(), _hm(cfg["expiry_et"]), tzinfo=vcal.ET)
    proposals, events, handed = [], [], []
    for it in doc["intents"]:
        if it["status"] not in (ARMED, VETOED) or (it["status"] == VETOED and it["would_trigger"] is not None):
            continue
        if it["status"] == ARMED and now_et >= expiry:
            it.update(status=EXPIRED, reason=f"not triggered by {cfg['expiry_et']} ET expiry")
            events.append({"event": "preclear_expired", "id": it["id"], "reason": it["reason"]})
            continue
        df = (market.get("intraday") or {}).get(it["symbol"])
        res, info = _evaluate(it, df, now_et) if df is not None and len(df) else ("waiting", {"bars": 0})
        it["checks"].append({"now_et": now_et.strftime("%H:%M"), "result": res, **info})
        if it["status"] == VETOED:
            if res != "waiting":
                it["would_trigger"] = res == "triggered"
                if it["would_trigger"]:
                    events.append({"event": "preclear_would_trigger", "id": it["id"], "symbol": it["symbol"],
                                   "side": it["side"], "qty": it["preclear_qty"], "price": info["bar_close"],
                                   "stop": it["stop"], "sleeve": it["sleeve"], "reason": it["reason"]})
            continue
        if res == "triggered":
            ok, why = _review_ok(it, cfg)
            long_ = it["side"] == "BUY"
            price = info["bar_close"]
            stop, _ = _stop(it["side"], price, info["or_mid"], it.get("atr14"), a_cfg.get("stop_atr_fraction", 0.10))
            stop = max(stop, it["stop"]) if long_ else min(stop, it["stop"])
            stop = round(min(stop, price - 0.01) if long_ else max(stop, price + 0.01), 2)
            qty = min(it["qty"], _sized(state.get("total_equity"), a_cfg, it.get("risk_mult") or 1.0, price, stop))
            if cfg["require_review"]:
                outs = {r: (it["review"].get(r) or {}).get("output") for r in REVIEWERS}
                comm = committee.combine(outs["chart_analyst"], outs["flow_analyst"], outs["red_team"], policy)
                it["committee"] = comm
                if comm["action"] == committee.HOLD:
                    ok = False
                    why = why or "committee_hold: " + "; ".join(comm["reasons"])[:160]
                else:
                    qty = int(math.floor(qty * comm["size_factor"]))
            beyond = float(a_cfg.get("entry_limit_beyond_pct", 0.1)) / 100.0
            limit = round(price * (1 + beyond) if long_ else price * (1 - beyond), 2)
            signal = {"level": info["level"], "bar_closed_ts": info["bar_closed_ts"],
                      "expires_at": expiry.timestamp(), "limit": limit}
            quote = (market.get("quotes") or {}).get(it["symbol"]) or {}
            signal_hold = current_signal_hold({"side": it["side"], "meta": {"entry_signal": signal}},
                                              now.timestamp(), quote.get("price"))
            if signal_hold:
                ok, why = False, signal_hold
            it["entry_signal"] = signal
            it.update(status=TRIGGERED, entry_price=price, entry_stop=stop, entry_qty=qty, entry_limit=limit,
                      triggered_et=now_et.strftime("%H:%M"), handed=ok and qty >= 1,
                      reason=None if ok and qty >= 1 else (why or "resized qty < 1"))
            events.append({"event": "preclear_triggered", "id": it["id"], "handed": it["handed"],
                           "reason": it["reason"], **info})
            if it["handed"]:
                handed.append(it)
                q = U.get_quote(market, it["symbol"])
                proposals.append(build_proposal(
                    symbol=it["symbol"], side=it["side"], qty=qty, price=price, stop_price=stop, sleeve=it["sleeve"],
                    quote_ts=q["quote_ts"], market_cap=q["market_cap"], asset_class=q["asset_class"],
                    expected_edge_usd=U.provisional_edge(qty, 0.5 * (it.get("atr14") or abs(price - stop))),
                    account_id=state.get("account_id"), leveraged_inverse=q["leveraged_inverse"],
                    session=state.get("session", "regular"),
                    meta={"setup": "orb_breakout", "preclear_id": it["id"], "precleared": True,
                          "limit": limit, "rvol": it.get("rvol"), "entry_signal": signal,
                          "review_receipts": copy.deepcopy(it["review"])}))
                proposals[-1]["quote_price"] = quote["price"]
                proposals[-1]["precleared"] = True
                it["_proposal"] = proposals[-1]
        elif res == "no_break" and cfg["trigger_mode"] == "first_bar":
            it.update(status=EXPIRED, reason=f"first bar after the opening range ({info['bar_et']}) closed "
                      f"{info['bar_close']} vs level {info['level']}: no breakout")
            events.append({"event": "preclear_expired", "id": it["id"], "reason": it["reason"], **info})
    existing = sum(1 for p in state.get("positions", []) or [] if p.get("sleeve") == "A")
    keep = max(0, min(int(a_cfg.get("top_n", 4)), int(a_cfg.get("max_concurrent", 4)) - existing))
    handed.sort(key=lambda i: i.get("rvol") or 0.0, reverse=True)
    for it in handed[keep:]:
        it.update(handed=False, reason=f"top_n: {keep} higher-RVOL breakouts taken")
        proposals.remove(it["_proposal"])
        for e in events:
            if e.get("id") == it["id"] and e["event"] == "preclear_triggered":
                e.update(handed=False, reason=it["reason"])
    for it in handed:
        it.pop("_proposal", None)
    return proposals, events


def agent_veto_candidates(doc, market, policy, now, state):
    if vcal.to_et(now).strftime("%H:%M") >= _cfg(policy)["expiry_et"]:
        return []
    replay = copy.deepcopy(doc)
    blocked = set()
    for it in replay["intents"]:
        if it["status"] not in (ARMED, VETOED) or it.get("would_trigger") is not None:
            continue
        if not it.get("gate_qty") or it.get("synthetic_data") or it.get("label"):
            it["status"] = EXPIRED
            continue
        outputs = {r: (it["review"].get(r) or {}).get("output") for r in REVIEWERS}
        comm = committee.combine(outputs["chart_analyst"], outputs["flow_analyst"], outputs["red_team"], policy)
        if any(comm[r] is None for r in ("chart", "flow", "red")):
            it["status"] = EXPIRED
            continue
        flags = (it["review"].get("red_team") or {}).get("red_flags") or {}
        keys = ("earnings_within_2d", "extended", "crowded", "adverse_flow", "sector_weak", "stale_catalyst")
        if flags.get("flag") is not False or any(flags.get(k) not in (0.0, 1.0) for k in keys) or sum(flags[k] for k in keys) >= 2:
            it["status"] = EXPIRED
            continue
        if comm["action"] == committee.HOLD or any((r or {}).get("verdict") == "VETO" for r in it["review"].values()):
            blocked.add(it["id"])
        factor = comm["red"]["downsize_factor"]
        if committee.cfg(policy)["no_view_half_size"] and comm["flow"]["score"] == 0 and comm["flow"]["direction"] == "no view":
            factor *= 0.5
        it["qty"] = math.floor(min(it["qty"], it["gate_qty"]) * factor)
        it["status"] = ARMED
    replay_policy = {**policy, "preclear": {**(policy.get("preclear") or {}), "require_review": False}}
    proposals, _ = step(replay, market, replay_policy, now, state)
    return [p for p in proposals if p["meta"]["preclear_id"] in blocked]


def _hm(s):
    h, m = str(s).split(":")[:2]
    return time(int(h), int(m))


def summary(doc):
    if not doc:
        return None
    c = {}
    for it in doc["intents"]:
        c[it["status"]] = c.get(it["status"], 0) + 1
    return {"date": doc.get("et_date"), "label": doc.get("label"), "counts": c,
            "intents": [{k: it.get(k) for k in ("id", "side", "trigger", "limit", "qty", "stop", "status", "reason",
                                                  "would_trigger", "handed")} for it in doc["intents"]]}
