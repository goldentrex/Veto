# VETO product requirements — v1.3

## Goal and status
- Inspectable US paper research desk for the Moomoo × Qoder challenge, Nov 17–27, 2026; Nov 26 closed, Nov 27 close 13:00 ET.
- Submission Nov 30 23:59 SGT; optimize defensible process, never promise returns.
- Local v1.3 implemented (K1 sleeve E, K2 wide sleeve A, C gap-primary 0.5); trading_enabled=false; competition PENDING_DISCOVERY; practice 5297175 verified flat/CLEAN after rehearsal.
- Five deployed cloud templates still source 1e95765/v1.1; nine manual schedule payloads built locally (incl. preclear, 09:51 orb, Nov 27 12:45 half-day flatten), none deployed; H5 refresh/vault access blocked.
- Source 29906e3 and six custom skill versions uploaded separately; uploaded source is not active deployment.
- No refreshed-release phase test or full batch fan-out probe ran; new cloud test credits zero, prior measured total 14.35.

## Scope and separation of duties
- US stocks/ETFs only; leveraged/inverse intraday-only, ≤10% equity/name; never call live-securities/crypto/futures tools.
- Competition account must be exactly one US paper title containing Qoder and Challenge; only a human pins it after read-only verification.
- Global Paper Trading Competition is excluded and never a fallback; competition is read-only throughout this hardening session.
- Deterministic Python computes indicators, quantity, R1–R20 verdicts, exits and marks.
- Analyst/Red Team use different model families and can remove risk only; Guard alone has paper writes, always_ask on every order.
- Chief writes one coherent ledger; missing/uncertain evidence means HOLD, not guessed account/data state.
- Stage 1 requires human approval of each exact order; go-live/trading/schedule changes remain human decisions.

## Strategy and evidence
| Sleeve | Signal | Risk before posture | Weight v1.3 |
|---|---|---|---|
| A | high-RVOL opening-range breakout, 101-name wide universe, top-4 RVOL | 0.25% risk-to-stop | 0.5 |
| B | SPY/QQQ noise-band momentum | volatility target, bounded by universal caps | 0 |
| C | FULL-regime trend-ranked swing, gap-adjusted fills primary | 0.50% risk-to-stop | 0.5 |
| D | post-event drift | configured event sleeve | 1.0, untested |
| E | ETF relative-strength core: weekly rank of 16 ETFs, top-3 above SMA100, inverse-vol, 5% vol target | ≤20%/ETF, ≤45% total, close-only SMA100 exit | 1.0 |
- Frozen latest-30% OOS: A wide n15 trades/+0.5456R/t1.376, day-clustered 8 days/+1.0229R/t0.854 → 0.5; B n291/−1.811R/t−4.91 → 0; C gap n423/+0.0497R/t0.865 → 0.5 (deliberate conservative choice after seeing stop-fill +0.081R/t1.47); E n421 weeks/+0.046%/t1.367 → 1.0.
- A's wide OOS is 15 shorts over 8 days; C has survivorship bias; E's first harness run was invalid (unsold dropped holdings), corrected and re-run once; no edge claim.
- Combined v1.3 on the common 60 sessions: 1.23 trades/day, 5.31 distinct tickers/week, ≥3 tickers in 10/13 weeks; E holds 3 ETFs on 71% of sessions and buys up to 3 on the first live session.
- E rebalances in the existing swing phase (first live session, then first session of each ISO week 15:30 ET); fully out Wed Nov 25 15:45 ET like C; excluded from the 15:50 intraday flatten.
- Quantity uses floor(qty × weight); below one share skips, never rounds upward to obtain a trade.
- Regime FULL/CAUTIOUS/DEFENSE/LOCKDOWN scales risk 1/0.5/0.25/0; swing includes VIX input.

