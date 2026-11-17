# VETO submission deck — outline (10 slides, skeleton only; no slides rendered today)

Criteria (handbook): risk-adjusted return 25% · Qoder & Cloud Agent usage 30% · strategy & risk design 30% · reusability & documentation 15%.
Blank = the competition has not produced the number yet; never fill with a backtest or synthetic figure.

| # | Slide | One line of content | Criterion |
|---|---|---|---|
| 1 | Thesis | VETO is a paper-only US desk where deterministic Python computes and adversarial LLMs may only remove risk: five sleeves, one R1–R20 gate, human-approved execution. | Strategy & risk design |
| 2 | Separation of duties | Chief coordinates; Analyst (Qwen) and Red Team (DeepSeek, different family) veto/downsize only; Guard alone holds order tools, always_ask on every order; 30 live/crypto/futures tools hidden+denied on all five templates. | Qoder & Cloud usage |
| 3 | Cloud orchestration | 5 templates + 9 manual schedules (preclear 09:36 fan-out, orb 09:51 closed bars, Nov 27 12:45 broker-state flatten), 6 reusable skills, 14 measured test runs for 14.35 credits, projected 46–161 credits/day vs 225 budget. | Qoder & Cloud usage |
| 4 | Pre-registered evidence | Frozen protocol (734d4e3) + K1/K2 addenda committed before runs; latest-30% OOS once: A 0.5 (8 days, t 0.854), B 0 (n 291, t −4.91), C 0.5 (n 423, gap fills, t 0.865), D 1.0 untested, E 1.0 (421 weeks, t 1.367). | Strategy & risk design |
| 5 | Three-ticker answer | Sleeve E ranks 16 ETFs weekly, holds the top 3 above SMA100 (3 holdings on 71% of 6755 sessions), buys up to 3 on day one; combined v1.3 trades 1.23/day with ≥3 distinct tickers in 10/13 weeks. | Strategy & risk design |
| 6 | Risk controls | 20% single-name / 3% heat / 120% intraday / 60% overnight caps, −1% daily-loss stop and −1.5% flatten, −3%/−5% drawdown responses, loser-streak halving, soft stops polled 5-min, reducing exits bind only R1/R20. | Strategy & risk design |
| 7 | Backtest vs SPY | Common 60 sessions −0.15% vs SPY −3.13% (OOS part +0.62% vs −4.29%, Sharpe 1.005); long C+E 2010–2026 Sharpe 0.542, maxDD −7.88% vs SPY −33.7%; E lost only −3.5% in 2008 and −3.9% in 2022 — not proof of edge. | Risk-adjusted return |
| 8 | Competition results | Return ____%, Sharpe ____, maxDD ____%, ____ trades, ____ distinct tickers, P&L $____ vs SPY ____% (Nov 17–27, competition account only). | Risk-adjusted return |
| 9 | What failed, what we fixed | B killed at t −4.91; C halved deliberately to the conservative gap-fill model; E's first harness run invalid (unsold holdings) — declared, fixed, re-run once; cloud refresh host-blocked, recorded not bypassed; practice rehearsal +$1.08 net proves plumbing only. | Reusability & documentation |
| 10 | Runnable package | One-command release script (dry-run/--verify/--apply, never cron, never trading-on), 387 tests, packaged skills, cockpit with dollar/R attribution, runbooks and this deck's evidence chain in git. | Reusability & documentation |