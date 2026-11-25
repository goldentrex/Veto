"""D6: every earn-step transition, both tiers, invariants, ledger rebuild, halving on top."""
import copy
import json
from datetime import datetime, timezone

import pytest

import risk_gate as rg
from veto import step as vstep


def pol(**over):
    p = {"earn_the_size": {"enabled": True, "start_multiplier": 0.5, "full_multiplier": 1.0,
                           "winning_sessions_to_step_up": 2}}
    p["earn_the_size"].update(over)
    return p


# --- earn_multiplier: every transition ---------------------------------------

@pytest.mark.parametrize("pnls,expected", [
    ([], 0.5),                       # no history -> start
    ([1.0], 0.5),                    # one win: not yet
    ([1.0, 2.0], 1.0),               # two consecutive wins -> full
    ([1.0, 2.0, 3.0], 1.0),          # stays full
    ([1.0, 2.0, -0.5], 0.5),         # any loss -> back to start
    ([1.0, 2.0, -0.5, 1.0], 0.5),    # streak reset: one win after loss
    ([1.0, 2.0, -0.5, 1.0, 1.0], 1.0),  # re-earned
    ([-1.0], 0.5),                   # loss from start stays start
    ([0.0], 0.5),                    # flat session
    ([1.0, 0.0, 1.0], 0.5),          # flat breaks the streak, no step down
    ([1.0, 1.0, 0.0], 1.0),          # flat after full keeps full
    ([None, "x", 1.0, 1.0], 1.0),    # unusable entries skipped
])
def test_earn_transitions(pnls, expected):
    assert vstep.earn_multiplier(pnls, pol()) == expected


def test_earn_disabled_and_custom_config():
    assert vstep.earn_multiplier([-5.0], pol(enabled=False)) == 1.0
    assert vstep.earn_multiplier([1.0, 1.0], pol(winning_sessions_to_step_up=3)) == 0.5
    assert vstep.earn_multiplier([1.0, 1.0, 1.0], pol(winning_sessions_to_step_up=3)) == 1.0
    assert vstep.earn_multiplier([], pol(start_multiplier=0.25)) == 0.25


# --- apply_risk_tier: both tiers x both steps, invariants ---------------------

@pytest.fixture
def base():
    return rg.load_policy(session_pnls=[1.0, 1.0])


@pytest.mark.parametrize("tier,step,a,c,heat,halt,flat", [
    ("conservative", 1.0, 0.25, 0.5, 3.0, -1.0, -1.5),
    ("conservative", 0.5, 0.125, 0.25, 3.0, -1.0, -1.5),
    ("risk_on", 1.0, 0.5, 1.0, 6.0, -1.5, -2.0),
    ("risk_on", 0.5, 0.25, 0.5, 6.0, -1.5, -2.0),
])
def test_tier_step_matrix(base, tier, step, a, c, heat, halt, flat):
    p = dict(base, risk_tier=tier)
    eff = rg.apply_risk_tier(p, step)
    assert eff["risk_tier_active"] == tier and eff["earn_step"] == step
    assert eff["risk"]["R7"]["risk_per_trade_pct"]["A"] == pytest.approx(a)
    assert eff["risk"]["R7"]["risk_per_trade_pct"]["C"] == pytest.approx(c)
    assert eff["sleeves"]["A"]["risk_per_trade_pct"] == pytest.approx(a)
    assert eff["sleeves"]["C"]["risk_per_trade_pct"] == pytest.approx(c)
    assert eff["risk"]["R8"]["portfolio_heat_max_pct"] == heat
    assert eff["risk"]["R10"]["daily_loss_halt_pct"] == halt
    assert eff["risk"]["R10"]["daily_loss_flatten_pct"] == flat


def test_non_tier_limits_never_change(base):
    cons = rg.apply_risk_tier(dict(base, risk_tier="conservative"), 1.0)
    on = rg.apply_risk_tier(dict(base, risk_tier="risk_on"), 0.5)
    for rid in ("R3", "R5", "R9", "R11", "R12"):
        assert cons["risk"][rid] == on["risk"][rid] == base["risk"][rid], rid
    assert cons["sleeves"]["E"] == on["sleeves"]["E"] == base["sleeves"]["E"]


