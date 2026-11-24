"""Sleeve E — ETF relative-strength core (Faber 2007; Antonacci dual momentum; Moreira & Muir).

Protocol: docs/protocol-addendum-K1-sleeve-E.md (pre-registered). Weekly rank on
0.30 R12m + 0.30 R6m + 0.20 R3m + 0.20 R1m (21 sessions per month); hold the top 3 that close
above their own SMA100, a failing slot stays in cash. Inverse-20d-vol weights scaled to a 5%
annualised basket-vol target, capped 20% per ETF and 45% total. Close-only stop at SMA100.
"""
from __future__ import annotations
import math

import pandas as pd

from . import sleeve_util as U
from .proposals import build_proposal, exit_proposal

SYMBOLS = ["SPY", "QQQ", "IWM", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI",
           "XLU", "XLB", "XLC", "XLRE", "TLT", "GLD"]
MONTH_DAYS = 21
SCORE_WEIGHTS = ((12, 0.30), (6, 0.30), (3, 0.20), (1, 0.20))


def targets(daily: dict, asof, equity: float, cfg: dict) -> dict | None:
    """Pure weekly ranking + weights. `daily` frames must end at or before `asof` (the rank day).
    Returns None until at least 3 ETFs are eligible. Shares are floored against `equity`."""
    trend_n = int(cfg.get("trend_sma_days", 100))
    vol_n = int(cfg.get("vol_days", 20))
    min_hist = int(cfg.get("min_history_days", 253))
    top_n = int(cfg.get("top_n", 3))
    asof_ts = pd.Timestamp(asof)
    tz = next((f.index.tz for f in daily.values() if f is not None and len(f) and f.index.tz is not None), None)
    if tz is not None and asof_ts.tzinfo is None:
        asof_ts = asof_ts.tz_localize(tz)
    elif tz is None and asof_ts.tzinfo is not None:
        asof_ts = asof_ts.tz_localize(None)
    rows = {}
    for sym in cfg.get("symbols", SYMBOLS):
        df = daily.get(sym)
        if df is None or len(df) < min_hist:
            continue
        df = df[df.index <= asof_ts]
        if len(df) < min_hist or df.index[-1] != asof_ts:
            continue
        close = df["close"].astype(float)
        rets = close.pct_change().dropna()
        if len(rets) < vol_n:
            continue
        score = 0.0
        for months, w in SCORE_WEIGHTS:
            n = months * MONTH_DAYS
            score += w * (float(close.iloc[-1]) / float(close.iloc[-1 - n]) - 1.0)
        sma = float(close.iloc[-trend_n:].mean())
        sigma = float(rets.iloc[-vol_n:].std(ddof=1)) * math.sqrt(252)
        if not sigma or sigma <= 0:
            continue
        rows[sym] = {"score": score, "close": float(close.iloc[-1]), "sma100": sma,
                     "passes": float(close.iloc[-1]) > sma, "sigma": sigma,
                     "rets": rets.iloc[-vol_n:]}
    if len(rows) < top_n:
        return None
    ranked = sorted(rows, key=lambda s: -rows[s]["score"])
    top = ranked[:top_n]
    inv = {s: 1.0 / rows[s]["sigma"] for s in top}
    tot = sum(inv.values())
    w = {s: inv[s] / tot for s in top}
    rets_df = pd.DataFrame({s: rows[s]["rets"] for s in top}).dropna()
    basket = sum(w[s] * rets_df[s] for s in top)
    sigma_basket = float(basket.std(ddof=1)) * math.sqrt(252) if len(basket) > 1 else None
    k = (float(cfg.get("target_vol_annual", 0.05)) / sigma_basket) if sigma_basket else 0.0
    cap_each = float(cfg.get("max_per_etf_pct", 20.0)) / 100.0
    cap_total = float(cfg.get("max_total_pct", 45.0)) / 100.0
    weights = {s: min(cap_each, k * w[s]) if rows[s]["passes"] else 0.0 for s in top}
    total = sum(weights.values())
    if total > cap_total:
        weights = {s: v * cap_total / total for s, v in weights.items()}
    for s in top:
        rows[s].update({"weight": weights[s],
                        "shares": int(math.floor(weights[s] * equity / rows[s]["close"])) if weights[s] > 0 else 0})
    return {"asof": str(asof_ts.date()), "ranked": ranked, "top": top,
            "sigma_basket": sigma_basket, "k": k, "total_weight": sum(weights.values()), "rows": rows}


