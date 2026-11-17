# Protocol addendum K1: Sleeve E, the ETF relative-strength core (pre-registered)

Written and committed before any Sleeve E code ran and before any Sleeve E number was seen.
It extends docs/backtest-protocol.md (frozen at 734d4e3) and does not change that file.
Basis: Faber (2007) tactical asset allocation; Antonacci dual momentum; Moreira & Muir (2017) volatility management.
Harness: backtest/sleeve_e_run.py. It is run once with `--segment all`. Output: backtest/sleeve_e_results.json.

## Data
- Universe: 16 ETFs, fixed. SPY QQQ IWM XLK XLF XLE XLV XLY XLP XLI XLU XLB XLC XLRE TLT GLD.
- Bars: Yahoo daily via yfinance, auto_adjust=True, so closes are total return.
- Data end: 2026-11-16, the same END as the main protocol.
- Cache: data/cache/sleeve_e/, which is git-ignored. The manifest (rows, first, last) is written into the results.
- History: each ETF's data starts on 1 January of its first full calendar year after inception. Earlier bars are dropped.
- Missing ETF: if yfinance returns no data, the ETF is listed under `missing` and the run continues without it. Nothing is filled in.

## Signal (weekly)
- Rank day: the last session of each ISO week, normally Friday. Values are taken at that day's close.
- Score: 0.30·R12m + 0.30·R6m + 0.20·R3m + 0.20·R1m.
  - R_k is the total return over 21·k sessions: R12m = 252, R6m = 126, R3m = 63, R1m = 21.
- Eligibility: the ETF needs at least 253 bars up to the rank day, and a bar on the rank day itself.
- Top 3: the three highest scores among eligible ETFs.
- Trend test: a top-3 ETF is held only if its close is above its own 100-session simple average (SMA100).
  - A slot that fails stays in cash. It is not passed to the 4th-ranked ETF.
- Evaluation start: the first rank day with at least 3 eligible ETFs. The run goes to the last complete week before END.

## Weights
- Raw weight: w_i = (1/σ20_i) / Σ_top3 (1/σ20_j).
  - σ20 is the standard deviation of the last 20 daily returns, annualised with √252.
  - The sum runs over all three top-3 ETFs.
- Vol scaling: k = 0.05 / σ_basket.
  - σ_basket is the annualised volatility of the 20-day daily return series of Σ w_i·r_i over all three top-3 ETFs.
  - The full basket is used so that a cash slot really lowers exposure, rather than being scaled back up.
- Targets: target_i = k·w_i for passing slots and 0 for failing slots.
- Caps: each target is capped at 20% of equity. If the total is above 45%, all targets are scaled down in proportion until the total is 45%.
- Shares: floor(target_i × equity_at_rank_close / close_at_rank_day).
  - The book is $100,000, compounding. Cash earns 0.

## Execution
- Primary model: orders fill at the open of the next session after the rank day, normally Monday.
- Rebalance band: a resize is skipped if |Δshares × price| < 1% of book equity. New entries and full exits always trade.
- Intra-week exit: at every session close, including the rank day, a holding that closes below its SMA100 is sold at that close.
  - The live stand-in is the 15:30 swing-phase check.
  - The ETF is not re-bought until a later rank day selects it again and it passes the trend test.
- Costs, as in the main protocol, per order:
  - $0.99 platform fee.
  - 2 bps slippage on notional.
  - On sells only: activity fee min(0.000166 × shares, $8.30).
- No regime gate in the backtest. The rule above is the strategy.
  - Live, LOCKDOWN still blocks E entries through R8 (multiplier 0). This is declared as a live-only difference.

## Statistics and weight
- Weekly sleeve return: P&L from one rank-day close to the next, divided by equity at the earlier close.
  - The return of the week that ends on rank day w belongs to week w.
- Split: out-of-sample (OOS) = the most recent ceil(30%) of weeks, evaluated once. In-sample (IS) = the rest.
- t statistic: t = mean / (sd / √n) on weekly returns, with ddof = 1.
- Weight rule on OOS weekly returns:

  | OOS result | Weight |
  |---|---|
  | mean > 0 and t ≥ 1 | 1.0 |
  | mean > 0 and t < 1 | 0.5 |
  | otherwise | 0 |

  - PASS means weight > 0.

## Reported, not used for the decision
- Per calendar year: return, Sharpe and max drawdown. 2008, 2020 and 2022 are also listed separately.
- Turnover: Σ|traded notional| / mean equity, per year.
- Orders per week: mean and max.
- Worst day and worst week.
- Correlation of E's daily returns with Sleeve A's daily P&L and with Sleeve C's daily P&L, each over the common dates.
  - A: the frozen 60-session A run.
  - C: the frozen C rules with gap-adjusted stop fills, 2010+.
- Context variant: fills at the close of the next session instead of its open, close to the live 15:30 timing.
- Context variant: every E proposal is passed through the live risk gate, on E's own book only. The report gives how often R8 or R9 would DOWNSIZE or VETO.
- Average gross exposure, average number of ETFs held, and the share of weeks holding 0, 1, 2 or 3 ETFs.

## Combined picture (K3), declared now
- Common window: the 60 frozen A sessions.
  - A runs at its v1.3 weight from K2.
  - C runs at 0.5 with gap-adjusted P&L.
  - E runs at the weight this rule gives.
  - B is at 0.
- Long window: C + E only, from 2010-01-04 to END.
- Each window reports:
  - Daily Sharpe, max drawdown and worst day.
  - Trades per day.
  - Distinct tickers per week and the number of weeks with at least 3 tickers.
  - SPY buy-and-hold over the same window.

## Live implementation, only if PASS
- Sleeve "E" is computed inside the existing swing phase at 15:30 ET. There is no new schedule.
- Live rebalance timing:
  - E rebalances on the first live session.
  - After that, it rebalances on the first session of each week, at 15:30 ET.
  - Closes at 15:30 replace the backtest's Monday open; the close-fill variant above measures this difference.
- E is a swing sleeve:
  - It is excluded from the 15:50 intraday flatten.
  - It is closed by 2026-11-25 15:45 ET, like C.
  - Its exits come from the exit engine (close below SMA100 at the swing check).
- Stop: stop_price = SMA100, flagged close-only so that the 5-minute stops poll does not treat it as an intraday stop.
- State: positions are recovered from broker remarks.

## Harness correction (2026-11-17, after the first run; protocol unchanged)
- The first run of backtest/sleeve_e_run.py did not implement this protocol: at rebalance it only
  resized the new top 3 and never sold holdings that dropped out of the top 3. Positions accumulated
  (average gross 50.8%, max 142%, days with more than 3 holdings), violating the 45% total cap above.
  That run is INVALID and is not used for any decision.
- Fix: a holding that is not in the new top 3 is fully exited at the rebalance fill ("New entries and
  full exits always trade"). The same fix was applied to the live generator (reason rebalance_exit).
  No signal, weight, cap, cost or split parameter was changed. The corrected harness is run once and
  its OOS result is the single evaluation for the weight rule.
