# Protocol addendum K4 — Sleeve F: intraday VWAP mean reversion (pre-registered)

Status: PRE-REGISTERED. Written before any sleeve F backtest number was seen. This addendum fixes the hypothesis, universe, parameters, exits, cost model, and decision rule for sleeve F. After the out-of-sample (OOS) results are observed, the ONLY permitted change is applying the pre-registered weight rule (0 / 0.5 / 1.0). No parameter tuning, no universe edits, no exit tweaks after seeing results.

> Provenance note: the original pre-registration commit `b382c41` (this file, parameters only) was made before the backtest run, then discarded when a concurrent session reset `main` back to `1b186f2`. The file is restored here with byte-identical parameters; the run used exactly these parameters and no tuning occurred after seeing numbers. The result section below was appended after the single evaluation.

## Motivation

Sleeve A (ORB breakout) is momentum-triggered and fires only on the first 5-minute bar; sleeve C (swing) is blocked in CAUTIOUS/DEFENSE. Trade count is therefore low and market-dependent. Sleeve F adds a distinct, intraday mean-reversion source: buy short-term oversold dips relative to the session VWAP in names that are in a daily uptrend, expecting reversion toward VWAP. This is a different edge from A (breakout) and C (multi-day swing), so it can add trades without loosening any risk gate.

## Hypothesis

In large-cap US names in a daily uptrend, an intraday pullback to >= 0.75 ATR(14) below the session VWAP tends to revert toward VWAP before the close. Long-only; no shorting.

## Universe and eligibility

- Candidate set: `universe.orb_wide` (the 172-name K3 wide pool). No new symbols are added by K4.
- Per-name eligibility on each session date (no lookahead): prior daily close >= $10 and market cap >= $5B (same floors as K2 `eligible()`).
- Daily trend filter (using prior daily bars only): prior close > EMA(20) AND EMA(10) > EMA(20). Names failing the trend filter are skipped that day.

## Signal and parameters (FIXED)

- Bar data: frozen 5-minute bars (cache `data/cache/protocol`, END = 2026-11-16), same sessions as K2 (QQQ 5m sessions with >= 70 bars; 70/30 IS/OOS split via `protocol_run.split`).
- Check times (ET): 10:00, 11:00, 12:00, 13:00, 14:00. Decisions use bars CLOSED by the check time (bar open + 5min <= check), mirroring `cycle.load_market`.
- Session VWAP: typical-price (H+L+C)/3 volume-weighted over today's closed bars.
- ATR: Wilder ATR(14) on prior daily bars.
- Stretch = (session_VWAP - last_closed_close) / ATR14_daily.
- Entry: LONG when stretch >= `entry_stretch_atr` = 0.75 and trend filter passes.
- Stop: entry_price - `stop_atr_mult` (0.75) x ATR14.
- Target: the session VWAP at entry time (fixed for the trade). R:R ~ 1:1 by construction.
- Ranking: among qualifying names at a check, rank by stretch descending; take top `top_n` = 4.
- Concurrency: `max_concurrent` = 4 open F positions; one entry per symbol per session; no re-entry after a stop-out (R17).
- Sizing: fixed-fractional `risk_per_trade_pct` = 0.25% of equity x regime multiplier; notional cap 15% of equity per name; sleeve weight applied via `weighted_qty`.

## Regime gating

- FULL: F long (frac 1.0). CAUTIOUS: F long_half (frac 0.5). DEFENSE: none. LOCKDOWN: none.
- F is long-only; it never shorts.

## Exits (gap-adjusted PRIMARY, conservative stop-first)

On bars after entry, in order within each bar:
1. Stop hit (low <= stop): if the bar opens below stop, fill at the open (`stop_gap`); else fill at stop (`stop`).
2. Target hit (high >= target): if the bar opens above target, fill at the open (`target_gap`); else fill at target (`target`).
3. Time: flat by 15:50 ET (`time`), exit at the last closed bar close <= 15:50.
Stop is evaluated before target within a bar (conservative). No resting stops live; gap-through fills at open (Prompt 04 model).

## Cost model

Same as the frozen protocol (`backtest/run.py`): platform fee 0.99 x 2 per round trip + activity fee min(qty x 0.000166, 8.30); slippage 2 bps/side against the trade.

## Decision statistic and weight rule (pre-registered)

- PRIMARY: day-clustered OOS (K2 method): one observation per trading day = sum of that day's trade R (pnl / risk_usd); t = mean / (sd / sqrt(n_days)).
- Weight rule (`a_wide_run.day_weight`): mean_day_R <= 0 or n_days == 0 -> 0.0; mean_day_R > 0 and t >= 1.0 -> 1.0; mean_day_R > 0 and t < 1.0 -> 0.5.
- Trade-level OOS expectancy/t reported for context only.
- Sleeve F is armed live ONLY if the day-clustered OOS weight > 0. If weight = 0, F stays disabled (weight 0) and this addendum records the negative result.

## Discipline
Parameters above are frozen before the run. After the OOS numbers are seen, the ONLY permitted action is applying the weight rule (0 / 0.5 / 1.0). No threshold, universe, exit, or sizing change is allowed post-hoc. If weight = 0, sleeve F stays disabled and this addendum records the negative result.

## Result (single evaluation, `--segment all`, frozen <= 2026-11-16)

Run once after the parameters were fixed; no parameter was changed after seeing numbers.

| Segment | Sessions | Trades | Expectancy (R) | t | Win rate | Net P&L |
|---|---|---|---|---|---|---|
| In-sample | 42 | 10 | -0.0715 | -0.438 | 30% | -$71.29 |
| Out-of-sample | 18 | **0** | n/a | n/a | n/a | $0.00 |

- Day-clustered OOS: `n_days = 0` -> **weight 0.0** by the pre-registered rule (n = 0 -> 0).
- Exit mix (all sessions): 8 time, 1 target, 1 stop — the dip rarely reverted to VWAP before the 15:50 flat.
- The setup is rare: 10 entries in 42 in-sample sessions (~0.24/day), and in-sample expectancy is itself negative.

**Decision: sleeve F is NOT armed.** The VWAP mean-reversion edge as specified did not survive the frozen out-of-sample window (zero OOS trades, negative in-sample expectancy). Per the discipline above, no threshold/universe/exit/sizing tuning was performed to chase a better number.

## Disposition

F is kept as a **backtest-only research artifact** (`backtest/sleeve_f_impl.py`, `backtest/sleeve_f_run.py`, `backtest/sleeve_f_results.json`, `tests/test_sleeve_f.py`). It is **not** imported by the live cycle, **not** added to `config/policy.yaml`, and the live `regime.allowed_sleeves` map is unchanged — so there is no deployed-source change and no re-apply is required. The F posture rules are inlined in the backtest impl to reproduce the evaluation without touching live source. A future mean-reversion attempt would need a new pre-registered addendum (a different hypothesis/parameters), not a tweak of this one.