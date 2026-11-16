# VETO backtest report — sleeves A / B / C

> **REAL DATA** loaded from yfinance/cache. Out-of-sample = the frozen last-20-session test window, evaluated once. No parameter was tuned: policy defaults were frozen before the run, so the train window is reported for context only.


Data sources: real=42 synthetic=0 loads; missing=none. Split: first 39 complete 5-min sessions for parameter choice, last 20 evaluated once. Dates: {'intraday_train': ['2026-08-24', '2026-10-16'], 'intraday_test': ['2026-10-19', '2026-11-13'], 'daily_train': ['2026-05-27', '2026-10-16'], 'daily_test': ['2026-10-19', '2026-11-13']}.

Friction: $0.99/order x2 + sell activity fee min($0.000166/sh, $8.30) + 2 bps slippage/side. Stops: conservative intrabar (filled if the bar trades through). A/B flat by close; C holds 2-5 days, stop/trail(10EMA)/max-hold exit (partial-take simplified out).

## Test window (out-of-sample) — unfiltered shadow vs gated

| Sleeve | Shadow Sharpe | Shadow maxDD% | Shadow exp(R) | Trades/day | Return% | Gated Sharpe | Gate approved/blocked |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| A | 3.642 | 0.0 | 2.9029 | 0.1 | 0.153 | 3.642 | 2/0 |
| B | 1.95 | -0.146 | -0.4669 | 0.8 | 0.223 | 1.95 | 16/0 |
| C | -7.064 | -1.585 | -0.683 | 0.25 | -1.489 | -7.064 | 5/0 |

SPY buy-and-hold (test): return -1.58%, Sharpe -0.826, maxDD -5.186%.

## Train window (context; no tuning performed)

| Sleeve | Shadow Sharpe | Shadow exp(R) | Trades | Return% |
| :-- | --: | --: | --: | --: |
| A | -2.575 | -1.0594 | 1 | -0.061 |
| B | -0.106 | -0.274 | 31 | -0.023 |
| C | -0.634 | -0.0905 | 30 | -0.866 |

## Weight policy

- Rule: real OOS expectancy <= 0 -> sleeve weight 0 in config/policy.yaml. Synthetic OOS never changes weights.
- Rule output this run: {'A': 1.0, 'B': 0.0, 'C': 0.0}. Applied in policy v1.1 (see its changelog). D (post-earnings drift) is not backtested and keeps weight 1.0.
- If A, B and C were all zero the posture would fall back to core beta only in FULL regime plus Sleeve C at half risk; that fallback is NOT triggered because A is positive.

## How weak this evidence is

- A's positive OOS figure rests on 2 trades; its train window had 1 trade with -1.06R. That is noise, not an edge.
- B (16 OOS trades) and C (5 OOS trades) are also far below any meaningful sample; zeroing them is a risk-control decision, not proof that they lose.
- The test window (2026-10-19 to 2026-11-13) was a falling market (SPY -1.6%); one regime, one month.
- yfinance serves only ~60 days of 5-min history, so a larger intraday sample is not available from this source.

## Honest limitations

- 20-session OOS is tiny; published ORB/noise-band edges are friction-sensitive backtests, not proven live. Treat all results as plausible, not proven.
- Synthetic bars have unrealistic overnight/weekend continuity; intraday session structure is only faithful with real 5-min data.
- Sleeve C partial-take-at-2R and breakeven move are simplified to a full exit on stop/trail/max-hold.
- One entry check/day for A (09:46) and B (10:00); live B checks every :00/:30.
- No survivorship bias control; universe is today's leaders.
