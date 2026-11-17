# Tonight's runbook — Tue Nov 17 ET session (opens 22:30 SGT)

Cockpit for all modes: http://localhost:3100 (`npx next dev -p 3100`; port 3000 is another project).
Standing limits: competition account read-only until YOU pin it; trading_enabled false until YOU change it;
schedules stay manual; practice 5297175 = one-share SPY/QQQ (default) or `--practice-size competition`
(policy size on a fixed $100k notional equity, any universe symbol), left flat at session end; never the
Global Paper Trading Competition account; risk_tier switches are user-only. SGT = ET + 13 h.

## Mode C — local shadow (READY NOW, nothing needed, 0 credits)
- Start: `nohup python3.11 scripts/run_session.py --mode shadow >> runs/session.log 2>&1 & disown`
- Stop: `python3.11 scripts/run_session.py --stop` (clean exit ≤30 s; also self-exits after 16:10 ET postmortem)
- Watch: cockpit "Local session runner" panel (status RUNNING, heartbeat <60 s old, errors 0) + Decision log.
- caffeinate is attached automatically; the nohup launch survives this Qoder task closing.
- Healthy 22:20 SGT (09:20 ET): premarket tick done, ACCOUNTS_PREFLIGHT_SKIPPED logged, cycles ≥1.
  22:40 (09:40): preclear done; shadow reviews logged NOT_REVIEWED(shadow). 23:00 (10:00): orb done,
  WOULD_HAVE_ARMED rows for any triggered intent, stops ticking every 5 min, first monitor tick.
- Remedy: heartbeat stale >2 min → `tail runs/session.log`, check `state/session.lock` pid, restart the start
  command (stale lock is taken over automatically). Every cycle logs an action+reason, even when closed.

## Mode B — practice rehearsal (release applied for cloud; local practice needs only the bridge)
- B1 local practice: start
  `nohup python3.11 scripts/run_session.py --mode practice >> runs/session.log 2>&1 & disown`;
  stop `python3.11 scripts/run_session.py --stop`. Same cockpit panel; credits 0 cloud.
  Two sizing options (cockpit "Local session runner" panel shows which is active):
  - `--practice-size one-share` (DEFAULT): 1 share SPY/QQQ only.
  - `--practice-size competition`: practice 5297175 traded at the size the policy would use on a
    $100,000 account — notional equity fixed at $100,000 regardless of the practice balance,
    conservative tier, earn-step 0.5×, all R1–R20 evaluated against that $100,000, any universe
    symbol. Rehearses sizing, exposure caps, sleeve E multi-position rebalance, partial fills and
    fees realistically. config/policy.yaml is never written; the competition account is untouched.
  The ONLY Qoder-dependent step is the order bridge. Tell the bridging task exactly:
  "In /Users/victorgaya/Documents/Software_projects/Veto: loop `python3.11 scripts/broker_bridge.py outbox`;
  for each call place it with mcp__moomoo__sim_trade_input_order using EXACTLY the given arguments
  (acc_id 5297175 only; if the runner heartbeat says practice_size one-share: SPY/QQQ qty 1 only —
  refuse anything else; if competition: any universe symbol at the given policy qty — still refuse
  any other account); record
  `python3.11 scripts/broker_bridge.py submitted <key> '<tool response JSON>'`; then save
  account_orders_detail/account_positions JSON to state/broker/orders.json and positions.json and run
  `python3.11 scripts/broker_bridge.py ingest @state/broker/orders.json @state/broker/positions.json --account 5297175`.
  Never touch any other account. Leave the account flat at session end."
  Cost per session: not measurable locally (no credit hook on local MCP tasks); 0 cloud credits.
  If the bridge does not answer an intent within 60 s the runner logs BRIDGE_TIMEOUT, cancels that intent
  and degrades it to a shadow row — no retry storm; the session continues.
- B2 cloud rehearsal (release applied, no competition account needed): start
  `python3.11 scripts/qca_schedules.py --phases premarket,preclear,orb,monitor,stops,swing,flatten,postmortem --cap 55`
  (one supervised manual pass; re-trigger stops every 5 min while positions exist). Stop:
  `python3.11 scripts/qca_schedules.py --stop-all --apply` (pauses schedules + cancels active turns;
  never touches broker orders — flatten practice first via the bridge/panic_flatten plan).
  Expected credits: ~6 measured per no-proposal pass (3 chief ×1.15 + 5 lite ×0.43); up to ~8.4 extra per
  fan-out; --cap 55 aborts above 55 cumulative (now 14.97). trading_enabled stays false; every order
  confirmation is denied. Watch: cockpit Fleet panel + runs/cloud/ledger.jsonl.
