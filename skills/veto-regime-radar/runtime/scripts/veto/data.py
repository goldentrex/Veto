"""Data layer: yfinance loader with disk cache + Moomoo candle-JSON adapter + labelled synthetic
fallback so the harness runs offline. Returns tidy DataFrames (open/high/low/close/volume, ts index).

Network is only touched by load_yf(); tests and the offline dry run use the adapter / synthetic.
Nothing here prints raw candles (scripts emit compact JSON only).
"""
from __future__ import annotations
import hashlib
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = ROOT / "data" / "cache"
COLS = ["open", "high", "low", "close", "volume"]


def _cache_path(symbol, interval, period):
    key = hashlib.sha1(f"{symbol}|{interval}|{period}".encode()).hexdigest()[:16]
    return CACHE_DIR / f"{symbol.replace('.', '_')}_{interval}_{key}.pkl"


def _normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    lower = {c: str(c).lower() for c in df.columns}
    df = df.rename(columns=lower)
    for c in COLS:
        if c not in df.columns:
            df[c] = np.nan
    df = df[COLS].astype(float)
    if not isinstance(df.index, pd.DatetimeIndex):
        if "ts" in df.columns:
            df.index = pd.to_datetime(df["ts"], unit="ms", utc=True)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df


def adapt_moomoo_candles(payload) -> pd.DataFrame:
    """Accept Moomoo kline JSON: {"kline_list":[{time_key(ms),open_price,high_price,low_price,
    close_price,volume}]} (also tolerates a bare list or {"data":{"items":[...]}})."""
    if isinstance(payload, dict):
        rows = payload.get("kline_list")
        if rows is None:
            rows = payload.get("data", {}).get("items") if isinstance(payload.get("data"), dict) else None
        if rows is None:
            rows = payload.get("items") or payload.get("candles") or []
    else:
        rows = payload or []
    recs = []
    for r in rows:
        tk = r.get("time_key", r.get("ts"))
        recs.append({
            "ts": pd.to_datetime(int(tk), unit="ms", utc=True) if tk is not None else None,
            "open": r.get("open_price", r.get("open")),
            "high": r.get("high_price", r.get("high")),
            "low": r.get("low_price", r.get("low")),
            "close": r.get("close_price", r.get("close")),
            "volume": r.get("volume", 0),
        })
    df = pd.DataFrame(recs)
    if len(df) == 0:
        return pd.DataFrame(columns=COLS)
    df = df.set_index("ts")
    return _normalize(df)


def yahoo_symbol(symbol):
    code = str(symbol).upper().split(".", 1)[1] if str(symbol).upper().startswith("US.") else str(symbol).upper()
    if code in ("VIX", "^VIX"):
        return "^VIX"
    return code.replace(".", "-")     # BRK.B -> BRK-B


CACHE_TTL_SECONDS = {"5m": 20, "1d": 6 * 3600}
QUOTE_META = {}


def load_yf(symbol, interval="5m", period="60d", use_cache=True, max_age=None):
    """yfinance Ticker.history (curl_cffi browser session) with a TTL disk cache.

    Index = bar OPEN time in America/New_York; bar close = open + interval. Prices are
    split/dividend adjusted (auto_adjust=True). Returns (df, source) with source in {cache,yfinance}.
    """
    import time
    cp = _cache_path(symbol, interval, period)
    ttl = CACHE_TTL_SECONDS.get(interval, 3600) if max_age is None else max_age
    if use_cache and cp.exists() and (ttl < 0 or time.time() - cp.stat().st_mtime <= ttl):
        try:
            obj = pickle.loads(cp.read_bytes())
            if isinstance(obj, dict) and "df" in obj:
                if obj.get("meta"):
                    QUOTE_META[yahoo_symbol(symbol)] = obj["meta"]
                return obj["df"], "cache"
            return obj, "cache"
        except Exception:
            pass
    import logging
    import yfinance as yf   # imported lazily; not needed offline
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)
    tk = yf.Ticker(yahoo_symbol(symbol))
    raw = None
    for attempt in range(3):
        try:
            raw = tk.history(interval=interval, period=period, auto_adjust=True, prepost=False)
            if raw is not None and len(raw):
                break
        except Exception:
            raw = None
        time.sleep(0.5 * (2 ** attempt))
    if raw is None or len(raw) == 0:
        raise RuntimeError(f"yfinance returned no data for {symbol} {interval} {period}")
    raw.index = raw.index.tz_convert("America/New_York")
    df = _normalize(raw)
    qmeta = None
    try:
        meta = tk.history_metadata or {}
        qts = meta.get("regularMarketTime")
        qts = float(qts.timestamp()) if hasattr(qts, "timestamp") else (float(qts) if qts else None)
        qmeta = {"price": meta.get("regularMarketPrice"), "quote_ts": qts}
        QUOTE_META[yahoo_symbol(symbol)] = qmeta
    except Exception:
        pass
    if use_cache:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cp.write_bytes(pickle.dumps({"df": df, "meta": qmeta}))
    return df, "yfinance"


