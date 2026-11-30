# VETO supervised launch runbook

All times are SGT (ET +13 hours during this competition). The VETO cockpit is `http://localhost:3100`; port 3000 belongs to another project.

Standing state: competition account `5830147`, practice account `5297175`, stocks/ETFs only, `autonomy_stage: 1`, manual phases only. Never use “The 3rd Global Paper Trading Competition.”

## Safety invariants

- Keep `trading_enabled: false` until the user performs the activation steps below.
- Stage 1 requires a terminal confirmation for every order-writing tool. Approval requires typing the exact displayed `APPROVE <tool-use-id>` token; anything else denies.
- Every phase refreshes positions, complete order history, funds and quotes. Missing, stale, future-dated, paginated or cross-account evidence holds new entries.
- Preclear files are scoped by date, account and mode. Synthetic, stale or cross-account files cannot be reused for practice or competition.
- Schedules remain manual. `qca_schedules.py` is release testing only and denies every order request; it refuses live trading mode.
- Stops are software polls, not resting broker orders. Keep the stage-1 session and five-minute stop checks running while positions exist.

## Before activation: validate and release disabled code

Released source paths must be committed because the release script refuses dirty source. Review and commit only the intended files, then run:

```bash
python3.11 -m pytest -q
python3.11 scripts/qca_release.py
python3.11 scripts/qca_release.py --apply --cap 150
python3.11 scripts/qca_release.py --verify
```

`--apply` writes cloud templates/files and consumes test credits. It never creates cron/interval schedules and, in this section, keeps trading disabled.

Start exception delivery:

```bash
rm -f state/notify_watch.stop
nohup python3.11 scripts/notify_watch.py --interval 30 >> runs/notify_watch.log 2>&1 & disown
```

## Optional supervised practice validation

Stop an older runner before restarting it so it loads the repaired code:

```bash
python3.11 scripts/run_session.py --stop
nohup python3.11 scripts/run_session.py --mode practice --practice-size one-share >> runs/session.log 2>&1 & disown
```

The Qoder bridge task must stay open. Tell it:

> Work only in this VETO repository and only on practice account 5297175. Before each entry cycle, run `python3.11 scripts/broker_bridge.py --account 5297175 snapshot-start`; fetch complete successful raw `sim_trade_position_list`, `sim_trade_history_order_list`, and `sim_trade_cash_info` responses for account 5297175 in parallel; write them only to the returned capture's new file paths; then run `python3.11 scripts/broker_bridge.py --account 5297175 snapshot --capture <capture>`. An expired capture means HOLD and a new capture with new broker reads, never a refreshed timestamp or reused responses. Run `python3.11 scripts/broker_bridge.py --account 5297175 outbox`; place only those exact paper orders and record each response with `broker_bridge.py submitted`. Never touch another account. Refresh and ingest after submissions. At 15:55 ET the runner uses `flatten_scope=all`; verify positions are empty before stopping.

A stale or absent snapshot keeps entries on HOLD. Do not touch file timestamps to simulate freshness.

## User-only stage-1 activation

Only after disabled release verification and supervised checks:

1. Set only `trading_enabled: true` in `config/policy.yaml`; keep `autonomy_stage: 1`, `risk_tier: conservative`, and account `5830147`.
2. Review and commit that policy change so released source is clean.
3. Run:

```bash
python3.11 scripts/qca_release.py --activate-stage1
python3.11 scripts/qca_release.py --apply --activate-stage1 --cap 150
python3.11 scripts/qca_release.py --verify --activate-stage1
```

The explicit flag is mandatory. Templates remain manual; it does not create trading cron schedules.

## November 18 supervised phase sequence

Use one persistent cloud session so preclear reviews and ORB triggers share state:

```bash
# 22:15 SGT
python3.11 scripts/qca_session.py stage1-start premarket

# 22:36 SGT
python3.11 scripts/qca_session.py stage1-phase preclear

# 22:51 SGT
python3.11 scripts/qca_session.py stage1-phase orb
```

Run stops every five minutes while positions or pending orders exist:

```bash
python3.11 scripts/qca_session.py stage1-phase stops
```

Run monitor at `:00` and `:30` from 23:00 SGT through 04:30 SGT. Remaining checkpoints:

```bash
# 04:30 SGT Thursday
python3.11 scripts/qca_session.py stage1-phase swing

# 04:50 and 04:55 SGT Thursday
python3.11 scripts/qca_session.py stage1-phase flatten

# 05:10 SGT Thursday, only after broker state is flat/protected
python3.11 scripts/qca_session.py stage1-phase postmortem
```

FOMC blackout is 02:45–03:15 SGT Thursday. Sleeve D’s NVDA symbol is calendar-driven and uses the latest completed prior-session close plus the first completed five-minute bar.

## Approval and shutdown

Before approving, verify the displayed account is `5830147`, the order matches the gated proposal exactly, and fresh state/quote evidence is present. Deny uncertainty; do not resubmit an uncertain submission.

To stop the cloud conversation after direct broker verification shows no unprotected exposure:

```bash
python3.11 scripts/qca_session.py stage1-stop
```

To turn entries back off, set `trading_enabled: false`, commit the policy change, then run disabled `qca_release.py --apply` and `--verify`. Do not stop a session or disable stop checks while a position remains open; deny new entries and approve only validated reducing exits until flat.