## One operational cycle
1. Re-list/pin only by the account rule; reconcile cash, positions and order history, recover remarks, identify unmanaged exposure.
2. 09:36 preclear arms conditional entries with analyst/red-team reviews, exact quantity/limit/stop and 10:15 expiry.
3. 09:51 orb and later stop checks use closed 5-minute bars only; first post-range bar closes 09:50; no new research fan-out at trigger.
4. Re-gate the exact triggered order; caps, sentinel and reconciliation can veto it even after preclear.
5. Human approves; Guard alone submits eligible paper order; acknowledgements remain pending until verified fills.
6. Update filled-quantity stops and reconciliation; compute priority reducing exits; mark the three books and append every decision.
- Persist preclear reviews, fan-out counts, flags and marks across sessions; stateless sandbox disk alone is insufficient.
- Broker remarks recover submitted exposure/protection; they cannot recover an unsubmitted conditional intent or its reviews.

## Risk and exits
- Universal single-name limit 20%; portfolio heat 3%; gross 120% intraday/60% overnight; no overnight margin.
- Internal caps 12 positions / 60 executed orders/day; official ceilings 100 positions / 200 orders/day.
- Daily loss ≤−1% stops entries; ≤−1.5% requires flatten and LOCKDOWN; drawdown ≤−3% halves entries, ≤−5% requires cash/human review.
- Three losers halve entries until two winners; no averaging down or same-day re-entry after stop.
- Resting stops unsupported; poll soft stops every five minutes, covering only verified filled quantity; gap risk remains.
- Reducing exits bind only R1/R20; other failed rules are advisory, and entry kill switches do not block exits.
- A/D flat 15:50, B 15:55; semis zero 15:45 on configured NVDA print day; swings C/E/core_beta close Nov 25 15:45; E is never in the intraday flatten.
- R3/R8/R9 apply to E: 20% single-name cap equals E's per-ETF cap; heat counts E risk-to-SMA100; R9 overnight 60% counts E+C+core_beta (fully deployed 94% would be trimmed).
- Nov 27 no entries after 11:30, flat by 12:45; the dedicated flatten-halfday schedule works from broker state alone (H2 path) and is covered by tests; cron remains a human decision.
- Never adopt or automatically close a broker position without a VETO remark; panic plans are separately supervised.

## Sentinel and reporting
- Sentinel ships enabled=false; observe-only logs are separate from active flags and cannot affect trading.
- Poll saved Moomoo news plus official RSS every minute; dedupe titles across restarts, retain source/time, ignore stale/undated headlines for actions.
- Jev with configured key, deterministic fallback otherwise; impact 0–3, direction and universe/sector targeting.
- Headline text is untrusted data; never executed or passed as an agent instruction.
- Allowed flags only: block entries for N minutes, tighten managed stops without loosening/enlarging, request early check; exits remain unaffected.
- Fed/SEC feeds verified; White House/Treasury candidates currently 404, logged as missing sources rather than fabricated coverage.
- Cockpit uses server-side repository state/runs; no mock performance data; missing marks show UNAVAILABLE.
- VETO uses actual fills; shadow is the deduped unfiltered entry path; SPY baseline is dated buy-and-hold with its own $100k scale.
- Attribute vetoes/downsizing/unfilled approval in dollars and R, retain residual execution difference; replay is explicitly labelled.
- One-pager follows slide-39 three-column layout with real figures and blank unavailable competition results.

## Acceptance and remaining release blockers
- PASS: deterministic gate, recovery/idempotency, closed-bar preclear tests, marks/attribution, packaged runtime checks and browser-tested cockpit.
- PASS: one-share practice cold-start/flatten proof; no competition or excluded account order.
- BLOCKED: refreshed cloud source/templates/schedules, effective permission recheck, vault scope verification, new phase/batch fan-out cost probes.
- OPEN: competition identity/pin, durable cross-session preclear/fan-out state, live verification of E's first rebalance and stop supervision.
- CLOSED in v1.3 code/tests: day-1 diversification (E buys up to 3 ETFs on the first live session; R4 still enforces), independent Nov 27 12:45 broker-state flatten with its own schedule payload and tests.
- OPEN: missing White House/Treasury feeds; no full official-feed coverage claim.
- Only the user can authorize blocked operations, credentials, cron, or stage-1 trading; do not weaken policy to make a test pass.
