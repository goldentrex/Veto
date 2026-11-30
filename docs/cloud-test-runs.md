# QCA cloud test runs — 2026-11-17 SGT (2026-11-16 ET)

Source of truth: `runs/cloud/ledger.jsonl` (usage.total_credits read from GET /sessions/{id} after each run).
All schedules are `manual`; `trading_enabled: false`; no order was placed by any cloud session.

## Runs

| # | label | template | kind | status | duration | credits | output |
|---|---|---|---|---|---|---|---|
| 1 | refusal-analyst | veto-analyst | test session | idle | 17.0 s | 1.99 | order tool not exposed; analyst saw 5 read-only sim tools only (PASS) |
| 2 | ask-guard | veto-guard | test session | idle | 12.2 s | 0.39 | sim_trade_input_order → evaluated_permission=ask → denied by runner; no order in practice history (PASS) |
| 3 | sandbox-1 | desk-chief-lite | test session | idle | 33.0 s | 0.46 | Python 3.12.13, pip 26.2.1, `pip install -r requirements.txt` rc 0, yfinance real SPY 5m bars |
| 4 | sandbox-2 | desk-chief-lite | test session | idle | 22.4 s | 0.12 | persistence check: nothing from run 3 survived (see qca-notes.md) |
| 5 | run-premarket | desk-chief | schedule run | completed | 19.8 s | 0.41 | NO_ACTION, outside competition window |
| 6 | run-orb | desk-chief | schedule run | completed | 19.9 s | 0.11 | NO_ACTION, outside competition window |
| 7 | run-monitor | desk-chief-lite | schedule run | completed | 15.4 s | 0.39 | NO_ACTION, outside competition window |
| 8 | run-stops | desk-chief-lite | schedule run | completed | 21.4 s | 0.12 | NO_ACTION, outside competition window |
| 9 | run-swing | desk-chief | schedule run | completed | 20.8 s | 0.15 | NO_ACTION, outside competition window |
| 10 | run-flatten | desk-chief-lite | schedule run | completed | 18.4 s | 0.11 | NO_ACTION, outside competition window |
| 11 | run-postmortem | desk-chief-lite | schedule run | completed | 15.3 s | 0.10 | NO_ACTION, outside competition window |
| 12 | costprobe-fullpath | desk-chief | test session | idle | 59.5 s | 1.15 | full ORB cycle, 0 proposals (offline synthetic fixture), guard dry-run |
| 13 | costprobe-fanout | desk-chief | test session | idle | 181.9 s | 8.42 | real P0001 SPY SELL → analyst HOLD, red-team VETO, guard dry-run VETO; found fastjudge short-side bug (fixed b0a6960) |
| 14 | costprobe-stops-lite | desk-chief-lite | test session | idle | 27.9 s | 0.43 | stops cycle incl. bootstrap + pip; still window-gated |

**Total spent: 14.35 credits of the 150 authorised.**

## Unit costs used for projection (measured, not estimated)

- Light cycle, lite template, bootstrap + pip + cycle: **0.43** (run 14).
- Full cycle on chief, no proposals: **1.15** (run 12). Used as the conservative upper bound for any in-window cycle.
- Cycle with a proposal fanned out to analyst + red team + guard: **8.42** (run 13).
- Not measurable today: a true in-window run (window opens 2026-11-17 ET), so real in-window cost may differ.

## Projection per trading day vs 225 credits/day

Original cadence: premarket 1, orb 1, monitor 12 (:00/:30 10:00–15:30), swing 1, flatten 1, postmortem 1, stops every 5 min 09:00–16:55 (96).

| scenario | stops | other cycles | fan-outs | credits/day |
|---|---|---|---|---|
| original, low (lite 0.43, chief 1.15, no proposals) | 96 × 0.43 = 41.3 | 14 lite × 0.43 + 3 chief × 1.15 = 9.5 | 0 | **50.8** |
| original, high (every cycle 1.15, orb+swing+12 monitor fan out) | 96 × 1.15 = 110.4 | 3 × 1.15 = 3.5 | 14 × 8.42 = 117.9 | **231.8 — OVER 225** |

Cut applied (keeps the R16 5-minute soft-stop poll during RTH; cron `*/5 9-15 * * 1-5` in config/calendar.yaml):
- stops 09:00–15:55 ET every 5 min → 84 runs; the 16:00–16:55 polls are dropped (flatten at 15:50 leaves nothing to poll).
- at most 6 analyst/red-team fan-outs per day; further proposals that day → HOLD and log `fanout_cap`.

