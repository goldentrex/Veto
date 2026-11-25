"""Shadow book marks, VETO book, dated SPY baseline and veto attribution ($ and R, with n).

Shadow book: every real-data unfiltered ENTRY proposal at its policy size and decision price. One open shadow
position per (symbol, side, sleeve): repeats while it is open are duplicates, not new trades. Exits are
modelled on closed 5-min bars with the live exit rules: soft stop on the bar high/low (fill at the stop, or
the bar open if it gapped through), intraday sleeves A/D flat at 15:50 and B at 15:55 (bar close), C/core
marked at the last close. VETO book: real fills from the order ledger (probe slugs excluded). Baseline: SPY
bought at the first 5-min open of the baseline start date, on the competition capital.

Attribution is by gate verdict, never estimated: VETO/HOLD -> the shadow P&L avoided (sign flipped),
DOWNSIZE -> the removed fraction. Anything else in VETO - shadow is execution/timing (residual).
"""
from __future__ import annotations
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import yaml

from . import calendar as vcal, data, ledger

FLAT_ET = {"A": "15:50", "D": "15:50", "B": "15:55"}
CAPITAL = 100000.0
CONFIG_ROOT = Path(__file__).resolve().parent.parent.parent


def flat_overrides(et_date):
    """Calendar rules that bind the shadow book too: (default intraday cutoff, {code: cutoff}).
    NVDA print day -> semis flat by 15:45; half day -> every intraday sleeve flat by 12:45."""
    try:
        cal = yaml.safe_load((CONFIG_ROOT / "config" / "calendar.yaml").read_text())
        uni = yaml.safe_load((CONFIG_ROOT / "config" / "universe.yaml").read_text())
    except OSError:
        return None, {}
    default = None
    hd = vcal.half_day(et_date, cal)
    if hd:
        default = hd.get("flat_by_et", "12:45")
    per_code = {}
    for ev in cal.get("events") or []:
        if str(ev.get("date")) == str(et_date) and ev.get("rule") == "semis_zero_by_1545":
            for code in (uni.get("groups") or {}).get("semis", []):
                per_code[code] = ev.get("flatten_by_et", "15:45")
    return default, per_code


def _et_index(df):
    if df is None or len(df) == 0:
        return pd.DataFrame()
    df = df.copy()
    df.index = df.index.tz_localize(vcal.ET) if df.index.tz is None else df.index.tz_convert(vcal.ET)
    return df


def load_bars(symbols, now, allow_network=True):
    """Closed 5-min bars <= now per code. Synthetic data is refused (missing instead)."""
    out, missing = {}, []
    for code in symbols:
        try:
            df, meta = data.get_candles(f"US.{code}", "5m", "60d", allow_synthetic=False,
                                        allow_network=allow_network, use_cache=True)
        except RuntimeError:
            missing.append(code)
            continue
        df = _et_index(df)
        if meta.get("synthetic") or len(df) == 0:
            missing.append(code)
            continue
        out[code] = df[df.index + pd.Timedelta(minutes=5) <= now]
    return out, missing


def _hm(s):
    h, m = str(s).split(":")[:2]
    return int(h), int(m)


def entry_rows(date, count=None):
    """Real-data entry proposals from the shadow book, with their gate verdict (joined for legacy rows)."""
    dec = [d for d in ledger.read(date=date) if d.get("proposal_id") and not d.get("synthetic_data")]
    rows = []
    count = {} if count is None else count
    for s in ledger.read(path=ledger.runs_dir(date) / "shadow.jsonl"):
        if s.get("synthetic_data") or not s.get("entry_price"):
            continue
        t = float(s["now_ts"]) if s.get("now_ts") else _ts(s["ts"])
        count["real"] = count.get("real", 0) + 1
        if "is_entry" in s:
            if not s["is_entry"]:
                count["exits_excluded"] = count.get("exits_excluded", 0) + 1
                continue
            count["entries"] = count.get("entries", 0) + 1
            rows.append({**s, "t": t})
            continue
        d = next((x for x in dec if x["proposal_id"] == s["proposal_id"] and x.get("symbol") == s.get("symbol")
                  and abs(_ts(x["ts"]) - _ts(s["ts"])) <= 5), None)
        if d is None or not (d.get("risk_verdict") or {}).get("is_entry"):
            k = "unjoined_excluded" if d is None else "exits_excluded"
            count[k] = count.get(k, 0) + 1      # legacy row: unprovable entry, or an exit
            continue
        count["entries"] = count.get("entries", 0) + 1
        rows.append({**s, "t": t, "verdict": d.get("verdict"), "adjusted_qty": d.get("qty"),
                     "rules": d.get("rule_ids", []), "phase": d.get("phase"), "may_send": d.get("may_send")})
    return rows


