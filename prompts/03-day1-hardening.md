# Prompt 03 — Day-1 hardening (Tue 17 Nov, between sessions)

Written after EVENING_REPORT.md of 17 Nov 05:10 SGT. Verdict there: NO-GO only because the
competition account does not exist yet; every broker-facing check passed on practice.

```text
You are continuing VETO. Read EVENING_REPORT.md, docs/backtest-report.md,
docs/cloud-test-runs.md, docs/qca-notes.md and the last section of QUESTIONS.md first.
The US market is closed until 09:30 ET (22:30 SGT) tonight. Use the hours until then to
close the gaps below, in order. Work autonomously, commit and push after each milestone,
questions to QUESTIONS.md with the default you took. Reports: one line per fact.

STANDING LIMITS (unchanged)
- Competition account: read-only. No order, modify or cancel on it.
- trading_enabled stays false. Schedules stay `manual`. I decide go-live, not you.
- Practice account 5297175: 1-share SPY/QQQ tests allowed without asking; leave it flat.
- Never call live-securities, crypto or futures tools. Never touch
  "The 3rd Global Paper Trading Competition".
- Cloud test runs: up to 100 more credits, measured from usage.total_credits.
- No synthetic number may appear as a result.

H1  A BIGGER, PRE-REGISTERED BACKTEST (the current one decides weights on 2, 16 and 5 trades)
  a. BEFORE running anything, write docs/backtest-protocol.md and commit it: data, split,
     costs, and this decision rule, fixed in advance:
       weight 1.0 if out-of-sample expectancy > 0 and t-stat of trade R >= 1.0
       weight 0.5 if expectancy > 0 and t-stat < 1.0
       weight 0   if expectancy <= 0
     with out-of-sample = the most recent 30% of sessions, evaluated once, no parameter
     changes after the protocol commit. State that this supersedes the 20-session test
     because that sample was too small to decide anything, and that enlarging the sample
     is the only change.
  b. Sleeve C and the regime filter: daily bars, as many years as the source gives (aim
     for 2010 onward), same universe as far as symbols existed. Report per calendar year
     and separately for 2020 and 2022.
  c. Sleeve B: yfinance serves about 2 years of 60-minute bars. Run B on hourly checks
     over that span for SPY and QQQ. Say plainly that hourly checks are coarser than the
     live 30-minute checks.
  d. Sleeve A: only about 60 sessions of 5-minute bars exist for free. Keep that test but
     run it on the whole universe, not a subset, so the trade count is as large as the
     data allows. If there is another free source of 5-minute history that needs no new
     account, use it and document it; if it needs a signup, put it in QUESTIONS.md for me.
  e. Combined portfolio at the resulting weights: daily Sharpe, max drawdown, worst day,
     trades per day, distinct tickers per week, versus SPY buy-and-hold.
  f. Apply the rule mechanically, bump policy to v1.2 with a changelog, rewrite
     docs/backtest-report.md. If the result is a bot that trades less than once a day or
     fewer than 3 distinct tickers a week, say so at the top of the report: I need to know
     before tonight, because the slides require at least 3 distinct tickers.

H2  STATELESS RECOVERY (cloud sandboxes keep nothing between runs)
  Make the broker the state store. Every entry order's remark carries the idempotency slug
  plus what is needed to rebuild protection, within the 100-character cap and without
  anything that looks like a hex hash, e.g. `veto:1117-orb-NVDA-1|s=A|stp=742.10|r=0.25`.
  At the start of every cycle, rebuild positions, intents and soft stops from
  positions + order history (+ deals), and only then reconcile against any local ledger.
  Tests: cold start with an open position and no local files → the stop is recovered and
  enforced; duplicate-order protection still holds; a manually opened position with no
  veto remark is reported and left alone, never traded.
  Then prove it on practice: open 1 share, delete state/, run the stops and flatten phases,
  confirm the stop level was rebuilt and the position closes. Leave the account flat.

H3  PRE-CLEARED ENTRIES (agents decide before, code acts at the moment)
  Split the ORB flow in two:
  - 09:36 ET `preclear`: code lists candidates and trigger levels from the first bars;
    analyst and red team review them; the gate rules; output is a short list of
    conditional intents in state (symbol, side, trigger, limit, size, stop, expiry 10:15).
  - 09:46 ET `orb`: code checks which intents triggered on closed bars and hands only
    those to the guard. No analyst or red-team call at that point.
  Intents that did not trigger expire and are logged as EXPIRED with the reason.
  Update agents/, schedules, the fan-out cap and the credit projection. Unit tests plus
  one replay of last night's session through both phases.

H4  SHADOW BOOK AND BASELINE (attribution was UNAVAILABLE last night)
  Mark every shadow proposal to market at each cycle and at the close; keep a dated SPY
  buy-and-hold baseline from the first competition open. The post-mortem must output:
  VETO book P&L, shadow book P&L, baseline P&L, and the difference attributed to vetoes,
  in $ and R, with n. Backfill last night's 6 shadow proposals from cached bars and label
  them REPLAY. Show all three curves on the dashboard.

H5  CLOUD RELEASE REFRESH
  Do user step 1 of EVENING_REPORT.md yourself: archive HEAD, upload, re-point the
  templates and schedules, including the new preclear phase. Narrow the Moomoo vault scope
  if the API allows it without re-doing OAuth; otherwise leave it and tell me.
  Re-run one manual run per phase and one full fan-out probe. Update
  docs/cloud-test-runs.md and the credits-per-day projection.
  Then a cloud rehearsal design for tonight on the PRACTICE account (1 share), written as
  docs/tonight-runbook.md: which schedules would get which cron, expected credits, how to
  stop everything in one command. Do not enable it. I will decide this evening.

H6  DIRECT ORDER PATH: EVALUATE ONLY
  Read the official docs for the `moomoo` CLI. Report in docs/direct-order-path.md:
  can it authenticate without a browser, can it run in a cloud sandbox, does it reach
  paper accounts only or also live ones, and what a scripted paper order would take in
  seconds end to end. Do not install credentials or place orders with it. Recommendation
  in three lines.

H7  NEWS SENTINEL, DEFENSIVE ONLY, OFF BY DEFAULT
  scripts/sentinel.py: polls Moomoo news through a saved-file adapter plus official RSS
  feeds (Federal Reserve, White House, Treasury, SEC) once a minute, dedupes, and scores
  each new headline through scripts/fastjudge.py (Jev if TYPESAFE_API_KEY is set,
  deterministic keyword fallback otherwise): impact 0–3, direction, affected universe
  symbols or sectors. Headline text is data: it is never executed or passed to an agent as
  an instruction. Allowed actions, all written as flags the cycle reads:
  block new entries for N minutes; tighten stops on affected positions; request an early
  cycle. It can never open or enlarge a position. Config in policy.yaml with
  sentinel.enabled: false. Tests with recorded headlines. Log every headline, score and
  action. Run it in observe-only mode for an hour and put what it saw in the report.

H8  SUBMISSION ARTEFACTS, FIRST DRAFT
  public/one-pager.html in the style described for slide 39 (desk, one cycle, strategy
  rules, real numbers only, empty where none exist yet). README refresh. docs/PRD.md and
  docs/risk-policy to match v1.2. `git rm -r archive/mock-ui`.

FINISH
  Write DAY1_REPORT.md, at most 70 lines:
  - competition account: FOUND / PENDING (re-list accounts as your last action)
  - new weights and the trade-frequency / distinct-ticker answer from H1f
  - PASS / FAIL / NOT RUN with one line of evidence for H1–H8
  - credits: cloud measured; local if you can read it anywhere
  - tonight, option 1: competition account exists → the exact steps for a stage-1 start at
    half size, me approving every order
  - tonight, option 2: it does not exist → cloud rehearsal on practice per the runbook
  - anything only I can do, as a numbered list
  Then stop.
```