- Healthy 22:20: premarket run completed, practice pinned, reconcile CLEAN. 22:40: preclear completed with
  reviews or explicit no-candidates. 23:00: orb completed; stops runs completing every 5 min.
  Remedy: a failed/stalled run → re-trigger that phase once; two failures → stop-all and fall back to Mode C.

## Mode A — competition stage 1 (NOT READY: account PENDING_DISCOVERY; NO-GO tonight)
 Preconditions, in order, each checked before the next (all user-only):
 1. Account FOUND: title contains "qoder"+"challenge" (exactly one match; never the Global Paper Trading
    Competition). Discovery reports only — YOU pin `accounts.competition_id` in config/policy.yaml.
 2. YOU set `trading_enabled: true` with `autonomy_stage: 1` (every order needs your approval) and keep
    `risk_tier: conservative` (earn-the-size starts at 0.5×; code never switches tier).
 3. `python3.11 scripts/qca_release.py --apply` (uploads HEAD, re-points 7 templates + 9 manual schedules,
    runs post-apply tests: lesson-visibility sha256 check + fan-out probe with 60-credit ceiling abort).
 4. `python3.11 scripts/qca_release.py --verify` returns rc=0 (matches the released CONTENT hash; docs-only commits do not make it stale) before any phase runs.
- Start: the B2 command with the competition policy released; every order confirmation is YOUR approval
  (guard always_ask). Stop: `python3.11 scripts/qca_schedules.py --stop-all --apply`, then verify broker
  flat/positions protected — pausing stops does NOT protect an open position.
- Expected credits: 46–185/day depending on fan-outs (measured units; two-tier table in DESK2_REPORT.md).
- Bedtime (stop new entries, exits stay automatic): YOU set `trading_enabled: false` in config/policy.yaml
  and re-run `--apply` (or edit locally for the local runner). The gate then fail-closes every NEW entry
  ("kill switch") while exit intents keep generating every 5 min and pass the gate; in stage 1 approve the
  exits when prompted and deny everything else. Do not pause the stops schedule while a position is open.
- Healthy checks and remedies: as Mode B, plus account preflight must say FOUND+pin match at 22:20;
  any mismatch → stop-all, entries stay off, fall back to Mode C.

## Tomorrow (Wed Nov 18)
- NVDA reports AFTER tonight's close (Tue). Today the semis group is flat by 15:45 ET (calendar rule, applied
  to the shadow book too); no options through the print.
- Sleeve D trades the day AFTER the print only: gap ≥1.0×ATR, holds the 5-min OR, hard stop = gap-day low,
  intraday flat 15:50; carry into C only if close in top quartile (0.25). FOMC minutes 14:00 ET Wed (R13 gate).
- Cloud state: reuse_session PERSISTS (tested); preclear→orb hand-off needs reuse_session or the git sync
  (docs/qca-notes.md T3) before any cron. All schedules remain manual until then.

## Stage 2 — exception-only oversight (implemented 2026-11-17; enable only after a clean stage-1 day)
- YOU flip `autonomy_stage: 2` in config/policy.yaml (user-only, like trading_enabled), then re-run
  `--apply` + `--verify`. Guard order tools become always_allow; the deterministic gate R1–R20 stays the
  only authority (LLMs still never upsize). Stage 1 payloads require always_ask; validation fail-closes
  on any other stage value.
- Humans see exceptions only: every live VETO/DOWNSIZE (blocked exits = severity high) and reconcile
  hold appends to runs/<ET date>/notifications.jsonl + rolling state/notifications.json (newest 50).
  Guard also logs via `python3 scripts/notify.py --kind ... ` per its prompt. Silent when
  trading_enabled=false, so shadow/rehearsal logs stay clean.
- Review: cockpit **Exceptions panel** (#exceptions), `cat state/notifications.json`, or the day's
  notifications.jsonl; postmortem ledger carries an exceptions summary (total/high/subjects).
- Push: `nohup python3.11 scripts/notify_watch.py --interval 30 >> runs/notify_watch.log 2>&1 & disown`
  pushes new HIGH exceptions to macOS notifications (deduped, fail-soft); stop with
  `touch state/notify_watch.stop`. Silent tonight while trading_enabled=false.