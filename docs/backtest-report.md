# VETO backtest report — sleeves A / B / C

> **SYNTHETIC DATA — HARNESS VALIDATION ONLY.** No live Moomoo connector and Yahoo returned 429, so these numbers come from labelled synthetic bars. They prove the backtest engine runs; they are **NOT measured edge** and must not be quoted as performance. Re-run with `--real` (or cached Moomoo candles) for real OOS numbers.


Data sources: real=0 synthetic=42 loads. Frozen split: 40 train / 20 test sessions (40/20 of 60).

Friction: $0.99/order x2 + sell activity fee min($0.000166/sh, $8.30) + 2 bps slippage/side. Stops: conservative intrabar (filled if the bar trades through). A/B flat by close; C holds 2-5 days, stop/trail(10EMA)/max-hold exit (partial-take simplified out).

## Test window (out-of-sample) — unfiltered shadow vs gated

| Sleeve | Shadow Sharpe | Shadow maxDD% | Shadow exp(R) | Trades/day | Return% | Gated Sharpe | Gate approved/blocked |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| A | -5.281 | -0.197 | -1.0869 | 0.1 | -0.197 | -3.642 | 1/1 |
| B | -3.121 | -2.136 | -0.7979 | 1.0 | -1.645 | -3.159 | 18/2 |
| C | 2.935 | -0.135 | 0.3308 | 0.275 | 0.467 | 2.935 | 11/0 |

SPY buy-and-hold (test): return -3.641%, Sharpe -8.484, maxDD -4.238%.

## Train window (for tuning only)

| Sleeve | Shadow Sharpe | Shadow exp(R) | Trades | Return% |
| :-- | --: | --: | --: | --: |
| A | 2.886 | 0.6659 | 8 | 1.334 |
| B | -0.624 | -0.5684 | 38 | -0.471 |
| C | 1.825 | 0.1108 | 12 | 0.359 |

## Weight policy

- Real OOS expectancy <= 0 or Sharpe < 0 -> set sleeve weight 0 in config/policy.yaml.
- Synthetic OOS (this run) NEVER changes weights; provisional weight 1.0 stands until real data.

## Honest limitations

- 20-session OOS is tiny; published ORB/noise-band edges are friction-sensitive backtests, not proven live. Treat all results as plausible, not proven.
- Synthetic bars have unrealistic overnight/weekend continuity; intraday session structure is only faithful with real 5-min data.
- Sleeve C partial-take-at-2R and breakeven move are simplified to a full exit on stop/trail/max-hold.
- One entry check/day for A (09:46) and B (10:00); live B checks every :00/:30.
- No survivorship bias control; universe is today's leaders.
