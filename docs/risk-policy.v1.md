# VETO risk policy v1.3 — executable if/then contract

Source of truth: config/policy.yaml and scripts/risk_gate.py. Official rule quotations live in
competition-rules.md; this file describes implemented internal checks, not invented exchange rules.
Units are percentages of equity unless stated. Every verdict includes all R1-R20 values and limits.

## Verdict precedence and authorization
If any rule VETOs, return VETO; otherwise HOLD, then SKIP also roll up to VETO with the respective
dominant_action. Otherwise apply the smallest binding DOWNSIZE quantity; never exceed original_qty.
If no whole share fits, VETO. Entry may_send requires an eligible verdict, the pinned account and
trading_enabled=true (or the explicitly practice-only rehearsal overlay). Human consent is separate.
Reducing exits bind only R1/R20; other failed rules are advisory, and trading_enabled=false does not
block exits. It is an entry kill switch, not a broker liquidation command.
Ships paper_only=true, trading_enabled=false, practice_id=5297175, competition_id=PENDING_DISCOVERY.
Competition identity is exactly one US paper title containing both Qoder and Challenge; human pin only.
The Global Paper Trading Competition is excluded; practice rehearsal never repins the competition gate.

| Rule | If | Then |
| :-- | :-- | :-- |
| R1 account/market | Competition ID unpinned, proposal/account-state ID mismatched, market not US, or asset not stock/ETF | VETO. Never call real, crypto or futures tools, even to read. |
| R2 eligibility | Entry lacks price or market cap | HOLD. If price<$1 or cap<$500M, VETO under competition rules; internal price<$10 or cap<$5B also VETO. Exits skip eligibility. |
| R3 concentration | Existing absolute symbol notional + entry notional exceeds min(20%,38%,40%) equity | DOWNSIZE to remaining room. Existing price-move breach is not a forced-sale trigger here. |
| R4 diversification | is_day1_end and distinct_tickers_today plus proposal symbol contains fewer than 3 names | VETO. Before that flag, informational PASS; the gate does not force trades for diversification. |
| R5 order count | orders_today>=60 | VETO; 180 internal hard cap and 200 competition cap are also evaluated. Count executed orders, not cancels/amends. |
| R6 positions | New entry projects >12 distinct open positions (>100 competition ceiling) | VETO. Exits exempt. |
| R7 per-trade risk | A risk-to-stop >0.25% or C >0.5%, multiplied by posture | DOWNSIZE. Missing equity/positive stop distance HOLD. B and other unconfigured sleeves skip fixed-fractional R7. |
| R8 heat | Any open position lacks cost/stop, or equity is unavailable | HOLD. If open risk + proposed entry risk >3% x posture, DOWNSIZE to remaining risk room. |
| R9 gross | Entry gross >120% intraday or >60% overnight | DOWNSIZE. If overnight gross>100% and margin disallowed, VETO. C/E/core_beta imply overnight. |
| R10 daily loss | Daily P&L<=-1% | VETO entries; at <=-1.5%, require intraday flatten + LOCKDOWN. Exit proposals pass this rule; gate itself does not create exits. |
| R11 drawdown | Equity-to-peak drawdown<=-3% | DOWNSIZE to half original quantity. At <=-5%, VETO entries and require CASH/human review. Exits exempt. |
| R12 loser streak | losing_streak>=3 and winners_since_streak<2 | DOWNSIZE entry to half. Exits exempt. |
| R13 sessions | Closed session; extended-hours entry; non-limit extended exit; entry in first 5 or final 10 RTH minutes | VETO. Other extended limit exits allowed. |
| R14 calendar | Holiday or outside competition dates | VETO. New entry in event blackout, after no-entry or flat-by cutoff also VETO. Exits skip entry cutoffs. |
| R15 evidence | Synthetic data; invalid/non-finite quantity, side or price; missing/non-finite timestamps/equity; quote future-dated or >60 seconds old; entry lacks finite stop | HOLD for entries; advisory for reducing exits. Require positive whole shares and BUY/SELL. Synthetic quotes are never execution evidence. |
| R16 stop | Entry stop absent/nonpositive or on the wrong side of entry | VETO. Long stop<price, short stop>price. Soft-stop implementation required when resting stops unsupported. |
| R17 discipline | Entry symbol stopped out today, or BUY below an existing position's cost | VETO. Exits exempt. |
| R18 leveraged | Leveraged/inverse entry is overnight, C/E/core_beta or after-hours | VETO. Intraday entry >10% equity DOWNSIZE. Missing equity HOLD. |
| R19 friction | Expected edge missing, or <=3x modeled round-trip cost | SKIP. Cost=$1.98 + 2bps/side + min($0.000166 x shares sold,$8.30). Exits exempt. |
| R20 fills | submitted_is_filled=true; invalid verification source; open position submitted_unverified | VETO for invented fill/invalid source, HOLD for unverified exposure. Verification sources history/deals; pending is not filled. |

Posture multipliers: FULL 1, CAUTIOUS 0.5, DEFENSE 0.25, LOCKDOWN 0. A/C fixed-fractional limits and
heat use this multiplier; B's vol target is bounded again by universal concentration/exposure rules.
R11 and R12 simultaneous half-size constraints bind by minimum, not compounded quarter-sizing.

