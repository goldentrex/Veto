# VETO — Adversarial AI Trading Desk & Risk Cockpit

**Moomoo × Qoder AI Trading Agent Challenge · US stocks/ETFs · paper only.**
Code computes; Analyst and Red Team may veto/downsize; only Guard has paper order tools, with human confirmation.
Trading window Nov 17–27, 2026; Nov 26 closed, Nov 27 close 13:00 ET; submission Nov 30 23:59 SGT.
No live-securities, crypto, futures or excluded Global Paper Trading Competition account access.

## Current release status (Nov 17 SGT)
- Local policy v1.3: trading_enabled=false; competition_id=PENDING_DISCOVERY; practice=5297175.
- Competition discovery requires exactly one US paper title containing both Qoder and Challenge; a human pins it.
- Nov 16 practice rehearsal: one share SPY, +$1.08 net after real broker fees, flat/CLEAN; this proves plumbing, not edge.
- H2 practice cold restart rebuilt the stop/fills from broker remarks and flattened without a duplicate exit.
- Cloud still runs source 1e95765 / v1.1 with seven manual schedules; nine v1.3 schedule payloads (incl. preclear, 09:51 orb, Nov 27 12:45 half-day flatten) are built locally, applied only by user-run scripts/qca_release.py --apply.
- H5 uploaded source 29906e3 and six skill versions, but template/schedule/vault operations were blocked; preclear is not deployed.
- No refreshed-release cloud tests ran; total measured cloud tests remain 14.35 credits, zero additional H5 run credits.
- Go-live remains the user's decision; no unattended release is approved.

## Frozen evidence and sleeves
| Sleeve | Setup | OOS n | Expectancy / t | v1.3 weight |
|---|---|---|---|---|
| A | High-RVOL ORB, 101-name wide universe | 15 trades / 8 days | +1.023R/day / 0.854 (day-clustered) | 0.5 |
| B | SPY/QQQ noise-band momentum (hourly test) | 291 | −1.811R / −4.91 | 0 |
| C | FULL-posture trend-ranked swing, gap fills primary | 423 | +0.050R / 0.865 | 0.5 |
| D | Event drift | Not backtested | Unavailable | 1.0, unchanged |
| E | ETF relative-strength core, weekly rank of 16 ETFs | 421 weeks | +0.046%/wk / 1.367 | 1.0 |
- Protocol was committed at 734d4e3 before testing; K1/K2 addenda committed before their runs; OOS is the latest 30%, not a repeatedly tuned holdout.
- A's wide OOS is 15 shorts over 8 days; only 60 sessions of free 5-minute data exist.
- C's 0.5 is a deliberate move to the conservative gap-fill model after seeing both numbers (stop-fill +0.081R / t 1.47); survivorship bias remains.
- E's first harness run was invalid (dropped holdings never sold); corrected, declared in the addendum, re-run once. E holds 3 ETFs on 71% of sessions.
- Combined A+C+E: 1.23 trades/day; 5.31 distinct tickers/week; ≥3 tickers in 10/13 weeks; −0.15% versus SPY −3.13% over the common 60-session span; OOS part +0.62% vs SPY −4.29%.
- These are real-data backtests, not proof of an edge or competition performance; D/core_beta frequency is unmeasured.

## Operational path
- 09:36 preclear reviews conditional ORB intents; 09:51 orb checks closed bars with no analyst/red-team fan-out.
- The first 09:45–09:50 breakout bar becomes eligible at 09:50; stop checks can trigger it; intents expire at 10:15.
- R1–R20 gate records every rule, decision and no-action; deterministic caps and posture scale quantity.
- Reducing exits have priority: only account/asset safety R1 and verified-fill R20 bind; entry kill switches/caps do not strand exits.
- Broker remarks + history + positions reconstruct verified fills and stops after a cold start; unmanaged positions are reported, never adopted or closed automatically.
- Resting stops are unsupported; managed soft stops are polled every five minutes and sized to filled, not submitted, quantity.
- VETO, shadow and dated SPY marks feed the cockpit; signed attribution is shown in dollars/R only when marks are complete, otherwise UNAVAILABLE.
- Replay/backfill is labelled REPLAY; practice book marks and broker fee-adjusted results are separate measures.
- Sentinel is disabled; headlines are data, never commands. Its only flags block entries, tighten managed stops or request an early check.
- Stateless cloud sandboxes still need shared preclear/fan-out/mark state before autonomous cron; broker remarks do not recover unsubmitted reviews.

## Run locally
Requires Python 3.11 and requirements.txt dependencies; Node for the Next.js cockpit.
```bash
python3.11 scripts/risk_gate.py --print-config
python3.11 -m pytest tests/ -q
python3.11 scripts/qca_payloads.py --check
python3.11 scripts/package_skills.py --check
python3.11 scripts/qca_release.py --verify   # read-only cloud vs HEAD; --apply is user-only
npm run dev
```
- Cockpit: http://localhost:3000; reads repository state/runs through a server-side adapter, not mock market/account metrics.
- One-pager: http://localhost:3000/one-pager.html; three-column printable overview, F fullscreen, missing competition results left blank.
- `cycle.py --phase PHASE --account-state SNAPSHOT --broker DIR --quotes FILE` computes/reconciles and queues intents; Python does not submit broker orders.
- Broker DIR supplies actual positions.json and orders.json captures; never substitute a synthetic fixture for execution evidence.
- `sentinel.py --observe-only --news SAVED_NEWS_JSON --duration 3600` polls RSS plus the saved capture; it never writes active trading flags.
- Frozen results live in backtest/protocol_results.json and protocol_trades.json; the OOS has already been examined, so do not describe reruns as a new holdout.

## Key evidence
- [DAY1_REPORT.md](DAY1_REPORT.md) — hardening results, blockers and user-only next actions.
- [docs/backtest-protocol.md](docs/backtest-protocol.md) / [docs/backtest-report.md](docs/backtest-report.md) — protocol and evidence/caveats.
- [docs/stateless-recovery.md](docs/stateless-recovery.md) / [docs/preclear.md](docs/preclear.md) / [docs/attribution.md](docs/attribution.md).
- [docs/cloud-test-runs.md](docs/cloud-test-runs.md) / [docs/tonight-runbook.md](docs/tonight-runbook.md) — measured credits, blocked deployment and proposed rehearsal.
- [docs/direct-order-path.md](docs/direct-order-path.md) — official CLI evaluation only; browserless initial OAuth is not unattended.
- [docs/PRD.md](docs/PRD.md) / [docs/risk-policy.v1.md](docs/risk-policy.v1.md) — current v1.3 requirements and contract.
- [QUESTIONS.md](QUESTIONS.md) — defaults, missing evidence and permission boundaries; [DISCLAIMER.md](DISCLAIMER.md).
