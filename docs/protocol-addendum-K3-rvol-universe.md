# Protocol addendum K3: Sleeve A RVOL floor + wider universe (user-authorized, live-only)

Authorized by the user on 2026-11-19: "lower the RVOL threshold and widen the universe so we get
more trades tonight, but keep the risk gates and only good trades." This is a **frequency /
eligibility** change to the live Sleeve A candidate funnel. It extends docs/backtest-protocol.md
(frozen at 734d4e3) and does not change that file, and it does **not** re-run or re-weight any
backtest. Sleeve weights are untouched (A stays 0.5).

## What changed (policy v1.4 -> v1.5)
- `sleeves.A.rvol_min`: **1.5 -> 1.2**. RVOL is still first-5-min volume / 14-session average of
  first-bar volume; 1.2 still requires above-average opening volume ("in play"), just less extreme.
- `config/universe.yaml groups.orb_wide`: **101 -> 172 names**. Added 71 liquid US large-caps,
  every one validated on live yfinance at fetch time (last price >= $10, marketCap >= $5B).
  The added names span software/internet, semis, financials, healthcare, consumer, travel,
  industrials, energy and materials. Pinned in config/universe.yaml (K3 comment block).

## What did NOT change (the "keep the risk gates / only good trades" guarantee)
- Deterministic gate **R1-R20** verbatim, including R2 price >= $1 / mktcap >= $500M re-check on
  every order, R3 single-symbol, R5 order caps, R7 risk-per-trade, R9 gross, R11 drawdown,
  R15 quote freshness, R17 no re-entry after stop.
- `top_n = 4` and `max_concurrent = 4`: at most 4 concurrent A entries regardless of universe size.
  The wider pool only changes *which* 4 are chosen (highest RVOL among actual breakouts).
- Direction / regime posture (shorts only in DEFENSE), the 15-min opening-range fallback,
  first-bar trigger mode, the chart/flow/red-team committee (may only veto/downsize), fixed-fractional
  sizing x regime multiplier, 15% notional-per-name cap, and the 15:50 flat. All unchanged.
- Regime breadth is still computed on the pre-adoption leader set, so the added names cannot move
  the posture (same isolation as K2).

## Evidence for the threshold (real cached candles, no synthetic)
Replay of the last 10 sessions on the then-current 101-name universe, direction-allowed name-days
(n = 482): RVOL median 0.70, p75 1.10, p90 1.64. Name-days passing each floor:
- >= 1.5 : 58
- >= 1.3 : 84
- >= 1.2 : 99  (+71% vs 1.5)
- >= 1.1 : 121
- >= 1.0 : 144

The marginal band **1.2 <= RVOL < 1.5** produced 4 breakouts that actually triggered over those 10
sessions, and **all 4 were gate-APPROVE / may_send=True**: JPM SELL (1.307), BKNG SELL (1.304),
AMAT SELL (1.406), CRM SELL (1.289). So the lowered floor admits candidates that the unchanged gate
still clears — more good trades, not forced ones. Script: /tmp/rvol_threshold_evidence.py (ad-hoc
analysis, not part of the shipped harness).

## Bias / disclosure
- Universe membership and the $5B cap screen are as of 2026-11-19 (survivorship / look-ahead bias),
  same disclosure as K2. Over a single live session this is negligible.
- This change was made after two live sessions produced zero A entries and the 2026-11-18 filtering
  audit found RVOL >= 1.5 dropped 851/1010 name-days. It is a deliberate response to that drought,
  authorized by the user, not a parameter tuned on a held-out test window.
- The widened universe increases preclear data-loading (172 names x daily+5m). Loading is cached and
  serial; the autopilot timeout (600 s) is unchanged and comfortably exceeds the expected load.