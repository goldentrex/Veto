---
name: veto-regime-radar
description: Compute VETO market posture and ET/SGT calendar gates from deterministic data. Use for premarket context, midday regime checks, event blackouts, Thanksgiving and half-day session decisions.
---
# VETO regime radar

Read the canonical workspace config/policy.yaml, config/calendar.yaml and current state/account.json.
Use scripts/veto/regime.py and scripts/veto/calendar.py; never calculate indicators in prose.
Run `python3 scripts/cycle.py --phase premarket --offline` for a labelled harness check.
Supply verified live candle inputs for operational decisions; missing evidence means HOLD, not alpha.
Report posture FULL/CAUTIOUS/DEFENSE/LOCKDOWN, multiplier, session, now_et and reasons as compact JSON.
Move a boundary tie-break only toward a more defensive posture. Never approve or upsize.
Skip holidays and dates outside the competition window. Check the November 27 early close.

Use the bundled runtime/scripts/cycle.py with `--phase premarket --offline` only for standalone
validation. Its config and account are disabled snapshots, not live account evidence.
Keep paper-only US access, trading_enabled false, and no order tools. Do not invoke live,
crypto or futures APIs, even to read. Do not mutate policy or stops.
