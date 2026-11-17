# Prompt 04 — Strategy breadth and release script (Tue 17 Nov, daytime)

Written after DAY1_REPORT.md (07:54 SGT). Plumbing passes; the open problems are a thin
strategy mix (0.38 trades/day, 1.69 tickers/week) and a cloud refresh the host blocked.

```text
You are continuing VETO. Read DAY1_REPORT.md, docs/backtest-report.md,
docs/backtest-protocol.md and the "Prompt 03" section of QUESTIONS.md first. Work
autonomously, commit and push per milestone, questions to QUESTIONS.md with your default.
One line per fact in reports.

STANDING LIMITS (unchanged): competition account read-only; trading_enabled false;
schedules manual; practice 5297175 1-share SPY/QQQ tests only and left flat; no
live/crypto/futures tools; never the Global Paper Trading Competition account; no
synthetic numbers as results; if the host blocks an action, do not retry by another
route, record it and move on.

ANSWERS TO YOUR OPEN QUESTIONS
- Sleeve C weight: use the gap-adjusted fill model as primary from now on. We have no
  resting stops, so a gap through a soft stop fills at the open; that is the realistic
  model. Result per your own sensitivity run: C = 0.5. Record this as a deliberate move
  to the more conservative assumption, made after seeing both numbers, and say so.
- ORB timing: move the orb run to 09:51 ET so the first post-range bar is closed when it
  runs. Update schedules, docs and tests.
- Baseline scale: show VETO, shadow and SPY curves in percent of their own starting
  capital on one axis, with the dollar figures in the tooltip/table.
- Deeper 5-minute history: no signup, no 1,000-call pull. Stay on yfinance.
- Three tickers: do not add forced trades. Solve it with K1 below.

K1  SLEEVE E: ETF RELATIVE-STRENGTH CORE (pre-registered, then tested once)
  Purpose: a slow, diversified core that holds at least three tickers from day one and
  can be tested on a long history. Basis: Faber (2007) tactical allocation, Antonacci
  dual momentum, Moreira & Muir volatility management.
  Write the protocol addendum and commit it BEFORE any run:
  - Universe: SPY, QQQ, IWM, XLK, XLF, XLE, XLV, XLY, XLP, XLI, XLU, XLB, XLC, XLRE, TLT,
    GLD. Daily bars from each fund's first full year.
  - Rank weekly (Friday close, trade Monday open) by 0.30·R12m + 0.30·R6m + 0.20·R3m +
    0.20·R1m total return. Hold the top 3 that are also above their own 100-day average;
    a slot whose ETF fails that test stays in cash.
  - Weight inverse to 20-day volatility; scale the sleeve to 5% annualised target
    volatility, capped at 45% of equity in total and 20% per ETF.
  - Exit a holding intramonth only if it closes below its 100-day average.
  - Costs as in the main protocol. Out-of-sample = most recent 30% of weeks, once.
  - Same mechanical weight rule as before, on weekly sleeve returns instead of trade R:
    mean > 0 and t >= 1 → 1.0; mean > 0 and t < 1 → 0.5; else 0.
  Report per year, 2008, 2020 and 2022 separately, turnover, orders per week, worst day,
  worst week, and correlation of its daily returns with sleeves A and C.
  If it passes, implement it as a live sleeve with its own `rebalance` logic inside the
  existing swing phase (no new schedule), exits covered by the exit engine, state
  recoverable from broker remarks, and tests. Competition-window specifics: first
  rebalance on the first session we are live; fully out by Wed 25 Nov 15:45 ET like C.

K2  SLEEVE A ON A WIDER UNIVERSE (pre-registered, then tested once)
  The published strategy picks high relative-volume names from a broad list; 20 leaders
  give 4 trades. Addendum committed first: universe = S&P 100 constituents plus the
  current 20 leaders, filtered by policy price and market-cap floors; everything else
  identical to live Sleeve A including top-4-by-RVOL and the 15-minute range. Run on the
  ~60 sessions available, same 70/30 split. Report trade count, expectancy, t-stat with
  trades clustered by day (one observation per day), and the long/short split.
  Apply the weight rule on the day-clustered t-stat. If the wider universe is adopted,
  update config/universe.yaml, the preclear arm limit and the data refresh budget, and
  re-measure cycle seconds.

K3  POLICY v1.3 AND THE COMBINED PICTURE
  Apply K1, K2 and the C change. Re-run the combined portfolio on the common window and,
  for C + E, on the long window: daily Sharpe, max drawdown, worst day, trades per day,
  distinct tickers per week, weeks with at least 3 tickers, versus SPY buy-and-hold.
  Rewrite the READ FIRST block of docs/backtest-report.md with the new answer to
  "how often does it trade and does it hold three tickers". Update risk-policy, PRD,
  one-pager and the cockpit to v1.3. Check R3, R8 and R9 still hold with E's exposure
  added, and that E's positions are excluded from the 15:50 intraday flatten.

K4  ONE RELEASE SCRIPT I CAN RUN MYSELF
  The host blocked your template, schedule and vault updates. Write
  scripts/qca_release.py: dry-run by default, prints the exact diff it would apply
  (source file, template re-pointing, the eight manual schedules including preclear and
  the 09:51 orb, skill versions), reads QODER_PAT from .env.local, and with --apply
  performs it, then runs one manual run per phase plus one preclear fan-out probe and
  writes the results to docs/cloud-test-runs.md. Never sets cron. Never enables trading.
  Include a --verify mode that only reads current cloud state and compares it with HEAD.
  Unit-test the payload building. Do not run --apply yourself.

K5  HALF-DAY AND SHARED-STATE SAFEGUARDS YOU FLAGGED
  You listed "shared state" and "independent Nov 27 12:45 flatten" as unresolved. Close
  them in code and tests: the flatten phase must work from broker state alone (H2 path),
  and a dedicated Nov 27 12:45 ET manual schedule entry must exist in the release script
  with its own test. State what, if anything, still depends on local files.

K6  DECK SKELETON
  submission/deck-outline.md: 10 slides, one line of content each, mapped to the four
  judging criteria, real numbers only with blanks where the competition has not produced
  them yet. No slides rendered today.

FINISH
  Re-list paper accounts as your last action. Write DAY1B_REPORT.md, at most 50 lines:
  competition account FOUND / PENDING; v1.3 weights with n and t for each sleeve; the
  trade-frequency and three-ticker answer; PASS / FAIL / NOT RUN for K1–K6; what the
  release script's --verify says; cloud credits; and the numbered list of what only I can
  do before 22:15 SGT. Then stop.
```
