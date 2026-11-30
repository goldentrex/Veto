# VETO Challenge Demo Video — Production Plan (code-first)

> PLAN ONLY. We implement this with code later (Remotion / React + TypeScript) so the video is clean,
> reproducible, version-controlled, and **data-driven from real ledger/scorecard JSON — no fabricated numbers**.
> Goal: a genuinely excellent animated explainer that shows the challenge cockpit panels AND makes the
> actual mechanism understandable at a glance. Aligned to the judging rubric.

---

## 1. Goals & principles
- **Show, don't tell:** animate the real pipeline (universe → regime → sleeves → risk gates → committee → order → exits → postmortem) with a single "trade" traveling through it.
- **Real panels:** feature the actual cockpit (`:3100`) — equity curves vs SPY/shadow/agent-veto, scorecards, gate-by-rule, attribution, cloud usage.
- **Rubric coverage:** every scene maps to a scoring criterion (Strategy/risk 30%, Qoder/Cloud 30%, Risk-adjusted return 25%, Reuse/docs 15%).
- **Integrity story:** include the pre-registration discipline and the honest rejection of sleeve F ("what failed and why" — required by the handbook).
- **Clean code:** modular scenes + reusable animated primitives + a typed data layer; one command renders the MP4 and deck stills.
- **Honest results:** final equity/return are pulled from real data; until the window closes, scenes use clearly-labeled placeholders, never invented performance.

## 2. Format & specs
- Duration: **~120 s** (tight, cinematic). Optional 60 s cutdown for social.
- Resolution: **1920×1080, 30 fps**, H.264 MP4 (`out/demo.mp4`). Optional 4K (3840×2160) master.
- Aspect: 16:9 primary; optional 9:16 vertical cutdown (reuse scenes, reflow layout).
- Still export: key frames as PNG for the presentation deck (`npx remotion still`).
- Captions: burned-in lower-thirds (accessible, sound-off friendly).

