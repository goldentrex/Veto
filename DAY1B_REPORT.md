# DAY1B REPORT — Prompt 04 (K1–K6), 2026-11-17

- Competition account: **PENDING**. sim_trade_account_list (last action) returns 6 paper accounts; zero titles contain Qoder+Challenge. Practice 5297175 present; Global account never touched.
- Policy v1.3 weights (frozen rule exp>0/t≥1→1, exp>0/t<1→0.5, else 0):
  - A **0.5** — wide 101-name ORB, OOS 15 trades/8 days, day-clustered +1.023R/day, t 0.854 (trade t 1.376).
  - B **0** — n 291, −1.811R, t −4.91.
  - C **0.5** — n 423, gap-adjusted fills PRIMARY +0.0497R, t 0.865; deliberate conservative choice after seeing stop-fill +0.081R/t 1.47.
  - D **1.0** — not backtested, unchanged.
  - E **1.0** — 421 OOS weeks, +0.046%/wk, t 1.367 (IS 981 weeks t 1.423).
- Trade frequency / three tickers: combined v1.3 trades **1.23/day** (74 trades, common 60 sessions), **5.31 distinct tickers/week**, **≥3 in 10/13 weeks** (was 0.38/day, 1.69, 5/13 at v1.2). E holds **3 ETFs on 71% of sessions** and buys up to 3 on the first live session — no forced trades.
- K1 **PASS** — E addendum committed before runs; first harness run INVALID (dropped holdings unsold, gross max 142%), declared, fixed, re-run once: Sharpe 0.367, maxDD −14.0%, 2008 −3.5%, 2022 −3.9%; live sleeve + 10 tests.
- K2 **PASS** — wide universe adopted (config/universe.yaml orb_wide 101, preclear arm cap 20); BRK.B excluded ($5B cap floor, mcap unavailable); cycle re-measured: preclear real-data 34.8s.
- K3 **PASS** — combined re-run (common −0.15% vs SPY −3.13%; OOS part +0.62% vs −4.29%, Sharpe 1.005; long C+E Sharpe 0.542, maxDD −7.9% vs SPY −33.7%); report/PRD/risk-policy/one-pager/README at v1.3; cockpit reads v1.3 snapshot; R3/R8/R9 hold with E (R9 trims a fully deployed 94% overnight); E excluded from 15:50 flatten.
- K4 **PASS** (script) — scripts/qca_release.py: dry-run prints the exact 21-op diff; --apply is user-only and **NOT RUN**; 7 unit tests; never cron, never trading-on.
- K5 **PASS** — flatten works from broker JSON alone (--broker + --flatten-scope all); dedicated Nov 27 12:45 ET manual schedule payload + 4 tests. Still local-file-dependent: account pin (state/account.json), packaged config, preclear docs/ledger (rebuilt from broker remarks); shared preclear/fan-out/sentinel state needs durable storage before cron. The half-day flatten itself needs only broker state + packaged config.
- K6 **PASS** — submission/deck-outline.md: 10 slides, one line each, mapped to the four criteria, blanks for unproduced competition numbers; no slides rendered.
- --verify (read-only, run): cloud still source **1e95765 / v1.1** on all 5 templates, VETO_TRADING_ENABLED=false; 7 schedules manual; **preclear and flatten-halfday missing**; 23 mismatches (5 source_commit, 5 policy_version, 5 files, 7 phase prompts, 1 orb template_id). Exit 1 = stale, as expected.
- Cloud credits: **14.35** cumulative measured; 0.00 new this session; no cloud write attempted (refresh remains host-blocked; release script is the user's path).
- Tests: 387 pass; tsc --noEmit clean. Commits pushed: 0c6200e/9e480d6 (K1), 7331b2b (K2), aab49e5 (K3), b348830 (K4), f8ff3ec (K6).

## Only you can do these before 22:15 SGT (09:15 ET, Tue Nov 17)
1. Find the competition account in the moomoo app (Discover → Paper Trade → Competition → Ongoing, "Moomoo X Qoder AI Paper Trading Agent Challenge"); verify exactly one US Qoder+Challenge title with $100,000 and pin its ID in state/account.json — never practice/Global as fallback.
2. Run `python3.11 scripts/qca_release.py --apply` (review the dry-run diff first): uploads HEAD source, re-points 5 templates, creates preclear + flatten-halfday, runs 9 manual phase tests + 1 fan-out probe (~≤25 credits expected, cap 150). It never sets cron and never enables trading.
3. Authorize vault credential inspection and narrow the Moomoo OAuth scope (accid:*) to practice + competition IDs once pinned.
4. Decide go-live: today is shadow mode per plan; stage-1 human-approved orders earliest Wed Nov 18 after E's first rebalance is verified. trading_enabled stays false until you say otherwise.
5. Optional: add a fine-grained GitHub token (contents:write, this repo) to a QCA vault for durable cloud ledger persistence; without it, cloud runs stay stateless and manual.