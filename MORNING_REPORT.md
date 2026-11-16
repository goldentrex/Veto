# VETO — morning handoff

**NO ORDERS WERE SENT. This is a validated local research harness, not a deployed trading bot.**
The competition account was not accessed. Both account IDs remain `PENDING_DISCOVERY`;
`trading_enabled: false`, `stop_orders_supported: false`, autonomy stage 1. No live-securities,
crypto or futures tools were called. The Next.js dashboard is unchanged and still mocked.

## What is done, partial or blocked

| Milestone | Result |
| :-- | :-- |
| M0 discovery | Documentation completed; actual Moomoo tool/account discovery, practice smoke test and multi-model bake-off blocked. |
| M1–M2 skeleton/config | Completed locally: Python 3.11 layout, US-only policy, universe, event calendar and disabled defaults. |
| M3 risk gate | Completed locally: deterministic R1–R20, binding downsizing, fail-closed evidence checks, compact JSON. Not a broker sender. |
| M4 signal engine | Completed local entry/proposal harness, calendar, sizing, append-only ledger and shadow primitives. Full exit management and live reconciliation remain incomplete. |
| M5 backtest | Synthetic harness run completed; genuine out-of-sample evaluation remains blocked. No measured trading edge. |
| M6 fastjudge | Deterministic fallback and optional documented Jev/cheap-LLM interfaces implemented/tested locally. No live Jev call. |
| M7 QCA agents | Four role prompts, two chief tiers, five template drafts and seven manual/cron schedule pairs validated. Cloud deployment blocked. |
| M8 skills | Six custom skills, runtime snapshots, reproducible ZIPs and checksums verified locally. Official download and custom commit/push denied; no retry or upload. |
| M9 documentation | PRD, executable risk policy, setup definitions and clean-clone/release runbook completed. |
| M10 dry run | All seven phases completed offline; live market/account verification and practice round trip blocked/skipped. |
| FINISH | This report and milestone/blocker logs completed. No unattended deployment authorized. |

Continuation commits pushed to `origin/main`: M7 `77c4910`, M9 `51312be`,
M10 `eb1ab74`. The final handoff documentation is a separate FINISH commit.
M8 files remain intentionally untracked and absent from the remote repository.
Do not remove them or retry the denied publication without human review/permission.

## Final validation

- **219 local tests passed in 6.78s.** This includes 14 tests requiring unpublished M8 files.
- **205 publishable core tests passed in 3.35s**, excluding those package tests.
- Generated QCA payload/source synchronization: PASS, but `deployable: false`.
- Six custom archive/source/manifest checks: PASS locally; largest ZIP 46,865 bytes.
- Shipped configuration check: all 20 rule IDs present; trading disabled and accounts unpinned.
- Dashboard source unchanged; no browser test, live broker test or cloud execution claimed.

M10 additionally rejects non-finite/invalid prices and quantities, stale/future quotes,
synthetic execution evidence and account-state mismatches. It filters future/incomplete
bars and skips closed/calendar-ineligible sessions before loading data. Guard instructions
require verified filled quantities before registering soft stops and fresh consent for changed
orders. ORB draft moved from 09:36 to **09:46 ET** for the completed 15-minute fallback.

Evidence: [dryrun.jsonl](runs/2026-11-17/dryrun.jsonl),
[decisions.jsonl](runs/2026-11-17/decisions.jsonl),
[validation.json](runs/2026-11-17/validation.json).

| Phase | Fixed ET clock | Outcome | Proposals | May send |
| :-- | :-- | :-- | --: | --: |
| premarket | 09:15 | NO_ACTION | 0 | 0 |
| orb | 09:46 | NO_ACTION | 0 | 0 |
| monitor | 10:00 | BLOCKED_BY_GATE | 1 | 0 |
| stops | 10:05 | NO_ACTION | 0 | 0 |
| swing | 15:30 | NO_ACTION | 0 | 0 |
| flatten | 15:50 | NO_ACTION | 0 | 0 |
| postmortem | 16:10 | NO_ACTION; attribution UNAVAILABLE | 0 | 0 |