def test_apply_risk_tier_is_pure_and_validates(base):
    before = copy.deepcopy(base)
    rg.apply_risk_tier(dict(base, risk_tier="risk_on"), 0.5)
    assert base == before
    with pytest.raises(ValueError):
        rg.apply_risk_tier(dict(base, risk_tier="yolo"), 1.0)
    for bad in (0.0, -0.5, 1.5):
        with pytest.raises(ValueError):
            rg.apply_risk_tier(base, bad)


# --- step rebuilt from persisted records, never a step file -------------------

def _verified_point(day, pnl, **changes):
    from veto import calendar
    ts = datetime.fromisoformat(day + "T16:10:00").replace(tzinfo=calendar.ET).timestamp()
    point = {"label": "LIVE", "source": "broker_verified", "synthetic_data": False,
             "account_id": "5830147", "completed": True, "phase": "postmortem", "session_pnl": pnl,
             "equity": 100000 + pnl,
             "broker_evidence": {"account_id": "5830147", "observed_at": ts,
                                 "sha256": {k: "a" * 64 for k in ("funds", "orders", "positions")}},
             "session_opening": {"account_id": "5830147", "source": "paper_api", "equity": 100000,
                                 "ts": datetime.fromisoformat(day + "T09:25:00").replace(tzinfo=calendar.ET).timestamp()}}
    return {**point, **changes}


def test_only_completed_verified_competition_sessions_can_earn_size(tmp_path):
    runs = tmp_path / "runs"
    rows = {
        "2026-11-12": [_verified_point("2026-11-12", 7)],
        "2026-11-13": [_verified_point("2026-11-13", 10, label="REPLAY")],
        "2026-11-16": [_verified_point("2026-11-16", 20, account_id="5297175")],
        "2026-11-17": [_verified_point("2026-11-17", 30, completed=False)],
        "2026-11-18": [_verified_point("2026-11-18", 40, source="unverified")],
        "2026-11-19": [_verified_point("2026-11-19", 9)],
    }
    for day, points in rows.items():
        (runs / day).mkdir(parents=True)
        (runs / day / "marks.jsonl").write_text("".join(json.dumps(p) + "\n" for p in points))
    now = datetime(2026, 11, 19, 22, tzinfo=timezone.utc)
    series = vstep.session_pnl_series(runs, account_id="5830147", now=now)
    assert series == [("2026-11-19", 9)]
    assert vstep.earn_multiplier([p for _, p in series], pol()) == 0.5
    (runs / "2026-11-18" / "marks.jsonl").write_text(json.dumps(_verified_point("2026-11-18", 8)) + "\n")
    series = vstep.session_pnl_series(runs, account_id="5830147", now=now)
    assert series == [("2026-11-18", 8), ("2026-11-19", 9)]
    assert vstep.earn_multiplier([p for _, p in series], pol()) == 1


def test_legacy_marks_and_order_fallback_cannot_earn_size(tmp_path):
    day = tmp_path / "2026-11-16"
    day.mkdir()
    (day / "marks.jsonl").write_text(json.dumps({"veto": 500, "label": "LIVE"}) + "\n")
    (tmp_path / "orders.json").write_text(json.dumps({"intents": {"practice": {"filled_qty": 1}}}))
    assert vstep.session_pnl_series(tmp_path, account_id="5830147") == []


def test_intraday_profit_cannot_step_up_but_verified_loss_steps_down(tmp_path):
    from veto import calendar
    day = "2026-11-24"
    (tmp_path / day).mkdir()
    now = datetime(2026, 11, 24, 12, tzinfo=calendar.ET)
    point = _verified_point(day, 30, completed=False, phase="monitor")
    point["broker_evidence"]["observed_at"] = now.timestamp()
    path = tmp_path / day / "marks.jsonl"
    path.write_text(json.dumps(point) + "\n")
    assert vstep.session_pnl_series(tmp_path, account_id="5830147", now=now) == []
    point.update(session_pnl=-30, equity=99970)
    path.write_text(json.dumps(point) + "\n")
    assert vstep.session_pnl_series(tmp_path, account_id="5830147", now=now) == [(day, -30)]