| scenario | stops | other cycles | fan-outs | credits/day |
|---|---|---|---|---|
| cut, low | 84 × 0.43 = 36.1 | 14 × 0.43 + 3 × 1.15 = 9.5 | 0 | **45.6** |
| cut, high | 84 × 1.15 = 96.6 | (17 − 6 fanned out) = 11 × 1.15 = 12.7 | 6 × 8.42 = 50.5 | **159.8** |

Cut high case = 71 % of the 225/day budget. Over the 8 trading days (Nov 17–20, 23–25, 27 half day) the high case is about 1,278 credits.
The fan-out cap is enforced in `scripts/cycle.py:gate_all` (`fanout.max_per_day: 6` in config/policy.yaml): the 7th sendable real entry of the day is downgraded to HOLD with rule `fanout_cap` (tests/test_cycle_safety.py).

## H3 preclear/orb split (2026-11-17)

- New phase `preclear` 09:36 ET on veto-desk-chief (strong): the only ORB fan-out; analyst + red team review all armed intents in one cycle.
- `orb` 09:51 (moved from 09:46) moves to veto-desk-chief-lite (cheap): code checks closed bars only, no analyst/red-team call.
- Triggered precleared entries do not count toward `fanout.max_per_day`; the conditional proposals at preclear do.
- Schedule is now 18 non-stops cycles/day (premarket, preclear, orb, 12 monitor, swing, flatten, postmortem).

| scenario | stops | other cycles | fan-outs | credits/day |
|---|---|---|---|---|
| H3 cut, low | 84 × 0.43 = 36.1 | 15 lite × 0.43 + 3 chief × 1.15 = 9.9 | 0 | **46.0** |
| H3 cut, high | 84 × 1.15 = 96.6 | (18 − 6 fanned out) = 12 × 1.15 = 13.8 | 6 × 8.42 = 50.5 | **160.9** |

- H3 cut high = 72 % of 225/day; 8 trading days ≈ 1,287 credits.
- Not measured: a preclear fan-out reviewing several intents in one cycle (run 13 reviewed one proposal); H5 was blocked before its probe.

## H5 refresh attempt (2026-11-16 ET / 2026-11-17 SGT)
- Source 29906e3 uploaded: file_00vpmolkiou0wfcpmnhk, veto-src-29906e3.b64.txt, HTTP 201.
- Six custom skill version uploads returned HTTP 201; latest skill content changed independently of template source.
- Template/schedule update batch was host-blocked before execution; no re-pointing or preclear creation occurred.
- Read-only verification: all five templates source 1e95765 / v1.1 / VETO_TRADING_ENABLED=false; all seven schedule triggers manual with no upcoming runs.
- Credential-list access denied; vault scope left unchanged, no alternate-channel retry.
- Refreshed phase tests: NOT RUN; full fan-out probe: NOT RUN; source upload is not deployment validation.
- Additional measured cloud test credits: 0.00; cumulative test-run ledger remains 14.35; prompt-03 limit is 100 additional credits.
- Local credits unavailable; no zero-cost inference from absence of a local billing API.
- Desired H3 projection remains 46.04 low / 160.92 high using historical unit costs; batch preclear/recovery/sentinel costs are unmeasured.
- The six/day cap currently counts proposals in a persisted daily ledger, not a platform billing limit; stateless sessions cannot enforce a shared-day cap without state continuity.
- docs/tonight-runbook.md describes the proposed rehearsal and tested dry-run shutdown path; no schedule was enabled.

## Desk v2 fan-out projection (2026-11-17, prompt 05 D1)

Fan-out shape changed: preclear now runs chief + chart analyst + flow analyst + red team + red-team
challenger (logged only) + guard per reviewed intent. Real measurement is NOT RUN: `--verify` shows the
cloud still on source 1e95765 / v1.1 (20 field mismatches; veto-chart-analyst, veto-flow-analyst,
veto-red-team-challenger return 404 — not created; schedules preclear and flatten-halfday missing).
Projection from measured analogues only (runs/cloud/ledger.jsonl):

| component | analogue (measured) | credits |
|---|---|---|
| chief + analyst + red + guard fan-out | run 13 (one proposal, old single analyst) | 8.42 |
| second analyst (flow), same model/effort as the refusal-test analyst session | run 12 | 1.99 |
| challenger red team (gfmodel 0.1x, same prompt size; upper bound = analyst session) | run 12 bound | ≤ 1.99 |
| **projected per fan-out** | | **≈ 12.40** |

| scenario | stops | other cycles | fan-outs | credits/day |
|---|---|---|---|---|
| desk v2 low | 84 × 0.43 = 36.1 | 15 lite × 0.43 + 3 chief × 1.15 = 9.9 | 0 | **46.0** |
| desk v2 high | 84 × 1.15 = 96.6 | 12 × 1.15 = 13.8 | 6 × 12.40 = 74.4 | **184.8** |

