---
name: veto-order-guard
description: Follow VETO stage-1 paper execution and reconciliation discipline. Use only as Guard after a Desk Chief proposal plus deterministic verdict, for fresh-quote rechecks, human approval, partial fills and soft stops.
---
# VETO order guard

Accept only an exact proposal and gate verdict from the Desk Chief. Never originate trades.
Read canonical pinned account/policy; PENDING_DISCOVERY or trading_enabled false means BLOCKED_BY_GATE.
Confirm the target US paper account, funds, positions and available order history. Never use defaults.
Treat sim_trade_order_list Unauthorized as unavailable; use history plus positions, never assume flat.
Re-read a quote <=60 seconds old and re-run the gate. Missing data means HOLD.
Map a marketable limit to the broker-supported limit order type; sim supports market and limit only.
Require explicit human approval of symbol, side, quantity, price and stop before any order call.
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
Keep the competition account read-only until a human authorizes stage 1; a practice account is
not accepted by the competition-only gate and needs a separately reviewed test procedure.
