---
name: veto-post-mortem
description: Audit VETO daily decisions, rejected proposals, reconciled fills and signed shadow/SPY attribution. Use for the 16:10 ET report, daily failure review and judge-inspectable evidence without invented capital saved.
---
# VETO post-mortem

Read canonical runs/<date>/decisions.jsonl and shadow.jsonl plus reconciled account state.
Use scripts/veto/shadow.py for signed real-equity-minus-shadow and real-equity-minus-SPY attribution.
Compare only matching dates, verified marks, initial equity and execution/friction assumptions.
If shadow or SPY marks are missing, report attribution UNAVAILABLE rather than zero or savings.
Count NO_ACTION, HOLD, SKIP, VETO, DOWNSIZE and verified fills; submitted does not mean filled.
Separate synthetic harness outputs, provisional expected edge and real paper-trading performance.
Report losses and foregone gains as well as avoided losses. Never fabricate capital saved.
Append the daily summary without altering prior ledger lines; the Desk Chief remains ledger writer.
Return compact JSON with date, counts, failed rules, evidence availability and remaining blockers.

Run `python3 runtime/scripts/cycle.py --phase postmortem --offline` for standalone validation only;
its empty ledger/default marks are not genuine attribution. Use the canonical persistent workspace
for operational reporting. Never place orders or call live-securities, crypto or futures tools.