def test_load_policy_rebuilds_step_from_ledger(monkeypatch):
    from veto import step
    monkeypatch.setattr(step, "session_pnl_series", lambda *a, **k: [("d1", -5.0)])
    assert rg.load_policy()["earn_step"] == 0.5
    monkeypatch.setattr(step, "session_pnl_series", lambda *a, **k: [("d1", 1.0), ("d2", 2.0)])
    assert rg.load_policy()["earn_step"] == 1.0
    assert rg.load_policy(session_pnls=[-1.0])["earn_step"] == 0.5  # explicit override


# --- gate end-to-end: tier x step x R11/R12 halving on top --------------------

def gate_env(tier, pnls):
    p = rg.load_policy(session_pnls=pnls)
    p["risk_tier"] = tier
    p = rg.apply_risk_tier(p, vstep.earn_multiplier(pnls, p))
    p["accounts"]["competition_id"] = "COMP123"
    p["trading_enabled"] = True
    prop = {"proposal_id": "p1", "account_id": "COMP123", "symbol": "US.SPY", "side": "BUY",
            "qty": 200, "price": 500.0, "order_type": "limit", "stop_price": 495.0,
            "sleeve": "A", "asset_class": "etf", "market_cap": 4e11, "quote_ts": 1000.0,
            "expected_edge_usd": 1000.0, "is_entry": True, "fill_verification": "history",
            "submitted_is_filled": False, "hold_overnight": False, "leveraged_inverse": False}
    state = {"account_id": "COMP123", "total_equity": 100000.0, "cash": 100000.0,
             "positions": [], "open_orders": [], "orders_today": 0,
             "distinct_tickers_today": ["SPY"], "daily_pnl_pct": 0.0,
             "peak_equity": 100000.0, "current_drawdown_pct": 0.0, "losing_streak": 0,
             "winners_since_streak": 0, "stopped_out_today": [], "regime": "FULL",
             "session": "regular", "now_ts": 1010.0, "now_et": "10:00",
             "rth_open_et": "09:30", "rth_close_et": "16:00", "is_holiday": False,
             "outside_window": False, "in_event_blackout": False, "after_no_entry_et": False,
             "after_flat_by_et": False, "is_day1_end": False}
    return prop, state, p


def test_tier_changes_r7_budget_through_the_gate():
    # qty 200 x $5 risk = $1000 risk (1%): R7 fails in both tiers; R3's 20% internal cap
    # (40 shares) is tier-invariant and binds the final size in both columns.
    prop, state, cons = gate_env("conservative", [1.0, 1.0])
    v = rg.evaluate(prop, state, cons)
    r7 = next(r for r in v["rules"] if r["rule"] == "R7")
    assert r7["limit"] == pytest.approx(0.25) and v["adjusted_qty"] == 40
    prop, state, on = gate_env("risk_on", [1.0, 1.0])
    v = rg.evaluate(prop, state, on)
    r7 = next(r for r in v["rules"] if r["rule"] == "R7")
    assert r7["limit"] == pytest.approx(0.5) and v["adjusted_qty"] == 40  # R3 unchanged by tier


def test_earn_step_halves_r7_inside_the_gate():
    prop, state, p = gate_env("conservative", [1.0])  # one win -> still 0.5x
    assert p["earn_step"] == 0.5
    v = rg.evaluate(prop, state, p)
    r7 = next(r for r in v["rules"] if r["rule"] == "R7")
    # step budget $125 -> 25 shares, below the tier-invariant R3 cap of 40: step binds
    assert r7["limit"] == pytest.approx(0.125) and v["adjusted_qty"] == 25


def test_r11_and_r12_halving_apply_on_top_of_tier_and_step():
    prop, state, p = gate_env("risk_on", [1.0, 1.0])
    state["current_drawdown_pct"] = -3.5   # R11 halve band (-3, -5]
    state["losing_streak"] = 3             # R12 halve
    v = rg.evaluate(prop, state, p)
    # R7 target 100, R11/R12 halve targets 100, R3 cap 40 -> R3 still the min
    assert v["adjusted_qty"] == 40
    prop["qty"] = 60                       # halving (30) now binds below the R3 cap (40)
    v = rg.evaluate(prop, state, p)
    assert v["adjusted_qty"] == 30 and v["verdict"] == "DOWNSIZE"