- Projected high = 82 % of the 225/day budget → no cut to reviewed intents needed (cap stays 6/day).
- Cap is now also enforced in code at review time: `veto/preclear.py:review` refuses a new intent once
  `review_cap` (= fanout.max_per_day, stored on the preclear doc) intents have any review (tests/test_preclear.py).
- Tool separation proof in a live cloud session: NOT RUN (templates stale). Proven at payload level instead:
  each analyst's enabled MCP set equals exactly its lane slice, every other read tool hidden + always_deny
  (qca_payloads.validate + tests/test_qca_payloads.py::test_analyst_tool_lanes_are_disjoint_and_enforced).
- Additional measured cloud test credits this prompt so far: 0.00 (read-only --verify only); cumulative ledger 14.35 of 150.

## D4 challenger credits (2026-11-17)
- Challenger = veto-red-team-challenger, GLM-5.3-Flash (gfmodel, price_factor 0.1 — same factor as the
  champion DeepSeek-Flash dfmodel 0.1, cheapest capable family-distinct option in docs/qca-models.json).
- Measured challenger credits/day: NOT RUN (cloud stale at 1e95765/v1.1; challenger template 404).
- Projection (labelled, from measured analogues): ≤1.99/session × ≤6 reviewed intents/day = **≤11.94/day**,
  already inside the desk-v2 high projection 184.8/day (82% of 225). No budget cut needed.
- Logging: `python scripts/preclear.py challenge --id <ID> --output '<JSON>'` validates the same fixed
  contract and appends runs/<date>/challenger.jsonl with decision_effect:false; preclear reviews untouched
  (tests/test_tournament.py). Scoring: scripts/veto/tournament.py (postmortem hook writes state/tournament.json).
- Promotion: user-only one-line `tournament.promoted: red_team` in config/policy.yaml swaps champion/challenger
  models at payload build (families stay distinct, validate still passes); code never writes it (tested).

## T4 release final check (2026-11-17, dry-run + --verify ONLY; --apply never run)

- Dry-run rc=0 at HEAD 9ba981b: 6 skill uploads, 1 source upload, 7 templates (4 update + 3 create), 9 schedules (7 update + 2 create), all trigger_policy manual, VETO_TRADING_ENABLED false.
- --verify rc=1 (expected): cloud still on 1e95765 / policy v1.1; HEAD is v1.4.
- Mismatches (20): 4 deployed templates carry source_commit 1e95765, policy v1.1, old source file; all 7 existing schedule prompts differ from HEAD; orb re-points to the new chief template.
- Missing in cloud (5): templates veto-chart-analyst, veto-flow-analyst, veto-red-team-challenger; schedules preclear, flatten-halfday.
- Read errors (3): GET 404 on the three not-yet-created templates (expected pre-apply).
- Post-apply tests added: lesson-visibility check (sandbox sha256 of state/lessons.md vs HEAD, lite template, 1.5 budget) and one measured fan-out probe with a 60-credit ceiling that cancels the session when reached (qca_session.run abort_at).
- New unit tests: ceiling abort cancels, below-ceiling never cancels, lesson PASS/FAIL parsing, post-apply wiring; full suite 517 passed.
- Credits unchanged: 14.35 measured cumulative; this check spent 0 (read-only GETs).

## Release c0a0972 (scripts/qca_release.py --apply, 2026-11-17T04:49:40+00:00)

- BLOCKED at source_upload veto-src-c0a0972.b64.txt; no alternate route attempted; remaining ops not run.
| label | status | duration | credits | denied asks |
|---|---|---|---|---|

- Cumulative measured test credits: 14.97. All schedules manual; trading_enabled false; every always_ask confirmation denied.

## Release c0a0972 (scripts/qca_release.py --apply, 2026-11-17T04:52:13+00:00)

- BLOCKED at template_update veto-desk-chief; no alternate route attempted; remaining ops not run.
| label | status | duration | credits | denied asks |
|---|---|---|---|---|

- Cumulative measured test credits: 14.97. All schedules manual; trading_enabled false; every always_ask confirmation denied.

## Release c0a0972 (scripts/qca_release.py --apply, 2026-11-17T05:00:45+00:00)

- BLOCKED at template_update veto-desk-chief; no alternate route attempted; remaining ops not run.
| label | status | duration | credits | denied asks |
|---|---|---|---|---|

- Cumulative measured test credits: 14.97. All schedules manual; trading_enabled false; every always_ask confirmation denied.

