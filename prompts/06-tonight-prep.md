# Prompt 06 — Get tonight runnable in three modes (Tue 17 Nov, afternoon)

Written after DESK2_REPORT.md (11:06 SGT). Local build is at v1.4 with 497 tests; what is
left is user-only (competition account, release --apply, mode) plus the gaps below.

```text
You are continuing VETO. Read DESK2_REPORT.md, docs/tonight-runbook.md, docs/qca-notes.md
and docs/cloud-test-runs.md first. The US session opens tonight at 09:30 ET (22:30 SGT).
Your job: whatever I decide at 22:00, one command starts it and one command stops it.
Work autonomously, commit and push per milestone, questions to QUESTIONS.md with your
default. One line per fact in reports.

STANDING LIMITS (unchanged): competition account read-only; trading_enabled false;
schedules manual, no cron or interval; practice 5297175 1-share SPY/QQQ tests only and
left flat; no live/crypto/futures tools; never the Global Paper Trading Competition
account; never run scripts/qca_release.py --apply; never switch risk_tier; no synthetic
numbers as results; if the host blocks an action, record it and move on.
Cloud test runs: up to 40 credits, measured.

T1  LOCAL SHADOW RUNNER WITH NO MODEL IN THE LOOP (the zero-credit fallback)
  scripts/run_session.py --mode shadow: a plain Python process that runs the whole
  session on this laptop on the real clock: accounts preflight skipped (no broker
  needed), premarket 09:15, preclear 09:36, orb 09:51, stops every 5 min, monitor on
  :00/:30, swing 15:30, flatten 15:50/15:55, postmortem 16:10 ET. Real data, real gate,
  full decision ledger, shadow book and marks, scorecards, lessons, cockpit snapshot.
  No orders, no MCP, no LLM: committee reviews are recorded as NOT_REVIEWED(shadow) and
  such intents are logged as would-have-armed, clearly separated from reviewed ones.
  Requirements: survives a data error or a missed tick without dying (log, continue);
  refuses to start twice (lock file); writes a heartbeat the cockpit shows; exits by
  itself after the postmortem; `--stop` ends it cleanly; `--dry-clock <ET datetime>`
  replays a past session fast for testing. Semis-flat-by-15:45 for tonight's NVDA print
  and every calendar rule apply to the shadow book too.
  Prove it: fast replay of 2026-11-16 and 2026-11-13 end to end, plus a 20-minute run on
  the real clock now (market closed → every cycle must log NO_ACTION with the reason).
  Add caffeinate (or equivalent) so the laptop does not sleep mid-session, and say how
  to launch it detached from Qoder so it does not depend on this task staying open.

T2  PRACTICE MODE THROUGH THE SAME RUNNER
  --mode practice: same loop, 1-share orders on practice 5297175 through the existing
  outbox, with the order bridge being the only step that needs a Qoder task. Document
  exactly what the bridging task must be told, what it costs per session if measurable,
  and make the runner degrade to shadow for an intent if the bridge does not answer
  within 60 seconds (logged as BRIDGE_TIMEOUT, no retry storm). Do not place orders now.

T3  DURABLE CLOUD STATE (you flagged it as required before any cron)
  Find out what actually persists in QCA Forward and record it in docs/qca-notes.md:
  a. `session_mode: reuse_session` on a schedule: does the sandbox filesystem survive
     between two manual runs of the same schedule? Test with a throwaway template and
     schedule, two runs, then delete both. If the host blocks creation, record and skip.
  b. The GitHub route: make the ledger/lessons/preclear sync code complete and tested so
     that it works the moment a repo token exists in a vault, and is a logged no-op when
     it does not. No token handling by you.
  c. State which phases are safe to run from cron with broker-only recovery today, and
     which need (a) or (b). The 09:36 preclear → 09:51 orb hand-off is the critical one.

T4  RELEASE SCRIPT FINAL CHECK
  Run scripts/qca_release.py in dry-run and --verify only. Confirm the printed diff
  matches HEAD (v1.4, 7 templates, 9 manual schedules, skills, lessons). Add to the
  script's post-apply tests: the lesson-visibility check and one measured fan-out probe
  with a 60-credit ceiling that aborts when reached. Put the diff summary in the report.

T5  SENTINEL FEEDS
  Fix or replace the two official feeds that return 404 with working official sources,
  and make the Moomoo news adapter refresh from a file the bridge can update, with a
  staleness flag. Sentinel stays disabled; in shadow mode it runs observe-only and its
  would-be flags are logged next to the decisions they would have affected.

T6  TONIGHT'S RUNBOOK, THREE MODES, ONE PAGE
  Rewrite docs/tonight-runbook.md:
  Mode A, competition stage 1 (only if the account is found and pinned by me, the
    release is applied and --verify matches): my exact steps, in order, with the checks
    that must pass before each; every order needs my approval; conservative tier at 0.5×;
    what I do at bedtime (stop new entries, exits stay automatic) and how.
  Mode B, cloud practice rehearsal (release applied, account not needed).
  Mode C, local shadow (nothing needed): the one command.
  For each: start command, stop command, where to watch (cockpit URL), expected credits,
  what "healthy" looks like at 22:20, 22:40 and 23:00 SGT, and what to do if it is not.
  Include tomorrow's note: NVDA reports after tonight's close; sleeve D rules for Wed.

FINISH
  Re-list paper accounts as your last action. Write TONIGHT_READY.md, at most 40 lines:
  competition account FOUND / PENDING; which of modes A, B, C are ready right now and
  what each still needs; PASS / FAIL / NOT RUN for T1–T6; credits; the three start
  commands and three stop commands. Then stop.
```