def _ts(iso):
    return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()


def dedupe(rows, bars, now, default_flat=None, code_flat=None):
    """Open shadow positions; repeats while one is open are folded into it."""
    positions = []
    for r in sorted(rows, key=lambda x: x["t"]):
        code = str(r["symbol"]).removeprefix("US.")
        t = r["t"]
        cur = next((p for p in positions if p["code"] == code and p["side"] == r["side"]
                    and p["sleeve"] == r.get("sleeve") and p.get("account_id") == r.get("account_id")
                    and p.get("label") == r.get("label") and (p["exit_ts"] is None or p["exit_ts"] > t)), None)
        if cur:
            cur["duplicates"] += 1
            cur["verdicts"].append(r.get("verdict"))
            if r.get("adjusted_qty") is not None:
                cur["adjusted_qty"] = max(int(cur.get("adjusted_qty") or 0), int(r["adjusted_qty"]))
            continue
        p = {"code": code, "side": r["side"], "sleeve": r.get("sleeve"), "qty": int(r["qty"]),
             "entry": float(r["entry_price"]), "stop": r.get("stop"), "entry_ts": t, "proposal_id": r["proposal_id"],
             "verdicts": [r.get("verdict")], "adjusted_qty": r.get("adjusted_qty"), "duplicates": 0,
             "phase": r.get("phase"), "rules": r.get("rules"), "label": r.get("label"),
             "account_id": r.get("account_id"), "exit_ts": None}
        _exit(p, bars.get(code), now, default_flat, (code_flat or {}).get(code))
        positions.append(p)
    return positions


def _exit(p, df, now, default_flat=None, code_flat=None):
    """Entry bar is skipped (intrabar order unknown); stop on later bars; intraday flat at the bar ending at cutoff.
    code_flat (e.g. semis 15:45 on NVDA print day) and default_flat (half day) override the sleeve cutoff."""
    p.update(exit=None, exit_ts=None, exit_reason=None, mark=None, status="UNMARKED")
    if df is None or len(df) == 0:
        return
    t0 = pd.Timestamp(p["entry_ts"], unit="s", tz="UTC").tz_convert(vcal.ET)
    bars = df[df.index >= t0.floor("5min") + pd.Timedelta(minutes=5)]
    long_, stop = p["side"] == "BUY", p.get("stop")
    flat = code_flat or (default_flat if p["sleeve"] in FLAT_ET else None) or FLAT_ET.get(p["sleeve"])
    cutoff = None
    if flat:
        h, m = _hm(flat)
        cutoff = t0.normalize() + pd.Timedelta(hours=h, minutes=m)
        if t0 >= cutoff:
            p.update(exit=p["entry"], exit_ts=p["entry_ts"], exit_reason="after_flatten_deadline", status="CLOSED")
            return
    for ts, bar in bars.iterrows():
        end = ts + pd.Timedelta(minutes=5)
        if cutoff is not None and end > cutoff:
            done = df[(df.index + pd.Timedelta(minutes=5) <= cutoff) & (df.index >= t0.floor("5min"))]
            px = float(done["close"].iloc[-1]) if len(done) else p["entry"]
            p.update(exit=px, exit_ts=cutoff.timestamp(), exit_reason=f"intraday_flatten_{flat.replace(':', '')}",
                     status="CLOSED")
            return
        if stop is not None and ((long_ and float(bar["low"]) <= stop) or (not long_ and float(bar["high"]) >= stop)):
            gap = (long_ and float(bar["open"]) < stop) or (not long_ and float(bar["open"]) > stop)
            p.update(exit=float(bar["open"]) if gap else float(stop), exit_ts=end.timestamp(),
                     exit_reason="soft_stop", status="CLOSED")
            return
    if cutoff is not None and now >= cutoff.to_pydatetime():
        done = df[(df.index + pd.Timedelta(minutes=5) <= cutoff) & (df.index >= t0.floor("5min"))]
        if len(done):
            p.update(exit=float(done["close"].iloc[-1]), exit_ts=cutoff.timestamp(),
                     exit_reason=f"intraday_flatten_{flat.replace(':', '')}", status="CLOSED")
            return
    p.update(mark=float(df["close"].iloc[-1]), status="OPEN")


