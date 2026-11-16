# VETO risk policy v1 — executable if/then contract

Source of truth: config/policy.yaml and scripts/risk_gate.py. Official rule quotations live in
competition-rules.md; this file describes implemented internal checks, not invented exchange rules.
Units are percentages of equity unless stated. Every verdict includes all R1-R20 values and limits.

## Verdict precedence and authorization
If any rule VETOs, return VETO; otherwise HOLD, then SKIP also roll up to VETO with the respective
dominant_action. Otherwise apply the smallest binding DOWNSIZE quantity; never exceed original_qty.
If no whole share fits, VETO. APPROVE/DOWNSIZE allows may_send only when trading_enabled is true and
the proposal matches the pinned competition account. Stage-1 human consent is still separately required.
Ships with paper_only true, trading_enabled false and both account IDs PENDING_DISCOVERY.
The competition-only gate is not a practice-account execution gate.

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
| R9 gross | Entry gross >120% intraday or >60% overnight | DOWNSIZE. If overnight gross>100% and margin disallowed, VETO. C/core_beta imply overnight. |
| R10 daily loss | Daily P&L<=-1% | VETO entries; at <=-1.5%, require intraday flatten + LOCKDOWN. Exit proposals pass this rule; gate itself does not create exits. |
| R11 drawdown | Equity-to-peak drawdown<=-3% | DOWNSIZE to half original quantity. At <=-5%, VETO entries and require CASH/human review. Exits exempt. |
| R12 loser streak | losing_streak>=3 and winners_since_streak<2 | DOWNSIZE entry to half. Exits exempt. |
| R13 sessions | Closed session; extended-hours entry; non-limit extended exit; entry in first 5 or final 10 RTH minutes | VETO. Other extended limit exits allowed. |
| R14 calendar | Holiday or outside competition dates | VETO. New entry in event blackout, after no-entry or flat-by cutoff also VETO. Exits skip entry cutoffs. |
| R15 evidence | Synthetic data; invalid/non-finite quantity, side or price; missing/non-finite timestamps/equity; quote future-dated or >60 seconds old; entry lacks finite stop | HOLD for entries AND exits. Require positive whole shares and BUY/SELL. Never treat synthetic quotes as execution evidence. |
| R16 stop | Entry stop absent/nonpositive or on the wrong side of entry | VETO. Long stop<price, short stop>price. Soft-stop implementation required when resting stops unsupported. |
| R17 discipline | Entry symbol stopped out today, or BUY below an existing position's cost | VETO. Exits exempt. |
| R18 leveraged | Leveraged/inverse entry is overnight, C/core_beta or after-hours | VETO. Intraday entry >10% equity DOWNSIZE. Missing equity HOLD. |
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

## Known gaps blocking live deployment
R4 counts today's supplied tickers and a proposed symbol, not all verified competition fills.
R5 applies even to exits; no emergency-exit exception has been approved. R8 also evaluates exits and
can block them when open stops are missing or posture heat collapses. R17 only implements BUY-below-
cost averaging-down detection, not the symmetric short rule. R16 validates a level but does not prove
soft-stop registration. Required-field/account-schema enforcement is incomplete outside the new
M10 checks. Deterministic eligibility is not enough to release a production execution workflow.
No automatic policy weakening or exception is permitted to make a trade pass.
