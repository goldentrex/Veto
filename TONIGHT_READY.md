# TONIGHT_READY — 2026-11-17 ~12:47 SGT (00:47 ET Tue; session opens 22:30 SGT)

Competition account: **FOUND** — 5830147 "Moomoo x Qoder AI Paper Trading Agent Challenge" (market 100,
exactly one title match; Global Paper Trading Competition absent). NOT pinned — pinning is user-only;
state/accounts_discovery.json reports FOUND, policy still PENDING_DISCOVERY. Polling stopped.

Modes: C READY now. B READY now for local practice (bridge task needed for fills); cloud B needs your
`qca_release.py --apply`. A NOT READY: needs your pin of 5830147, trading_enabled true (stage 1),
--apply, then --verify rc=0. NO-GO defaults unchanged; full steps in docs/tonight-runbook.md.

- T1 PASS: Nov16+Nov13 replays 103 cycles each, 0 errors; 20-min real-clock run all NO_ACTION+reason;
  --stop clean; cockpit session panel verified at :3100; caffeinate+nohup detached launch documented.
- T2 PASS: practice mode via outbox bridge; BRIDGE_TIMEOUT 60s degrade-to-shadow tested, no retry storm;
  bridge instructions in runbook; cost not measurable locally (0 cloud credits); no orders placed.
- T3 PASS: reuse_session PERSISTS (0.62 cr, throwaway probe; DELETE 405 host-blocked → schedule paused);
  cloud_sync.py complete+tested, logged no-op without vault token; cron-safe phases in docs/qca-notes.md
  (preclear→orb hand-off needs reuse_session or git sync; all schedules stay manual).
- T4 PASS: dry-run rc=0, --verify rc=1 (cloud 1e95765/v1.1 vs HEAD v1.4: 7 templates, 9 manual schedules,
  6 skills, lessons; 3 templates + 2 schedules missing in cloud). Post-apply lesson-visibility check and
  60-credit-ceiling fan-out probe added. --apply NEVER run. Diff: docs/cloud-test-runs.md.
- T5 PASS: white_house /news/feed/ + treasury rss.xml fixed (all 4 feeds OK live, 0 errors); moomoo
  staleness flag added; sentinel stays disabled, observe-only would-be flags logged beside decisions.
- T6 PASS: docs/tonight-runbook.md rewritten, one page, modes A/B/C + bedtime + NVDA/sleeve-D Wed notes.

Credits: 14.97 measured cumulative (14.35 + 0.62 probe); tonight prep otherwise 0; local runner 0.
Suite: 520 passed. Milestones committed+pushed through ccc8a68 (+ discovery/report commit).

Start (C): nohup python3.11 scripts/run_session.py --mode shadow >> runs/session.log 2>&1 & disown
Start (B): nohup python3.11 scripts/run_session.py --mode practice >> runs/session.log 2>&1 & disown
Start (A/B-cloud, after preconditions): python3.11 scripts/qca_schedules.py --phases premarket,preclear,orb,monitor,stops,swing,flatten,postmortem --cap 55
Stop (C/B-local): python3.11 scripts/run_session.py --stop
Stop (A/B-cloud): python3.11 scripts/qca_schedules.py --stop-all --apply
Stop (any, cockpit): http://localhost:3100 — session panel shows status/heartbeat; cloud Fleet panel shows runs.

Your next decisions: pin 5830147 in config/policy.yaml (in-app confirmation), choose mode at 22:00 SGT.
NVDA prints after tonight's close; semis flat by 15:45 ET today; sleeve D trades Wed only (gap≥1×ATR,
5-min OR hold, stop=gap-day low). FOMC minutes Wed 14:00 ET.