One synthetic BUY 30 US.SPY proposal was vetoed by R1/R2/R3/R15; the decision ledger
preserves all 20 rule results. There are eight cycle records (postmortem was rechecked once)
plus an explicit practice SKIP: nine dry-run records, zero real market loads and zero orders.
JSONL `ts` reflects logging on November 16 UTC; `now_ts`/`now_et` and the November 17 folder
are fixed simulation clocks. These records are not evidence of a live November 17 session.
Shadow attribution is unavailable because marks/SPY baseline are missing and evidence is synthetic.

## Backtest results — SYNTHETIC ONLY

Frozen 40 training / 20 test sessions, $0.99/order, capped sell activity fee and 2 bps
slippage per side, conservative intrabar stops. These values validate computation, not returns
achievable in the challenge. Full report: [docs/backtest-report.md](docs/backtest-report.md).

| Sleeve | Shadow Sharpe | Max drawdown % | Expectancy R | Trades/day | Return % |
| :-- | --: | --: | --: | --: | --: |
| A | -5.281 | -0.197 | -1.0869 | 0.100 | -0.197 |
| B | -3.121 | -2.136 | -0.7979 | 1.000 | -1.645 |
| C | 2.935 | -0.135 | 0.3308 | 0.275 | 0.467 |

Synthetic SPY test return -3.641%, Sharpe -8.484, max drawdown -4.238%.
Real combined portfolio performance and live gate-versus-shadow attribution are not established.
Weights remain provisional: synthetic negatives do not select live weights. Obtain verified data,
freeze the train/test split and evaluate once; genuine negative OOS expectancy/Sharpe requires
weight zero, not repeated retuning on held-out data. Do not trade based on the positive C number.

## Are resting stop orders supported?

**Not in the documented official paper-trading CLI: only market and limit are supported.**
Stop-market, stop-limit and trailing stops are not supported there. Actual MCP acceptance remains
unverified because no connector/account smoke test could run. The conservative shipped answer is
`stop_orders_supported: false`; no invented stop type was submitted.

Five-minute soft-stop polling is not broker-native protection: gaps, missed sessions, approval
latency and lost state can leave exposure unprotected. The gate checks stop parameters, not actual
registration. Pending/unfilled shares must never create a full-size exit stop. Durable filled-share
protection and emergency exits must be verified before any connected trading deployment.

## Credits and keys

Actual credits used: **unknown — no billing meter is exposed**. Earlier progress estimates are
unverified historical figures, not billed totals. No new cloud sessions, templates, schedules,
skill uploads or broker calls were launched in this continuation; only the read-only QCA model
catalog was queried. No Jev live request was made. This does not establish that local agent work
was free or that the approximately 600-credit cap was measured.

QODER_PAT and TYPESAFE_API_KEY were supplied locally; neither value was printed or committed.
Load them only from ignored `.env.local` with `set -a; source .env.local; set +a`.
Review actual billing before authorizing paid cloud sessions; the QCA limit is per-session,
not a guaranteed daily/schedule budget.

## Exact human handoff sequence

**Keep trading disabled and all schedules manual throughout setup. A policy flip alone is not consent.**

1. Run the local checks with Python 3.11. In this workspace the executable is
   `/opt/homebrew/bin/python3.11`; a clean clone uses the environment procedure in
   [docs/runbook.md](docs/runbook.md).
   ```bash
   python3.11 scripts/risk_gate.py --print-config
   python3.11 -m pytest -q --ignore=tests/test_skill_packages.py
   python3.11 scripts/qca_payloads.py --check
   ```
2. Complete Moomoo OAuth manually in QCA Vault and attach the verified paper connector to the
   intended environment. Follow organizer Market Data/Watchlists guidance; resolve the documented
   SIM order-scope conflict with the provider, not by granting broad live-trading access. Record
   actual environment/vault identifiers. Do not grant non-Guard runtimes order-capable CLI credentials.
3. List paper accounts only. Identify exactly **Qoder AI Trading Agent Challenge**, US, $100,000,
   and a distinct US practice account. Pin their actual IDs in canonical policy, preserving false
   trading_enabled. If either cannot be identified, place no orders. Keep challenge account read-only
   during rehearsal; never reset it.
