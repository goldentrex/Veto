# VETO runbook — clean clone and stage-1 release

## 1. Clean-clone local validation (Python 3.11)
```bash
git clone https://github.com/goldentrex/Veto.git
cd Veto
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/risk_gate.py --print-config
python -m pytest -q
python scripts/qca_payloads.py --check
python scripts/cycle.py --phase orb --offline --now 2026-11-17T09:51:00-05:00
```
Expected: v1, trading_enabled=false, both account IDs PENDING_DISCOVERY, no order sent and
n_may_send=0. pytest may print normal test output; executable desk scripts emit compact JSON.
Do not flip policy merely to satisfy a test. Dependencies are minimum versions, not a locked
reproducible environment; use the documented Python version and verify tests on your machine.

## 2. All-phase offline smoke test
```bash
python scripts/cycle.py --phase premarket --offline --now 2026-11-17T09:15:00-05:00
python scripts/cycle.py --phase orb --offline --now 2026-11-17T09:51:00-05:00
python scripts/cycle.py --phase monitor --offline --now 2026-11-17T10:00:00-05:00
python scripts/cycle.py --phase swing --offline --now 2026-11-17T15:30:00-05:00
python scripts/cycle.py --phase flatten --offline --now 2026-11-17T15:50:00-05:00
python scripts/cycle.py --phase stops --offline --now 2026-11-17T10:05:00-05:00
python scripts/cycle.py --phase postmortem --offline --now 2026-11-17T16:10:00-05:00
```
Review runs/2026-11-17/dryrun.jsonl and phase_proposals.json files. These commands append to the
ledger; repeated runs are separate observations, not fills. Synthetic outputs are not live data
or account evidence. Reject missing/future/stale quote evidence before any execution.
Use a disposable clone for experiments; never clear a production ledger to get a clean test.

## 3. Backtest and judgment
```bash
python backtest/run.py --help
python backtest/run.py
python scripts/fastjudge.py --self-check
```
Default backtest may use labelled synthetic fallback and writes backtest-report.md. Existing report
is SYNTHETIC HARNESS VALIDATION ONLY. For verified data use --real after checking supported arguments,
cache provenance and interval coverage. Freeze forty training/twenty test sessions; no repeated
held-out tuning. Negative genuine OOS expectancy/Sharpe requires sleeve weight zero by human review.

Load QODER_PAT/TYPESAFE_API_KEY only from ignored .env.local (`set -a; source .env.local; set +a`).
Never print the file, environment, headers or token values. Use non-sensitive minimized state for
external judgment; Jev is optional, two-second timeout, deterministic/abstention fallback. Keep
raw vendor response/token details out of logs. No new LLM backend is needed to validate offline code.

## 4. Packages and QCA drafts
Six custom skill folders and ZIPs were verified locally. **Their M8 commit/push was denied by
workspace policy and may be absent in a clean remote clone.** Obtain manual confirmation/review of
those local files before publishing; do not retry a denied integration through another channel.
Once accepted local sources are available:
```bash
python scripts/package_skills.py
python scripts/package_skills.py --check
python scripts/qca_payloads.py
```
Custom archives are <50 MB, single matching top-level folders, with disabled runtime snapshots.
Use canonical persistent workspace code for operational runs; bundle runtime is an offline copy.
Official-source download was separately denied. Package each allowed official skill only after
confirmation, including required shared references and repairing relative links. Exclude real-
trading and crypto skills; do not run installer scripts to bypass the denial.

Upload accepted ZIPs manually via QCA skills UI/API; record returned IDs. Substitute environment,
vault, skill, repository token and roster-template IDs in generated payload copies. Never commit
rendered credentials. Create roster first, then coordinators, then manual-trigger schedules.
See agents/schedules.md for documented API commands. These are BLOCKED drafts until checks below pass.

## 5. Read-only connection and release checklist
1. Complete Moomoo OAuth manually, following organizer scopes. Never access live/crypto/futures APIs.
2. Enumerate paper accounts with certainty; pin the challenge US $100,000 account and a distinct
   US practice account. Keep challenge account read-only throughout rehearsal.
3. Enumerate actual MCP names/schemas. Explicitly hide ALL live/crypto/futures tools on every
   template, plus paper writers on non-Guard templates. Verify effective permissions and reject
   unknown config-name prefixes. No order-capable CLI credential in non-Guard runtimes.
4. Verify candle intervals, timestamp units, market cap and current quote mapping. Do not pass
   one same JSON file as both daily and intraday history. Any incomplete evidence means HOLD.
5. Test cloud Python/deps, outbound access and durable state across sessions. Reconcile pending
   orders, full/partial fills, ledger and filled-quantity stops with no assumed empty order book.
6. Verify loss, earnings, swing and half-day exits plus emergency-order handling; unresolved exit
   gaps block deployment even if entry tests pass. Verify ORB uses the shipped 09:51 draft for
   the 15-minute fallback and add an independently verified half-day flatten trigger.
7. Run a tiny approved practice test using its own reviewed procedure, not by switching the gate's
   competition pin. Only one share SPY/QQQ; explicitly approve, verify fills, close/cancel, reconcile.
8. Only the human can authorize stage 1 and flip trading_enabled in canonical policy. Re-gate
   each exact order after consent; test no approval/no execution before switching schedules to cron.
9. Keep stops manual with no positions to avoid 96 idle sessions/day, but never pause stops while
   risk is open without a functioning replacement. Budget is per-session, not a schedule guarantee.
10. Pause/archive schedules after November 27 13:15 ET. Monitor actual credit spend in QCA.

## 6. Incident handling
Missing data/unknown fills/Unauthorized history: HOLD new risk; reconstruct history plus positions.
Uncertain submission: do not duplicate, query that order once and return pending if unverified.
Stop-state loss or reconciliation mismatch: HOLD, notify human; direct paper-account manual control
is the fallback. Turning trading_enabled false blocks automated exits too, so flatten/reconcile
through a separately approved manual procedure before disabling a healthy execution path.
Never delete an order/state/ledger to hide a mismatch. No reset cards.

The Next.js cockpit remains mocked and src/ is unchanged under this brief. Browser/live UI testing
is out of this overnight scope; do not treat dashboard metrics as broker truth.
