# VETO backtest report — pre-registered run (policy v1.1 → v1.2)

> **READ FIRST.**
> - At the v1.2 weights (A 1.0, B 0, C 1.0), the backtested bot trades **0.38 times a day**, so less than once a day.
> - It averages **1.69 distinct tickers a week**: only **5 of 13** weeks reached the 3 distinct tickers the slides require, and the minimum was 0.
> - The rule is applied as written. Sleeve D and core_beta are not backtested and not counted here, so their contribution to frequency and tickers is unmeasured.
> - Gate R4 and the day-1 ≥3-ticker check remain the only live enforcement.

- Protocol: [docs/backtest-protocol.md](backtest-protocol.md), committed at `734d4e3` before any run. It was evaluated once, with `backtest/protocol_run.py --segment all`.
- Raw outputs: `backtest/protocol_results.json` (stats) and `backtest/protocol_trades.json` (every trade).
- Data: yfinance with auto-adjust, end 2026-11-16 inclusive, no missing symbols. The manifest is in the results file.
- Costs: $0.99/order × 2, sell-side activity fee min(0.000166×shares, $8.30), 2 bps per side. No margin interest.
- Out-of-sample (OOS) = the most recent 30% of each sleeve's sessions. The decision is taken on unfiltered shadow trades; gated numbers are context.
- This supersedes the v1.1 20-session report. That sample (2 / 16 / 5 trades) was too small to decide anything.

## Decision (rule: exp>0 & t≥1 → 1.0; exp>0 & t<1 → 0.5; exp≤0 → 0)

| sleeve | bars | IS span | IS n / exp R / t | OOS span | OOS n | OOS exp R | OOS t | OOS win | v1.1 → v1.2 |
|---|---|---|---|---|---|---|---|---|---|
| A ORB | 5-min, all 20 leaders | 2026-08-24..10-21 (42) | 10 / −0.476 / −1.43 | 2026-10-22..11-16 (18) | 4 | +2.348 | 2.52 | 0.75 | 1.0 → **1.0** |
| B index momentum | 60-min, SPY+QQQ | 2023-12-19..2026-01-02 (511) | 621 / −3.227 / −2.92 | 2026-01-05..11-16 (219) | 291 | −1.811 | −4.91 | 0.24 | 0.0 → **0.0** |
| C swing (regime-gated) | daily, 20 leaders | 2010-01-04..2021-10-19 (2970) | 935 / +0.070 / 1.94 | 2021-10-20..2026-11-16 (1274) | 423 | +0.081 | 1.47 | 0.45 | 0.0 → **1.0** |
| D post-earnings drift | — | not backtestable | — | — | — | — | — | — | 1.0 → 1.0 |

Dollar results, OOS on a $100k book:
- A: +$258, Sharpe 3.74, maxDD 0%, 0.22 trades/day.
- B: −$2,448, −2.58%, Sharpe −1.70, maxDD −2.95%, 1.33 trades/day.
- C: +$18,053, +15.14%, Sharpe 0.53, maxDD −7.86%, worst day −1.70%, 0.33 trades/day.

## What the numbers do not say (one line each)

- A's OOS is effectively **one day**: all 4 trades were shorts on 2026-11-05 in DEFENSE (TSM +3.93R, UBER −0.34R, MU +2.76R, NVDA +3.05R). The t of 2.52 treats them as independent; they are not.
- A in-sample was negative (n=10, −0.48R). Only ~60 sessions of 5-min data exist, so A stays unproven.
- B's R has a huge spread (sd 6–28R) because some band stops sit very close to entry. The dollar loss is negative in both segments, so weight 0 does not depend on the R definition.
- B is checked hourly (10:30–15:30), **coarser than the live :00/:30 checks**, and 10:30 cannot fire because the first hourly bar is a single bar. A 30-min test needs a data source we do not have (see Data sources).
- C uses **today's** 20 leaders back to 2010 (PLTR, UBER, etc. only from their listings). That survivorship bias inflates C.
- With gap-adjusted stop fills (gap through the stop fills at the open), C's OOS drops to **+0.050R, t 0.87**, which would be weight 0.5. The registered fill model gave 1.0; the sensitivity is reported, not acted on.
- C's partial take at 2R was simplified out of the harness (protocol §mechanics). Entries are at the close, with no slippage beyond 2 bps.
- C always-FULL (no regime gate): IS n=1466 +0.100R t 3.34; OOS n=578 +0.085R t 1.79. The gate cut trades by 27% without improving expectancy.

## C per calendar year (regime-gated; return on a $100k sleeve compounding from 2010)

