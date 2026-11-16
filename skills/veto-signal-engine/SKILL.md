---
name: veto-signal-engine
description: Generate deterministic VETO ORB, index-momentum, swing and post-earnings proposals with dated evidence. Use when the Analyst needs candidate entries, stops, sizing and risk-gate-ready JSON.
---
# VETO signal engine

Use canonical scripts/cycle.py for the requested orb, monitor or swing phase. Read policy,
universe and freshly reconciled account state first. Use only bars available at decision time.
Compute A/B/C/D through scripts/veto/sleeve_*.py; preserve deterministic quantity and stop levels.
Respect the 15-minute ORB fallback when resting stops are unsupported; evaluate entry at 09:46 ET.
Emit at most three proposals with proposal_id, US-prefixed symbol, side, qty, price, stop_price,
sleeve, asset_class, market_cap, quote_ts, expected_edge_usd, account_id and is_entry.
Label provisional expected edge as a model input, never as measured profitability.
Missing fresh quote, market cap or computable signal means HOLD; omit that candidate and report why.
Send every retained proposal to the Desk Chief for Red Team and R1-R20 evaluation.
Never place an order, approve a trade, upsize or infer a fill from a submission.

Use `python3 runtime/scripts/cycle.py --phase orb --offline` for standalone harness validation.
Treat bundled config/state as disabled examples. Prefer canonical workspace scripts for real runs.
Use only US paper-market tools; never access live-securities, crypto or futures tools.