def _pnl(p):
    px = p["exit"] if p["status"] == "CLOSED" else p["mark"]
    if px is None:
        return None, None
    d = 1.0 if p["side"] == "BUY" else -1.0
    pnl = d * p["qty"] * (px - p["entry"])
    risk = abs(p["entry"] - float(p["stop"])) * p["qty"] if p.get("stop") is not None else 0.0
    return pnl, (pnl / risk if risk > 0 else None)


def veto_book(book_path, account_id, et_date, bars, now):
    """Real fills of entries created on et_date (probe slugs excluded), marked or closed."""
    raw = json.loads(Path(book_path).read_text()) if Path(book_path).exists() else {"intents": {}}
    its = raw.get("intents", {})
    out = []
    for key, it in its.items():
        if it.get("purpose") != "ENTRY" or str(it.get("account_id")) != str(account_id):
            continue
        meta = it.get("meta") or {}
        if (not it.get("filled_qty") or not it.get("avg_fill_price") or key.split("-")[-1].endswith("p") or
                meta.get("setup") == "PROBE" or meta.get("synthetic_data") or meta.get("shadow") or
                str(meta.get("label") or "LIVE").upper() != "LIVE"):
            continue
        if vcal.to_et(datetime.fromtimestamp(it["created_ts"], timezone.utc)).date().isoformat() != et_date \
                or it["created_ts"] > now.timestamp():
            continue
        if it.get("filled_at") and it["filled_at"] > now.timestamp():
            continue
        exits = [x for x in its.values() if x.get("parent_key") == key and x.get("filled_qty")
                 and (x.get("filled_at") or x["created_ts"]) <= now.timestamp()]
        q, d = int(it["filled_qty"]), 1.0 if it["side"] == "BUY" else -1.0
        closed_q = sum(int(x["filled_qty"]) for x in exits)
        realized = sum(d * int(x["filled_qty"]) * (float(x["avg_fill_price"]) - float(it["avg_fill_price"])) for x in exits)
        open_q = q - closed_q
        df = bars.get(it["code"])
        mark = float(df["close"].iloc[-1]) if open_q and df is not None and len(df) else None
        unreal = d * open_q * (mark - float(it["avg_fill_price"])) if open_q and mark is not None else 0.0
        pnl = None if (open_q and mark is None) else realized + unreal
        risk = abs(float(it["avg_fill_price"]) - float(it["stop_price"])) * q if it.get("stop_price") else 0.0
        out.append({"key": key, "code": it["code"], "side": it["side"], "sleeve": it.get("sleeve"), "qty": q,
                    "entry": float(it["avg_fill_price"]), "entry_ts": it["created_ts"], "stop": it.get("stop_price"),
                    "exit": float(exits[-1]["avg_fill_price"]) if exits else None, "open_qty": open_q, "mark": mark,
                    "status": "CLOSED" if open_q == 0 else "OPEN", "pnl": pnl,
                    "r": pnl / risk if pnl is not None and risk > 0 else None,
                    "account_id": str(account_id), "proposal_id": it.get("proposal_id"),
                    "exit_reason": exits[-1].get("reason") if exits else None,
                    "filled_at": it.get("filled_at"), "broker_order_id": it.get("broker_order_id"),
                    "source": "broker_fills" if it.get("broker_order_id") and it.get("filled_at") else "unverified",
                    "label": "LIVE"})
    return out


def baseline(bars_spy, start_date, now, capital=CAPITAL):
    if bars_spy is None or len(bars_spy) == 0:
        return {"status": "UNAVAILABLE", "reason": "no SPY bars"}
    day = bars_spy[bars_spy.index.date == pd.Timestamp(start_date).date()]
    if len(day) == 0:
        return {"status": "UNAVAILABLE", "reason": f"no SPY bar on {start_date} yet (first open not reached)"}
    open_px, last = float(day["open"].iloc[0]), float(bars_spy["close"].iloc[-1])
    return {"status": "AVAILABLE", "start_date": start_date, "start_bar_et": day.index[0].strftime("%Y-%m-%d %H:%M"),
            "open": open_px, "mark": last, "mark_bar_et": bars_spy.index[-1].strftime("%Y-%m-%d %H:%M"),
            "capital": capital, "pnl": round(capital * (last / open_px - 1.0), 2)}


