import pytest

from veto import sizing as S

POLICY = {"risk": {"R11": {"drawdown_halve_pct": -3.0},
                   "R12": {"losing_streak_trigger": 3, "halve_size_until_winners": 2}}}


def test_fixed_fractional_basic():
    assert S.fixed_fractional(100000, 0.25, 1.0, 500, 495) == 50


def test_fixed_fractional_regime_half():
    assert S.fixed_fractional(100000, 0.25, 0.5, 500, 495) == 25


def test_fixed_fractional_invalid_zero():
    assert S.fixed_fractional(0, 0.25, 1.0, 500, 495) == 0
    assert S.fixed_fractional(100000, 0.25, 1.0, 500, 500) == 0   # zero stop distance
    assert S.fixed_fractional(100000, 0.25, 0.0, 500, 495) == 0   # LOCKDOWN multiplier
    assert S.fixed_fractional(100000, 0.25, 1.0, 0, 495) == 0


def test_fixed_fractional_round_to():
    assert S.fixed_fractional(100000, 0.25, 1.0, 500, 495, round_to=10) == 50
    assert S.fixed_fractional(100000, 0.27, 1.0, 500, 495, round_to=10) == 50


def test_vol_target_cap_binds():
    # notional = 100000*0.005/0.01 = 50000, capped at 35% = 35000 -> 70 shares @500
    assert S.vol_target(100000, 0.5, 0.01, 500, 35.0) == 70


def test_vol_target_uncapped():
    # notional = 100000*0.005/0.02 = 25000 -> 50 shares
    assert S.vol_target(100000, 0.5, 0.02, 500, 35.0) == 50


def test_vol_target_invalid():
    assert S.vol_target(100000, 0.5, 0.0, 500, 35.0) == 0
    assert S.vol_target(0, 0.5, 0.01, 500, 35.0) == 0


def test_apply_halving_drawdown():
    assert S.apply_halving(100, -3.0, 0, 0, POLICY) == 50
    assert S.apply_halving(100, -2.0, 0, 0, POLICY) == 100


def test_apply_halving_streak():
    assert S.apply_halving(100, 0.0, 3, 0, POLICY) == 50
    assert S.apply_halving(100, 0.0, 3, 2, POLICY) == 100   # 2 winners -> streak cleared


def test_apply_halving_both():
    assert S.apply_halving(100, -3.0, 3, 0, POLICY) == 25


def test_reward_risk():
    assert S.reward_risk(100, 95, 110) == pytest.approx(2.0)
    assert S.reward_risk(100, 100, 110) is None


def test_min_stop_distance_ok():
    assert S.min_stop_distance_ok(100, 95, 4)
    assert not S.min_stop_distance_ok(100, 95, 6)
    assert not S.min_stop_distance_ok(None, 95, 4)