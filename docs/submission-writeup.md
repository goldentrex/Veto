# VETO — Qoder AI Paper Trading Agent Challenge: Submission Write-up

> SKELETON — fill the `[FILL]` placeholders with final numbers by **Nov 30 23:59 SGT**.
> Structure is aligned 1:1 to the handbook judging rubric so a judge can score each section directly.
> Companion assets: presentation deck (`[FILL deck link]`), demo video (`docs/video-plan.md` → `out/demo.mp4`),
> runnable package (this repo), decision log (`runs/cloud/ledger.jsonl`), fills (`[FILL fills export]`).

**Title:** VETO — a defensible multi-agent paper-trading desk for the Moomoo × Qoder AI Paper Trading Agent Challenge
**Account:** competition `5830147` (pinned; "Qoder … Challenge"), $100,000 start, US paper, no leverage.
**Window:** Nov 17–27 2026 (Nov 26 closed; Nov 27 half-day, flat 12:45 ET). **Submission:** Nov 30 23:59 SGT.
**Repo / commit:** `[FILL final commit]` · **Policy:** v1.6 · **Deployed content hash:** `[FILL]`.

---

## 0. Executive summary (≤200 words)
`[FILL: one paragraph — what VETO is, the final equity / risk-adjusted result, and the single most important
design choice (pre-registered, gate-bounded, regime-aware multi-agent desk). Never promise returns; state the
result honestly with its sample-size caveat.]`

| Metric | Value |
|---|---|
| Final equity | `[FILL]` |
| Net return % | `[FILL]` |
| Risk-adjusted (Sharpe / return ÷ max-DD) | `[FILL]` |
| Max drawdown % | `[FILL]` |
| SPY buy-and-hold benchmark (same window) | `[FILL]` |
| Live trades / win rate | `[FILL]` |
| Gate vetoes / downsizes | `[FILL]` |
| Qoder credits spent | `[FILL]` |

---

## 1. Strategy & risk design — 30%
*Rubric: clear thesis and edge, invalidation conditions, robust risk controls (position limits, drawdown responses, kill switches).*

### 1.1 Thesis
`[FILL: plain-thesis — combine a few positively-expectant, uncorrelated sleeves under a hard risk gate and a
market-regime switch; participation is earned, not forced.]`

### 1.2 Sleeves (the edge sources)
| Sleeve | Setup | Horizon | Weight | Evidence |
|---|---|---|---|---|
| A | Opening-range breakout, RVOL≥1.2, top-4 of 172 large-caps | intraday, flat 15:50 ET | 0.5 | K2/K3 addenda |
| C | Daily swing in uptrends (EMA trend + ATR stop) | 2–5 days, flat by Nov 25 | 0.5 | protocol OOS |
| D | Event-driven (e.g., NVDA post-earnings drift) | event | 1.0 | not backtestable |
| E | ETF relative-strength core, weekly rebalance | weekly | 1.0 | K1 addendum |
| B | Index intraday momentum | intraday | **0.0** | negative OOS → disabled |
| F | VWAP mean reversion (researched) | intraday | **0.0** | K4: zero OOS trades → rejected |

### 1.3 Invalidation conditions (when we stand down)
- Regime radar: FULL → CAUTIOUS → DEFENSE → LOCKDOWN (breadth, QQQ vs EMA20, VIX).
- **Circuit breakers (kill switches), always armed even in v1.6 FULL overlay:** R10 daily-loss flatten, VIX>30, VIX day-change ≥25%, missing-data fail-closed.
- Per-sleeve invalidation: A no first-bar trigger; C trend break / EMA10 exit / max-hold; E SMA100 trend fail → cash.

### 1.4 Risk controls (position limits, drawdown response)
- Per-order gates **R1–R20** (account identity, price/mkt-cap floors, freshness, concurrency, notional caps, risk-per-trade, time gates, no re-entry after stop, etc.). `[FILL: cite the gate table from docs/risk-policy.v1.md]`
- Sizing: fixed-fractional risk-per-trade × regime multiplier; notional cap per name; sleeve weight scales qty.
- Concurrency: top_n=4, max_concurrent=4. Committee may **veto/downsize only, never upsize**.
- Drawdown response: regime de-risking + daily-loss flatten + peak-equity tracking.
- Competition constraints honored: no leverage, $1/$500M floors, flat-by-close intraday, swing flat Nov 25, half-day flat Nov 27, final-day after-hours excluded.