def sent_qty(p, veto_rows):
    return sum(v["qty"] for v in veto_rows if v["code"] == p["code"] and v["side"] == p["side"] and
               p["entry_ts"] - 600 <= v["entry_ts"] <= (p["exit_ts"] or 1e12))


def attribute(positions, veto_rows):
    """Signed effect vs the shadow book, by gate outcome. Positive = the gate (or not sending) avoided a loss.
    vetoed/downsized are gate effects; approved_not_sent = trading disabled; sent = size sent below the policy
    size (1-share rehearsal); not_reviewed = shadow-only intents with no committee review (never a gate effect);
    the rest of VETO - shadow is execution and exit timing (residual)."""
    by = {k: [0.0, 0.0, 0] for k in ("vetoed", "downsized", "approved_not_sent", "sent", "not_reviewed")}
    unmarked = 0
    for p in positions:
        pnl, r = _pnl(p)
        p["pnl"], p["r"] = (round(pnl, 2) if pnl is not None else None), (round(r, 3) if r is not None else None)
        p["sent_qty"] = sent_qty(p, veto_rows)
        p["sent"] = p["sent_qty"] > 0
        ok = [v for v in p["verdicts"] if v in ("APPROVE", "DOWNSIZE")]
        if pnl is None:
            unmarked += 1
            p["gate_bucket"] = "unmarked"
            continue
        if any(v == "NOT_REVIEWED" for v in p["verdicts"]):
            key, frac = "not_reviewed", 1.0   # shadow-only: no committee review happened; not a gate veto
        elif not ok and not p["sent"]:
            key, frac = "vetoed", 1.0
        elif "APPROVE" not in ok and "DOWNSIZE" in ok and p.get("adjusted_qty") is not None and p["qty"]:
            key, frac = "downsized", 1.0 - min(1.0, float(p["adjusted_qty"]) / p["qty"])
        elif not p["sent"]:
            key, frac = "approved_not_sent", 1.0
        else:
            key, frac = "sent", 1.0 - min(1.0, p["sent_qty"] / p["qty"])   # sent smaller than policy size
        p["gate_bucket"] = key
        by[key][0] += -pnl * frac
        by[key][1] += -(r or 0.0) * frac
        by[key][2] += 1
    return {k: {"usd": round(v[0], 2), "r": round(v[1], 3), "n": v[2]} for k, v in by.items()}, unmarked


def agent_veto_rows(et_date, now, account_id):
    rows, seen = [], set()
    d = datetime.fromisoformat(et_date)
    for date in (et_date, (d + timedelta(days=1)).strftime("%Y-%m-%d")):
        for row in ledger.read(path=ledger.runs_dir(date) / "agent-veto.jsonl"):
            t = row.get("now_ts", 0)
            if not row.get("eligible") or row.get("synthetic_data") or row.get("label"):
                continue
            if str(row.get("account_id")) != str(account_id) or not (row.get("risk_verdict") or {}).get("may_send"):
                continue
            if t > now.timestamp() or vcal.to_et(datetime.fromtimestamp(t, timezone.utc)).date().isoformat() != et_date:
                continue
            if row["proposal_id"] in seen:
                continue
            seen.add(row["proposal_id"])
            rows.append({**row, "t": t, "verdict": "VETO"})
    return rows


