# VETO — Adversarial AI Trading Desk & Risk Cockpit

**Moomoo x Qoder AI Paper Trading Agent Challenge · US stocks/ETFs · paper only.**
Code computes; chart/flow analysts and Red Team may veto/downsize ORB risk; only Guard has paper order tools. Other sleeves remain deterministic. Stage 2 sends gate-clean orders; exceptions fail closed.

Trading window: Nov 17–27, 2026 (Nov 26 closed; Nov 27 closes 13:00 ET). Managed flatten target: Nov 27 12:45 ET. Submission: **Nov 30, 23:59 SGT**.

## Current submission snapshot (verified Nov 30)
- Local policy v1.6, stage 2, competition account **5830147**. Practice account 5297175 is separate; excluded Global Paper Trading Competition accounts are never traded.
- Read-only coordinator metadata advertises source `3231a7f`, policy v1.6 and stage 2. This is not a full deployed-byte comparison. Submission records the dirty working tree separately.
- One five-minute autopilot cron runs weekdays in America/New_York. Other schedules are manual; analysts do not each have a cron.
- Latest sealed broker observation: Nov 25 19:10 UTC, equity **$99,921.375**, four filled orders, two closed round trips and zero open positions. The window is closed, but post-close broker verification is missing, so the state remains `closed_window_unverified`.
- No resting broker stops: soft stops depend on scheduler latency and verified fills. Gaps can exceed intended risk.
- Broker remarks/history recover fills and managed stops; unsubmitted reviews require shared cloud state. Unmanaged positions are reported, not adopted automatically.
- No live-securities, crypto or futures access. No cloud activation or orders are part of building this submission.

## Submission deliverables
- [Strategy, risk and results write-up](docs/submission-writeup.md)
- [Editable 10-slide deck](submission/veto-submission-deck.pptx)
- [90-second demo](video/out/explanation.mp4)
- [Metrics](submission/metrics.json) and [hashed evidence](submission/evidence/MANIFEST.sha256.json)
- `submission/veto-submission-draft.zip`: source, docs, skills, evidence and media. Its runtime policy is disabled/unpinned; active workspace policy is not changed.

The four-fill, two-ticker result does not establish an edge. The slides' ≥3-distinct-ticker requirement remains unresolved; the handbook rules tab omits it. We disclose that rather than force trades. Broker coverage misses Nov 17/25/27 daily closes, so Sharpe is unavailable; observed drawdown can miss gaps. Credit totals are a measured lower bound, not account-wide billing.

## Research evidence
| Sleeve | Setup | OOS sample | Expectancy / t | Weight |
|---|---|---|---|---|
| A | High-RVOL ORB, wide universe | 15 trades / 8 days | +1.023R/day / 0.854 | 0.5 |
| B | SPY/QQQ noise-band momentum | 291 trades | −1.811R / −4.91 | 0 |
| C | Trend-ranked swing, gap fills | 423 trades | +0.050R / 0.865 | 0.5 |
| D | Event drift | Not backtested | Unavailable | 1.0 |
| E | Weekly relative strength, 16 ETFs | 421 weeks | +0.046%/wk / 1.367 | 1.0 |
| F | VWAP mean reversion, research only | 0 OOS trades | Rejected | 0 |

Protocol commit `734d4e3` precedes designated tests, not every later choice. C's conservative gap-fill choice followed comparison; E's invalid holdings harness was corrected and rerun once; later K1–K4 changes are documented. Historical v1.3 results exclude the v1.6 FULL-posture overlay and do not validate that overlay. D/core_beta frequency is unmeasured. The already-inspected OOS is not a new holdout on rerun.

## Safe local inspection
Requires Python 3.11 and `requirements.txt`; Node for the Next.js cockpit.

```bash
python3.11 -m pip install -r requirements.txt
python3.11 scripts/risk_gate.py --print-config
python3.11 -m pytest tests/test_risk_gate.py tests/test_committee.py tests/test_submission_export.py -q
npm ci
npm run dev -- --port 3100
```

Cockpit: `http://localhost:3100`; reads recorded repository state. Stale observations remain labelled. Port 3000 belongs to a separate project.

Current Python validation: **894 full-suite tests** and **133 focused tests** pass; raw JUnit and the test summary are included in `submission/evidence/`. Video TypeScript passes. The archive isolates the cockpit TypeScript scope from video and Worker projects.

`cycle.py --dry-run` can still write local ledgers/state; use an isolated copy for experiments. `--offline` observations are synthetic, never execution evidence. Cloud release/verification needs credentials and shared state; `qca_release.py --apply` is not a local demo command and requires separate authorization.

## Refresh and finalization
```bash
python3.11 scripts/submission_refresh.py --offline
# After Nov 27 close and fresh sealed broker evidence:
python3.11 scripts/submission_refresh.py --final
```

Refresh generates evidence, metrics, write-up, video snapshots and a bundle. `--render-video` rerenders the demo. It never uploads, places orders or activates cloud agents. The editable deck must be reviewed against refreshed metrics before submission; refresh does not silently relabel it final.

## Further documentation
- [Competition rules](docs/competition-rules.md) / [Disclaimer](DISCLAIMER.md)
- [Protocol](docs/backtest-protocol.md) / [Backtest report](docs/backtest-report.md)
- [Risk policy](docs/risk-policy.v1.md) / [Preclear](docs/preclear.md)
- [Stateless recovery](docs/stateless-recovery.md) / [Attribution](docs/attribution.md)
- [Direct order path](docs/direct-order-path.md)

No credential files are included in the submission archive. No submission upload is implied by this repository.