4. Enumerate actual tool names/schemas. Hide/deny every live/crypto/futures tool on every template;
   hide paper order writers on all non-Guard templates. The three draft names are not a complete
   deny list. Verify effective permissions, required quote timestamp/market-cap fields and real
   candle interval mapping. Unknown tools/evidence mean HOLD and block deployment.
5. Review the denied local M8 artifacts before authorizing publication or upload. Run
   `python3.11 scripts/package_skills.py --check` when those accepted local files are available.
   Upload each approved custom ZIP separately through QCA skills UI/API and record returned IDs.
   Official packaging is still missing; resolve its download denial explicitly and review the
   pinned revision before packaging permitted quote/paper references. Exclude real-trading and
   crypto skills; no automatic installer or alternate-channel retry.
6. Prepare secret-free copies of generated templates. Replace environment, vault, skill and roster
   IDs with verified values; any required Git repository authorization token is write-only and must
   never be committed. Create Analyst, Red Team and Guard first, then strong/lite chiefs using those
   returned template IDs. Draft model IDs/efforts were checked against the saved live catalog.
   Follow [agents/schedules.md](agents/schedules.md) and [docs/qca-notes.md](docs/qca-notes.md);
   do not submit the still-blocked drafts unchanged.
7. Create schedules with `trigger_policy: {type: manual}`, not an invented create-paused field.
   Smoke-test Python/dependencies, outbound access, persistent account/ledger/stop state, delegation,
   effective permissions and no-approval/no-execution behavior before patching anything to cron.
   Verify the 09:46 ORB, Thanksgiving closure and independent November 27 12:45 ET flatten trigger.
8. Have the execution sender, idempotency, partial-fill reconciliation and complete loss/earnings/
   swing/half-day exits implemented and reviewed. R5/R8 and the kill switch can obstruct exits;
   establish an explicitly approved direct paper-account manual fallback. Entries passing tests
   does not establish position protection.
9. Only after the distinct practice account is verified, perform a separately reviewed,
   explicitly approved **one-share SPY or QQQ** test during US regular hours: fresh quote/state,
   exact-order approval, submit, verify full/partial fill, register protection only for filled
   shares, close/cancel, then reconcile history/deals/positions/stops. Do not repin the competition
   gate to bypass its account rule. If absent evidence or permission, skip and place nothing.
10. Repeat all seven phases with verified real data and challenge account read-only. Obtain genuine
    OOS evidence and inspect full rule ledgers. Only then can the human separately authorize stage 1,
    enable canonical policy and patch schedules to cron. Never pause stops with open risk without
    functioning replacement protection; leave them manual when no positions (96 idle runs/day
    otherwise). Pause/archive schedules after November 27 13:15 ET and monitor real billing.

## Top five risks for the first connected paper session

1. **Unprotected exposure:** no broker-native stops, five-minute polling and incomplete loss/event/
   swing/half-day exits; R5/R8/kill-switch interactions can block exits. Requires tested manual fallback.
2. **Wrong account or excessive access:** unknown tool inventory/OAuth scopes and credentials shared
   through Bash could bypass role prompts. Requires paper account pins and verified credential isolation.
3. **Stale or fabricated evidence:** candle timestamps/fallback quotes and mixed interval files are
   not broker snapshots; backtests are entirely synthetic. Requires verified current quotes and real OOS.
4. **Duplicate orders or mismatched stops:** sender/idempotency/cloud persistence and partial-fill
   parsing are untested. Requires durable pending intent, exact approval and filled-quantity reconciliation.
5. **Cloud readiness and spend:** official/custom skill publication blocked, approval lifecycle and
   scheduled persistence untested, no daily budget guarantee or visible billing meter. Keep manual/off.

Decision: **do not enable unattended or connected trading yet**. Safe next action is human-reviewed,
read-only OAuth/account/tool discovery, followed by the staged acceptance checks above.
Blockers/defaults: [QUESTIONS.md](QUESTIONS.md). Milestone history: [PROGRESS.md](PROGRESS.md).
