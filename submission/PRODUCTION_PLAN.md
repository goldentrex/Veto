# VETO — Submission Production Plan (master)

> Current Nov 30 refresh supersedes historical status and metering below. Deck/report use `submission/metrics.json`; the rebuilt 90-second demo uses eleven diagram-first light-theme chapters, a four-second opening and a new original 128 BPM D-major score. Credit evidence is 1,003.59, a deduplicated lower bound. `scripts/submission_refresh.py` refreshes local artifacts; no upload or cloud activation. Full suite: 894 passed in 26.69s; focused bundle suite: 133 passed in 1.79s.
> Deadline: **Nov 30 2026, 23:59 SGT**. Trading window ended **Nov 27 13:00 ET / 18:00 UTC / Nov 28 02:00 SGT**.
> Rule that governs everything: **no fabricated numbers and no synthetic finality.** The last sealed broker observation is Nov 25, before the close, so the package state is `closed_window_unverified`. `--final` still requires genuine post-close sealed broker evidence.

---

## 1. Deliverables & rubric mapping

| Deliverable | File(s) | Rubric coverage | Status |
|---|---|---|---|
| Explanation video 90 s, 1080p30 H.264 | `video/out/explanation.mp4` (+ stills) | Qoder/Cloud 30%, strategy/risk 30%, return 25%, reuse/docs 15% | Faster diagram-first light-theme cut with a 4-second opening and original 128 BPM D-major score; 2,700 frames, 1920×1080, H.264/AAC; all 90 encoded seconds reviewed |
| Deck, 10 slides | `submission/veto-submission-deck.pptx` per `submission/deck-outline.md` | Same mapping, slide-by-slide | Final 10-slide PPTX saved, reopened and geometry-audited; broken Keynote PDF excluded |
| Write-up | `docs/submission-writeup.md` | 1:1 rubric sections | Generated from current closed-window metrics and final test evidence |
| Evidence pack | sealed broker data, fills, equity history, cloud runs/usage, SPY bars, tests | Supports every claim | Refreshed offline; manifest current; broker seal unchanged |
| Runnable package | repo + `skill-packages/*.zip` + `submission/veto-submission-draft.zip` | Reuse/docs 15% | Rebuilt with the final 90-second video and upbeat score: credential scan clean, runtime policy disabled/unpinned; isolated verification passed with 133 safe tests |

## 2. What the submission shows

1. **Mechanism legible at a glance** — one trade traveling Universe → Regime → Sleeves → R1–R20 funnel → Committee (veto/downsize only) → Order → Exits → Postmortem. The gate funnel is the money shot.
2. **Real data, drawn natively** — observed equity, account isolation, loss comparison, credits and evidence gaps are redrawn from the packaged JSON; no scaled cockpit text or other-account imagery.
3. **Qoder Cloud orchestration** — agent roster with disjoint inputs, cron phases, content-hashed release path, measured cost (766 schedule runs, 94 metered sessions, 1,003.59 measured credits).
4. **Discipline / honesty** — pre-registered addenda K1–K4 committed before results; sleeve B disabled (negative OOS), F rejected (0 OOS trades). The submission states what worked, what failed, and why.
5. **Risk-adjusted result with caveat** — last sealed equity/return/max-DD vs SPY, live sample size stated, short-window variance acknowledged. The three-ticker requirement is explicitly reported as not met; no trade was manufactured to conceal it.

## 3. Finalization schedule (SGT)

| When | Work | Output |
|---|---|---|
| **Nov 27 after 18:00 UTC** | Read-only export after the half-day close; capture completed Nov 27 SPY bar and closed-window status without starting a cloud agent | `closed_window_unverified` metrics unless genuine post-close broker evidence appears |
| **Nov 28** | Re-render write-up; update deck slide 8 and operational-failure note; save PPTX; refresh video data, stills and final MP4 | Final candidate media |
| **Nov 29** | Rebuild ZIP, run isolated verification, inspect every artifact against metrics, record hashes | Submission-ready package |
| **Nov 30** | Buffer day; submit well before 23:59 SGT | Submitted |

## 4. Build commands

```bash
python3.11 scripts/submission_export.py
python3.11 scripts/submission_render.py
cd video && npm run snapshot && npm run stills && npm run render
cd ..
python3.11 scripts/submission_pack.py
python3.11 scripts/submission_verify.py
```

The data layer reads real files only. A single `provisional` flag and explicit `submission_status` gate not-yet-final numbers behind visible labels. Missing daily closes remain unavailable. Re-render and review the deck/media after refreshing; the date alone never makes a final submission.

## 5. Integrity gates

- [x] Every number in video/deck/write-up traces to a repo file (broker seal, fills, ledger, scorecard, backtest JSON, SPY bars).
- [x] Mechanism matches `docs/video-plan.md` §5 exactly (weights A .5 / B 0 / C .5 / D 1 / E 1 / F 0; R1–R20; flat 15:50; half-day close 13:00 ET).
- [x] No yellow/amber anywhere; cool blue/slate; English captions; sound-off friendly.
- [x] “What worked / failed / why” present (B, F, day-1 reconcile hold fix 8f7f59a, operational failures).
- [x] Competition account only: 5830147; practice/shadow numbers never mixed into results.
- [x] Final commit hash + policy v1.6 + deployed content hash recorded in write-up.
- [x] Deck slide 8 and video results beat use the sealed broker results, not backtest figures.
- [x] Two-ticker limitation is visible in deck, video, write-up and metrics.
- [x] `closed_window_unverified` is disclosed; no `final_verified` claim without a post-close broker seal.
- [x] Isolated package verifies hashes, disabled policy, evidence consistency and safe tests.

## 6. Asset generation

- **Visuals:** code-first Remotion (React/TS) — curves/bars re-drawn natively from JSON; screenshots only for dense tables.
- **Music:** original locally synthesized 128 BPM D-major electronic score (Python stdlib → stereo 48 kHz WAV), royalty-free by construction; 90 seconds / 48 bars with bright pluck arpeggios, bass, pad, four-on-the-floor kick, clap/hats and a lead hook; no samples. `video/assets/audio/drive.wav`; `--no-audio` variant kept.
- **Captions:** burned-in English open captions with a blue rule; no boxes and no VO for v1.
- **Deck:** editable PPTX from the same metrics and observed-equity chart.
- **Fonts:** Inter + JetBrains Mono (open license), bundled locally.
