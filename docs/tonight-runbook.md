# H5 — tonight's PRACTICE cloud rehearsal design (not enabled)

## Release status
- NO-GO now: five deployed templates still source 1e95765 / policy v1.1; all seven schedules manual.
- Source archive 29906e3 uploaded as file_00vpmolkiou0wfcpmnhk; six custom skill versions uploaded, but template/schedule re-pointing was host-blocked.
- The uploaded archive covers H1–H4, not later sentinel or submission edits; a fresh accepted final-HEAD archive is required before release.
- Preclear schedule does not exist remotely; local payloads are desired drafts, not proof of deployment.
- Vault scope unchanged: credential-list access was denied; documented refresh.scope mutability does not establish the current scopes.
- No new cloud phase run or fan-out probe executed; no refreshed-release validation claim.

## Conditions before the user chooses a rehearsal
- User authorizes the blocked cloud refresh and vault inspection; upload final code, re-point all five templates and eight manual schedules, and verify effective configurations.
- Review/upload matching custom skill snapshots; old deployed source and latest uploaded skills must not be mixed without validation.
- Run each manual phase plus a full preclear batch fan-out; deny all order confirmations during these tests and measure usage.total_credits.
- Pin only PRACTICE 5297175 for rehearsal, explicitly restrict entries to one share SPY/QQQ, and use --rehearsal; never repin the competition gate to practice.
- trading_enabled stays false; the deliberate rehearsal overlay is practice-only, and Guard remains always_ask.
- Competition account remains read-only; Global Paper Trading Competition is never a fallback.
- Verify broker positions/history and recovery before every cycle; unresolved reconciliation blocks new entries.
- Persist same-day preclear reviews/intents and fan-out counts in coherent shared state before enabling cron; broker remarks recover fills/stops, not unsubmitted reviews or budget counters.
- Existing sandboxes are stateless; without shared state use supervised manual sequential runs carrying state files, not autonomous preclear cron.
- No signal is a valid no-trade outcome; do not inject an unreviewed probe just to obtain a fill.

## Proposed cron only (America/New_York, ordinary full session)
| Phase | Proposed cron | Template | Purpose |
|---|---|---|---|
| premarket | `15 9 * * 1-5` | chief | account discovery, fresh data, regime |
| preclear | `36 9 * * 1-5` | chief | conditional SPY/QQQ review; analyst + red team |
| orb | `46 9 * * 1-5` | lite | closed-bar trigger check; no research fan-out |
| monitor | `0,30 10-15 * * 1-5` | lite | monitoring and eligible proposals |
| stops | `*/5 9-15 * * 1-5` | lite | first ORB trigger at 09:50; reducing exits/soft stops |
| swing | `30 15 * * 1-5` | chief | research only; no swing practice overnight position |
| flatten | `50 15 * * 1-5` | lite | A/D close at 15:50; stops at 15:55 close B |
| postmortem | `10 16 * * 1-5` | lite | verify flat/CLEAN and export ledger/attribution |
- These are proposals only; no trigger was changed, and only the user may enable cron.
- ORB 09:46 cannot use the still-forming 09:45–09:50 breakout bar; keep the first eligible 09:50 stop check.
- Full-session cadence is not safe unchanged on Nov 27; user must provide an independent 12:45 flatten and stop supervision before the 13:00 close.

## Credits (projection, not a new measurement)
- Historical units: lite 0.43, chief no-proposal 1.15, one-proposal fan-out 8.42 credits.
- 84 stop checks + 18 other cycles: low 46.04, conservative high 160.92 credits/day with at most six fan-outs.
- A multi-intent preclear batch was not measured; 160.92 is a scenario, not an enforced upper bound or guarantee.
- Cap prompt-03 paid tests at 100 additional measured credits above 14.35 baseline; no prompt-03 runs occurred.
- Stop on measured budget excess, permission mismatch, stale data, unexplained positions or lost protection state.

## One-command stop (user-only, not executed here)
```bash
python3.11 scripts/qca_schedules.py --stop-all --apply
```
- Without --apply the command lists a dry-run plan; --apply pauses recorded VETO schedules and requests cancellation of active turns under the VETO identity/templates.
- POST schedules/{id}/pause blocks future/manual triggers; POST sessions/{id}/cancel requests current-turn cancellation, not session termination or a verified stop.
- Check each HTTP/status result: partial failures are reported, not hidden; verify cancellation completes and no child tool call remains active.
- This command never cancels broker orders or flattens a position; pausing soft-stop monitoring does not protect an open position.
- First arrange direct human practice-position protection; then inspect working orders, cancel only confirmed practice orders, close SPY/QQQ, verify broker flat and reconcile CLEAN.
- `python3.11 scripts/panic_flatten.py --account 5297175 --positions @positions.json --history @orders.json` prints the separate closing plan only; --execute merely queues intents, not broker execution.
- Never use this shutdown design as authority to touch the competition or excluded account.

## Evidence
- API pause: https://docs.qoder.com/cloud-agents/api/forward/schedules/pause.md.
- API turn cancellation: https://docs.qoder.com/cloud-agents/api/forward/sessions/cancel.md.
- Shutdown paths validated with mocked API tests; no cloud pause/cancel performed in this session.
