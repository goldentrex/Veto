# Books, baseline and veto attribution (H4)

Code: `scripts/veto/attribution.py`; per-cycle hook `cycle.mark_books`; backfill `scripts/backfill_attribution.py`.

- VETO book: real fills in state/orders.json on the pinned account, PROBE slugs excluded; exits from the ledger, open qty marked at the last closed 5-min bar.
- Shadow book: every real-data ENTRY proposal at its policy size and decision price, exits not sent through the gate.
- Shadow dedupe: one position per (symbol, side, sleeve) while open; repeats are counted, not added.
- Shadow exits: soft stop from the bar after entry (stop price, or bar open on a gap); A/D flat 15:50, B 15:55 (bar close); C marked.
- Baseline: SPY bought at the first 5-min open of calendar `trading_start` (2026-11-17) on $100,000; UNAVAILABLE before it.
- R: P&L / (qty x |entry - stop|) per position; book R is the sum.
- Attribution buckets (signed, + = loss avoided): vetoed (VETO/HOLD, never sent), downsized (removed fraction),
  approved not sent (trading off), sent below policy size (1-share rehearsal).
- "Attributed to vetoes" = vetoed + downsized, in $ and R with n; residual = VETO - shadow - all buckets (execution, exit timing).
- Any unmarked position or synthetic bar makes the report UNAVAILABLE; no number is filled in.
- Outputs: runs/<et_date>/marks.jsonl every non-skipped real-data cycle; state/attribution.json latest; runs/<et_date>/attribution.json at postmortem.
- Each mark uses only proposals, fills and bars known at that time.

## Nov 16 REPLAY (cached bars, 78 marks 09:35-16:00, close report 16:10 ET)

- Shadow rows: 8 real, 5 entries, 3 exits excluded.
- Shadow book: 1 position (SPY SELL 10 @ 742.95, stop 743.88, sleeve B), 4 repeats folded; flat 15:55 at 739.76: +$31.85, +3.39 R.
- VETO book: 1 trade (SPY SELL 1 @ 742.40, exit 739.335): +$3.06, +1.98 R. The 1-share A probe is excluded.
- SPY baseline (REPLAY, from the Nov 16 09:30 open 749.66 to 740.05): -$1,281.91 on $100,000.
- VETO - shadow: -$28.79 = vetoes $0.00 (0 R, n=0) + sent below policy size -$28.66 (-3.05 R, n=1) + residual -$0.13.
- Gate effect that day: none measurable; the 3 HOLDs were repeats of the idea it approved and sent.
