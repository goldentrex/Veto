# Follow-up prompts

## Prompt 02 — Deploy to QCA (Tue daytime, model: Ultimate for the review, then Efficient)

```text
Read MORNING_REPORT.md, docs/qca-notes.md and agents/. Using the QCA plugin:
1. Review scripts/risk_gate.py and agents/veto-guard.md line by line for anything that
   could send an order outside policy. List findings before changing anything.
2. Create Forward Mode templates veto-desk-chief, veto-analyst, veto-red-team, veto-guard
   from agents/*.md with the models in WINNING_PLAN.md section 5. Attach the moomoo-mcp
   vault, the uploaded skills and the GitHub repo. Set order tools to always_deny on every
   template except veto-guard. Configure veto-desk-chief as coordinator with the other
   three in its roster. Show me the proposed config before applying.
3. Run one manual session per phase with TRADING_ENABLED=false and show me the outputs,
   duration and credits per run.
4. Create the schedules from agents/schedules.md in state PAUSED. Do not unpause.
5. Estimate credits per trading day from step 3 and compare with the 225/day budget.
Stage-1 autonomy: every order requires my explicit approval in the channel.
```

## Prompt 03 — Dashboard to real data (model: Qwen4-Max)

```text
Read WINNING_PLAN.md section 7. Convert the Next.js cockpit from mock data to real data:
- src/app/api/cockpit/route.ts becomes the server-side adapter: ledger and state from
  runs/ and state/, fleet status from the QCA API using QODER_PAT from .env.local (never
  sent to the client).
- Remove every fabricated number, the SGX/SGD code paths and the hard-coded equity curve.
  Where real data does not exist yet, show an empty state, not a placeholder value.
- Add: guardrail bar, agent fleet monitor, full decision log with rule IDs, equity vs SPY
  vs shadow book, friction panel, reconciliation panel, "data as of" stamps, paper-only
  badge, /playbook route, public/one-pager.html.
- Move the chaos injector and pitch form to /sandbox.
Work through the 15 items in order, commit after each, run `npm run build` before each commit.
```

## Prompt 04 — Nightly review (after each close, model: Efficient, escalate to Ultimate only if a rule changes)

```text
Read today's runs/<date>/*.jsonl and the QCA session logs. Produce docs/journal/<date>.md:
P&L in $ and R, expectancy, fees and slippage, every VETO and what the shadow book says it
would have done, every error or missed cycle, credits used vs budget.
Then propose AT MOST ONE policy change, with the evidence, as a diff to config/policy.yaml
and a new docs/risk-policy.vN.md. Do not apply it: show it to me. Never loosen R10 or R11.
```
