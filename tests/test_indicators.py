import math
import numpy as np
import pandas as pd
import pytest

from veto import indicators as I


def _df(n=30, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2026-11-17 09:30", periods=n, freq="5min", tz="UTC")
    close = 100 + np.cumsum(rng.normal(0, 0.5, n))
    open_ = close - rng.normal(0, 0.2, n)
    high = np.maximum(open_, close) + 0.3
    low = np.minimum(open_, close) - 0.3
    vol = rng.integers(1000, 5000, n).astype(float)
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": vol}, index=idx)


def test_ema_matches_pandas():
    s = pd.Series([1, 2, 3, 4, 5], dtype=float)
    out = I.ema(s, 3)
    exp = s.ewm(span=3, adjust=False).mean()
    assert np.allclose(out.values, exp.values)


def test_ema_empty():
    assert len(I.ema(pd.Series([], dtype=float), 5)) == 0


def test_atr_wilder_positive_and_matches_ewm():
    df = _df(40)
    a = I.atr(df, 14)
    tr = I.true_range(df)
    exp = tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1]
    assert a == pytest.approx(exp)
    assert a > 0


def test_atr_short_returns_none():
    assert I.atr(_df(1), 14) is None


def test_vwap_within_range():
    df = _df(20)
    v = I.vwap(df)
    assert df["low"].min() <= v <= df["high"].max()


def test_vwap_zero_volume_none():
    df = _df(5)
    df["volume"] = 0.0
    assert I.vwap(df) is None


def test_session_vwap_resets_daily():
    d1 = _df(10, seed=2)
    d2 = _df(10, seed=3)
    d2.index = d2.index + pd.Timedelta(days=1)
    both = pd.concat([d1, d2])
    sv = I.session_vwap(both)
    day2_only = I.vwap(d2)
    assert sv == pytest.approx(day2_only)   # last value reflects day 2 only (reset)


def test_rvol():
    assert I.rvol(3000, 1000) == pytest.approx(3.0)
    assert I.rvol(3000, 0) is None
    assert I.rvol(3000, None) is None


def test_daily_vol_fraction():
    close = pd.Series([100, 101, 102, 103, 104], dtype=float)
    v = I.daily_vol(close, 14)
    assert 0 < v < 0.05


def test_daily_vol_short_none():
    assert I.daily_vol(pd.Series([100.0]), 14) is None


def test_regression_slope_r2_perfect_trend():
    x = np.arange(120)
    close = pd.Series(np.exp(0.001 * x))
    r = I.regression_slope_r2(close, 90)
    assert r["r2"] > 0.99
    assert r["slope"] == pytest.approx(0.001, abs=1e-6)
    assert r["score"] > 0


def test_regression_slope_r2_short_none():
    assert I.regression_slope_r2(pd.Series([1, 2, 3]), 90) is None


def test_breadth_pct():
    up = pd.Series(np.arange(1, 40, dtype=float))      # rising -> above EMA20
    down = pd.Series(np.arange(40, 1, -1, dtype=float))  # falling -> below EMA20
    b = I.breadth_pct({"UP": up, "DOWN": down}, 20)
    assert b == pytest.approx(50.0)


def test_breadth_empty_none():
    assert I.breadth_pct({}, 20) is None


def test_mean_abs_move_from_open():
    days = [{"open": 100, "price_at_t": 102}, {"open": 100, "price_at_t": 98}]
    assert I.mean_abs_move_from_open(days) == pytest.approx(0.02)
    assert I.mean_abs_move_from_open([]) is None


def test_opening_range_first_bar():
    df = _df(10)
    orc = I.opening_range(df, 5)
    first = df.iloc[0]
    assert orc["high"] == pytest.approx(first["high"])
    assert orc["low"] == pytest.approx(first["low"])
    assert orc["mid"] == pytest.approx((first["high"] + first["low"]) / 2)
    assert orc["bars"] == 1


def test_opening_range_empty_none():
    assert I.opening_range(pd.DataFrame(columns=["open", "high", "low", "close", "volume"]), 5) is None