"""Shared helpers for the four sleeves: session slicing, RVOL baselines, quote fallbacks,
universe metadata and posture/direction gating. Pure pandas/numpy; no network, no LLM.
"""
from __future__ import annotations
import math

import pandas as pd

from . import indicators, regime


def universe_meta(universe: dict) -> dict:
    meta = {}
    for group in ("etfs", "leaders", "hedges_intraday_only"):
        for row in universe.get(group, []) or []:
            code = str(row["symbol"]).upper()
            meta[code] = {
                "sector": row.get("sector"),
                "asset_class": row.get("asset_class", "stock"),
                "leveraged_inverse": bool(row.get("leveraged_inverse", False)),
            }
    return meta


def stock_codes(universe: dict) -> list:
    return [str(r["symbol"]).upper() for r in universe.get("leaders", []) or []]


def today_session(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or len(df) == 0:
        return pd.DataFrame()
    if isinstance(df.index, pd.DatetimeIndex):
        last_day = df.index[-1].date()
        return df[df.index.date == last_day]
    return df


def first_bar_volume_by_day(df: pd.DataFrame):
    if df is None or len(df) == 0 or not isinstance(df.index, pd.DatetimeIndex):
        return []
    g = df.groupby(df.index.date)["volume"].first()
    return [(d, float(v)) for d, v in g.items()]


def avg_first5_volume(df: pd.DataFrame, days: int = 14, exclude_today=True):
    vols = first_bar_volume_by_day(df)
    if exclude_today and vols:
        vols = vols[:-1]
    vols = vols[-days:]
    vals = [v for _, v in vols if v and v > 0]
    return float(sum(vals) / len(vals)) if vals else None


def probation_eligible(code: str, market: dict, baseline_days: int = 14) -> bool:
    """IPO probation names need min_history_days completed daily sessions plus a full
    prior-session RVOL baseline; avg_first5_volume alone would average a 1-2 day history."""
    rows = (market.get("universe") or {}).get("ipo_probation") or []
    row = next((r for r in rows if str(r.get("symbol", "")).upper() == str(code).upper()), None)
    if row is None:
        return True
    ddf = (market.get("daily") or {}).get(code)
    if ddf is None or len(ddf) < int(row.get("min_history_days", 15)):
        return False
    vols = first_bar_volume_by_day((market.get("intraday") or {}).get(code))
    prior = [v for _, v in vols[:-1] if v and v > 0]
    return len(prior) >= int(baseline_days)


def price_at_time(df: pd.DataFrame, hhmm: str):
    """Last close at or before hhmm on the latest session (for sleeve B noise band)."""
    t = today_session(df)
    if len(t) == 0 or not isinstance(t.index, pd.DatetimeIndex):
        return None
    try:
        h, m = hhmm.split(":")[:2]
        cutoff = t.index[-1].normalize() + pd.Timedelta(hours=int(h), minutes=int(m))
    except Exception:
        return float(t["close"].iloc[-1])
    sub = t[t.index <= cutoff]
    return float(sub["close"].iloc[-1]) if len(sub) else float(t["close"].iloc[0])


def moves_at_time(df: pd.DataFrame, hhmm: str, lookback: int = 14):
    """List of {open, price_at_t} per prior session at time hhmm (sleeve B band)."""
    if df is None or len(df) == 0 or not isinstance(df.index, pd.DatetimeIndex):
        return []
    out = []
    days = sorted(set(df.index.date))[-(lookback + 1):-1]
    try:
        h, m = hhmm.split(":")[:2]
        th, tm = int(h), int(m)
    except Exception:
        th, tm = 15, 30
    for d in days:
        day = df[df.index.date == d]
        if len(day) == 0:
            continue
        cutoff = day.index[0].normalize() + pd.Timedelta(hours=th, minutes=tm)
        sub = day[day.index <= cutoff]
        p = float(sub["close"].iloc[-1]) if len(sub) else float(day["close"].iloc[-1])
        out.append({"open": float(day["open"].iloc[0]), "price_at_t": p})
    return out


def get_quote(market: dict, code: str) -> dict:
    """Quote fields with fallback to last close. market_cap may be None -> gate R2 HOLDs."""
    q = dict((market.get("quotes", {}) or {}).get(code, {}))
    df = (market.get("intraday", {}) or {}).get(code)
    if df is None:
        df = (market.get("daily", {}) or {}).get(code)
    last = float(df["close"].iloc[-1]) if df is not None and len(df) else None
    meta = (market.get("universe_meta", {}) or {}).get(code, {})
    return {
        "price": q.get("price", last),
        "market_cap": q.get("market_cap"),
        "quote_ts": q.get("quote_ts"),
        "asset_class": q.get("asset_class", meta.get("asset_class", "stock")),
        "leveraged_inverse": q.get("leveraged_inverse", meta.get("leveraged_inverse", False)),
    }


def direction(posture: str, sleeve: str, policy: dict):
    """Return (long_ok, short_ok, size_fraction) for a sleeve in this posture."""
    allowed = regime.allowed_sleeves(posture, policy).get(sleeve, "none")
    if allowed in ("long", "both"):
        return True, allowed == "both", 1.0
    if allowed == "long_half":
        return True, False, 0.5
    if allowed == "short_half":
        return False, True, 0.5
    if allowed == "short_only":
        return False, True, 1.0
    if allowed == "both_half":
        return True, True, 0.5
    return False, False, 0.0   # none / LOCKDOWN


def cap_qty_notional(qty, equity, price, max_pct):
    if not equity or not price or price <= 0:
        return qty
    return int(min(qty, math.floor(equity * max_pct / 100.0 / price)))


def weighted_qty(qty, cfg):
    """Sleeve weight scales size (docs/backtest-protocol.md): floor(qty * weight), 0 if <1."""
    w = min(1.0, max(0.0, float(cfg.get("weight", 1.0))))
    return int(math.floor(int(qty) * w))


def provisional_edge(qty, per_share_move):
    """expected_edge_usd is a MODEL INPUT (provisional favorable move), not a measured result.

    R19 compares it to 3x round-trip cost. Sleeves pass a conservative per-share expectation
    (e.g. half an ATR); the backtest (M5) is what actually validates edge out of sample.
    """
    if qty is None or per_share_move is None:
        return None
    return float(qty) * float(per_share_move)