def rebalance_due(book, account_id, et_date) -> bool:
    """First live session, or the first swing run of a new ISO week (no E entry dated this week).
    Recoverable from broker remarks because the ledger itself is rebuilt from them."""
    if book is None or not book.intents:
        return True
    week = pd.Timestamp(et_date).isocalendar()[:2]
    for it in book.intents.values():
        if it.get("purpose") != "ENTRY" or it.get("sleeve") != "E":
            continue
        if account_id is not None and it.get("account_id") != str(account_id):
            continue
        d = pd.Timestamp(float(it["created_ts"]), unit="s", tz="UTC").tz_convert("America/New_York")
        if tuple(d.isocalendar()[:2]) == tuple(week):
            return False
    return True


def generate(market: dict, policy: dict, due: bool = True) -> list:
    """Rebalance deltas as proposals: buys/increases are entries, reductions are reducing exits."""
    cfg = policy.get("sleeves", {}).get("E", {})
    if not cfg.get("enabled", False) or float(cfg.get("weight", 0.0)) <= 0 or not due:
        return []
    state = market.get("state", {})
    equity = state.get("total_equity")
    if not equity or equity <= 0:
        return []
    daily = market.get("daily", {}) or {}
    last_days = [df.index[-1].date() for df in daily.values() if df is not None and len(df)]
    if not last_days:
        return []
    res = targets(daily, pd.Timestamp(max(last_days)), float(equity), cfg)
    if res is None:
        return []
    held = {}
    for p in state.get("positions", []) or []:
        if p.get("sleeve") == "E":
            code = str(p.get("symbol", "")).split(".", 1)[-1]
            held[code] = held.get(code, 0) + int(p.get("qty", 0))
    band_pct = float(cfg.get("rebalance_band_pct", 1.0)) / 100.0
    out = []
    for sym in res["top"]:
        r = res["rows"][sym]
        target, cur = r["shares"], held.get(sym, 0)
        delta = target - cur
        if delta == 0 or (cur > 0 and target > 0 and abs(delta) * r["close"] < band_pct * equity):
            continue
        q = U.get_quote(market, sym)
        price = q.get("price") or r["close"]
        if delta > 0:
            edge = delta * price * r["sigma"] / math.sqrt(52)
            out.append(build_proposal(
                symbol=sym, side="BUY", qty=delta, price=price, stop_price=r["sma100"], sleeve="E",
                quote_ts=q.get("quote_ts"), market_cap=q.get("market_cap"), asset_class="etf",
                expected_edge_usd=edge, account_id=state.get("account_id"), hold_overnight=True,
                order_type="limit", session=state.get("session", "regular"),
                meta={"setup": "etf_rs_rebalance", "score": round(r["score"], 4),
                      "sma100": r["sma100"], "target_weight": round(r["weight"], 4),
                      "stop_mode": "close_only"}))
        else:
            out.append(exit_proposal(symbol=sym, side="SELL", qty=-delta, price=price, sleeve="E",
                                     quote_ts=q.get("quote_ts"), account_id=state.get("account_id"),
                                     reason="rebalance_trim", session=state.get("session", "regular")))
    for sym, cur in held.items():
        if sym in res["top"] or cur <= 0:
            continue
        q = U.get_quote(market, sym)
        out.append(exit_proposal(symbol=sym, side="SELL", qty=cur, price=q.get("price"), sleeve="E",
                                 quote_ts=q.get("quote_ts"), account_id=state.get("account_id"),
                                 reason="rebalance_exit", session=state.get("session", "regular")))
    return out


def sma100(daily_df, days: int = 100):
    if daily_df is None or len(daily_df) < days:
        return None
    return float(daily_df["close"].astype(float).iloc[-days:].mean())
