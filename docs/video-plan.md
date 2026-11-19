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
- Animation: line `interpolate` draw-on; title spring fade+rise; subtitle "Moomoo × Qoder AI Paper Trading Agent Challenge".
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