import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backtest"))
import run as bt   # noqa: E402

POL = bt.backtest_policy()


def test_trade_pnl_includes_friction():
    gross = 100 * (105 - 100)
    pnl = bt.trade_pnl(100, 100, 105, "BUY", POL)
    assert pnl < gross              # slippage + fees reduce it
    assert pnl == pytest.approx(493.9, abs=0.5)


def test_activity_fee_cap():
    # 100k shares sold: activity fee capped at $8.30, not 100000*0.000166=$16.60
    assert bt.fees(100000, POL) == pytest.approx(1.98 + 8.30)
    assert bt.fees(100, POL) == pytest.approx(1.98 + 0.0166)


def test_short_pnl_sign():
    pnl = bt.trade_pnl(100, 100, 95, "SELL", POL)
    assert pnl > 0                  # short profits when price falls


def test_metrics_keys_and_drawdown():
    curve = [("d1", 100000), ("d2", 101000), ("d3", 100500)]
    trades = [{"pnl": 100, "risk_usd": 50}, {"pnl": -50, "risk_usd": 50}]
    m = bt.metrics(curve, trades, 3)
    assert m["max_dd_pct"] < 0
    assert m["n_trades"] == 2
    assert m["expectancy_R"] == pytest.approx(0.5)   # (2R + -1R)/2
    assert "sharpe" in m and "trades_per_day" in m


def test_metrics_empty():
    m = bt.metrics([], [], 0)
    assert m["sharpe"] is None and m["n_trades"] == 0


def test_spy_baseline():
    idx = pd.DatetimeIndex([pd.Timestamp("2026-11-10"), pd.Timestamp("2026-11-11")]).tz_localize("UTC")
    spy = pd.DataFrame({"close": [100.0, 110.0]}, index=idx)
    dates = [pd.Timestamp("2026-11-10").date(), pd.Timestamp("2026-11-11").date()]
    b = bt.spy_baseline(spy, dates)
    assert b["total_return_pct"] == pytest.approx(10.0)


def test_backtest_policy_pinned_and_enabled():
    assert POL["accounts"]["competition_id"] == "COMP_BT"
    assert POL["trading_enabled"] is True
    assert POL["stop_orders_supported"] is bt.POLICY.get("stop_orders_supported", False)