## Release c0a0972 (scripts/qca_release.py --apply, 2026-11-17T05:13:58+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| run-premarket | completed | 34.5 s | 1.26 | 0 |
| run-preclear | completed | 53.3 s | 0.71 | 0 |
| run-orb | completed | 28.3 s | 0.96 | 0 |
| run-monitor | completed | 40.6 s | 0.44 | 0 |
| run-swing | completed | 72.1 s | 1.31 | 0 |
| run-flatten | completed | 28.6 s | 0.37 | 0 |
| run-flatten-halfday | completed | 134.7 s | 1.84 | 0 |
| run-postmortem | completed | 53.0 s | 0.6 | 0 |
| run-stops | completed | 28.3 s | 0.38 | 0 |
| release-lesson-visibility | idle | 43.3 s | 1.21 | 0 |
| release-fanout-probe | idle | 86.0 s | 2.1 | 0 |

- Cumulative measured test credits: 26.15. All schedules manual; trading_enabled false; every always_ask confirmation denied.
- Lesson visibility: PASS (sandbox sha256 vs HEAD c0a0972).

## Release 2cbd874458dd25e3 (commit 6c74540, informational; scripts/qca_release.py --apply, 2026-11-17T11:29:42+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| run-premarket | completed | 53.4 s | 1.25 | 0 |
| run-preclear | completed | 66.4 s | 0.36 | 0 |
| run-orb | completed | 47.4 s | 1.21 | 0 |
| run-monitor | completed | 41.3 s | 0.36 | 0 |
| run-swing | completed | 34.6 s | 0.44 | 0 |
| run-flatten | completed | 53.4 s | 0.67 | 0 |
| run-flatten-halfday | completed | 59.9 s | 0.72 | 0 |
| run-postmortem | completed | 54.1 s | 0.7 | 0 |
| run-stops | completed | 53.8 s | 0.75 | 0 |
| release-lesson-visibility | idle | 17.3 s | 0.98 | 0 |
| release-fanout-probe | idle | 130.5 s | 3.29 | 0 |

- Cumulative measured test credits: 42.02. All schedules manual; trading_enabled false; every always_ask confirmation denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 2cbd874458dd25e3).

## Release 03b5d81f92c6e74d (commit ca6a1af, informational; scripts/qca_release.py --apply, 2026-11-17T17:10:22+00:00)

- BLOCKED at template_update veto-desk-chief; no alternate route attempted; remaining ops not run.
| label | status | duration | credits | denied asks |
|---|---|---|---|---|

- Cumulative measured test credits: 42.02. All schedules manual; trading_enabled false; release-test always_ask confirmations denied.

## Release 084caa593dfa14f9 (commit f3c7bf0, informational; scripts/qca_release.py --apply, 2026-11-17T17:35:35+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| run-premarket | completed | 96.0 s | 1.12 | 0 |
| run-preclear | completed | 110.7 s | 0.76 | 0 |
| run-orb | failed | 306.7 s | 1.29 | 0 |
| run-monitor | completed | 85.2 s | 0.83 | 0 |
| run-swing | completed | 137.2 s | 1.67 | 0 |
| run-flatten | completed | 116.6 s | 0.99 | 0 |
| run-flatten-halfday | completed | 141.8 s | 1.08 | 0 |
| run-postmortem | completed | 168.5 s | 1.13 | 0 |
| run-stops | failed | 129.3 s | 0.56 | 0 |
| release-lesson-visibility | idle | 23.0 s | 0.43 | 0 |
| release-fanout-probe | idle | 33.5 s | 0.51 | 0 |

- Cumulative measured test credits: 52.39. All schedules manual; trading_enabled false; release-test always_ask confirmations denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 084caa593dfa14f9).

## Release 2d422976fdf0a53f (commit 534ad85, informational; scripts/qca_release.py --apply, 2026-11-17T18:33:11+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| run-premarket | completed | 91.5 s | 1.06 | 0 |
| run-preclear | completed | 135.8 s | 1.18 | 0 |
| run-orb | completed | 306.0 s | 2.38 | 0 |
| run-monitor | completed | 104.5 s | 1.16 | 0 |
| run-swing | completed | 130.0 s | 1.85 | 0 |
| run-flatten | completed | 167.1 s | 1.26 | 0 |
| run-flatten-halfday | completed | 85.3 s | 0.74 | 0 |
| run-postmortem | completed | 167.8 s | 1.25 | 0 |
| run-stops | completed | 72.6 s | 0.54 | 0 |
| release-lesson-visibility | idle | 22.5 s | 0.42 | 0 |
| release-fanout-probe | idle | 28.0 s | 0.5 | 0 |

