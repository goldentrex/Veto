---
name: veto-risk-gate
description: Evaluate all VETO R1-R20 limits with deterministic proposal and account JSON. Use before any proposed paper order, for downsizing, stale-data HOLD, account pinning and kill-switch checks.
---
# VETO risk gate

Run canonical `python3 scripts/risk_gate.py --print-config`; verify policy version, pinned US
paper account and trading_enabled. Never substitute a different account or modify policy to pass.
Run `python3 scripts/risk_gate.py --proposal <file> --account-state <file> --policy config/policy.yaml`.
For entry re-gating add `--quotes <untouched fresh quote file>`; never use an imported evaluate() shortcut.
Keep preclear_id, entry_signal and review_receipts. The CLI verifies canonical intent bounds and independently
reads authenticated original reviewer events. Missing event access or changed receipts means HOLD.
ORB entries require a current quote beyond the range, within the fixed limit and before the next bar closes.
For an executable order add --prepare-order; the CLI rebuilds risk counters from fresh sealed broker evidence
and persists the exact dispatch receipt. Send only emitted broker_call.arguments unchanged, never handcrafted remarks.
Unknown dispatch cannot be replayed. Reducing exits need a recovered owned parent_key and no entry reviewer lookup.
Preserve every R1-R20 value, limit, action and reason in the verdict. Missing evidence means HOLD.
Interpret exit 0 as deterministic eligibility only. Human approval of the exact order is still
required in stage 1. Nonzero means no send; do not override or retry with weakened inputs.
Use adjusted_qty only to downsize; never increase quantity. Re-gate any changed price/quantity.
Return compact verdict JSON; let the Desk Chief append the decision ledger, including vetoes.
An order ID is not a fill; require Guard history/position reconciliation before counting exposure.

Run `python3 runtime/scripts/risk_gate.py --print-config` for standalone validation.
The bundled v1 policy ships false with PENDING_DISCOVERY; keep it unchanged.
Use only US paper data. Never call live-securities, crypto or futures tools, even to read.
