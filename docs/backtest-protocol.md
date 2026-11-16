# VETO backtest protocol v1.2 — pre-registered

Committed before any run of the enlarged backtest (2026-11-17 SGT, 2026-11-16 ET after the close).
Parent commit: 07419ee. Policy under test: config/policy.yaml **v1.1, frozen**. Nothing in this
document or in the policy parameters changes after this commit.

## Why this supersedes the 20-session test
- The 20-session test (docs/backtest-report.md, commit 1e95765) decided weights on 2 (A), 16 (B) and
  5 (C) out-of-sample trades. That sample was too small to decide anything.
- **Enlarging the sample is the only change.** Signal rules, sizing, stops, exits and costs are the
  v1.1 policy and the same sleeve code (scripts/veto/sleeve_*.py) the live cycle runs.
- Harness facts that follow from the new data, declared now so they are not chosen after results:
  1. Sleeve C posture is computed every day with `cycle.compute_regime` from the daily bars (as live).
     The 20-session harness hard-coded FULL for C, so it never tested the regime filter. The decision
     uses the regime-gated run; the always-FULL run is reported as context only.
  2. Sleeve C uses all 20 `leaders` (as live `stock_codes`); the old harness used the first 10.
  3. Sleeve A uses all 20 `leaders` (as live `orb_candidates`); the old harness used 6.
  4. Sleeve B runs on 60-minute bars (see below); the old harness used one 10:00 check on 5-minute bars.

## Data (source, span, frozen end date)
- Source: Yahoo Finance via yfinance 1.8.0, `auto_adjust=True` (split/dividend adjusted), regular
  session only (`prepost=False`). No synthetic bar may enter any result; a missing symbol is dropped
  and listed, never filled.
- **End date: 2026-11-16 inclusive** (last complete session at protocol time). Later bars are ignored.
- Daily bars (C, regime filter, daily inputs to A/B): `start=2008-01-01` so that the first decision day
  (2010-01-04) already sees a 504-bar window. Evaluation sessions: 2010-01-04 .. 2026-11-16.
