# H2 — stateless recovery (evidence)

Remark format (≤100 bytes, no hex): entry `veto:MMDD-phase-CODE-slot|s=SLEEVE|stp=STOP|r=RISK%`, exit `<entry slug>|x=<reason tag>[|stp=..]`.
Each cycle given `--broker DIR` (raw sim_trade_position_list + sim_trade_history_order_list) rebuilds intents, fills and soft stops from remarks, then folds in any local ledger (broker wins; tighter stop kept).
Manual position without a VETO remark: reported as `unmanaged`, no stop, no exit, does not hold entries.
Pre-remark texts (`veto:smoke-*`, old `veto:2026-…` keys): ignored at the broker; flat closed local history is kept, not a mismatch.
HOLD on: duplicate slug at the broker, orphan exit, local exposure unknown to the broker, untracked working order, order list unavailable.
No paper deal-list tool exists, so fills come from order cum_qty / avg_fill_price.

## Practice proof, account 5297175, Mon 16 Nov after hours (ET)
16:53 flat (SPY qty 0). Entry by hand (gate R13 vetoes extended-hours entries): 1 SPY limit 741.47, session 2, remark `veto:1116-monitor-SPY-1p|s=A|stp=732.59|r=0.25`, order 3378673.
16:54 filled 1 @ 739.37. Broker snapshots saved to runs/2026-11-16/h2/{orders,positions,quote}.json.
16:56 state/ deleted (moved to /tmp). `cycle.py --phase stops --rehearsal --broker runs/2026-11-16/h2 --quotes …`: cold_start true, entries 1, soft stop SPY BUY 1 @ 732.59 rebuilt, reconcile CLEAN, 5 legacy remarks ignored.
Stop not hit (after-hours 739.38 > 732.59); the 15:50 sleeve-A flatten fired: 1 exit, limit 737.90 (quote × 0.998), session 2, remark `veto:1116-monitor-SPY-1p|x=intradayflat`.
16:57 `--phase flatten` on the same broker view: exits_due [], outbox unchanged (one exit) — no duplicate.
16:57 exit sent, order 3378675, filled 1 @ 739.61. Position SPY qty 0, broker profit +0.24.
Final cold rebuild from broker after the fill: entry CLOSED, exit FILLED, stops [], reconcile CLEAN, outbox empty.
Bug found and fixed during the proof: exit reason was dropped (`x=exit`) because verdicts read `reason` instead of `meta.exit_reason`.
Quote note: after_market.price has no own timestamp; quote_ts = snapshot fetch time (labelled `moomoo_after_market_fetch_time`).

Outputs: runs/2026-11-16/h2/stops_out.json, flatten_out.json, stops_after_out.json. Tests: tests/test_recovery.py (11).
