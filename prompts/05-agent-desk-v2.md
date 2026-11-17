# Prompt 05 — Agent desk v2: split analysts, scorecards, lessons, challenger, risk-on tier

To run after prompt 04 (DAY1B_REPORT.md) has finished. Touches agents/, config/policy.yaml
and scripts/, so it must not run in parallel with prompt 04 in the same checkout.

```text
You are continuing VETO. Read DAY1B_REPORT.md, agents/*.md, docs/cloud-test-runs.md and
config/policy.yaml first. Work autonomously, commit and push per milestone, questions to
QUESTIONS.md with your default. One line per fact in reports.

STANDING LIMITS (unchanged): competition account read-only; trading_enabled false;
schedules manual; practice 5297175 1-share SPY/QQQ tests only and left flat; no
live/crypto/futures tools; never the Global Paper Trading Competition account; no
synthetic numbers as results; if the host blocks an action, record it and move on.
Cloud test runs: up to 60 credits, measured.

D1  SPLIT THE ANALYST INTO TWO AGENTS WITH DIFFERENT INFORMATION
  Agents that read the same data mostly agree. Give them disjoint inputs instead of
  different personalities.
  - veto-chart-analyst: sees only price, volume, levels, indicators and the regime
    output. No news, no sentiment, no flow tools.
  - veto-flow-analyst: sees only news, announcements, capital flow, sentiment and the
    earnings/event calendar. No candles beyond the last price.
  Each returns the same fixed JSON: score 0–3, direction agreement (agree / disagree /
  no view), three dated evidence items, one invalidation condition, confidence 0–1.
  They never see each other's output. The red team (different model family) sees both
  outputs plus the proposal and returns KEEP / KILL with evidence, as today.
  Combination is code, not a vote and not an LLM: in scripts/veto/committee.py,
    proceed to the gate only if chart score >= 2 AND flow score >= 1 AND neither says
    "disagree" AND red team is KEEP; flow score 0 with "no view" downsizes by half
    instead of blocking; any missing or malformed output means HOLD.
  Thresholds live in policy.yaml. Enforce the tool separation with the template tool
  permissions, and prove it in a test session (each analyst asked for the other's data
  must fail). Unit tests for every branch of the combination rule.
  Update agents/, the coordinator roster, qca payloads, the release script, the preclear
  fan-out, the fan-out cap and the credits-per-day projection (measure one real fan-out).
  If the projection goes over 225/day, cut the number of reviewed intents, not the split.

D2  SCORECARDS (who was right, measured)
  scripts/veto/scorecard.py, fed by the decision ledger, the shadow book and fills:
  - chart analyst and flow analyst: realised R of proposals by score bucket; rank
    correlation between score and outcome; Brier score of confidence vs "trade was
    profitable"
  - red team: P&L of killed ideas in the shadow book (kills that saved money vs kills
    that cost money), and of kept ideas
  - gate: same split per rule ID
  - guard: slippage vs decision price, time to fill, rejects
  Always print n next to every number, and "insufficient data" below n = 10.
  Add a Scorecards panel to the cockpit. Backfill from every REPLAY and rehearsal record
  that exists, labelled as such.

D3  LESSONS CARRIED FORWARD (the only learning these agents can do)
  The postmortem phase writes state/lessons.md: at most 10 dated one-line lessons, each
  tied to a ledger record, newest first, older ones dropped or merged. Rules: a lesson
  may tighten behaviour or add a check; it may never raise size, loosen a limit or
  remove a rule (those go to me as a proposed policy change). Each agent template reads
  the lessons relevant to its role at the start of a session. Because sandboxes keep
  nothing, persist lessons through the release path or the broker-independent store you
  chose in H2/K5, and say which. Test: a lesson written today is visible to tomorrow's
  session in the cloud.
  Do NOT add any text to agent prompts about rewards, punishment, being replaced or
  competing with other agents. Agents are told their role, their output contract and the
  lessons, nothing else.

D4  CHAMPION / CHALLENGER (replacement on data, not on threats)
  For the chart analyst, flow analyst and red team roles, allow one challenger template
  on a different model. The challenger receives the same inputs, its output is logged
  and scored, and it has no effect on any decision. scripts/veto/tournament.py compares
  champion and challenger per role on the scorecard metrics and prints a recommendation
  with n and a plain statement of whether the difference could be noise. Promotion is a
  one-line config change that only I make. Start with one challenger only (red team),
  chosen from docs/qca-models.json for low cost, and measure its credits per day; keep
  the total under budget.

D5  TRACK-RECORD WEIGHTING, OFF BY DEFAULT
  In committee.py, an optional mode where the thresholds for an analyst tighten when its
  scorecard shows no relation between score and outcome (rank correlation <= 0 with
  n >= 20). It can only make approval harder. policy: committee.adaptive: false. Tests.

D6  RISK TIERS AS A SWITCH I CONTROL
  policy.yaml gets risk_tier: conservative | risk_on, default conservative.
    conservative: A 0.25% per trade, C 0.5%, heat 3%, daily halt −1.0%, flatten −1.5%
    risk_on:      A 0.5%,  C 1.0%, heat 6%, daily halt −1.5%, flatten −2.0%
  Sleeve E, single-symbol, gross-exposure, drawdown (R11) and order-count limits do not
  change with the tier. Add "earn the size" stepping inside either tier: start at 0.5×
  the tier's risk; step to 1.0× after two consecutive profitable sessions; step back to
  0.5× after any losing session; R12 losing-streak halving still applies on top.
  The step state is rebuilt from the ledger/broker, not from local files only.
  Re-run the combined backtest at both tiers and report daily Sharpe, max drawdown,
  worst day and worst week for each, on real data, so I can see what risk_on costs.
  Show the active tier and step on the cockpit guardrail bar. Tests for every transition.
  Do not switch the tier yourself.

D7  WIRE-UP CHECK
  One replay of a full session through the new committee with both analysts, red team,
  challenger logging, scorecard update and lessons write. One cloud fan-out probe on the
  refreshed templates if the release has been applied; otherwise say NOT RUN and why.
  All tests green, cockpit build passes, PRD / risk-policy / one-pager updated.

FINISH
  Re-list paper accounts as your last action. Write DESK2_REPORT.md, at most 50 lines:
  competition account FOUND / PENDING; PASS / FAIL / NOT RUN for D1–D7 with one line of
  evidence; measured credits per fan-out and per day; the two-tier backtest table; what
  the release script must apply for the cloud to match; what only I can do. Then stop.
```
