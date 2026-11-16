# H3 — pre-cleared ORB entries (one fact per line)

- 09:36 ET `preclear` (strong tier): `scripts/veto/preclear.py:candidates` arms conditional ORB intents; the gate rules on each; analyst + red team record verdicts with `scripts/preclear.py review`.
- Intent fields: id `MMDD-orb-CODE`, side, trigger (provisional OR high/low), limit, qty (gate adjusted_qty), stop, expiry 10:15, rvol, atr14.
- 09:46 ET `orb` (lite tier) and the 5-min `stops` runs: `preclear.step` checks closed bars only; no analyst/red-team call; sleeve_orb no longer originates at orb.
- Trigger rule = backtest rule: first 5-min bar after the 15-min range (09:45 bar, closed 09:50) must close beyond max/min(trigger, final OR high/low).
- No breakout on that bar → EXPIRED with bar time, close and level; still ARMED at 10:15 → EXPIRED "not triggered by 10:15 ET expiry".
- On trigger: stop never looser than precleared, qty never larger, marketable limit = breakout close ±0.1 %; top_n applied among breakouts by RVOL.
- Missing review (require_review true) → TRIGGERED but not handed, reason "review missing: ...".
- Gate-vetoed intents are still checked: `would_trigger` recorded and, if true, a shadow entry `preclear:<id>` is written.
- Triggered precleared entries skip the fan-out cap; conditional proposals at preclear count toward it.
- Equivalence on real yfinance bars, 41 sessions 2026-09-21..11-16: identical entries to sleeve_orb at 09:51 on 41/41, 7 entries, qty never larger (runs/2026-11-16/h3/equivalence.json).
- Replay Nov 16 (last night, REPLAY): 0 intents armed; max RVOL 1.39 (AAPL) < 1.5; regime DEFENSE.
- Replay Nov 13 (REPLAY): 1 intent NVDA SELL trigger 165.38; as_configured VETOED by R1 (account PENDING), would_trigger false; gate_pinned EXPIRED, 09:45 close 162.285 vs level 162.19.
- Replay Nov 4 (REPLAY): 4 intents (AMD, TSLA, NVDA, META SELL); as_configured all VETOED R1; gate_pinned all EXPIRED on the first bar (no breakdown).
- Replay outputs: runs/2026-11-16/h3/<date>/replay.json; dry run; nothing sent.
- Tests: tests/test_preclear.py (16), tests/test_qca_payloads.py preclear/orb expectations.
