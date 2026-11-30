import json
import sys

import pytest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import submission_export as se  # noqa: E402


def test_max_drawdown_from_peak():
    assert se.max_drawdown_pct([100, 110, 99, 120]) == (99 / 110 - 1) * 100


def test_sharpe_undefined_for_flat_or_single_return():
    assert se.sharpe([100_000, 100_000], 100_000) is None
    assert se.sharpe([101_000], 100_000) is None


def test_daily_closes_never_invent_missing_days():
    pts = [{"ts": "2026-11-17T21:00:00+00:00", "equity": 100_500},
           {"ts": "2026-11-19T20:30:00+00:00", "equity": 99_800}]
    now = datetime(2026, 11, 19, 22, 0, tzinfo=timezone.utc)
    assert se.daily_closes(pts, now) == [("2026-11-17", 100_500.0)]


def test_performance_flat_book():
    pts = [{"ts": "2026-11-19T15:00:00+00:00", "equity": 100_000.0}]
    perf = se.performance(pts, datetime(2026, 11, 20, 22, 0, tzinfo=timezone.utc))
    assert perf["return_pct"] == 0 and perf["max_drawdown_pct"] == 0
    assert perf["sharpe_annualized"] is None and perf["return_over_dd"] is None
    assert perf["daily_closes"] == []
    assert len(perf["missing_daily_closes"]) == 4


def test_observations_after_window_close_are_excluded():
    pts = [{"ts": "2026-11-27T17:30:00+00:00", "equity": 101_000.0},
           {"ts": "2026-11-30T15:00:00+00:00", "equity": 90_000.0}]
    perf = se.performance(pts, datetime(2026, 11, 30, 16, 0, tzinfo=timezone.utc))
    assert perf["final_equity"] == 101_000.0


def test_parse_verdict_handles_fenced_json():
    assert se.parse_verdict('```json\n{"phase":"stops","action":"NO_ACTION"}\n```')["phase"] == "stops"
    assert se.parse_verdict("no json here") is None


def test_native_broker_partial_fill_is_counted(tmp_path, monkeypatch):
    broker = tmp_path / "state" / "broker_live"
    broker.mkdir(parents=True)
    rows = [{"order_id": "1", "symbol": "SPY", "cum_qty": "2", "status": 3,
             "create_time": str(int(datetime(2026, 11, 19, 15, tzinfo=timezone.utc).timestamp() * 1_000_000))},
            {"order_id": "2", "symbol": "QQQ", "cum_qty": "0", "status": 2,
             "create_time": str(int(datetime(2026, 11, 19, 16, tzinfo=timezone.utc).timestamp() * 1_000_000))}]
    (broker / "orders.json").write_text(json.dumps({"ret_code": 0, "data": {"orders": rows},
                                                    "pagination": {"has_more": False}}))
    monkeypatch.setattr(se, "ROOT", tmp_path)
    orders, fills = se.orders_and_fills()
    assert len(orders) == 2 and [f["symbol"] for f in fills] == ["SPY"]


def test_incomplete_broker_history_fails_closed(tmp_path, monkeypatch):
    broker = tmp_path / "state" / "broker_live"
    broker.mkdir(parents=True)
    (broker / "orders.json").write_text(json.dumps({"ret_code": 0, "data": {"orders": []},
                                                    "pagination": {"has_more": True}}))
    monkeypatch.setattr(se, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="incomplete"):
        se.orders_and_fills()


def test_closed_trade_summary_matches_filled_prices():
    fills = [
        {"symbol": "TEAM", "side": 1, "cum_qty": "10", "avg_fill_price": "143.105", "update_time": "1"},
        {"symbol": "BMY", "side": 1, "cum_qty": "29", "avg_fill_price": "61.635", "update_time": "2"},
        {"symbol": "BMY", "side": 2, "cum_qty": "29", "avg_fill_price": "60.88", "update_time": "3"},
        {"symbol": "TEAM", "side": 2, "cum_qty": "10", "avg_fill_price": "137.83", "update_time": "4"},
    ]
    summary = se.closed_trade_summary(fills)
    assert summary["round_trips"] == 2
    assert summary["closed_trade_price_pnl_usd"] == -74.645


def test_closed_window_without_post_close_snapshot_stays_provisional():
    status = se.submission_status(datetime(2026, 11, 28, 2, 0, tzinfo=timezone.utc), False,
                                  datetime(2026, 11, 25, 19, 10, tzinfo=timezone.utc).timestamp())
    assert status["state"] == "closed_window_unverified"
    assert status["window_closed"] is True
    assert status["post_close_broker_verified"] is False
    assert status["snapshot_predates_close"] is True


def test_final_status_requires_explicit_verified_mode():
    status = se.submission_status(datetime(2026, 11, 28, 2, 0, tzinfo=timezone.utc), True,
                                  datetime(2026, 11, 27, 18, 5, tzinfo=timezone.utc).timestamp())
    assert status["state"] == "final_verified"
    assert status["post_close_broker_verified"] is True