## Procedure requirements beyond the pure gate
- Freshly reconcile account cash, positions, history, executed-order count and pending orders.
  Missing account fields must not be replaced with the harness's demonstration defaults operationally.
- For changed price or resized quantity, recalculate risk/edge and evaluate the exact order again.
  Existing verdict rules describe original inputs, not a second full evaluation of adjusted quantity.
- Preserve every result in the append-only ledger, including HOLD/SKIP/NO_ACTION and rule IDs.
- Quote re-read, explicit human consent and broker max-quantity checks remain Guard responsibilities.
- Verify cumQty==qty with known fully-filled status/history; partial stops cover only filled shares.
  The gate's R20 checks discipline flags, not a broker fill-response parser.
- No resting stops in current sim CLI. state/stops.json needs shared durable storage and five-minute
  monitoring. A policy entry or alert alone does not register a broker stop.

## v1.3 signal, recovery and sentinel contract
- Frozen weight rule exp>0/t≥1 →1; exp>0/t<1 →0.5; exp≤0 →0; A=0.5 (wide, day-clustered t 0.854), B=0,
  C=0.5 (gap-adjusted fills primary; deliberate conservative choice after seeing stop-fill t 1.47), D=1 untested,
  E=1.0 (weekly OOS n 421, +0.046%/wk, t 1.367). v1.2 was A=1.0, C=1.0.
- Sleeve quantity is floor(qty × weight); the rule does not increase a small quantity to one share.
- Sleeve E: weekly rank of 16 ETFs (0.30·R12m+0.30·R6m+0.20·R3m+0.20·R1m), top 3 above own SMA100 else cash
  slot; inverse-20d-vol weights scaled to 5% annualised vol, caps 20%/ETF and 45% total, 1% rebalance band.
  Rebalance in the swing phase: first live session, then first session of each ISO week 15:30 ET. Dropped
  holdings are fully exited at rebalance. Exit intramonth only on a close below SMA100 (close-only; E is never
  soft-stop polled intraday). E is a swing sleeve: excluded from the 15:50 intraday flatten, fully out
  Nov 25 15:45 ET, caught by the Nov 27 12:45 broker-state flatten. R3/R8/R9 apply unchanged: E's 20% per-ETF
  cap equals R3; R8 counts E risk-to-SMA100; R9 overnight 60% counts E+C+core_beta (94% fully deployed → trimmed).
  Live LOCKDOWN blocks E via R8 mult 0; the backtest had no regime gate (declared difference).
- Preclear reviews conditional ORB entries at 09:36; orb 09:51 and later stop checks use closed bars only,
  with first post-range bar eligible 09:50, expiry 10:15 and no analyst/red-team fan-out at the trigger.
- Triggered entries are re-gated; preclear is not execution permission. Six/day proposal fan-out cap
  needs a shared persisted ledger and is not an enforced platform credit cap.
- Broker history/positions/remarks recover filled exposure and stops; preserve tighter local stops,
  hold on unknown exposure/working orders; report unmanaged positions without creating stops/exits for them.
- Sentinel enabled=false. Active fresh flags may block new entries, tighten managed stops once per
  headline with side-aware no-loosening logic, or request an early check. No entry/upsize authority.
- Tightening uses real, non-future quotes no older than R15's 60 seconds; triggered stops are not moved away.
- Observe-only logs never write active flags; stale/undated headlines log but do not create actions.
- Marked VETO/shadow/SPY books retain timestamps and dollar scales; unavailable marks are not zero returns.

