# VETO setups — implementation and evidence limits

Use deterministic functions under scripts/veto/. Entry prices, ATR, sizes and thresholds are not
LLM estimates. Read policy.yaml and compare all proposals against risk_gate.py before human review.
All quantities below are proposed ceilings; the universal gate may downsize further.

## A — stocks-in-play opening-range breakout
Select top four names with first-five-minute RVOL>=1.5 versus fourteen prior first bars. Opening
candle direction must agree with the trade. Above range high: long; below range low: short only
in DEFENSE. Stop distance=max(0.10xATR14, absolute entry-to-range-midpoint distance). Risk 0.25%
x posture, <=15% name notional, <=4 A positions. No target; intended flatten 15:50 ET.

Resting stops unsupported selects a 15-minute range. Preclear reviews conditional intents at
09:36; orb at 09:46 waits for a closed breakout bar, first eligible at 09:50 via a later stop check.
Untriggered intents expire at 10:15; trigger-time code re-gates without analyst/red-team fan-out.
Map marketable_limit to an explicit broker limit price. Five-minute soft stops are not native stops.

## B — QQQ/SPY noise-band momentum
At :00/:30, compute mean absolute open-to-same-time movement over fourteen prior sessions.
Bands=today open x(1 +/- mean move). Above upper: long with stop=max(upper,VWAP); below lower:
short with stop=min(lower,VWAP). No new proposal inside band. Target daily vol 0.5%, 35% sleeve
notional cap, multiplied by posture. Universal R3 currently binds at 20% before the 35% ceiling.
Expected edge is a provisional volatility-based input, not a calibrated probability.

B has weight zero under v1.2 and emits no new entries. The exit engine closes existing B exposure
at 15:55, including on a later stops cycle; the 15:50 flatten phase alone is not its deadline.
Noise-band flat-inside/trailing automation remains incomplete.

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
move stop to breakeven and trail EMA10. The exit engine can propose 2R partials, max-hold and
quote-supplied trail exits; verified-fill breakeven and live trail inputs remain incomplete.
Nov 25 15:45 closeout is implemented as a reducing intent, not an active cron or broker order;
before-earnings evidence/protection still requires validation.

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
Frozen weights are A 1.0, B 0, C 1.0; A's four OOS trades share one day and C has survivorship/
gap-fill sensitivity. These results do not establish a durable edge; do not tune on the holdout.