## 3. Visual language (theme tokens)
Dark, neutral, technical — consistent with the cockpit. **No yellow/amber anywhere.**
- Background: `slate-950` (#020617) → subtle radial `slate-900` (#0f172a); faint 1px grid `slate-800` at 6% opacity.
- Panels/cards: `slate-900` fill, `slate-700` hairline border, 3px radius (matches cockpit `rounded-[3px]`).
- Primary accent: **cool blue** `blue-400` (#60a5fa) / `blue-500` (#3b82f6); secondary `slate-300` (#cbd5e1).
- Semantic P&L only: gain `emerald-400` (#34d399), loss `rose-400` (#fb7185). Never amber.
- Regime colors (cool ramp): FULL `blue-400`, CAUTIOUS `slate-300`, DEFENSE `slate-400`, LOCKDOWN `slate-500` + a blue "kill" pulse (not red/amber alarm).
- Type: **Inter** (UI/headings), **JetBrains Mono** (numbers, `tabular-nums`). Headings 600, data 500.
- Motion: Remotion `spring` (damping 14–18) for entrances; `interpolate` + `Easing.out(cubic)` for transitions; staggered reveals (60–90 ms); animated number counters; flow "particles" along edges; gentle parallax on panel groups. No bounce/exaggeration.
- Iconography: thin-line (1.5px) lucide-style SVG, monochrome blue/slate.

## 4. Narrative arc / shot list
Total ~120 s. Each scene: time, visual, animation, data source, on-screen text / VO, rubric tag.

**S0 · Cold open (0:00–0:08) — hook**
- Visual: dark grid; a single equity line draws itself; title resolves: "VETO — a defensible AI trading desk".
- Animation: line `interpolate` draw-on; title spring fade+rise; subtitle "Moomoo x Qoder AI Paper Trading Agent Challenge".
- Text: "Not reckless. Defensible." Rubric: framing.

**S1 · The desk (0:08–0:22) — multi-agent orchestration [Qoder/Cloud 30%]**
- Visual: node graph of the agent roster around a central coordinator: desk-chief → chart-analyst, flow-analyst, red-team(+challenger), guard, post-mortem. Edge labels show disjoint inputs (price/structure vs volume/flow vs counterfactual).
- Animation: nodes spring in staggered; edges draw; a "review" pulse routes chief→analysts→committee→guard.
- Data: roster from `agents/*.md` / `scripts/veto/committee.py`.
- VO: "Six specialized agents on Qoder Cloud. Disjoint inputs, code-combined. Judgment may only veto or downsize — never upsize."

**S2 · The pipeline (0:22–0:52) — CORE mechanism explainer [Strategy/risk 30%]**
- Visual: left→right flow lanes: **Universe → Regime radar → Sleeves → Risk gates R1–R20 → Committee → Order → Exits → Postmortem**. A glowing blue "trade" particle enters and travels the lanes.
- Animation beats:
  1. Universe: counter ticks to "172 large-caps + leaders + ETFs"; dots cluster.
  2. Regime: a 4-state machine (FULL/CAUTIOUS/DEFENSE/LOCKDOWN) lights FULL; side callout "circuit breakers always armed: daily-loss · VIX>30 · VIX spike · data-gap". Show the v1.6 FULL overlay badge.
  3. Sleeves: four cards A/C/D/E fan in with weights (0.5/0.5/1/1); B and F shown greyed "0 — disabled by evidence".
  4. **Gate funnel:** proposals enter as N dots; each gate rule (R1…R20) strips some; counter falls N→…→approved; a few dots turn to "HOLD/VETO" and exit sideways. This is the money shot — make the funnel legible.
  5. Committee: a stamp "VETO / DOWNSIZE only" presses; one trade downsized (qty counter shrinks).
  6. Order: a limit ticket fills; position appears.
  7. Exits: stop line + target; clock to "flat 15:50 ET"; particle exits.
  8. Postmortem: a scorecard tile flips in.
- Data: gate counts from scorecard `gate.by_rule`; universe counts from `config/universe.yaml`.
- VO: "Every idea earns its size. The regime sets posture; twenty risk gates and a committee bound it; intraday names never hold overnight."

**S3 · The discipline (0:52–1:06) — pre-registration & honest failure [Strategy/risk 30%]**
- Visual: timeline of addenda K1→K2→K3→K4 as committed cards ("committed BEFORE results"); a weight-rule formula animates (exp>0 & t≥1 → 1.0 …). Then a "Sleeve F" card stamps **REJECTED — 0 OOS trades** in cool blue (not a red alarm).
- Animation: cards slide along a git-commit line; formula types on; F card flips to rejected with a one-line reason.
- Data: `docs/protocol-addendum-K*.md`, `backtest/sleeve_f_results.json`.
- VO: "We pre-register every change before seeing numbers. When a sleeve had no out-of-sample edge, we disabled it — we didn't tune it into existence."

**S4 · The cockpit (1:06–1:30) — real panels [Qoder/Cloud 30% + Return 25%]**
- Visual: animated montage of actual cockpit panels (captured, then motion-graphics overlays):
  - **Curves:** live equity vs SPY baseline vs shadow vs agent-veto counterfactual (legend draws on).
  - **Scorecards:** per-role mean R / win rate; **gate-by-rule** flags table.
  - **Attribution:** per-sleeve P&L bars grow.
  - **Cloud usage:** credits by model tier / phase counters.
  - KPI strip: equity, risk tier, risk/trade, flatten countdown.
- Animation: panel-by-panel reveal with callout labels; numbers count up from real data; curve draw-on.
- Data: cockpit JSON (`src/lib/cockpit.ts` shape), `state/account.json`, scorecards, ledger.
- VO: "One cockpit: performance against the market and against our own counterfactuals, every gate flag, and exactly what the cloud agents cost."

**S5 · Risk controls (1:30–1:42) — kill switches [Strategy/risk 30%]**
- Visual: the four circuit breakers as switches; a simulated VIX spike flips one → posture snaps to LOCKDOWN → "exits only" → positions flatten. Position-limit and notional-cap meters animate.
- Animation: switch flip (blue pulse), posture badge transitions, flat countdown.
- VO: "Position limits, drawdown de-risking, and hard kill switches. Even in our risk-on competition mode, the breakers stay armed."

**S6 · Results & honesty (1:42–1:54) — [Return 25%]**
- Visual: final equity counter + return % + Sharpe + max-DD cards; a small "live sample: N sessions" caveat chip; "what worked / what failed / why" three-line summary.
- Data: real final ledger/scorecard (placeholder until window closes, clearly labeled).
- VO: "[FILL final result]. Modest, risk-adjusted, and honest about a short sample."

**S7 · Reuse & close (1:54–2:00) — [Reuse/docs 15%]**
- Visual: skill zips + scripts + addenda fan into a "runnable package" box; repo path; QR/link to repo + deck. Final title card "VETO · Qoder Challenge".
- VO: "A runnable, documented package — skills, scripts, and pre-registered evidence. Built on Qoder."

## 5. Core explainer accuracy (must match the real system)
- Universe: 20 leaders + 11 ETFs + 172 orb_wide + 16 etf_rs + ANT probation (gate re-checks $1/$500M per order).
- Regime inputs: QQQ vs EMA10/20, breadth %, VIX; postures FULL/CAUTIOUS/DEFENSE/LOCKDOWN; v1.6 `force_posture: FULL` overlay with breakers intact.
- Sleeves & weights: A 0.5, B 0, C 0.5, D 1, E 1, F 0.
- Gates R1–R20; committee veto/downsize only; top_n=4, max_concurrent=4.
- Phases (ET): premarket 09:15, preclear 09:36, orb 09:51, monitor :00/:30, swing 15:30, flatten 15:50, postmortem 16:10, stops */5.
- Exits: intraday flat 15:50; swing flat Nov 25 15:45; half-day Nov 27 flat 12:45.
- Postmortem: scorecards + lessons + shadow + agent-veto counterfactual.

## 6. Cockpit capture plan
- Run cockpit at `:3100` (this repo). Capture panels with Playwright (`browser-use` MCP or a script) at 2× device scale for crisp 1080p/4K.
- Capture both **static screenshots** (for panel montages) and **DOM/SVG** where we want to re-animate curves natively in Remotion.
- Prefer re-drawing curves/bars in Remotion from the JSON (cleaner animation) over raw screenshots; use screenshots for dense tables (scorecards, gate-by-rule) with animated callout overlays.
- Asset dir: `video/assets/panels/` (PNG) + `video/assets/data/` (JSON snapshots).

## 7. Data layer (typed, real)
- `video/src/data/load.ts`: read `state/account.json`, `runs/cloud/ledger.jsonl`, scorecard JSON, `backtest/*_results.json`, `config/universe.yaml`, cloud usage.
- Derive: equity curve, net return %, Sharpe, max-DD, per-sleeve attribution, gate funnel counts, credits by model/phase, universe counts.
- A `placeholder` flag gates any not-yet-final number behind a visible "provisional" chip — never silently fabricate.

## 8. Tech stack & project structure
**Remotion** (React + TS) — matches the cockpit's React stack, lets us reuse panel components and animate natively.
```
video/
  package.json            # remotion, @remotion/cli, react, zod, lucide-react
  remotion.config.ts
  tsconfig.json
  src/
    index.ts              # registerRoot
    Root.tsx              # <Composition id="SubmissionDemo" .../> + cutdowns
    theme.ts              # colors, fonts, spacing, motion presets (no amber)
    data/                 # load.ts, schema.ts (zod), selectors.ts
    components/           # FlowNode, FlowEdge, Funnel, Counter, CurveChart, BarMeter,
                          # PanelFrame, RegimeBadge, GateStamp, Switch, LowerThird, GridBg
    scenes/               # S0_Hook … S7_Close (one file each, durationInFrames prop)
    sequences/            # transitions.ts (crossfade/slide presets)
  assets/panels/  assets/data/  assets/audio/
  scripts/capture-panels.ts   # Playwright capture
  out/                    # demo.mp4, stills/, demo-vertical.mp4
```
- Each scene is a pure component driven by `useCurrentFrame()` + data props → trivially testable and reorderable.
- Reusable primitives keep it clean and consistent; theme centralizes the no-amber rule.

## 9. Audio
- **Primary: text-driven** (burned-in captions + kinetic type) so it works sound-off; optional VO.
- VO script: the per-scene lines above (≈180 words, calm, confident). Record or TTS later.
- Music: subtle ambient electronic, low volume, ducked under VO; licensed/royalty-free. `assets/audio/`.
- Provide a `--no-audio` render variant.

## 10. Render & export pipeline
```
cd video && npm install
npm run capture                 # Playwright -> assets/panels + data snapshots
npx remotion render src/index.ts SubmissionDemo out/demo.mp4 --codec h264 --crf 18
npx remotion render src/index.ts SubmissionDemo out/demo-4k.mp4 --scale 2
npx remotion render src/index.ts DemoVertical out/demo-vertical.mp4   # 9:16 cutdown
npx remotion still src/index.ts SubmissionDemo out/stills/s4-cockpit.png --frame 2100
```
- Deck stills exported from key frames; GIF previews via ffmpeg for quick review.

## 11. Build order (clean milestones)
1. Scaffold Remotion + `theme.ts` + data schema/loaders (real JSON).
2. Primitives: GridBg, Counter, FlowNode/Edge, Funnel, CurveChart, PanelFrame, RegimeBadge, LowerThird.
3. S2 pipeline first (the hardest, highest-value scene) → review.
4. S1 desk, S3 discipline, S5 risk (diagram scenes).
5. Capture panels → S4 cockpit montage.
6. S0 hook, S6 results (real numbers), S7 close.
7. Assemble Root with timing/transitions; captions; audio.
8. Render 1080p → review → iterate → 4K + vertical + deck stills.

## 12. Quality bar / checklist
- [ ] Mechanism matches the real system (§5) — no invented gates/sleeves.
- [ ] All numbers from real data; provisionals clearly labeled; honest results.
- [ ] No yellow/amber; cool blue/slate palette; readable at 1080p.
- [ ] Smooth 30 fps; legible funnel; one clear "trade" journey.
- [ ] Rubric coverage: desk/orchestration, strategy/risk, risk-adjusted return, reuse/docs.
- [ ] "What worked / failed / why" included (F rejection).
- [ ] One-command render; version-controlled; deck stills exported.

## 13. Locked decisions (confirmed by user)
- **Duration:** ~120 s main video (full arc). Optional 60 s cutdown later if needed.
- **Audio:** text-driven (burned-in English captions + kinetic type) with subtle ducked music; **no voiceover** for v1. A VO track slot may be added later if desired.
- **Captions:** English only.
- **Resolution:** 1920×1080 30 fps H.264 primary; 4K master and 9:16 vertical are optional extras (not required for submission).
- Build approach: code-first Remotion, implemented in a later pass per the §11 milestones.
## 14. Addendum — Nov 20 (user-directed restyle)
- Deck and submission video now use the **cockpit light palette**: canvas `#f5f6f8`, white cards, rule `#d9dde3`, ink `#0f172a`, blue `#1d4ed8`; emerald `#047857` / red `#dc2626` only for P&L semantics. Minimal copy; generated flat illustrations (`submission/assets/`, mirrored to `video/assets/img/`) plus a live cockpit capture carry the explanation.
- Submission cut: composition `SubmissionDemo` = 10 light beats × 12 s → `out/explanation.mp4`. The earlier dark mechanism walkthrough is kept as composition `MechanismDark` → `out/mechanism-dark.mp4` (`npm run render:dark`).
- §13 locked decisions unchanged: ~120 s, 1920×1080@30 H.264, burned-in English captions + synthesized ambient music (measured mean −28.5 dB), no voiceover.
- Data layer: `backtest.json` now carries `combined` (common / OOS / long-window vs SPY) read from `backtest/combined_v13_results.json`; the SPY bars render from it, not hardcoded values.

## 15. Plan v2 — Nov 20 (user-directed: "animated things… show more our cockpit")

Goal: replace the illustration-slideshow feel with (a) **real moving cockpit footage**, (b) **native motion graphics** for concepts, (c) a **real-data session replay**. All §13 locks hold: 120 s, 1920×1080@30 H.264, English captions + ambient music, no VO, light palette. v1 render archived as `out/explanation-v1.mp4`.

### 15.1 Capture pipeline (new)
- Add `playwright` devDependency in `video/` + chromium (`npx playwright install chromium`). If the host blocks the download: one-line report + stop; fallback is a browser-use screenshot timelapse (lower quality) — never synthetic footage.
- `video/scripts/record-cockpit.mjs`: chromium viewport 1600×900, `recordVideo` 1600×900, `document.body.style.zoom = 1.25` (CSS 1280×720 → max-w-7xl full-bleed), `nextjs-portal` dev indicator hidden via injected CSS (recording page only), wait for `h1` + fonts. Five separate shots (one context each → clean segments), **main page + playbook only — the Practice tab is rehearsal and is never filmed**:
  1. `tour` — load `/`, slow scroll through `#account → #equity → #guardrails → #desk → #spend → #policy`, 3 s pause per anchor (26.8 s final).
  2. `guardrails` — dwell on the risk cage, pointer sweep over the meters (15.4 s).
  3. `equity` — `#equity` panel, pointer sweep across the curve so the real hover tooltip tracks (19.5 s).
  4. `spend` — `#spend` panel dwell + pointer moves (12.3 s).
  5. `playbook` — `/playbook` scroll tour (28.1 s).
- Measured tour dwells (1 fps contact sheets, source seconds): account 4.5–7.5, equity 7.6–11.4, guardrails 11.6–13.8, desk 13.9–16.5, spend 16.6–19.4, policy 20.6–22.6, return-top 23+. B1 windows six callouts to those dwells (`TOUR_FROM=4.2`, `TOUR_RATE=1.35`); chips sit in the y178 band above panel titles, left column except desk/policy where the right grid is empty.
- ffmpeg transcode webm → `video/assets/footage/*.mp4` (h264 crf 18, muted). Footage is the REAL live cockpit as of record date; every footage beat carries the `PROVISIONAL · WINDOW OPEN` chip until Nov 27 close, then re-record (task #7).

### 15.2 Motion language (new primitives in `src/light/`)
- `TransitionSeries` + `@remotion/transitions` (version-matched to remotion 4.0.545): 12-frame crossfades/wipes between beats instead of hard cuts.
- Persistent chrome: dark banner + caption card (existing) **plus** a bottom progress rail with 10 ticks and mono beat index that advances per beat.
- `Footage` component: `OffthreadVideo` in a bordered white card, slow scale 1→1.06 drift, `playbackRate` ramps to fit raw clips into beats, optional crop-zoom to a panel region.
- `Callout`: mono label + leader line that draws on (strokeDashoffset) and points at a region of the footage; used to name panels while the camera moves.
- `DrawPath`: frame-driven SVG path reveal for the equity curve and funnel connectors.
- Kinetic type: existing `Num` counters + type-on for the commit hash and command line.

### 15.3 Beat map v2 (variable lengths, Σ = 3600 frames)
| # | Beat | Frames | Content | Source |
|---|------|--------|---------|--------|
| B0 | Hook | 240 (8 s) | "Code computes. LLMs can only veto." kinetic type; funnel seeds | native |
| B1 | Cockpit cold open | 420 (14 s) | `tour` footage, callouts: account / equity / guardrails / desk / spend / policy; "the real cockpit, account 5830147" | footage |
| B2 | Mechanism | 360 (12 s) | animated funnel: candidate tokens flow gates, most filtered, one LLM VETO stamp; 8 templates → 3/16; 71% hold-3 | native |
| B3 | Frozen policy | 300 (10 s) | `734d4e3` type-on; sleeve weights animate into meter bars (B/F struck at 0); `playbook` footage inset | native + footage |
| B4 | Session replay | 480 (16 s) | native table styled as the real decision-log: actual Nov 17 records (3 HOLD + 1 VETO) appear with real ET timestamps; gate-flag chips; `guardrails` footage inset + live order/halt meters | footage + real data |
| B5 | Breakers | 360 (12 s) | animated equity dip → −2% flatten trips (red flash) → positions flatten; caps 60/200, heat 6%, DD ladder | native |
| B6 | Evidence vs SPY | 420 (14 s) | grid sweep + bars draw from `combined` snapshot; OOS +0.622% vs −4.287%, Sharpe 1.005; DD −7.88% vs −33.7% | native, real data |
| B7 | Live equity | 360 (12 s) | `equity` footage + native overlay drawing the 85 observed broker points; $100,000 flat, 0 fills / 0 orders; PROVISIONAL chip | footage + real data |
| B8 | Cost & rehearsal | 300 (10 s) | 466.01-credit lower bound: 157.93 deduplicated ledger + 308.08 additional scheduled; 377 schedule runs incl. development; +$1.08 plumbing-only; cockpit panel is a local subset | native + footage |
| B9 | Close | 360 (12 s) | kit illustration → command line type-on → "Run it yourself."; repo / account / window footer | native |

### 15.4 Integrity rules (unchanged, enforced in v2)
- Footage = real live cockpit only; no practice/shadow frames mixed into competition beats; PROVISIONAL chip on every live-data beat until close.
- Replay table renders only records present in `cockpit.json` `decisions` (270 real records available); timestamps/actions/reasons verbatim.
- Equity overlay uses `equity_history.json` (85 observed points) verbatim; flat line is shown as flat, not dramatized.
- Breaker animation is a labeled **mechanism illustration** ("how the breaker works"), not a claim it fired live.
- All numbers still flow from `video/assets/data/*.json` via `load.ts`; nothing hardcoded.

### 15.5 Build steps
1. Install deps; write + run `record-cockpit.mjs`; transcode; visually verify one frame per segment.
2. Add primitives (Transitions chrome, rail, Footage, Callout, DrawPath); archive v1 render.
3. Rebuild `Explanation.tsx` to the §15.3 map (variable-length Series/TransitionSeries).
4. Render → ffprobe + volumedetect + visual frame review (≥1 frame/beat); update `stills.mjs` frame numbers; re-emit stills.
5. Update write-up / PRODUCTION_PLAN references; §13/§14 stay as history.
6. Task #7 (Nov 28–30): re-record footage after close, flip PROVISIONAL, final numbers, final render, submit by Nov 30 23:59 SGT.

## 16. Final evidence addendum — Nov 28

This addendum supersedes the provisional figures in §15.3 and §15.4:

- Evidence state is `closed_window_unverified`: the trading window closed Nov 27 at 13:00 ET, but the latest sealed broker observation is Nov 25 at 19:10:25 UTC. The package does not claim a post-close broker verification.
- B7 uses `submission/assets/observed-equity.png`, generated from 374 observed broker polls. It shows equity $99,921.375, return −0.0786%, observed-poll maximum drawdown −0.0959%, four filled orders, two closed round trips, and two distinct tickers (BMY, TEAM). The three-ticker requirement is explicitly not met.
- SPY is marked through the Nov 27 close at −1.315%; the +1.2364 percentage-point difference is labeled indicative because the Veto and SPY evidence timestamps differ.
- B8 uses the deduplicated 1,003.59-credit measured lower bound: 157.93 ledger credits plus 845.66 additional scheduled-session credits across 766 schedule runs. The cockpit footage remains a local-ledger subset and is labeled accordingly.
- Main-page footage (`tour`, `guardrails`, `equity`, `spend`) was re-recorded from the real cockpit on `:3100`; Practice and the separate `:3000` project are excluded. The `/playbook` route returned a server error during the final capture, so B3 retains the earlier real playbook recording and labels it as a historical playbook. Live-data beats carry `WINDOW CLOSED · POST-CLOSE UNVERIFIED` rather than the historical window-open chip.

## 17. Rebuilt submission cut — Nov 28

The previous cut was replaced because it tried to explain too many dense panels at once. The new `SubmissionDemo` keeps the same 120-second, 1920×1080, 30 fps, H.264/AAC specification but uses ten plain-language chapters:

1. VETO in one sentence: AI proposes, code decides, the guard trades.
2. A cropped real competition-equity capture with account 5830147 and 374 observed polls; no practice or other-account content is shown.
3. The four-stage order path: fresh data → 20 risk gates → AI review → guard order.
4. The active policy limits: −1.5% halt, −2% flatten, 40% competition single-name cap, 6% portfolio heat.
5. What worked and what failed, including 184 failed schedule runs, four fills and the unmet three-ticker requirement.
6. The real $99,921.38 last sealed equity, −0.0786% return, BMY/TEAM only and `closed_window_unverified` status.
7. SPY context with the indicative-only comparison warning.
8. The 1,003.59-credit measured lower bound and its two sources.
9. The evidence timeline explaining why no post-close verification or Sharpe is claimed.
10. Reusable source, logs, hashes, 894 full-suite tests and 133 isolated bundle tests.

The music was replaced as well. `scripts/make_music.py` now synthesizes an original 112 BPM electronic pulse with plucks, bass, soft kick/snare/hats and pads, using only the Python standard library and no samples. It writes a 120-second stereo WAV to `video/assets/audio/pulse.wav`; the old ambient pad remains only for the separate dark mechanism composition. The new score is mixed at a lower level in Remotion.

Final MP4 validation on Nov 28 confirmed 120.000 seconds, 3,600 frames, 1920×1080 at 30 fps, H.264/yuv420p video and 48 kHz stereo AAC audio. The encoded soundtrack measured −24.5 dB mean and −6.5 dB maximum, with no clipping or unexpected silence. Ten settled frames were extracted from the encoded MP4 and reviewed for account isolation, legibility, evidence wording and layout.

## 18. Diagram-first readability rebuild — Nov 29

The repeated boxed-card layout was replaced at the user's direction. `src/light/Explanation.tsx` now gives each chapter one dominant visual on an open light canvas, with a faint blue radial glow/grid, short headlines and open captions. There is no generic `Card` component and no boxed lower-third. The cockpit light palette remains unchanged; no yellow/amber is used.

The final chapter visuals are:

1. A 20-spoke radial guard diagram with three inline facts.
2. A tightly cropped real Challenge-only equity capture; the Practice account and the next cockpit section are excluded.
3. A four-stage order pipeline: fresh data → 20 risk gates → AI review → guard order.
4. A daily-loss threshold rail plus 40% single-name and 6% portfolio-heat gauges.
5. Oversized worked/failed facts: 374 polls, 20 gates, 0 open positions versus 184 failed runs, 4 fills and 2/3 tickers.
6. A native observed-equity chart drawn from real polls; gaps are split rather than interpolated.
7. Proportional Veto/SPY loss bars and explicit differing end dates.
8. A measured-credit stacked bar and schedule-run donut.
9. An evidence-gap timeline with the missing post-close broker seal called out.
10. A source → decision log → broker seal → hash inspection path with 894 full-suite and 133 isolated-bundle tests.

The soundtrack was replaced again to make the cut brighter and more upbeat. `scripts/make_music.py` synthesizes an original 128 BPM D-major score, exactly 64 bars / 120 seconds, using pluck arpeggios, bass, pads, four-on-the-floor kick, clap, hats and a lead hook. It uses only the Python standard library and no samples, writing `video/assets/audio/drive.wav` (48 kHz stereo PCM). `SubmissionDemo` mixes it at 0.62 with head/tail fades. The earlier ambient track remains only for `MechanismDark`.

Final encoded-master checks on Nov 29 confirmed 120.000 seconds, 3,600 frames, 1920×1080 at 30 fps, H.264 High/yuv420p and AAC LC/48 kHz/stereo. File size is 9,933,176 bytes. Encoded audio measured −23.0 dB mean and −6.1 dB maximum, with no clipping or unexpected silence. SHA-256: `bbec096b3f8284072f7e1c6d374e480ec3a3f15d754306414714a4791db23689`. Ten settled encoded frames and representative transition frames were reviewed; the final cockpit frame was rechecked after removing the residual next-section heading. Full-suite validation passed 894 tests in 24.404s and focused bundle validation passed 133 tests in 1.70s.

## 19. Encoded-layout correction — Nov 30

The encoded-video audit found that the ten-second opening was too slow and that the scaled cockpit crop and supporting labels were too small. The opening is now six seconds. The cropped cockpit frame was replaced by a native account-isolation and observed-equity diagram for competition account 5830147, so no other-account or Practice content can enter the shot.

Titles, subtitles, captions, node labels, chart ticks, gauges, statistics and commands were enlarged; supporting copy and captions were shortened; right-side gauges moved inward; chart gaps remain split rather than interpolated. The 3,600-frame total is unchanged, with the extra opening time reassigned to the account, results and evidence chapters.

The corrected encoded master was reviewed at one frame per second across all 120 seconds plus ten settled chapter frames. No clipped text, out-of-frame content or unreadable data labels remain. Technical validation confirms 120.000 seconds, 3,600 frames, 1920×1080 at 30 fps, H.264 High/yuv420p and AAC LC/48 kHz/stereo. File size is 9,260,128 bytes; encoded audio measures −23.0 dB mean and −6.1 dB maximum with no clipping or unexpected silence. SHA-256: `da7e518b99af0da35b52f78d285a3efda136443e73d4b13281252236425f3877`. Type-check passed; the full suite passed 894 tests in 26.28s and the focused bundle suite passed 133 tests in 1.75s.

## 20. Faster 90-second recut — Nov 30

The competition rules require a demo but do not mandate a two-minute runtime. The final cut is therefore 90 seconds / 2,700 frames at 1920×1080 and 30 fps, with eleven chapters and eight-frame crossfades:

1. 00:00–00:04 — four-second hook: AI proposes, code decides, the guard trades.
2. 00:04–00:12 — competition account 5830147 and the native observed-equity diagram.
3. 00:12–00:21 — fresh data → 20 risk gates → AI review → guard order.
4. 00:21–00:32 — Qoder Cloud orchestration: desk chief, chart + flow, different-model red team and sole-writer guard; five-minute autopilot, six content-hashed skills and read-only cockpit/logs.
5. 00:32–00:40 — daily-loss rails and position caps.
6. 00:40–00:51 — strong controls versus weak outcome, including four fills and the unmet three-ticker requirement.
7. 00:51–01:00 — the real $99,921.38 last sealed result and `closed_window_unverified` status.
8. 01:00–01:06 — SPY context with the indicative-only warning.
9. 01:06–01:12 — the 1,003.59-credit measured lower bound and schedule-run status.
10. 01:12–01:21 — why the result stayed weak: too few entries, operational drag, no proven edge and the missing post-close seal.
11. 01:21–01:30 — source, logs, broker seals, hashes and local inspection commands.

`scripts/make_music.py` defaults to 90 seconds and accepts a `DUR` override; the final asset is 48 bars of the original 128 BPM D-major score at 48 kHz stereo. The soundtrack uses plucks, bass, pads, kick, clap and hats, with no external samples. `SubmissionDemo` keeps the 0.62 mix and head/tail fades.

The final encoded master is 7,740,824 bytes. FFprobe reports 90.005 seconds because of AAC encoder padding; the video composition is exactly 2,700 frames / 90.000 seconds. Streams are H.264 High/yuv420p at 1920×1080, 30 fps and AAC LC at 48 kHz stereo. Encoded audio measures −23.2 dB mean and −6.1 dB maximum, with no clipping or unexpected silence. SHA-256: `760faa61ac17fb8a6dd72e75d7d388b46d63ce190c07eced5e5658b2a2fc39a5`.

All 90 encoded seconds were reviewed through one-second audit frames and eight contact sheets. Eleven settled source stills were re-rendered at the actual chapter boundaries and reviewed for account isolation, legibility, evidence wording, clipping and transition ghosting. No yellow/amber accents, other-account content, Practice content or synthetic finality are present. Type-check passed; the full suite passed 894 tests in 26.69s and the focused bundle suite passed 133 tests in 1.79s.