- 60-minute bars (B): `period=730d` (Yahoo's maximum), SPY and QQQ: 2023-12-19 .. 2026-11-16.
- 5-minute bars (A): `period=60d` (Yahoo's maximum), all 20 leaders + SPY/QQQ/VIX: about 60 sessions.
- Universe: config/universe.yaml. Daily set = 20 leaders + SPY, QQQ, VIX + the 7 SPDR sector ETFs
  (XLK XLF XLE XLV XLY XLI XLC). A symbol enters on the first day it has enough history for the rule
  that uses it (e.g. PLTR from 2020-09-30, UBER from 2019-05-10, XLC from 2018-06-19).
- Each decision day sees only the trailing 504 daily bars ending the prior session (A/B) or that day's
  completed bar (C at its 15:30 check, approximated by the day's close), matching the live 2-year load.
- Raw bars are cached under data/cache/protocol/ (git-ignored). A manifest (symbol, interval, rows,
  first, last) is committed with the results in backtest/protocol_results.json.
- Another free 5-minute source: Moomoo `quote_history_kline` (existing account, no signup) serves
  5-minute bars at least one year back (probe: NVDA 2025-11-13), but only 370 bars per call through the
  agent's context, about 1,000 calls for the universe. Not used; a scripted pull is in QUESTIONS.md.

## Split
- Per sleeve, its evaluation sessions are sorted; **out-of-sample = the most recent 30% of sessions**
  (`ceil(0.30 × N)`), in-sample = the rest. Each sleeve runs once, continuously, over all its sessions;
  a trade belongs to the segment of its **entry** session.
- In-sample is reported for context. Nothing is tuned on it or on out-of-sample.
- Out-of-sample is evaluated **once**. Disclosure: every out-of-sample window contains the
  2026-10-19..11-13 window the 20-session test already showed; it is not unseen data. The protection
  is that no parameter changes.

## Costs (policy v1.1 friction, unchanged)
- $0.99 platform fee per order, 2 orders per round trip.
- Activity fee on the shares sold: min($0.000166 × shares, $8.30), once per round trip.
- Slippage 2 bps per side, against the trade.
- No margin interest (A/B are flat by close; C notional ≤ 12% each, ≤ 4 positions). No borrow fee.

## Sleeve mechanics (as live; listed so they cannot drift)
- Start equity $100,000 per sleeve, compounding, sized by the policy (A/C fixed-fractional, B vol target),
  regime multiplier applied, every proposal passed through `risk_gate.evaluate` (gated and shadow kept).
- Stops: conservative intrabar — if a later bar trades through the stop, the exit is at the stop.
- A: one check per session on 5-minute bars at 09:46 (bars with open ≤ 09:45, so effectively 09:50),
  15-minute opening range, RVOL ≥ 1.5 vs 14 prior sessions, exit at stop or session close.
- B: 60-minute bars re-indexed by **bar close time** so a check at time t uses only bars closed by t.
  Checks at 10:30, 11:30, 12:30, 13:30, 14:30, 15:30. First signal opens the position; exit at the stop
  (fixed at entry, as the live soft stop) or session close. After a stop, no re-entry that symbol that
  session (R17). At most one B trade per symbol per session. **Hourly checks are coarser than the live
  30-minute checks (:00/:30), so B's live trade count will be higher than this test shows.**
- C: daily, entry at the day's close (stand-in for the 15:30 limit), max 4 positions, exits on stop
  (day low), close below EMA10 after ≥ 2 days, or 5-day max hold. Partial take at +2R simplified out
  (as before). Positions open at the end are closed at the last close.

## Statistic and decision rule (fixed in advance)
- Trade R = net P&L after costs / initial risk ($ = qty × |entry − stop|).
- Expectancy = mean R of the out-of-sample trades. t-stat = mean / (sd(ddof=1) / √n).
- **weight 1.0** if out-of-sample expectancy > 0 and t-stat of trade R ≥ 1.0
- **weight 0.5** if expectancy > 0 and t-stat < 1.0
- **weight 0** if expectancy ≤ 0
- Edge cases: n = 0 → expectancy undefined → weight 0. n = 1 → t-stat undefined → treated as < 1.0.
- Decided on the **unfiltered shadow** trades (every sleeve signal), as in the 20-session test; gated
  results are reported beside them.
- Applies to A, B, C. D (post-earnings drift) is not backtestable here and keeps weight 1.0. core_beta
  is not reweighted by this protocol.
- Weight 0.5 is implemented as half the policy quantity (floor, minimum 1 share or skip).

## Regime filter (reported, not reweighted)
- Daily posture 2010..2026 from `cycle.compute_regime` on the prior close.
- SPY next-session return conditional on posture (n, mean, annualised vol).
- SPY held only after a FULL close vs SPY buy-and-hold: return, Sharpe, max drawdown.
- C regime-gated (decision) vs C always-FULL (context).

## Reporting
- Per calendar year 2010..2026 (2026 = through 2026-11-16) for C and the regime filter, and the
  2020 and 2022 rows called out separately.
- Per sleeve, in-sample and out-of-sample: n trades, expectancy R, t-stat, win rate, daily Sharpe,
  max drawdown, trades/day.
- Combined portfolio at the resulting weights (sleeve daily P&L × weight, summed) over the sessions
  where every weighted sleeve has data, and over the out-of-sample part of that span: daily Sharpe,
  max drawdown, worst day, trades per day, distinct tickers per week, versus SPY buy-and-hold over the
  same sessions.
- If the combined bot trades less than once a day or fewer than 3 distinct tickers a week, that goes
  at the top of docs/backtest-report.md.

## Run discipline
- A harness smoke test may run on in-sample sessions only, before any out-of-sample number exists.
- If the run errors before printing the out-of-sample table, the harness may be fixed and re-run;
  each fix is logged in the report. Once an out-of-sample table exists it is final: a defect found
  later is reported, not fixed, for this decision.
- Results: backtest/protocol_results.json (machine) and docs/backtest-report.md (human), committed with
  the policy v1.2 change in the same commit as the code that produced them.
