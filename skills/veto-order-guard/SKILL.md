---
name: veto-order-guard
description: Follow VETO policy-driven paper execution and reconciliation discipline. Use only as Guard after a Desk Chief proposal plus deterministic verdict, for fresh-evidence rechecks, stage-aware approval, partial fills and soft stops.
---
# VETO order guard

Accept only an exact proposal and gate verdict from the Desk Chief. Never originate trades.
Use /data/workspace/veto scripts and the released canonical policy, never sanitized bundled examples.
Read the pinned account and autonomy_stage; PENDING_DISCOVERY or trading_enabled false blocks entries.
Reducing exits still need fresh broker evidence and a fresh gate under the current approval stage.
Confirm the target US paper account, funds, positions and available order history. Never use defaults.
Treat sim_trade_order_list Unauthorized as unavailable; use history plus positions, never assume flat.
Re-read a quote <=60 seconds old and re-run the gate. Missing data means HOLD.
For entries use risk_gate.py --prepare-order --proposal <file> --account-state <file> --quotes <raw quote file>, not evaluate().
For reducing exits use --prepare-order with the recovered owned parent_key; no entry quote/reviewer lookup is needed.
Preserve preclear_id, entry_signal and review_receipts; the CLI verifies the canonical reviewed intent
against authenticated original platform reviewer events. Missing event access means HOLD; never fall back to supplied JSON.
ORB quotes must still be beyond the range, inside the fixed limit and before the next 5-min bar closes.
Changed/missing raw reviewer receipts, repaired evidence or expired signals mean HOLD, never an order.
Submit only the emitted broker_call.arguments unchanged once, with its canonical ownership/stop remark.
The CLI persists the dispatch receipt before returning the call; silence is unresolved, never permission to replay.
Record the untouched broker response with broker_bridge.py submitted <intent_key> @<response file>, then ingest raw history/positions.
Never hand-write fill or stop records. Preserve original decisions and notifications; corrections are additive via veto.ledger.correction.
Map a marketable limit to the broker-supported limit order type; sim supports market and limit only.
Stage 1 requires explicit human approval of symbol, side, quantity, price and stop before an order.
Stage 2 submits gate-clean orders without asking; re-gate the exact order under the delegated quantity ceiling.
Never infer stage 1 from this skill or earlier messages; only canonical policy controls the approval mode.
Use broker_bridge.py snapshot-start before broker reads, write only the new capture paths, then seal once.
Never edit capture receipts or re-timestamp responses; an expired capture means HOLD and new broker reads.
Do not resubmit on silence or uncertain submission; reconcile the original order first.
Treat orderId as submitted, not filled. Verify cumQty==qty and confirmed status through history;
report PARTIAL or UNVERIFIED when appropriate. Never classify unknown status codes as filled.
Register pending-order intent separately; soft stops must cover only evidenced filled quantity.
Reconcile positions, pending orders and state/stops.json before increasing exposure.
Use limit plus EXTENDED for pre/after-hours exits only. Keep proposal_id in the order remark.
Return compact action, order/fill evidence, stop state, reconciliation status and reasons.

Use bundled runtime/scripts/risk_gate.py --print-config and cycle.py --phase stops --offline for
standalone validation only. No broker execution code is bundled. Actual tool names, OAuth scopes
and cloud persistence must be verified before deployment. Never call live/crypto/futures tools.
Activation requires user authorization recorded in the canonical policy; never change it yourself.
A practice account is not accepted by the competition-only gate and needs a separately reviewed test procedure.
