# TONIGHT_READY — 2026-11-17 ~19:45 SGT (06:45 ET Tue; session opens 22:30 SGT)

Competition account: **5830147 PINNED** (user-confirmed ~11:45 SGT; "Moomoo x Qoder AI Paper Trading Agent
Challenge", market 100, $100,000 flat re-verified 19:15 SGT). Global Paper Trading Competition excluded.

Cloud release: **APPLIED + VERIFIED** by user ~19:30 SGT. Content hash 2cbd874458dd25e3 (HEAD 6c74540,
policy v1.4); --verify matches=true, 0 mismatches. Lesson visibility PASS; fan-out probe under ceiling.
fastjudge short-side fix, 6/day fan-out cap and account-matching rule are now deployed.
Credits: **42.02 of 150** cumulative. All schedules manual; trading_enabled false.

Broker path: moomoo MCP re-authorized ~19:10 SGT. Practice probe PASS on 5297175: 1-share SPY@650 +
QQQ@580 limits placed (3379732/3379733), status 2, remarks verbatim, cancelled → status 5 in ~30 s,
flat reconcile, cash unchanged. Audit: runs/2026-11-17/rehearsal.jsonl. Suite: **558 passed**
(incl. stage-2 exception-only oversight: implemented, tested, OFF until user flips autonomy_stage).

Final-readiness items (done ~22:05 SGT, before the 22:20 auto-launch):
- Cockpit **Exceptions panel** (#exceptions): rolling state/notifications.json, high-severity count,
  12 newest rows; empty state while trading is disabled. Verified in browser, both states.
- **Push delivery**: scripts/notify_watch.py (--once / --interval 30) pushes new HIGH exceptions via
  macOS notifications, deduped in state/notify_watch_seen.json; postmortem ledger now carries an
  exceptions summary. Wiring tested with a labelled test push. Start: nohup python3.11
  scripts/notify_watch.py --interval 30 >> runs/notify_watch.log 2>&1 & disown
- **Model bake-off harness**: scripts/model_bakeoff.py prepare|run|score (isolated templates, R8 task,
  deterministic 5-case rubric, docs/bakeoff-results.md). Cloud runs NOT executed yet (~3-5 credits);
  run Wed morning or user-run if the host classifier blocks. Promotion is user-only.
- NOTE: scripts changed since the applied release → cloud content hash is stale again; re-run
  --apply + --verify Wed before go-live (user-run).

Modes: C READY. B READY (release applied; local B1 needs only the bridge task). A NOT TONIGHT:
Tuesday is observe-only by plan; stage-1 half-size go-live is Wed Nov 18 after the gates below.

- T1 PASS: replays 103 cycles each, 0 errors; real-clock run NO_ACTION+reason; --stop clean; cockpit verified.
- T2 PASS: practice via outbox bridge; BRIDGE_TIMEOUT 60 s degrade-to-shadow, no retry storm.
- T3 PASS: reuse_session PERSISTS; cloud_sync.py complete; cron-safe phases documented; schedules manual.
- T4 PASS: dry-run rc=0 → user --apply DONE → --verify matches=true (this supersedes the earlier rc=1 diff).
- T5 PASS: all 4 official feeds OK live; moomoo staleness flag; sentinel observe-only.
- T6 PASS: docs/tonight-runbook.md one page, modes A/B/C + bedtime + NVDA/sleeve-D Wed notes.

Start (C): nohup python3.11 scripts/run_session.py --mode shadow >> runs/session.log 2>&1 & disown
Start (B1): nohup python3.11 scripts/run_session.py --mode practice >> runs/session.log 2>&1 & disown
  (--practice-size one-share DEFAULT, or --practice-size competition for policy sizing on $100k notional)
Start (B2-cloud): python3.11 scripts/qca_schedules.py --phases premarket,preclear,orb,monitor,stops,swing,flatten,postmortem --cap 55
Stop (C/B1): python3.11 scripts/run_session.py --stop
Stop (B2): python3.11 scripts/qca_schedules.py --stop-all --apply
Watch: http://localhost:3100 — session panel + Exceptions panel + Fleet panel + Cloud usage.

Wed Nov 18 stage-1 gates (all must hold): account pinned+verified ✓; release refreshed+verified ✓;
tonight's session log reviewed; YOU flip trading_enabled (autonomy_stage 1, risk_tier conservative);
YOU switch schedules to cron. Stage-2 exception-only oversight approved by user AFTER first clean
stage-1 session. NVDA prints after tonight's close; semis flat by 15:45 ET today; sleeve D trades Wed
only (gap≥1×ATR, 5-min OR hold, stop=gap-day low). FOMC minutes Wed 14:00 ET.