def live_quotes(codes, now_ts, max_age=60):
    import math
    import yfinance as yf

    out = {}
    for code in codes:
        cached = QUOTE_META.get(yahoo_symbol(code)) or {}
        try:
            if not cached.get("quote_ts") or not 0 <= now_ts - float(cached["quote_ts"]) <= max_age:
                info = yf.Ticker(yahoo_symbol(code)).get_info()
                cached = {"price": info.get("regularMarketPrice"), "quote_ts": info.get("regularMarketTime"),
                          "market_cap": info.get("marketCap")}
            price, ts = float(cached["price"]), float(cached["quote_ts"])
            if math.isfinite(price) and price > 0 and math.isfinite(ts) and 0 <= now_ts - ts <= max_age:
                out[code] = {"price": price, "quote_ts": ts, "quote_source": "yahoo_regular_market"}
                if cached.get("market_cap"):
                    out[code]["market_cap"] = float(cached["market_cap"])
        except Exception:
            continue
    return out


def market_caps(codes, max_age=24 * 3600):
    """Market cap per code from yfinance fast_info, cached daily in data/cache/market_caps.json."""
    import json
    import time
    path = CACHE_DIR / "market_caps.json"
    cached = json.loads(path.read_text()) if path.exists() else {}
    fresh = path.exists() and time.time() - path.stat().st_mtime <= max_age
    missing = [c for c in codes if not fresh or c not in cached]
    if missing:
        import yfinance as yf
        for c in missing:
            try:
                t = yf.Ticker(yahoo_symbol(c))
                cap = t.fast_info.get("marketCap")
                if not cap:
                    # ETFs report fund net assets, not an equity marketCap; R2 needs a real size figure.
                    cap = (t.info or {}).get("totalAssets")
                if cap:
                    cached[c] = float(cap)
            except Exception:
                continue
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cached, sort_keys=True))
    moomoo_path = ROOT / "config" / "market_caps_moomoo.json"
    moomoo = json.loads(moomoo_path.read_text()) if moomoo_path.exists() else {}
    return {c: cached.get(c) or moomoo.get(c) for c in codes}


def synthetic_candles(symbol="SPY", days=60, interval="5m", seed=7, base=500.0,
                      end_date="2026-11-17"):
    """Deterministic labelled synthetic bars for offline harness/backtest fallback.

    NOT real data. df.attrs['synthetic']=True so reports never present it as measured edge.
    Intraday bars are session-aware (business days, 09:30-16:00, per_day bars) and share a coherent
    recent date range with the daily series so train/test splits and the SPY baseline align.
    """
    rng = np.random.default_rng(seed + sum(ord(c) for c in symbol))
    end = pd.Timestamp(end_date)
    if interval.endswith("m"):
        per_day = {"1m": 390, "5m": 78, "15m": 26, "30m": 13, "60m": 7}.get(interval, 78)
        session_days = pd.bdate_range(end=end, periods=days)
        idx = pd.DatetimeIndex([])
        for d in session_days:
            start = d.normalize() + pd.Timedelta(hours=9, minutes=30)
            idx = idx.append(pd.date_range(start, periods=per_day, freq=interval.replace("m", "min")))
        idx = idx.tz_localize("UTC")
        n = len(idx)
    else:
        idx = pd.bdate_range(end=end, periods=days).tz_localize("UTC")
        n = days
    rets = rng.normal(0.0002, 0.004, n)
    close = base * np.cumprod(1 + rets)
    open_ = close / (1 + rets)
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.002, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.002, n)))
    vol = rng.integers(1_000_000, 5_000_000, n).astype(float)
    df = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": vol}, index=idx)
    df.attrs["synthetic"] = True
    df.attrs["symbol"] = symbol
    return df


def get_candles(symbol, interval="5m", period="60d", moomoo_json=None, allow_synthetic=True,
                use_cache=True, allow_network=True):
    """Priority: Moomoo JSON adapter -> cache/yfinance -> labelled synthetic. Returns (df, meta).

    allow_network=False skips yfinance entirely (reproducible offline dry run); cache is still used.
    """
    if moomoo_json is not None:
        df = adapt_moomoo_candles(moomoo_json)
        if len(df):
            return df, {"source": "moomoo", "synthetic": False, "rows": len(df)}
    err = "network-disabled"
    if allow_network:
        try:
            df, src = load_yf(symbol, interval, period, use_cache=use_cache)
            if len(df):
                return df, {"source": src, "synthetic": False, "rows": len(df)}
        except Exception as e:
            err = str(e)[:120]
        else:
            err = "empty"
    elif use_cache and _cache_path(symbol, interval, period).exists():
        try:
            df = pickle.loads(_cache_path(symbol, interval, period).read_bytes())
            df = df["df"] if isinstance(df, dict) else df
            return df, {"source": "cache", "synthetic": False, "rows": len(df)}
        except Exception:
            pass
    if allow_synthetic:
        days = 60 if interval.endswith("m") else 504
        base = 18.0 if str(symbol).upper().endswith("VIX") else 500.0
        df = synthetic_candles(symbol, days=days, interval=interval, base=base)
        return df, {"source": "synthetic", "synthetic": True, "rows": len(df), "fallback_reason": err}
    raise RuntimeError(f"no data for {symbol}: {err}")