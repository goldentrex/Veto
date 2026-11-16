# VETO — Adversarial AI Trading Desk & Risk Cockpit

**Moomoo × Qoder AI Trading Agent Challenge entry.**
*An autonomous paper-trading desk where specialist agents pitch trades, a Red Team tries to kill
them, and a deterministic risk gate has the final word.*

> **US-listed stocks & ETFs only. Paper trading only. Trading window Tue 17 – Fri 27 Nov 2026
> (26 Nov closed, 27 Nov half-day 13:00 ET). Submission deadline Mon 30 Nov 2026, 23:59 SGT.**
> See [DISCLAIMER.md](DISCLAIMER.md). No live trading, crypto or futures — ever.

---

## Design principle: code computes, LLMs judge

Every indicator, position size and rule check is **deterministic Python**. LLM agents only
*judge* (regime posture, thesis quality, adversarial review) and may **veto or downsize — never
upsize**. Only the **Guard** role may execute; draft QCA templates hide paper order tools on other
roles, but actual MCP names/permissions still require verification before deployment. The risk gate
fail-closes: missing
evidence, an unpinned account, or a stale quote ⇒ **HOLD/VETO**, never an automatic order.

## The four sleeves (from published work, not curve-fitted)

| Sleeve | Idea | Source |
| :-- | :-- | :-- |
| **A — ORB** | Opening-range breakout on high-RVOL stocks "in play" | Zarattini/Barbon/Aziz (2024) |
| **B — Index momentum** | QQQ/SPY intraday momentum noise-band | intraday momentum literature |
| **C — Swing** | Trend-ranked pullbacks (slope × R²) | Minervini / Kell / O'Neil; Clenow ranking |
| **D — Event drift** | Post-earnings drift (e.g. NVDA day after) | PEAD literature |

Mostly intraday, **flat by close**. Regime postures FULL / CAUTIOUS / DEFENSE / LOCKDOWN scale risk
1.0 / 0.5 / 0.25 / 0. A **shadow book** (unfiltered proposals) and **SPY buy-and-hold** functions
support signed attribution when complete verified marks exist. No live attribution is established
and no "capital saved" claim is made.

## Risk gate R1–R20

`scripts/risk_gate.py` is a pure function `proposal + account_state + policy → verdict JSON`
listing every rule ID with its value and limit; verdict APPROVE / DOWNSIZE / VETO; exit code 0
only when an order may be sent. Rules cover account pinning & US-only (R1), eligibility (R2),
position/notional caps (R3), ≥3 tickers (R4), order/position counts (R5/R6), per-trade risk &
portfolio heat (R7/R8), gross exposure (R9), daily-loss & drawdown circuit breakers (R10/R11),
loser streak (R12), session/time gates (R13/R14), quote freshness (R15), stops (R16), no
averaging-down/re-entry (R17), leveraged ETF limits (R18), edge-vs-cost (R19), submitted≠filled
(R20). Full if-then spec: [docs/risk-policy.v1.md](docs/risk-policy.v1.md).

**Resting stop orders are NOT supported** by Moomoo sim trading (market + limit only — confirmed
from the official CLI reference). R16 stops are therefore **soft stops** persisted in
`state/stops.json` and polled every 5 minutes by the `stops` phase.

## Repository layout (matches organisers' slide 28)

```
agents/        QCA Forward Mode system prompts: desk-chief, analyst, red-team, guard + schedules.md
config/        policy.yaml (R1–R20 thresholds, v1), universe.yaml, calendar.yaml
scripts/       risk_gate.py, cycle.py, fastjudge.py
scripts/veto/  data, indicators, regime, sleeves, sizing, calendar, ledger, shadow
backtest/      sleeves A/B/C on yfinance (60d 5-min, 2y daily), frozen 40/20 train/test split
skills/        custom SKILL.md folders (regime-radar, signal-engine, red-team, risk-gate, order-guard, post-mortem)
skill-packages/ one ZIP per skill (QCA upload format)
docs/          PRD, risk-policy.v1, competition-rules, moomoo-mcp-tools, qca-notes, backtest-report, runbook, setups
runs/          append-only JSONL decision ledger per date (incl. NO_ACTION/SKIP/HOLD/VETO)
state/         account snapshot, stops.json, regime state
tests/         pytest: risk gate R1–R20, indicators, calendar edge cases, sizing
submission/    final deck + runnable package artefacts
src/           Next.js risk cockpit UI (mock data until prompt 03 wires it to runs/ + state/)
```

## Running locally

Requires **Python 3.11** with `pandas numpy pyyaml pytest yfinance` (minimal deps).

```bash
# risk gate self-check + pinned account / policy version
python3.11 scripts/risk_gate.py --print-config

# all tests (must pass)
python3.11 -m pytest tests/ -q

# one cycle phase against an account-state snapshot (prints compact JSON, sends NO orders)
python3.11 scripts/cycle.py --phase orb --account-state state/account.json

# backtest sleeves A/B/C and write docs/backtest-report.md
python3.11 backtest/run.py
```

The cockpit UI (separate, Node): `npm install && npm run dev` → http://localhost:3000.
**The UI currently shows placeholder/mock data**; wiring it to the real ledger is prompt 03.

## Status & honest limitations

This repo was built autonomously overnight (Day 0, Mon 16 Nov 2026) **without live Moomoo/QCA
connectors**. QCA/Jev keys were subsequently supplied, but cloud deployment remains blocked;
M8 official downloads and custom-package publication were denied by workspace policy. Custom
packages exist locally and may be absent from a remote clone. No orders were placed, accounts are
`PENDING_DISCOVERY`, the order smoke test and model bake-off were not run live, and backtest
numbers are only reported from real data where available (otherwise clearly labelled). See
[QUESTIONS.md](QUESTIONS.md), [PROGRESS.md](PROGRESS.md) and the morning report for exact manual
steps (connector OAuth, skill uploads, template creation) and remaining risks.

## Key documents

- [WINNING_PLAN.md](WINNING_PLAN.md) — the strategy spec.
- [docs/competition-rules.md](docs/competition-rules.md) — verbatim handbook rules + flagged differences.
- [docs/moomoo-mcp-tools.md](docs/moomoo-mcp-tools.md) — tool/CLI map, schemas, stop-order finding.
- [docs/qca-notes.md](docs/qca-notes.md) — confirmed QCA API schemas.
- [docs/PRD.md](docs/PRD.md) · [docs/runbook.md](docs/runbook.md) — product spec & clean-clone rerun.