### 1.5 The discipline that makes it defensible
- **Pre-registration:** every parameter change committed in an addendum (K1–K4) *before* its single backtest run; weight set by a fixed rule (exp>0 & t≥1 → 1.0; exp>0 & t<1 → 0.5; else 0). No post-hoc tuning.
- **Honest negative results:** B disabled (negative OOS); **F rejected** (zero OOS trades) and documented rather than tuned into existence. `[FILL: link K4]`

---

## 2. Qoder & Qoder Cloud Agent usage — 30%
*Rubric: multi-agent orchestration and automation, dashboards, reports, reusable skills.*

### 2.1 Multi-agent desk (disjoint inputs, code combination)
`[FILL: describe the roster and why inputs are disjoint — desk-chief (coordinator), veto-chart-analyst (price/structure),
veto-flow-analyst (volume/flow), veto-red-team + challenger (counterfactual veto), veto-guard (order safety),
veto-post-mortem (scorecards/lessons). Combination rule in scripts/veto/committee.py.]`

### 2.2 Automation (Qoder Cloud)
- Autopilot cron `*/5 9–16 * * 1-5 America/New_York`, reuse-session; phases premarket/preclear/orb/monitor/swing/flatten/postmortem/stops.
- Stage-2 release path (`scripts/qca_release.py`): content-hashed source + skill uploads, template/schedule updates, cron activation, session archive.
- Local live-feed poller (`scripts/poll_broker.py`, launchd) seals broker snapshots for the cockpit — no extra broker calls, no credits.

### 2.3 Dashboards & reports
- Cockpit (`:3100`, Next.js): equity/P&L curves (live vs SPY baseline vs shadow vs agent-veto counterfactual), positions book, attribution, **scorecards** (per-role mean R / win rate, gate-by-rule flags), cloud usage (credits by model/phase), exceptions.
- Postmortem scorecards + lessons rebuilt from the ledger each session.

### 2.4 Reusable skills
`[FILL: list the packaged skills (veto-signal-engine, veto-risk-gate, veto-order-guard, veto-regime-radar, veto-post-mortem, veto-red-team-checklist) and that they are versioned zips with runtime snapshots.]`

### 2.5 Cost discipline
Credits by model tier (cheap/cheapest for high-frequency phases, strong for judgment). `[FILL: total credits, credits/day, model bakeoff reference docs/model-bakeoff.md]`.

---

## 3. Risk-adjusted return — 25%
*Rubric: trading performance evaluated relative to the risks taken.*

### 3.1 Final result
`[FILL: final equity, net return %, Sharpe, max drawdown, return÷DD. State the live sample size and that short-window results are variance-dominated.]`

### 3.2 Benchmark & counterfactuals
- vs SPY buy-and-hold same notional/window: `[FILL]`.
- Shadow book (unfiltered proposals) and agent-veto counterfactual (what the gate removed): `[FILL — show the gate added value or honestly note where it did not]`.

### 3.3 Attribution by sleeve
`[FILL: per-sleeve live P&L / R contribution from the cockpit attribution panel.]`

### 3.4 What worked, what failed, and why (required demo narrative)
- Worked: `[FILL]`.
- Failed: `[FILL — e.g., B negative OOS; F zero OOS; CAUTIOUS suppressed C early; any gate HOLDs from reference-data gaps and the fix]`.
- Why: `[FILL — root causes, not excuses]`.

---

## 4. Reusability & documentation — 15%
*Rubric: reference-ready templates, reusable skills/scripts, presentation slides or report.*
- Runnable package: this repo (`scripts/cycle.py --phase …`, `scripts/qca_release.py`, backtest harnesses).
- Pre-registered addenda K1–K4; `docs/backtest-protocol.md`; `docs/risk-policy.v1.md`; `docs/runbook.md`.
- Reusable skill zips + payload templates (`agents/payloads/`).
- This write-up + deck + demo video.
`[FILL: links/paths]`

---

## 5. Appendices (evidence pointers)
- Decision log: `runs/cloud/ledger.jsonl` · Fills: `[FILL export]` · Scorecards: `[FILL]`.
- Backtest evidence: `backtest/protocol_results.json`, `a_wide_results.json`, `sleeve_e_results.json`, `sleeve_f_results.json`.
- Gate audit: `docs/risk-policy.v1.md`, scorecard gate-by-rule.
- Reproducibility: `[FILL exact commands to re-run a session and the backtests]`.

## 6. Demo video
`[FILL: link out/demo.mp4]` — produced per `docs/video-plan.md` (code-first Remotion; real cockpit panels + animated mechanism).