"""Deterministic indicators (code computes, never an LLM). pandas/numpy only.

EMA, ATR (Wilder), VWAP (session), RVOL, Clenow regression slope x R^2, daily vol, breadth.
All functions tolerate short/empty input and return None / 0.0 rather than raising.
"""
from __future__ import annotations
import math

import numpy as np
import pandas as pd


def ema(series, span: int):
    s = pd.Series(series).astype(float)
    if len(s) == 0:
        return s
    return s.ewm(span=span, adjust=False).mean()


def true_range(df: pd.DataFrame) -> pd.Series:
    h = df["high"].astype(float)
    l = df["low"].astype(float)
    pc = df["close"].astype(float).shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr


def atr(df: pd.DataFrame, period: int = 14):
    """Wilder ATR. df needs high/low/close columns."""
    if len(df) < 2:
        return None
    tr = true_range(df)
    a = tr.ewm(alpha=1.0 / period, adjust=False).mean()
    val = a.iloc[-1]
    return float(val) if pd.notna(val) else None


def vwap(df: pd.DataFrame):
    """Session VWAP from typical price. df is one session (or reset per day via session_vwap)."""
    if len(df) == 0 or df["volume"].astype(float).sum() == 0:
        return None
    tp = (df["high"].astype(float) + df["low"].astype(float) + df["close"].astype(float)) / 3.0
    vol = df["volume"].astype(float)
    cum = (tp * vol).cumsum() / vol.cumsum()
    return float(cum.iloc[-1])


def session_vwap(df: pd.DataFrame):
    """VWAP resetting each calendar day; returns the latest session's VWAP (df ts-indexed)."""
    if len(df) == 0:
        return None
    if not isinstance(df.index, pd.DatetimeIndex):
        return vwap(df)
    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    vol = df["volume"].astype(float)
    pv = tp * vol
    day = df.index.date
    g = pd.DataFrame({"pv": pv.values, "v": vol.values, "d": day})
    sums = g.groupby("d")[["pv", "v"]].sum()
    row = sums.loc[day[-1]]
    return float(row["pv"] / row["v"]) if row["v"] else None


def rvol(first5_volume: float, avg_first5_14d: float):
    if not avg_first5_14d or avg_first5_14d <= 0:
        return None
    return float(first5_volume) / float(avg_first5_14d)


def daily_vol(close, window: int = 14):
    """Std of daily simple returns over window (fraction, not pct)."""
    s = pd.Series(close).astype(float)
    r = s.pct_change().dropna()
    if len(r) < 2:
        return None
    r = r.tail(window)
    v = r.std(ddof=1)
    return float(v) if pd.notna(v) else None


def regression_slope_r2(close, window: int = 90):
    """Clenow score: annualised log-price regression slope x R^2 over window."""
    s = pd.Series(close).astype(float).dropna().tail(window)
    n = len(s)
    if n < 5 or (s <= 0).any():
        return None
    y = np.log(s.values)
    x = np.arange(n, dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    yhat = slope * x + intercept
    ss_res = float(np.sum((y - yhat) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    r2 = max(0.0, min(1.0, r2))
    annual_slope = math.expm1(slope * 252.0)   # (e^slope)^252 - 1
    return {"slope": float(slope), "r2": r2, "annual_slope": annual_slope,
            "score": annual_slope * r2}


def breadth_pct(closes_by_symbol: dict, span: int = 20):
    """% of symbols whose last close is above their own EMA(span)."""
    above = 0
    total = 0
    for sym, closes in closes_by_symbol.items():
        e = ema(closes, span)
        if len(e) == 0 or pd.isna(e.iloc[-1]):
            continue
        total += 1
        c = pd.Series(closes).astype(float).iloc[-1]
        if c > e.iloc[-1]:
            above += 1
    return (100.0 * above / total) if total else None


def mean_abs_move_from_open(intraday_by_day: list):
    """Mean absolute move from open to time t across sessions (for sleeve B noise band).

    intraday_by_day: list of dicts {open, price_at_t}. Returns mean |price/open - 1|.
    """
    moves = []
    for d in intraday_by_day:
        o = d.get("open")
        p = d.get("price_at_t")
        if o and p and o > 0:
            moves.append(abs(p / o - 1.0))
    return float(np.mean(moves)) if moves else None


def opening_range(df: pd.DataFrame, minutes: int = 5):
    """High/low/mid of the first `minutes` of the session (df sorted, 1-min or 5-min bars)."""
    if len(df) == 0:
        return None
    first = df.iloc[0]
    start_ts = df.index[0]
    if hasattr(df.index, "dt") or isinstance(start_ts, pd.Timestamp):
        cutoff = start_ts + pd.Timedelta(minutes=minutes)
        window = df[df.index < cutoff]
        if len(window) == 0:
            window = df.iloc[:1]
    else:
        window = df.iloc[:max(1, minutes)]
    hi = float(window["high"].max())
    lo = float(window["low"].min())
    return {"high": hi, "low": lo, "mid": (hi + lo) / 2.0,
            "open": float(first["open"]), "bars": len(window)}