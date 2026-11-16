# VETO product requirements — v1

## Goal and delivery status
Build an inspectable US paper-trading research desk for the Moomoo × Qoder challenge, trading
November 17–27, 2026; closed November 26; November 27 regular close 13:00 ET. Submit November 30,
23:59 SGT. Optimize risk-adjusted process, not promised returns. Code computes; LLMs may remove risk.

**Not deployed and not approved for trading.** Python research/gating and local custom packages
are implemented. Account IDs remain PENDING_DISCOVERY, trading_enabled is false, QCA resources
are drafts, official skill integration/publication is blocked, and the dashboard still uses mock
data. No order was placed. Synthetic backtests validate the harness, not investment edge.

## Scope
- US stocks and ETFs from config/universe.yaml, including SPY/QQQ and liquid leaders.
- Leveraged/inverse ETFs intraday only, <=10% equity/name. Options, crypto, futures and non-US
  assets are outside v1. Do not access live-securities APIs even for reading.
- A: high-relative-volume opening-range breakout; B: QQQ/SPY noise-band momentum;
  C: FULL-posture trend-ranked swing; D: day-after-earnings drift. core_beta is conditional SPY/QQQ.
- Deterministic indicators, position sizing, R1-R20 verdicts, rejected-decision ledger, shadow book.
- Stage 1: a human approves every exact paper order. No unattended execution authority.

## Architecture
```text
Verified US paper quotes/candles/news     Reconciled paper account/history
                  |                                  |
                  +------> Python context/signals <--+
                                   |
                          Desk Chief (one ledger writer)
                          /                      \
                    Analyst                  Red Team
                    Qwen family              DeepSeek family
                          \                      /
                           deterministic R1-R20 gate
                                   |
                     disabled / HOLD / VETO --> ledger + shadow
                                   |
                         exact order + human approval
                                   |
                          Guard (only execution role)
                          fresh quote -> re-gate -> sim order
                          history/fills -> stops -> reconciliation
                                   |
                             persistent state/ledger
                                   |
                    post-mortem + SPY/shadow attribution
                                   |
                       dashboard integration (future work)
```
Bash and prompts do not provide credential isolation. Verify actual MCP names and hide every
live/crypto/futures tool before attaching a connector. Never give non-Guard runtimes order-capable
CLI credentials. Different cloud sessions must share coherent durable state before cron is enabled.

## Entry, exit and exposure requirements
Regime multipliers FULL/CAUTIOUS/DEFENSE/LOCKDOWN = 1/0.5/0.25/0. Risk per trade A 0.25%, C 0.5%,
portfolio heat 3%, multiplied by posture. B targets 0.5% daily volatility before concentration caps.
The binding universal single-name limit is 20%, not the B sleeve's proposed 35% cap.
Gross limits 120% intraday/60% overnight; no overnight margin. Maximum 12 positions and a soft
60 executed-order/day stop; competition ceilings remain 100 positions and 200 orders/day.
Daily P&L <=-1% halts entries; <=-1.5% requires flattening and LOCKDOWN. Peak drawdown <=-3% halves
quantity; <=-5% requires cash/human review. Three losers halve until two winners.

Every entry needs a structural side-correct stop and sufficient expected edge (>3x modeled cost).
No averaging down or same-day re-entry after a stop. Extended hours: limit exits only.
Intraday flatten target A 15:50, B 15:55 ET; semiconductors flat by 15:45 on the configured NVDA
print day; swings closed by November 25 15:45. November 27: no entries after 11:30, flat by 12:45.
Resting stops are unsupported in the official sim CLI; soft stops need persistent state and a
functioning five-minute scheduler. Stop levels are not guaranteed execution prices.

## Approval hierarchy and failures
1. Python produces numbers and all twenty checks. Analyst/Red Team can veto or reduce, never upsize.
2. Chief preserves the exact proposal and verdict. may_send is eligibility, not human consent.
3. Human approves symbol/side/quantity/price/stop. Guard rechecks changed inputs before sending.
4. Submission acknowledgements remain pending. Only verified history/fills and reconciled positions
   establish exposure. Unknown statuses, partial fills and unavailable history mean HOLD on new risk.
5. Unauthorized order-list is unavailable, never evidence of an empty book. Use history + positions;
   unresolved state blocks orders. Do not retry uncertain submissions.

No fresh quote, market cap, required input or reliable account evidence means HOLD. Preserve failed
and idle decisions as well as trades. Never invent savings or replace missing marks with zero P&L.
Keep all schedules manual until the acceptance checklist passes.

## Acceptance tests and release blockers
- [x] Unit pass/fail coverage for R1-R20; disabled/unpinned gate cannot send.
- [x] Indicator, sizing, Thanksgiving, half-day and DST-offset tests.
- [x] Model IDs/efforts, manual-first schedules and draft order permissions validated locally.
- [x] Six local custom ZIPs: single root, disabled policy, exact source snapshots, standalone tests.
- [ ] Official Moomoo packages: workspace policy denied integration; require manual confirmation.
- [ ] OAuth/account certainty, fresh timestamp/market-cap mapping and separate practice account.
- [ ] Fully denied dangerous MCP tools and tested stage-1 permission behavior in cloud.
- [ ] Shared state persistence, pending-order reconciliation and filled-quantity soft stops.
- [ ] End-to-end operational exit coverage: loss/earnings/swing/half-day deadlines and emergency orders.
- [ ] Real 40/20 OOS evidence and negative-edge sleeve disablement.
- [ ] Live-data all-phase dry run and authorized practice round trip.
- [ ] Real dashboard connection; do not present mock UI metrics as performance.

## Known implementation limits
cycle.py is a deterministic proposal/dry-run harness and contains no broker sender. Guard execution
is a procedure/prompt, not a tested broker adapter. Candle closes are not a live-quote substitute.
The current Moomoo candle-directory format does not distinguish daily and intraday files.
Configured event/swing flatten requirements are not all scheduled or implemented as exits.
The raw shadow book marks proposals, not a fully reconciled execution simulation; missing marks
invalidate attribution. See risk-policy.v1.md for rule-level limitations and runbook.md for reruns.