- Cumulative measured test credits: 64.73. All schedules manual; trading_enabled false; release-test always_ask confirmations denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 2d422976fdf0a53f).

## Release 846675ca41ade3fa (commit 743bd2a, informational; scripts/qca_release.py --apply, 2026-11-17T19:07:11+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| run-premarket | completed | 141.5 s | 1.47 | 0 |
| run-preclear | completed | 110.0 s | 0.97 | 0 |
| run-orb | completed | 91.4 s | 1.05 | 0 |
| run-monitor | completed | 66.1 s | 0.62 | 0 |
| run-swing | completed | 177.4 s | 1.81 | 0 |
| run-flatten | completed | 180.6 s | 1.45 | 0 |
| run-flatten-halfday | completed | 278.6 s | 2.35 | 0 |
| run-postmortem | completed | 116.8 s | 1.11 | 0 |
| run-stops | completed | 66.2 s | 0.42 | 0 |
| release-lesson-visibility | idle | 22.7 s | 0.42 | 0 |
| release-fanout-probe | idle | 33.5 s | 0.51 | 0 |

- Cumulative measured test credits: 76.91. All schedules manual; trading_enabled false; release-test always_ask confirmations denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 846675ca41ade3fa).

## Release 40ef7faa861c3bdb (commit ea02000, informational; scripts/qca_release.py --apply, 2026-11-18T09:18:45+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| run-premarket | completed | 85.7 s | 1.89 | 0 |
| run-preclear | completed | 116.8 s | 2.19 | 0 |
| run-orb | completed | 91.3 s | 2 | 0 |
| run-monitor | completed | 252.5 s | 4.37 | 0 |
| run-swing | completed | 117.7 s | 3.1 | 0 |
| run-flatten | completed | 92.0 s | 1.98 | 0 |
| run-flatten-halfday | completed | 97.8 s | 1.69 | 0 |
| run-postmortem | completed | 161.5 s | 2.33 | 0 |
| run-stops | completed | 47.8 s | 0.75 | 0 |
| release-lesson-visibility | idle | 17.5 s | 0.97 | 0 |
| release-fanout-probe | idle | 285.6 s | 14.49 | 0 |

- Cumulative measured test credits: 152.81. All schedules manual; trading_enabled true; release-test always_ask confirmations denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 40ef7faa861c3bdb).

## Release 4cd780377ca585e7 (commit 0896416, informational; scripts/qca_release.py --apply, 2026-11-18T10:56:54+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| release-lesson-visibility | idle | 35.0 s | 1.94 | 0 |

- Cumulative measured test credits: 154.75. Only the autopilot schedule is cron (stage 2); all others manual; trading_enabled true; release-test always_ask confirmations denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 4cd780377ca585e7).

## Release 5d3c36fd01355655 (commit 2236cb4, informational; scripts/qca_release.py --apply, 2026-11-18T11:14:52+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| release-lesson-visibility | idle | 18.6 s | 0.97 | 0 |

- Cumulative measured test credits: 155.72. Only the autopilot schedule is cron (stage 2); all others manual; trading_enabled true; release-test always_ask confirmations denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 5d3c36fd01355655).

## Release 6f4e80507e281046 (commit 6cd529d, informational; scripts/qca_release.py --apply, 2026-11-19T03:28:04+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| release-lesson-visibility | idle | 22.8 s | 0.99 | 0 |

- Cumulative measured test credits: 156.71. Only the autopilot schedule is cron (stage 2); all others manual; trading_enabled true; release-test always_ask confirmations denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 6f4e80507e281046).

## Release 992e6d9e34db1a29 (commit 1b186f2, informational; scripts/qca_release.py --apply, 2026-11-19T04:26:17+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| release-lesson-visibility | idle | 17.6 s | 0.21 | 0 |

- Cumulative measured test credits: 157.92. Only the autopilot schedule is cron (stage 2); all others manual; trading_enabled true; release-test always_ask confirmations denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 992e6d9e34db1a29).

## Release 2144f2a3194b5999 (commit 9f61a6f, informational; scripts/qca_release.py --apply, 2026-11-19T07:13:08+00:00)

| label | status | duration | credits | denied asks |
|---|---|---|---|---|
| release-lesson-visibility | idle | 17.2 s | 0.98 | 0 |

- Cumulative measured test credits: 159.20. Only the autopilot schedule is cron (stage 2); all others manual; trading_enabled true; release-test always_ask confirmations denied.
- Lesson visibility: PASS (sandbox sha256 vs released state/lessons.md, content 2144f2a3194b5999).
