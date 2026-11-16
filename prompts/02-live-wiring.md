# Prompt 02 — Live wiring, real data, rehearsal, cloud deploy (long task)

Supersedes "Prompt 02 — Deploy to QCA" in `02-to-04-followups.md`.
Before pasting: the `moomoo OpenAPI` connector must show Ready in THIS Qoder workspace
(Extensions → Connectors), and you need a second US paper account for tests.

```text
You are continuing VETO. Last night you built a tested local harness but nothing is
connected: no Moomoo tools, synthetic backtest, no order sender, incomplete exits, mock
dashboard. The competition opens tonight, Tue 17 Nov 22:30 SGT (09:30 ET). Your job now is
to turn the harness into a connected, rehearsed system and tell me GO or NO-GO.

Read first: MORNING_REPORT.md, QUESTIONS.md, WINNING_PLAN.md sections 3–4, docs/qca-notes.md.
Work autonomously; do not wait for me. Questions go to QUESTIONS.md with the default you
took. Commit and push after every milestone. Keep reports short and factual: no
disclaimers repeated, no advice to "seek review". One line per fact.

WHAT I AUTHORISE (you do not need to ask again)
- Committing and pushing skills/, skill-packages/, scripts/package_skills.py and
  tests/test_skill_packages.py. They are my own project files.
- On the PRACTICE paper account only: test orders on SPY or QQQ, 1 share each, as many as
  the tests below need, without asking for approval per order. Leave it flat at the end.
- Creating QCA resources (environment, skills, templates, manual schedules, manual test
  sessions) through the API using QODER_PAT from .env.local, up to 150 credits of cloud
  test runs in total. Read usage.total_credits from each session and keep a running total.
- pip installing into a project virtualenv; installing the official `moomoo` CLI if the
  official docs describe it.

WHAT STAYS FORBIDDEN
- Any order, modify or cancel on the competition account. It is read-only for this task.
- Setting trading_enabled: true, or creating any cron/interval schedule. Schedules stay
  `manual`.
- Live-securities, crypto or futures tools, even to read.
- Printing, committing or sending any secret.
- Inventing data. Synthetic numbers must never appear in a report as results.

N0  PREFLIGHT (10 minutes, then branch)
  List the MCP tools available in this session. If Moomoo tools (quote / sim_trade) are
  present: continue with N1. If they are absent: write "MOOMOO CONNECTOR MISSING" as the
  first line of EVENING_REPORT.md, skip N1, N4 and the broker parts of N3/N5, and do
  everything else (N2 with other data sources, N3 against a mock broker, N5 up to template
  drafts, N6, N7).

N1  CONNECT AND PROVE (do this first: the US market is open until 05:00 SGT / 16:00 ET)
  a. Replace docs/moomoo-mcp-tools.md with the REAL tool inventory: exact names, parameter
     schemas, and for each whether it is read, paper-write, or live/crypto/futures
     (the last group goes on a deny list in config/tool_permissions.yaml).
  b. List paper accounts. Pin the competition account ("Qoder AI Trading Agent Challenge",
     US, $100,000) and a different US practice account in config/policy.yaml. If there is
     no second US paper account, do the read-only parts only and say so.
  c. Read-only checks on the competition account: funds, positions, order history. Save
     the raw shapes (values redacted to types) in docs/broker-shapes.md.
  d. Practice-account smoke test, results in docs/order-smoke-test.md:
     - limit buy far below market → appears in open orders → cancel → gone
     - marketable limit buy 1 share → verify fill via history/deals → sell → flat
     - try each of stop-limit, stop-market, trailing-stop once through the MCP tool. Record
       accepted or the exact error. Set stop_orders_supported accordingly.
     - what the remark/text field supports (we use it as the idempotency key)
     - if an order call returns a permission error, record the exact message and which
       OAuth scope it names; that is a job for me, move on.
  e. Quote freshness: record what timestamp fields a snapshot returns and their lag
     against the system clock, and whether market cap is in the snapshot.

N2  REAL DATA AND AN HONEST BACKTEST
  a. Data access without burning model tokens. Evaluate, in this order, and pick the first
     that works headless: (1) the official `moomoo` CLI called from Python; (2) Moomoo MCP
     candle tools with results written straight to data/cache/ as files; (3) yfinance with
     backoff and a browser-like session; (4) Stooq CSV for daily bars only.
     Record the choice and its limits in docs/data-sources.md. The cycle scripts must be
     able to refresh the bars they need for one phase in under 60 seconds.
  b. Build the cache: 2 years of daily bars and at least 40 sessions of 5-minute bars for
     the universe (fewer symbols is fine: say which). Validate: no gaps, correct session
     boundaries in ET, split-adjusted, timestamps are bar-close.
  c. Re-run backtest/run.py on real data only. First N−20 sessions for parameter choice,
     last 20 evaluated once. Rewrite docs/backtest-report.md with real numbers, trade
     counts, and a plain statement of how weak the evidence is.
  d. Apply the weight policy without re-tuning on the test window: a sleeve with negative
     out-of-sample expectancy gets weight 0 in policy.yaml. If every sleeve is zeroed, the
     live posture becomes "core beta only when regime is FULL, plus Sleeve C at half risk"
     and you say so in the report. Bump policy to v1.1 with a changelog entry.

N3  EXECUTION AND EXITS (the gap that blocks release)
  a. scripts/veto/execution.py: an order-intent state machine
     INTENT → SUBMITTED → PARTIAL → FILLED → EXIT_PENDING → CLOSED (plus CANCELLED,
     REJECTED), persisted in state/orders.json, each intent with a unique idempotency key
     written into the broker remark field. A re-run of the same cycle must never create a
     second order for the same intent.
  b. reconcile(): broker positions + history/deals vs our ledger. Any mismatch → HOLD on
     new entries, logged with both sides. Handles the order-list Unauthorized fallback.
  c. Exits, all implemented and tested: soft stop breach, 15:50 ET intraday flatten,
     daily loss (R10) flatten, drawdown (R11), semis-flat-before-NVDA today 15:45 ET,
     swing trail / partial at +2R / max hold, Wed 25 Nov swing close-out, Fri 27 Nov
     12:45 ET full flatten, competition-end.
  d. Exit priority rule: a reducing order is never blocked by R5, R8, R10, R11, the kill
     switch or a regime change. Only R1 (account/market) and R20 can stop it. Add tests
     proving each of those rules lets an exit through.
  e. Stops only ever cover FILLED quantity. Tests for partial fills.
  f. A mock broker for tests that reproduces the shapes saved in N1c, including partial
     fills (volume × 20 rule), rejects and Unauthorized on order list.
  g. scripts/panic_flatten.py: one command that lists every open position and the exact
     closing orders, for me to run by hand if agents fail. Dry-run by default.

N4  LIVE REHEARSAL ON THE PRACTICE ACCOUNT (only while the market is open)
  Run the real loop locally against live data with the practice account and a rehearsal
  policy override: every position size forced to 1 share, everything else per policy.
  Run premarket/orb if the time allows, otherwise start at monitor: one cycle every 30
  minutes, stops every 5, then flatten at 15:50 ET and postmortem at 16:10 ET. Log to
  runs/<ET date>/rehearsal.jsonl. I want to see: at least one real entry, one real exit,
  reconciliation clean after each, the practice account flat at the close, and wall-clock
  seconds per cycle. If the market closes before N3 is ready, run the rehearsal against
  recorded bars from today instead and label it REPLAY.

N5  CLOUD DEPLOYMENT, TRADING DISABLED
  a. Through the QCA API: list environments, vaults, skills, templates. If there is no
     vault holding the Moomoo MCP OAuth, write the exact steps for me and continue with
     everything that does not need it.
  b. Upload the six custom skill zips. For the official Moomoo skills: package only
     moomoo-sim-trading, moomoo-quote, moomoo-news-search, moomoo-stock-digest and the
     capital-flow / technical / sentiment ones. If your workspace policy blocks the
     download, stop trying, and put the two commands I should run myself in the report.
  c. Create templates veto-analyst, veto-red-team, veto-guard, then veto-desk-chief as
     coordinator. Models per docs/qca-models.json: cheapest capable model for chief and
     guard, a different model family for the red team than for the analyst. Paper-write
     tools enabled only on veto-guard; the deny list from N1a applied to all four.
     Verify effective permissions by asking a non-guard template to place an order in a
     test session and confirming it is refused.
  d. Prove the sandbox: Python version, pip install of requirements, outbound access to
     the data source chosen in N2a, repo clone and push, state surviving between two
     sessions. Whatever does not persist, redesign around the git repo and document it.
  e. Create the schedules as `manual`. Trigger one manual run per phase. For each: status,
     duration, usage.total_credits, output. Put the table in docs/cloud-test-runs.md and
     project credits per trading day against the 225/day budget. If the projection is over
     budget, cut cadence or model tier and show the new projection.

N6  DASHBOARD ON REAL DATA
  Execute "Prompt 03" from prompts/02-to-04-followups.md (the 15 items in WINNING_PLAN.md
  section 7). Order of importance if time runs short: remove all fabricated numbers and
  SGX code; server-side adapter reading runs/ and state/ plus QCA fleet status;
  guardrail bar; full decision log with rule IDs; equity vs SPY vs shadow book;
  reconciliation panel. Empty states where data does not exist yet. `npm run build` must
  pass before each commit.

N7  GO / NO-GO
  Write EVENING_REPORT.md, at most 80 lines:
  - a checklist with PASS / FAIL / NOT RUN and one line of evidence each: tools
    enumerated; accounts pinned; practice round trip; stop-order answer; real backtest and
    resulting sleeve weights; idempotency test; exit-priority tests; reconciliation on
    live shapes; rehearsal (LIVE or REPLAY); cloud manual runs; non-guard order refusal;
    credits per day projection; panic script; dashboard free of mock data.
  - GO means every broker-facing item is PASS. Otherwise NO-GO with the shortest list of
    what is missing.
  - If GO: the exact five-minute sequence for me to go live tonight at stage 1 (I approve
    every order), half size: which config lines change, which schedules get which cron,
    and how to stop everything.
  - If NO-GO: the plan for running tonight in read-only shadow mode (real signals, real
    gate, no orders) so we collect a full session of evidence and go live Wednesday.
  - Credits used: cloud total measured, local "not measurable" if that is still true.
  Then stop.
```