| year | n | exp R | t | return % | maxDD % |
|---|---|---|---|---|---|
| 2010 | 54 | +0.027 | 0.19 | −0.08 | −2.8 |
| 2011 | 52 | +0.200 | 0.84 | +2.52 | −3.8 |
| 2012 | 78 | −0.181 | −1.68 | −4.50 | −6.5 |
| 2013 | 81 | −0.056 | −0.53 | −0.87 | −2.5 |
| 2014 | 103 | +0.029 | 0.29 | −0.69 | −3.1 |
| 2015 | 66 | −0.128 | −1.09 | −2.09 | −5.7 |
| 2016 | 66 | +0.178 | 1.76 | +6.44 | −1.9 |
| 2017 | 160 | +0.079 | 0.87 | +5.06 | −3.5 |
| 2018 | 84 | +0.350 | 3.09 | +9.78 | −1.8 |
| 2019 | 93 | +0.136 | 1.18 | +5.10 | −3.6 |
| **2020** | **34** | **−0.087** | **−0.40** | **−0.52** | **−3.5** |
| 2021 | 86 | +0.308 | 2.07 | +9.08 | −2.7 |
| **2022** | **6** | **−0.396** | **−0.90** | **−0.44** | **−1.7** |
| 2023 | 95 | +0.141 | 1.18 | +5.60 | −4.8 |
| 2024 | 137 | +0.133 | 1.40 | +7.54 | −4.4 |
| 2025 | 113 | −0.029 | −0.33 | −2.94 | −5.8 |
| 2026 | 50 | −0.080 | −0.50 | −0.16 | −3.2 |

- 2020: the gate allowed FULL on only 31 days, so C took 34 trades and lost 0.52% while SPY rose 15.6%. Always-FULL C made 159 trades, +0.294R, +20.4%.
- 2022: FULL on only 15 days, so C took 6 trades, −0.44%, while SPY fell 19.0%. Always-FULL C made 29 trades, −0.36R, −3.7%. The gate did its job in 2022 and cost in 2020.
- 2025–2026 are negative. The recent edge is not evident year by year.

## Regime filter (reported only; it changes no weight)

- Daily postures 2010–2026: FULL 2105, CAUTIOUS 680, DEFENSE 1164, LOCKDOWN 294.
- SPY mean next-day return by posture:
  - FULL +0.026% (annualised vol 9.6%)
  - CAUTIOUS +0.072% (16.5%)
  - DEFENSE +0.070% (18.6%)
  - LOCKDOWN +0.193% (39.3%)
- The filter selects calm days, not up days.
- SPY buy-and-hold 2010–2026: +777%, Sharpe 0.84, maxDD −33.7%. SPY held only after FULL closes: +67.4%, Sharpe 0.49, maxDD −18.8%. The filter roughly halves drawdown but costs most of the return.

## Combined portfolio at v1.2 weights (A 1.0 + C 1.0), span where both exist

The span is 60 sessions, 2026-08-24..11-16. A has only 60 sessions of 5-min data, so the combined view is limited to that.

| view | Sharpe | maxDD % | return % | worst day % | trades | trades/day | distinct tickers/wk (mean / min) | weeks ≥3 tickers |
|---|---|---|---|---|---|---|---|---|
| VETO A+C, C rescaled to $100k (correct scale) | −1.74 | −1.63 | −1.37 | −0.91 | 23 | 0.38 | 1.69 / 0 | 5 of 13 |
| VETO A+C, as first computed (C on its compounded $146k book) | −1.72 | −2.20 | −1.94 | −1.33 | 23 | 0.38 | 1.69 / 0 | 5 of 13 |
| SPY buy-and-hold | −0.80 | −5.92 | −3.13 | −4.41 | — | — | — | — |
| OOS part only (18 sessions; all 4 trades are A) | 3.74 | 0.00 | +0.26 | 0.00 | 4 | 0.22 | 0.8 / 0 | 1 of 5 |
| SPY over the OOS part | −2.44 | −5.19 | −4.29 | −4.41 | — | — | — | — |

- Defect found after the OOS table existed: the combined curve used C's dollar P&L from a book compounded since 2010 ($146,420 at the span start).
  - The decision is unaffected (weights come from R, not the combined curve).
  - `backtest/protocol_rescale.py` re-ran the frozen harness, asserted identical OOS stats, and added the rescaled row, scale 0.683.
- Over the span, VETO lost less than SPY (−1.37% vs −3.13%) with a much smaller drawdown, but had a negative Sharpe. That is not evidence of edge.

## Data sources

- yfinance 5-min data covers only the last 60 days and 60-min data the last 730 days. That caps A at 60 sessions and B at about 2 years.
- Moomoo `quote_history_kline` serves 5-min bars, but at 370 bars per call, pulling 20 symbols over 2 years is ~1,000 MCP calls. The protocol excluded this tonight; see QUESTIONS.md.
- Free deeper 5-min sources need a signup (Polygon, Alpha Vantage, Tiingo, Databento credits). They are listed in QUESTIONS.md for the user; none was used.

## Live code changes in v1.2

- `config/policy.yaml`: v1.2 weights plus a changelog.
- Sleeve weight now scales quantity, `floor(qty × weight)`, skipping below 1 share (`scripts/veto/sleeve_util.py:weighted_qty`).
- The swing phase now loads VIX. Before this, `compute_regime` never saw VIX in the swing phase, so posture could not reach FULL and C and core_beta could never fire live.