## Desk v2 governance (D1–D5, 2026-11-17)
- Analyst split: veto-chart-analyst (price/volume/levels/indicators/regime only) and veto-flow-analyst
  (news/flow/sentiment/calendar + last price only). Disjoint MCP tool lanes are proven at payload level
  (each analyst's enabled set equals exactly its slice; everything else hidden + always_deny). They never
  see each other's inputs or outputs. Red team (different model family) sees the proposal plus both outputs.
- Combination is CODE, not a vote: scripts/veto/committee.py — chart score ≥2 AND flow ≥1 AND neither
  "disagree" AND red KEEP; flow 0 + "no view" halves size; any missing/malformed output ⇒ HOLD.
  Thresholds in policy.yaml (committee). Reviews may only veto or downsize. Preclear arming is exempt
  (conditional); the committee combines stored outputs at trigger. Fan-out cap 6 reviewed intents/day is
  enforced in code at review time, highest RVOL first.
- D5 adaptive tightening ships OFF (committee.adaptive: false): when enabled it may only raise an analyst's
  min score (rank corr ≤0 with n≥20), never loosen.
- D4 challenger: veto-red-team-challenger (GLM-5.3-Flash, different family from the DeepSeek champion) gets
  the same inputs; verdicts logged via scripts/preclear.py challenge to runs/<date>/challenger.jsonl with
  decision_effect:false; scripts/veto/tournament.py scores champion vs challenger with n and a plain noise
  statement. Promotion is a user-only one-line change (tournament.promoted); code never promotes.
- D2 scorecards (state/scorecards.json, cockpit panel): realised R by score bucket, rank corr, Brier,
  red killed-vs-kept shadow P&L, gate per rule, guard slippage/time-to-fill/rejects; n<10 is "insufficient
  data", never a finding; REPLAY/rehearsal records backfilled and labelled.
- D3 lessons (state/lessons.md): postmortem writes ≤10 dated one-liners, newest first, each tied to a ledger
  record; tighten/add only — loosening text is refused and routed to QUESTIONS.md as a user-only proposed
  policy change. Role-tagged lessons are read at session start. Persistence = release source archive
  (state/lessons.md in SRC_PATHS); cloud visibility test NOT RUN while the cloud is stale.
- D7 replay: scripts/replay_desk2.py replayed 2026-11-13 end to end (premarket→preclear→reviews→orb→stops→
  flatten→postmortem) with labelled deterministic stand-in reviews: PROCEED ×2, PROCEED_HALF ×1 (qty 16→8),
  red VETO ×2, cap 6 enforced, challenger logged ×6, scorecard REPLAY backfill + one labelled lesson written.
  Stand-ins are not LLM judgments and not strategy results. Cloud fan-out probe NOT RUN (--verify:
  matches=false, 20 mismatches, chart/flow/challenger templates 404, preclear/flatten-halfday schedules missing).

## D6 risk tiers and earn-the-size (desk v2, 2026-11-17)
- `risk_tier: conservative|risk_on` in config/policy.yaml is a USER-ONLY switch; the agent never changes it.
  conservative reproduces v1.3 exactly. Only R7 (A/C risk per trade), R8 heat and R10 halt/flatten move:

| limit | conservative | risk_on |
|---|---|---|
| R7 A / C risk per trade | 0.25% / 0.5% | 0.5% / 1.0% |
| R8 portfolio heat | 3% | 6% |
| R10 daily halt / flatten | −1.0% / −1.5% | −1.5% / −2.0% |

- Sleeve E, R3 single-symbol, R9 gross, R11 drawdown and R5 order counts never change with tier.
- Earn-the-size inside either tier: start 0.5× the tier's risk per trade; 1.0× after 2 consecutive profitable
  sessions; back to 0.5× after any losing session (a flat session breaks the streak, never steps down).
  R11/R12 halving applies on top. The step is rebuilt every load from runs/*/marks.jsonl session P&L
  (REPLAY points only where no live point exists), falling back to realized order-ledger P&L per ET date —
  never from a local step file. Current live state: conservative, earn_step 0.5 (1 win then flat).
- state/policy_snapshot.json now carries risk_tier, earn_step and the EFFECTIVE limits; the cockpit
  Guardrails bar shows tier + step + effective A/C risk per trade.
- Two-tier backtest (backtest/tiers_run.py → tiers_results.json; linear rescale of the committed v1.3
  sleeve series, K3 methodology, common window 2026-08-24..11-16, 60 sessions, $100k book):

| row | daily Sharpe | maxDD % | worst day % | worst week % | return % | P&L $ |
|---|---|---|---|---|---|---|
| conservative (full step) | −0.035 | −3.127 | −1.582 | −2.937 | −0.149 | −148.52 |
| risk_on (full step) | −0.451 | −3.853 | −2.166 | −3.684 | −1.152 | −1151.51 |
| conservative @ earn-start 0.5× (labelled) | 0.231 | −2.766 | −1.292 | −2.563 | +0.353 | +352.97 |

  Disclosed approximations: same trades, fixed fees not rescaled; returns computed on running equity so
  Sharpe moves with the rescale; tier heat/halt/flatten selection effects not modelled; the conservative
  full-step row is asserted equal to the committed combined_v13_results.json. Neither tier shows an edge
  on this window; risk_on roughly doubles dollar risk for a worse Sharpe. The agent never switches tier.

## Remaining release blockers
- Competition identity/pin remains unresolved. Day-1 diversification is addressed by E (3 ETFs on 71% of
  backtested sessions, up to 3 buys on the first live session); combined v1.3 averages 5.31 traded tickers/week,
  ≥3 in 10/13 weeks — backtest evidence, not a live guarantee.
- R4 uses the supplied day-end ticker state; the caller must reconcile verified competition fills.
- R16 validates a level, not a resting broker order; soft-stop supervision and gap risk remain operational.
- Broker remarks cannot restore unsubmitted preclear reviews, fan-out counts or sentinel flags to a fresh sandbox.
- Shared cross-session state still needs durable storage before cron. The Nov 27 12:45 flatten itself is closed:
  broker-state-only path (--broker + --flatten-scope all), dedicated manual schedule payload, tests.
- Cloud refresh/vault inspection were host-blocked; deployed templates remain 1e95765/v1.1; nine manual schedule
  payloads are built locally (scripts/qca_release.py applies them only on explicit user --apply).
- C gap-primary expectancy (+0.0497R, t 0.865) and A's 8-day wide OOS do not establish an edge; E's corrected
  harness run is a single evaluation, not a repeatedly tuned holdout.
- No automatic policy weakening or exception is permitted to make a trade pass.