def report(et_date, now, book_path, account_id, baseline_start, allow_network=True, label=None):
    rowcount = {}
    rows = [r for r in entry_rows_for_et(et_date, rowcount) if r["t"] <= now.timestamp()
            and (r.get("account_id") is None or str(r["account_id"]) == str(account_id))
            and str(r.get("label") or "LIVE").upper() == str(label or "LIVE").upper()]
    opportunities = agent_veto_rows(et_date, now, account_id) if not label else []
    veto_codes = _veto_codes(book_path, account_id)
    codes = sorted({str(r["symbol"]).removeprefix("US.") for r in rows + opportunities} | veto_codes | {"SPY"})
    bars, missing = load_bars(codes, now, allow_network)
    default_flat, code_flat = flat_overrides(et_date)
    positions = dedupe(rows, bars, now, default_flat, code_flat)
    opportunity_positions = dedupe(opportunities, bars, now, default_flat, code_flat)
    opportunity_pnls = [_pnl(p)[0] for p in opportunity_positions]
    opportunity_pnl = (round(sum(opportunity_pnls), 2) if opportunity_pnls and all(p is not None for p in opportunity_pnls) else None)
    vrows = veto_book(book_path, account_id, et_date, bars, now)
    attr, unmarked = attribute(positions, vrows)
    sh = [p["pnl"] for p in positions]
    vb = [v["pnl"] for v in vrows]
    shadow_pnl = None if any(x is None for x in sh) else round(sum(sh), 2)
    veto_pnl = None if any(x is None for x in vb) else round(sum(vb), 2)
    base = baseline(bars.get("SPY"), baseline_start, now)
    status = "AVAILABLE" if shadow_pnl is not None and veto_pnl is not None else "UNAVAILABLE"
    reasons = ([f"missing bars: {','.join(missing)}"] if missing else []) + \
              ([f"{unmarked} shadow positions unmarked"] if unmarked else [])
    attributed = round(attr["vetoed"]["usd"] + attr["downsized"]["usd"], 2)
    attributed_r = round(attr["vetoed"]["r"] + attr["downsized"]["r"], 3)
    ok = status == "AVAILABLE"
    return {
        "et_date": et_date, "as_of_et": vcal.to_et(now).strftime("%Y-%m-%d %H:%M"), "label": label,
        "attribution_status": status, "reasons": reasons,
        "veto_book": {"pnl": veto_pnl, "n": len(vrows), "r": _sum_r(vrows), "account_id": str(account_id),
                      "trades": vrows},
        "shadow_book": {"pnl": shadow_pnl, "n": len(positions), "r": _sum_r(positions),
                        "duplicates_folded": sum(p["duplicates"] for p in positions), "positions": positions},
        "agent_veto": {"pnl": opportunity_pnl, "n": len(opportunity_positions),
                       "positions": opportunity_positions, "scope": "ORB decision-local opportunities only",
                       "note": "Gross hypothetical P&L, not actual fills or a portfolio replay. Risk gates, recorded downsizes and deterministic red flags retained; no historical backfill."},
        "baseline": base,
        "veto_minus_shadow": round(veto_pnl - shadow_pnl, 2) if ok else None,
        "attribution": attr,
        "attributed_to_vetoes_usd": attributed if ok else None,
        "attributed_to_vetoes_r": attributed_r if ok else None,
        "attributed_to_vetoes_n": attr["vetoed"]["n"] + attr["downsized"]["n"],
        "residual_execution_usd": round(veto_pnl - shadow_pnl - attributed - attr["approved_not_sent"]["usd"]
                                        - attr["sent"]["usd"] - attr["not_reviewed"]["usd"], 2) if ok else None,
        "shadow_rows": rowcount,
    }


def _sum_r(rows):
    rs = [x.get("r") for x in rows]
    return None if any(r is None for r in rs) else round(sum(rs), 3)


def _veto_codes(book_path, account_id):
    if not Path(book_path).exists():
        return set()
    its = json.loads(Path(book_path).read_text()).get("intents", {})
    return {i["code"] for i in its.values() if str(i.get("account_id")) == str(account_id)}


def entry_rows_for_et(et_date, count=None):
    """Shadow rows whose decision falls on et_date (ledger dirs are UTC dates: check both)."""
    d = datetime.fromisoformat(et_date)
    out = []
    for udate in (et_date, (d + timedelta(days=1)).strftime("%Y-%m-%d")):
        for r in entry_rows(udate, count):
            if vcal.to_et(datetime.fromtimestamp(r["t"], timezone.utc)).date().isoformat() == et_date:
                out.append(r)
    return out


def curve_point(rep):
    return {"as_of_et": rep["as_of_et"], "veto": rep["veto_book"]["pnl"], "shadow": rep["shadow_book"]["pnl"],
            "agent_veto": rep.get("agent_veto", {}).get("pnl"),
            "baseline": rep["baseline"].get("pnl"), "n_veto": rep["veto_book"]["n"],
            "n_shadow": rep["shadow_book"]["n"], "label": rep.get("label")}
