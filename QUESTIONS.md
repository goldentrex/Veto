# QUESTIONS.md — overnight build (Day 0, Mon 16 Nov 2026)

Defaults chosen autonomously per prompt 01 ("when you would ask a question, write it here
with the default you chose, and continue"). Newest decisions at the bottom of each section.

## TOP BLOCKER — no live Moomoo / QCA connectors tonight (read first)

**The Moomoo OpenAPI MCP connector is NOT installed in this Qoder session.** A full scan of
the 145 available MCP tools found zero `quote_*` / `sim_trade_*` / Moomoo tools. The Qoder
Cloud Agents (QCA) connector is also absent. The user subsequently supplied `.env.local` with
QODER_PAT and TYPESAFE_API_KEY; M7 queried the read-only model catalog. Keys are never printed.
Moomoo OAuth/account discovery remain blocked, so **NO orders tonight** still applies.

Consequences, and the defaults I chose:
- **M0a (enumerate live tools):** cannot be done live. Default: discover tool names from the
  official Moomoo docs + the organisers' slides and mark everything doc-based / UNCONFIRMED.
  See `docs/moomoo-mcp-tools.md`.
- **Account discovery:** cannot list paper accounts. Default: **place NO orders at all
  tonight.** Competition account ID is left as a placeholder `PENDING_DISCOVERY` in
  `config/policy.yaml`; `TRADING_ENABLED=false` ships pinned. See `docs/accounts.md`.
- **M0d (order-type smoke test):** live test SKIPPED (no connector, no trade:write, no trading
  password). BUT the resting-stop question is now **ANSWERED from the official docs**: the
  `moomoo-sim-trading` CLI reference supports **only `market` and `limit`** order types — no
  stop / stop-limit / trailing / conditional. Default: **`STOP_ORDERS_SUPPORTED=false`
  (CONFIRMED, upgraded from UNVERIFIED)** → R16 stops are **soft stops** polled every 5 min from
  `state/stops.json`. Whether the MCP connector exposes more types than the CLI is still
  UNCONFIRMED; assume market+limit until a live test. The brief's contingency applies: "if you
  cannot identify the competition account … place NO orders … skip M0d and the order part of
  M10 … continue with everything else." See `docs/order-smoke-test.md`, `docs/moomoo-mcp-tools.md`.
- **M10 (live data and practice-account 1-share round trip):** both remain BLOCKED/SKIPPED.
  All seven phases ran on explicitly synthetic data at fixed November 17 ET clocks; zero
  orders or send-eligible proposals. `runs/2026-11-17/dryrun.jsonl` records the offline decisions
  and practice SKIP. This does not satisfy the live-data portion; no account state was queried.
- **M0e (model bake-off):** this session runs as a single model; I cannot spawn Qwen4-Max /
  Ultimate / DeepSeek-V4-Pro as separate billed agents (subagent types are disabled in this
  runtime). Default: do NOT fabricate bake-off results. Provide the bake-off task + harness
  in `docs/model-bakeoff.md` for you to run, and record the limitation in PROGRESS.md.

**Why I did not auto-install the connector:** installing `moomoo OpenAPI` triggers an
interactive Moomoo OAuth login that a sleeping user cannot complete, and order placement
needs `trade:write` + a trading password I do not have. Auto-installing app extensions
overnight is an app-config change better left to you. Exact steps are in MORNING_REPORT.md.

## Competition-rule differences from WINNING_PLAN §1 (M0b — flagged at top per brief)

Full verbatim rules in `docs/competition-rules.md`. Differences/additions found vs the plan:
1. **Activity fee cap (NEW):** stock transaction activity fee $0.000166/share sold is **capped at
   $8.30/trade**. Plan omitted the cap. → friction model in `config/policy.yaml` caps it. (D7)
2. **≥3 distinct tickers (SOURCE MISMATCH):** rule appears in the **slides** (§2.2, 40/57) but is
   **NOT in the handbook rules tab**. Kept as R4 (slides are organiser material) but flagged.
3. **40% single-stock cap exception is broader:** handbook adds "**or option exercise**" (plan said
   price moves only). Gate R3 must not veto a breach caused solely by price moves/option exercise.
4. **Weekly marking (NEW):** weekly returns use prices as of **10:00 PM ET each Friday** (not the
   16:00 close). Final ranking still = final day regular close; final-day after-hours excluded.
5. **Options fees:** handbook gives the full schedule (commission $0.65/contract >$0.10 premium,
   $0.15 ≤$0.10, min $1.99/order; platform $0.30/contract; activity $0.00279/contract; regulatory
   $0.015/contract). Plan/slides only said "$1.99 min + $0.30/contract". We trade stocks/ETFs, so
   options fees are documented but not used tonight.
6. **Trading window:** handbook Timeline says "17–28 Nov 2026"; day-by-day (26 Nov closed, 27 Nov
   13:00 ET close) comes from slides §2.3, not the handbook rules tab. Consistent; calendar.yaml
   encodes both and `moomoo trading-days --market US` can verify live.

No other numeric differences: $100k start, margin 50/40 long & 60/50 short, 4.8%/6.0% interest,
200 executed orders/day (cancel/amend excluded), 100 positions, $1 price floor, $500M cap floor,
partial-fill volume×20, reset-card DQ, submission 30 Nov 23:59 SGT — all match.

## OAuth scope tension (FLAG — verify at connector setup)
Handbook §4.1: "Market Data and Watchlists are selected by default." Slides §2.2: check **ONLY**
Market Data + Watchlists; extra permissions "are not needed for MCP access to paper trading
accounts." But the Moomoo MCP marketplace description says trade calls need `trade:write` + a
trading password. **Whether SIM order placement requires Accounts & Orders / Trade Execution is
UNCONFIRMED.** Default: follow the slides (Market Data + Watchlists) for read-only tonight; if the
morning smoke test returns `PERMISSION_DENIED` on `sim order …`, re-OAuth with the trade scopes.
`PERMISSION_DENIED` = server-side entitlement denial, not a missing token (official dictionaries).

## Architecture discovery: CLI vs MCP (D6)
The official skills repo `MoomooOpen/moomoo-agent-hub` (v0.0.3) migrated from OpenD/flat
`sim-trade-*` endpoints to a **`moomoo` CLI** (`moomoo sim …`, `moomoo quote …`). The slides/QCA
path uses the **MCP connector** (`mcp__Moomoo__sim_trade_*`). Both wrap the same BFF IDs. Default:
document both; in QCA the Guard uses MCP tools (vault OAuth) with `permission_policy: always_deny`
on all other templates; the CLI is the local alternative. Neither is installed tonight.

## Decisions log

- D1: Python interpreter = `/opt/homebrew/bin/python3.11` (3.11.10). System `python3` is
  3.14.7 and lacks the deps. All scripts/tests use 3.11. Deps present: pandas 2.0.0,
  numpy 1.24.3, PyYAML 6.0.1, requests 2.28.2; installed pytest 9.2.0, yfinance 1.8.0.
- D2: Yahoo Finance returned HTTP 429 on a bare curl probe. Default: data layer caches to
  disk and accepts Moomoo candle JSON; backtest uses cached data and, if Yahoo stays
  throttled, a clearly-labelled synthetic/sample fallback so the harness still runs. Real
  out-of-sample numbers are only reported from real data; anything else is marked.
- D3: Git remote exists (`github.com/goldentrex/Veto.git`). Default: commit after each
  milestone and attempt push (pre-authorised by the brief). If push auth fails, keep local
  commits and note it.
- D4: Do NOT modify `src/` (the Next.js dashboard) tonight, per the brief. Dashboard fixes
  are prompt 03. The fabricated-metrics audit is recorded in docs for tomorrow.
- D5: Resting stop orders **CONFIRMED unsupported** (official sim CLI = market+limit only).
  Default: R16 implemented as soft stops in `state/stops.json`, polled by the `stops` phase
  every 5 min; `stop_orders_supported: false` pinned in policy.yaml. No resting-stop assumption
  anywhere in the engine or agents.
- D6: Both access paths documented (MCP connector for QCA, `moomoo` CLI locally). Guard holds
  order tools; all other templates `always_deny` them. See "Architecture discovery" above.
- D7: Friction model = $0.99 platform fee/order + sell-side activity fee
  min($0.000166 × shares_sold, **$8.30**) + 2 bps slippage/side (backtest). Round-trip cost
  baseline for R19 edge test ≈ $1.98 + slippage, with the activity-fee cap applied on large sells.
- D8 (resolved M7): `budget:{type:"limit",max_credit_cost:"100.00"}` exists on sessions only,
  not templates/schedules. Default: ~225 credits/day remains a target; scheduled runs use model,
  tool-round, timeout and concurrency limits. No invented schedule-budget field.
- D9: All schedules are manual-trigger drafts. The API creates schedules active and has no
  create-paused field; cron is enabled only by a human after smoke testing. Actual model IDs and
  supported efforts are validated against docs/qca-models.json.
- D10: MCP tool config names and unenumerated live/crypto/futures tools remain UNCONFIRMED.
  Default: deployment BLOCKED until all dangerous tools are explicitly hidden, and permissions
  checked. Bash access and a prompt are not credential isolation. Never give non-Guard agents an
  order-capable CLI credential. No live-securities/crypto/futures calls even for verification.
- D11 (resolved M10): ORB cron from the plan was 09:36, but unsupported resting stops require
  a completed 15-minute opening range. Shipped draft now uses 09:46; no live schedule changed.
  Keep stops manual with no positions (96 sessions/day otherwise).
- D12 (M8 BLOCKED): downloading the official Moomoo skill tarball was denied by workspace
  security policy (Untrusted Code Integration). Do not retry through another channel. Default:
  package only the six local custom skills; require human confirmation for official packages.
  Official source revision discovered read-only: 9e4554621f03f266cb495abec16261b34f565ae1.
  Exclude moomoo-trading and moomoo-crypto; never run their commands. No official ZIPs fabricated.
- D13: M8 commit/push also denied by the classifier, which described external extraction despite
  the generator only packaging canonical local VETO files. No staging or commit occurred. Default:
  retain custom sources/ZIPs locally and do not retry the denied publication; report the blocker.
- D14 (M10 PARTIAL): no verified live market/account input exists. Default: label all eight cycle
  records synthetic (seven phases plus one postmortem recheck); practice SKIP is the ninth dryrun
  record. ts is actual logging time, now_ts/now_et are simulated November 17 clocks. No orders.
  Postmortem attribution is UNAVAILABLE, not zero; signed live savings cannot be established.
- D15 (RELEASE BLOCKED): broker sender, durable pending/partial-fill/filled-stop reconciliation,
  unique execution idempotency and cloud state continuity are not validated. Candle timestamps
  are not verified live quote timestamps; one saved kline file cannot represent both daily and
  intraday histories. Complete loss, earnings, swing and half-day exits remain incomplete; R5/R8
  may obstruct exits and the kill switch blocks all sends. Default: no unattended deployment;
  use separately approved direct paper-account manual control if a position needs protection.
- D16: local validation is 219 passing tests, of which 14 require unpublished M8 package sources.
  Publishable core validates independently with 205 tests. Default: disclose both numbers and
  leave denied files untracked; do not imply the remote clone contains the six packaged skills.
  Credit total remains unknown; review actual QCA billing before authorizing paid sessions.

## Prompt 02 decisions
- N0: current MCP catalog has 145 tools and zero Moomoo quote/sim_trade tools. Branch exactly
  per brief: skip N1/N4/broker operations; continue other sources, mock execution, safe drafts/UI.
- N0 publication: Prompt 02 explicitly reauthorizes committing/pushing the six own skill folders,
  archives, package generator and package tests; this supersedes D13's lack of user confirmation.
  Host policy nevertheless denied the package commit/push; git log confirms neither ran.
  Those session-staged package files were unstaged without deleting content and remain local.
  Do not retry denied publication/upload through a different channel. Official download stays blocked.
- N0 clock: actual machine UTC is November 16 while the requested competition session is November
  17. Data reports use observed source timestamps; no market-open or future-data claim inferred.
- N5 branch: without actual broker inventory/OAuth, do not attach Moomoo or launch broker-facing
  sessions. Prepare credential-free, manual-only templates; paid tests require measured usage.
- Prompt 02 authorizes dashboard changes; D4's earlier no-src-edit restriction applied to Prompt 01.
## Prompt 02 — second session (connector present, 104 tools)
- N1 accounts: sim_trade_account_list shows 7 paper accounts and exactly one US (5297175, "US Margin
  Account [Paper Trading]", $1,000,000). No "Qoder AI Trading Agent Challenge" account is listed.
  Default: 5297175 pinned as PRACTICE (it cannot be the $100,000 challenge account); competition_id
  stays PENDING_DISCOVERY so R1 fail-closes every competition send. Question for you: does the
  challenge account appear only after kickoff (Discover → Paper Trade → Competition → Ongoing)?
  Re-run sim_trade_account_list after 22:30 SGT and pin it.
- N1 live tools: account_authorized_trd_accs/account_funds are live-securities tools; not called,
  even read-only, so the competition account was not searched there.
- N1 remark: host classifier blocks order remarks that look like hex hashes. Default: idempotency
  keys are short readable slugs (veto:<date>-<phase>-<symbol>-<seq>), never hex.
- 2026-11-17 account correction (user): competition = US paper account whose title contains "Qoder"
  and "Challenge" (organisers: "Moomoo X Qoder AI Paper Trading Agent Challenge"), exactly one match.
  "The 3rd Global Paper Trading Competition" is excluded (id unknown; not listed at 14:20 ET).
  Default: discovery reports only, a human pins. Cloud release with the new premarket prompt not yet
  re-uploaded; deployed schedules stay manual and run the previous tarball.
## Prompt 03 — Day-1 hardening (Tue 17 Nov)
- H1 data: Moomoo quote_history_kline has 5-min bars but 370 bars/call → ~1,000 MCP calls for 20 symbols x 2y.
  Default: not pulled (protocol 734d4e3); A stays on yfinance's 60 days. Question: pull via the `moomoo` CLI
  overnight, or sign up for a free deeper source (Polygon free tier, Alpha Vantage, Tiingo)? None used.
- H1 weights applied mechanically: A 1.0 (n=4, one day), B 0, C 1.0 (t 1.47; 0.5 under gap-adjusted fills).
  Default: no override. Question: you may want C at 0.5 given the gap sensitivity and survivorship bias.
- H1 frequency: A+C backtests to 0.38 trades/day and 1.69 tickers/week (3+ tickers in 5 of 13 weeks).
  Default: no parameter changed; R4/day-1 check stays the guard. Question: add a core_beta SPY/QQQ leg on day 1
  to satisfy >=3 tickers, or accept the risk?
- H3 trigger timing: with soft stops the OR is 15 min, so the first breakout bar (09:45) is only closed at 09:50,
  after the 09:46 orb run. Default: backtest-faithful first post-OR bar; orb at 09:46 logs "waiting", the
  09:50/09:51 stops run triggers or expires. Question: move orb to 09:51 so the trigger lands in the orb run?
- H3 top_n: the backtest takes the top 4 by RVOL among names that broke out, so preclear arms up to 10 names
  (max_armed) and cuts at trigger time. Default: reviewers see up to 10 intents in one fan-out.
- H3 replay: Nov 16 armed 0 intents (max RVOL 1.39 AAPL < 1.5, regime DEFENSE). Default: also replayed Nov 13
  and Nov 4 to exercise the path; reviews skipped in the gate_pinned variant (no LLM in a replay).
- H4 "6 shadow proposals": Nov 16 shadow.jsonl had 8 real rows: 5 SPY SELL 10 entries (one P0001 idea re-proposed
  every cycle) and 3 exits wrongly shadowed (bug, fixed: only entries are shadowed now). Default: the 5 entries
  fold into 1 shadow position (4 repeats while it was open), exits excluded; backfill labelled REPLAY.
- H4 baseline capital: $100,000 (competition capital) from the first 5-min open on 2026-11-17. The VETO book is
  1-share, so each dashboard curve has its own $ scale. Question: baseline on the same notional as VETO instead?
- H4 shadow exits: modelled with the live rules (soft stop from the bar after entry, A/D flat 15:50, B 15:55,
  C marked). Default: entry-bar range ignored (intrabar order unknown); gaps fill at the bar open.
- H5 partial: uploaded source 29906e3 and six custom skill versions; host blocked template/schedule updates
  and credential-list access. Default: no retry through another channel, no old-release tests presented as
  refreshed-release validation; five templates remain 1e95765/v1.1, seven schedules manual, preclear absent.
- H5 vault: the API documents mutable refresh.scope, but credential discovery was denied. Default: leave
  scope unchanged; the user must authorize credential access/narrowing and approve the release refresh.
- H6: official CLI --no-browser still requires a human OAuth callback; paper orders submit immediately.
  Default: document only, no installation or auth; end-to-end seconds UNMEASURED, retain MCP Guard.
- H7 sources: Fed and SEC RSS worked; configured White House/Treasury candidates returned HTTP 404.
  Default: log source failures, never substitute third-party headlines as official; sentinel stays disabled.
- H7 Moomoo: saved ten actual news_search titles/timestamps (English request returned mixed languages).
  Default: poll this fixed capture, not an unattended credential-bearing CLI; disclose that it is not live refresh.
- H7 observation: completed 3600.01 seconds and 60 polls; zero new headlines/active flags after initial dedupe,
  120 White House/Treasury 404 errors. Default: retain actual logs; full official-feed coverage remains FAIL.
- H8 archive removal: git rm -r archive/mock-ui was host-blocked before execution. Default: preserve it,
  do not retry deletion through another tool; active cockpit/one-pager use no archived mock data.
- H8 browser: mixed dev/build cache caused React prefetch failures; isolated dev cache validates navigation.
  Default: retain existing servers; fullscreen unavailable in the in-app browser, graceful fallback verified.
  Follow-up: trusted F-key fullscreen entry/exit passed in a fresh isolated Chromium profile.
- H8 snapshot: cold-start proof restored the older dashboard policy snapshot. Default: regenerated it from
  local v1.2 config without fetching market/account data; deployed cloud remains v1.1.

## Prompt 04 — strategy breadth (K1–K6, Nov 17)
- K1 sleeve E: first harness run never sold holdings dropping out of the top 3 (max gross 142%) → declared
  INVALID in the addendum, fixed harness + live generator, committed before the single corrected re-run.
  Default: corrected run is the one evaluation; no parameter was changed after seeing results.
- K1 E gate context: 544 VETOs are the R2 $10 internal floor on dividend-adjusted historical closes
  (XLK/XLF/XLU 2010–12, XLE Mar 2020, XLB 2010); all 2026 closes ≥$44. Default: historical artifact, no live
  blocker, no policy weakening; E backtest has no regime gate (live LOCKDOWN blocks via R8) — declared.
- K2 wide A: BRK.B excluded by the $5B cap floor (mcap unavailable). Default: disclose exclusion, never
  fetch a substitute cap to force inclusion; day-clustered t 0.854 → weight 0.5 as registered.
- C weight: gap-adjusted fills now PRIMARY (0.5), a deliberate conservative choice made after seeing both
  numbers (stop-fill t 1.47 vs gap t 0.865). Default: recorded as such in policy changelog and report.
- K3 combined: weights scale sleeve pnl linearly; fixed per-order fees not rescaled. Default: disclosed
  approximation in combined_v13_results.json and the report; no claim of exact fee accounting.
- K4 release: template update uses POST /templates/{id} (merge-patch like schedules); the docs URL now 404s,
  so the method is UNCONFIRMED. Default: --apply surfaces the HTTP error and stops, no alternate route;
  --verify is GET-only and was run (cloud 1e95765/v1.1, preclear + flatten-halfday missing, 23 mismatches).
- K5 shared state: flatten-halfday needs only broker JSON + packaged config; everything else still depends
  on local files (see DAY1B_REPORT). Default: no autonomous cron until durable shared state exists.
- K6 deck: skeleton only, blanks for unproduced competition numbers. Default: no slides rendered today.

## Prompt 05 — agent desk v2 (D1–D7, Nov 17)
- D1 committee scope: applies to sleeve A entries and any proposal carrying meta.committee outputs;
  C/E/core stay deterministic code. Default: policy committee.applies_to_sleeves ["A"]; preclear arming
  is exempt (reviews come after arming; the committee combines at trigger); rehearsal probes exempt.
- D1 require_review=false (backtest/test mode) skips the committee entirely. Default: kept for the
  top_n/backtest-faithful tests; live policy has require_review true.
- D1 fan-out cap: unchanged 6/day; now also enforced in code at review time (preclear doc review_cap).
  Projection 184.8/day high < 225 → no intent cut. Real fan-out measurement NOT RUN (cloud stale).
- D1 challenger model: gfmodel (GLM-5.3-Flash, 0.1x) vs champion dfmodel (DeepSeek-Flash, 0.1x) —
  different family, same price factor. Default: cheapest different-family model in docs/qca-models.json.
- D3 lessons persistence: release source archive (state/lessons.md added to SRC_PATHS). Default: no
  broker-independent store built; cloud visibility test NOT RUN until release applied.
- D6 earn-step source: runs/<date>/marks.jsonl last veto P&L per session (REPLAY points only for dates
  with no live point), fallback orders.json realized per ET date. Default: never a local step file.
- D6 tier backtest: linear risk rescale of committed real-data sleeve series (K3 methodology); R10
  intraday truncation not modelled from daily series. Default: disclosed approximation, both tiers.

## Prompt 06 (tonight prep, 2026-11-17)
- T5 treasury feed: old /news/press-releases/rss 404; ?format=rss returns HTML. Default: official
  https://home.treasury.gov/rss.xml (200, RSS verified). white_house -> /news/feed/ (200).
- T3a cleanup: DELETE template/schedule returns 405 (host-blocked). Default: schedule paused (200),
  throwaway template left inert (manual-only, no active schedule); recorded, not retried.
- T3a reuse_session: PERSISTS but reuses ONE session (conversation continues). Default: keep schedules
  manual; preclear->orb cron only after adopting reuse_session chain or git sync (docs/qca-notes.md T3c).
- T2 bridge cost: no local credit hook. Default: reported as not measurable, 0 cloud credits.
- Mode A tonight: account still PENDING_DISCOVERY at prep time. Default: NO-GO; Mode C ready, Mode B
  ready after user applies the release; runbook documents the user-only go-live steps.
