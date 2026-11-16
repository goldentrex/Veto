# VETO setups — implementation and evidence limits

Use deterministic functions under scripts/veto/. Entry prices, ATR, sizes and thresholds are not
LLM estimates. Read policy.yaml and compare all proposals against risk_gate.py before human review.
All quantities below are proposed ceilings; the universal gate may downsize further.

## A — stocks-in-play opening-range breakout
Select top four names with first-five-minute RVOL>=1.5 versus fourteen prior first bars. Opening
candle direction must agree with the trade. Above range high: long; below range low: short only
in DEFENSE. Stop distance=max(0.10xATR14, absolute entry-to-range-midpoint distance). Risk 0.25%
x posture, <=15% name notional, <=4 A positions. No target; intended flatten 15:50 ET.

Resting stops unsupported selects a 15-minute range and marketable limit entry at 09:46.
The shipped draft cron is now 09:46, adjusted from the original plan's incompatible 09:36.
Map marketable_limit intent to broker type limit with an explicit price; it is not a third
supported sim order type. Five-minute soft stops are not equivalent to broker-native stops.

## B — QQQ/SPY noise-band momentum
At :00/:30, compute mean absolute open-to-same-time movement over fourteen prior sessions.
Bands=today open x(1 +/- mean move). Above upper: long with stop=max(upper,VWAP); below lower:
short with stop=min(lower,VWAP). No new proposal inside band. Target daily vol 0.5%, 35% sleeve
notional cap, multiplied by posture. Universal R3 currently binds at 20% before the 35% ceiling.
Expected edge is a provisional volatility-based input, not a calibrated probability.

Flat-inside and trailing updates for existing positions are intended policy behavior; the current
generator emits entries/NO_ACTION, not a complete position-management implementation. Intended
flat-by is 15:55; the shared flatten schedule currently starts earlier, at 15:50.

## C — trend-ranked swing
FULL only. EMA template: close>EMA50>EMA150>EMA200, with EMA200 rising over twenty sessions.
Sector relative strength top five, 12/6/3/1-month composite weights 0.3/0.3/0.2/0.2 versus SPY;
rank by positive ninety-day annualized regression slope x R-squared.

Setups implemented:
- EMA crossback: prior close below EMA20, latest above, EMA10>EMA20.
- Base-and-break: latest close above previous twenty-bar highs.
- VCP proxy: breakout over previous ten highs with ATR contracting; not a full discretionary VCP.

Stop distance=min(entry-to-structural-low,1.5xATR14); use the smaller positive distance, then subtract
it from entry. Structural low is prior ten-bar low. Target proxy adds base height to entry; RR>=2.
Risk 0.5%xposture, <=12% equity/name, <=4 positions. Intended holds 2–5 days, partial 50% at 2R,
move stop to breakeven and trail EMA10. Partial/breakeven automation is not implemented in the
live harness; backtest simplifies these exits. Close before earnings and November 25 15:45 is a
release requirement, not proof of an active cron/exit adapter.

## D — day-after-print drift
Use a verified earnings timestamp, never trade the print itself. Gap>=1xATR and holding the
five-minute range enables gap-up long with stop at gap-day low. A gap down allows no new longs;
shorts only in DEFENSE, stop at gap-day high. Top-quartile-close carry-to-C is metadata requiring
FULL posture and another gate/human review, not automatic overnight permission.
Configured NVDA earnings dates are organizer-sourced and must be checked with live event evidence.

## core_beta
FULL only: intended SPY 15% + QQQ 10%, otherwise zero. Proposed stop is 2xATR (fallback 3%).
The harness generates this during swing context; the policy's 15:45 decision time is not a separate
schedule. It cannot guarantee >=3 executed tickers without verified fills.

## Evidence required for every setup
Fresh timestamped quote <=60s, eligibility market cap, reconciled account/stop state, decision-time
candles and prior completed daily bars, explicit invalidation and documented expected-edge model.
Synthetic candles are harness inputs only. A candle close is not a current quote. The flat CSV/JSON
candle adapter still needs interval separation and runtime timestamp validation before live use.
No positive live/OOS edge has been established; do not tune on the held-out test sample.
