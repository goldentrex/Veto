# VETO — Winning Plan (Moomoo x Qoder AI Paper Trading Agent Challenge)

Written Mon 16 Nov 2026, ~22:30 SGT. Companion to `SLIDES_MASTER_GUIDE.md`.
Prompts for Qoder live in `prompts/`.

---

## 0. The one-paragraph strategy

Raw return is 25% of the score and it is judged as **risk-adjusted** return over only
~7.5 sessions. With eight daily data points, Sharpe is decided by *not having a bad day*.
So VETO is built as a **low-volatility, mostly intraday, regime-gated momentum desk**
whose every number is computed by deterministic Python, with LLM agents used only for
what they are good at: reading evidence, arguing against a trade, and writing the log.
The other 75% (strategy/risk design, Qoder usage, reuse/docs) is won by making that
process inspectable: a rulebook, a gate script, an adversarial Red Team on a different
model family, a real shadow ledger of vetoed trades, and a dashboard with no mock data.

**Design rules that follow from this**

1. Code computes, LLMs judge. No LLM ever does arithmetic, sizing, or rule checks.
2. Judgment can only *remove* risk. Red Team and Jev may veto or downsize, never upsize.
3. One writer. Only the Guard agent holds order tools; every other agent has them denied.
4. Flat by default. Intraday sleeves close before the bell: no overnight interest, no gap risk.
5. Missing or stale data means HOLD. An order ID is not a fill. An alert is not a stop.
6. Every decision is logged, including SKIP / HOLD / VETO, with the rule that caused it.

---

## 1. Facts checked tonight (and what is still unverified)

| Topic | Finding | Status |
| :-- | :-- | :-- |
| Trading window | Tue 17 Nov – Fri 27 Nov (Thu 26 closed, Fri 27 closes 13:00 ET). **Tonight's US session (22:30 SGT) is Day 0: a free live-market rehearsal on a practice paper account.** | From slides |
| Final ranking price | Regular-session close of the final day; final-day after-hours trades excluded | Handbook (summary-level read) |
| Stock fees | $0 commission + **$0.99 platform fee per order**; sell-side activity fee $0.000166/share | Handbook (summary-level) |
| Fills | Partial fills when market volume × 20 < order quantity | Handbook (summary-level) |
| 40% cap | Breaches caused only by price moves do not count; cancelled/amended orders do not count toward the 200/day | Handbook (summary-level) |
| Shorting / margin | Allowed (60% / 50% short margin, 6.0% p.a.) | Handbook (summary-level) |
| Submission | Qoder-generated deck + runnable agent package, 30 Nov 23:59 SGT; top 10 present 8 Dec | Handbook (summary-level) |
| **Resting stop orders** | **Conflict.** Slide 69 shows 6 order types incl. stop and trailing stop. Alwin's own playbook says the paper API supports limit and market only. | **Must test tonight. Decides monitoring cadence.** |
| Moomoo MCP tool names | Official tool list is JS-rendered; could not be read. Known prefixes: `quote_*`, `sim_trade_*`. | **Qoder must enumerate tools live and write `docs/moomoo-mcp-tools.md`.** |
| QCA Forward guide (`kqcedzh3.qwenwork.page`) | 404 | Use docs.qoder.com instead |
| Order types guide | 401 (needs login) | Open it in your own browser |
| QCA API | Base `https://api.qoder.com/api/v1/forward`, `Authorization: Bearer pt-…`; schedules support `cron` (5-field + IANA tz), `interval` (min 1 min), `once`, `manual`; `timeout_ms` default 300000; `session_mode: reuse_session`; per-session `budget.max_credit_cost`; templates take `mcp_servers`, `skills` (≤20), `multiagent: {type: coordinator, agents: […]}`, and per-tool `permission_policy` (`always_allow / always_ask / always_deny`) | docs.qoder.com |

The handbook was read through a summarising fetch. Before relying on any number above,
Qoder should re-read `https://moomoo-qoder-challenge-rgkelnyuzbm.qoder.website/` and copy
the rules verbatim into `docs/risk-policy.v1.md`.

---

## 2. Literature review → what we actually take from it

### 2.1 Discretionary masters (setups, behaviour)

| Source | Core idea | What VETO uses |
| :-- | :-- | :-- |
| Livermore, *Reminiscences* / *How to Trade in Stocks* | Trade pivotal points with the trend; add only to winners; sit tight | No averaging down, ever. Pyramids only at a new buy point with total risk flat or lower |
| Darvas, *How I Made $2,000,000* | Box breakouts, stop under the box | Base-and-break setup definition |
| O'Neil, *How to Make Money in Stocks* (CAN SLIM) | Leaders in leading groups, volume-confirmed pivots, cut at 7–8% | Volume ≥1.5× 50-day on breakout; hard maximum loss per position |
| Weinstein, *Secrets for Profiting in Bull and Bear Markets* | Stage analysis; only buy Stage 2 | Universe filter: price > 30-week MA, 30wk rising (the screener from slide 65) |
| Minervini, *Trade Like a Stock Market Wizard* | Trend template, VCP, risk first, "progressive exposure" | Trend template as the swing eligibility test; size up only after wins, down after losses |
| Oliver Kell, *Victory in Stock Trading* | Cycle of price action: Reversal Extension → Wedge Pop → EMA Crossback → Base n' Break; 10/20 EMA | Swing setup library (same as Alwin's reference playbook, so judges recognise it) |
| Qullamaggie (Kristjan Kullamägi) | Breakouts, episodic pivots, tight stops at low of day, trail 10/20 MA | Episodic pivot = our post-earnings gap rule; low-of-day stops |
| Turtles (Dennis/Eckhardt; Covel, Faith) | Donchian breakouts, ATR ("N") unit sizing, portfolio heat limits | Size = risk ÷ stop distance; heat cap; correlated-unit limits |
| Schwager, *Market Wizards* (PTJ, Seykota, Druckenmiller, Raschke) | Defence first, 5:1 skew, cut losses, size only when right | Minimum 2R reward-to-risk at entry; daily loss stop |
| Connors & Raschke, *Street Smarts*; Connors RSI-2 | Short-term mean reversion in uptrends | Only as a *regime* tool: in CHOPPY regime, ORB sleeve is switched off |
| Aziz, *How to Day Trade for a Living* | Stocks in play, relative volume, VWAP, ORB | Stock-in-play selection for the ORB sleeve |
| Douglas, *Trading in the Zone* | Think in probabilities; execute the process | The agents' job is process, the ledger proves it |

### 2.2 Systematic / academic (where the measurable edge is)

| Source | Finding | What VETO uses |
| :-- | :-- | :-- |
| Zarattini, Barbon & Aziz (2024), "A Profitable Day Trading Strategy for the U.S. Equity Market" (SSRN) | 5-minute opening-range breakout restricted to high relative-volume "stocks in play", stop at 10% of ATR, exit at close | **Sleeve A.** Published results are backtests and friction-sensitive, so we re-test it ourselves out of sample |
| Zarattini, Aziz & Barbon (2024), "Beat the Market: An Effective Intraday Momentum Strategy for SPY" | Enter when price leaves a time-of-day noise band; trail with VWAP; volatility-target the size | **Sleeve B** on QQQ/SPY |
| Gao, Han, Li & Zhou (2018), "Market Intraday Momentum" (JFE) | First half-hour return predicts last half-hour return | 15:30 ET confirmation rule for holding Sleeve B to the close |
| Jegadeesh & Titman (1993); Moskowitz, Ooi & Pedersen (2012) | Cross-sectional and time-series momentum | Swing ranking; regime definition |
| Clenow, *Stocks on the Move* | Rank by annualised regression slope × R², ATR risk parity, index trend filter | Swing ranking formula |
| Bernard & Thomas (1989) | Post-earnings-announcement drift | **Sleeve D**: trade the day *after* NVDA, never the print |
| Moreira & Muir (2017), "Volatility-Managed Portfolios" | Scaling exposure inversely to recent variance raises Sharpe | Portfolio-level volatility target |
| Ariel (1990); Lakonishok & Smidt (1988) | Pre-holiday sessions have abnormally positive returns | Small tilt only: allow core beta on Wed 25 and Fri 27 if regime agrees |
| Kelly (1956); Thorp | Growth-optimal fraction | Used only as an upper bound. We have no calibrated win probabilities in 8 days, so sizing is fixed-fractional |
| Van Tharp, *Trade Your Way to Financial Freedom* | R-multiples, expectancy, position sizing is the system | All P&L logged in R; expectancy and R-distribution on the dashboard |
| Carver, *Systematic Trading* | Vol targeting, combine simple forecasts, do not over-fit | Few parameters, fixed before trading, versioned |
| López de Prado, *Advances in Financial ML*; Bailey et al. on backtest overfitting | Most backtests are false discoveries; separate tuning from evaluation | Frozen train/test split, parameter count kept tiny, deflated expectations in the docs |
| Taleb | Tail risk dominates | Defined risk only; no naked short options; no leveraged ETFs overnight |

### 2.3 LLM trading agents (state of the art, and its limits)

| Source | Finding | What VETO uses |
| :-- | :-- | :-- |
| TradingAgents (Xiao et al., 2024) | Analyst team → bull/bear debate → trader → risk team | The courtroom pipeline |
| FinCon (Yu et al., 2024); FinMem; FinAgent | Manager/analyst hierarchy, layered memory, verbal self-reflection after outcomes | Daily post-mortem writes "lessons" that are loaded next session; policy versions v1 → v2 |
| Du et al. (2023) multi-agent debate; evidence on correlated errors | Same-model agents tend to agree with each other | **Red Team runs on a different model family than the Analyst** (slide 73: agreement is not proof) |
| Benchmarks of LLM traders (e.g. FinBen, StockAgent-style studies) | LLM-only traders do not reliably beat buy-and-hold and are sensitive to prompts | Signals are deterministic; the LLM is a filter and a narrator |
| Kahneman System 1 / System 2 framing, Jev (TypeSafe AI) | Fast structured judgments (probability, choose-one, rubric score) at ~100–500 ms | Section 6 |

---

## 3. The algorithm

### 3.1 Universe (static config + a Moomoo watchlist named `VETO`)

About 40 names, all ≥ $10, market cap ≥ $5B, tight spreads:
- ETFs: SPY, QQQ, IWM, SMH, XLK, XLF, XLE, XLV, XLY, XLI, XLC
- Leaders: NVDA, AMD, AVGO, MSFT, AAPL, AMZN, GOOGL, META, TSLA, PLTR, ORCL, NFLX, CRM, MU, TSM, LLY, JPM, COST, WMT, UBER
- Hedges (intraday only): SQQQ, TQQQ, SOXL (never held overnight)

The gate re-checks price ≥ $1 and market cap ≥ $500M on every order regardless.

### 3.2 Regime Officer (pure Python, once pre-open and once at 12:00 ET)

Inputs: QQQ and SPY daily closes vs 10/20 EMA, VIX level and 1-day change, breadth
(% of universe above its 20 EMA), yesterday's range vs ATR, the event calendar.

| Posture | Condition | Risk multiplier | Allowed |
| :-- | :-- | :-: | :-- |
| FULL | QQQ > 20 EMA, 10 > 20, breadth ≥ 55%, VIX < 20 | 1.0 | All sleeves, longs |
| CAUTIOUS | QQQ > 20 EMA but breadth < 55% or VIX 20–25 or extended > 2 ATR above 20 EMA | 0.5 | A and B at half size, no new swing entries |
| DEFENSE | QQQ < 20 EMA | 0.25 | B (both directions), A shorts only at half size, no new longs in C |
| LOCKDOWN | VIX > 30 or VIX +25% on the day, or daily loss stop hit | 0 | Exits only |

Event overlay (hard-coded calendar, ET):
- Tue 17 Nov 08:30 Retail Sales: no pre-market orders; normal open.
- **Tue 17 Nov after close, NVDA earnings: by 15:45 ET semis exposure (NVDA, AMD, AVGO, MU, TSM, SMH, SOXL) must be zero.** No options through the print.
- Wed 18 Nov 14:00 FOMC minutes: no new entries 13:45–14:15; stops stay.
- Wed 25 Nov 08:30 PCE, 14:00 Beige Book: same 15-minute blackout; volume thins after 13:00, stop new entries at 14:30.
- Thu 26 Nov: closed, no runs.
- Fri 27 Nov: half day. No new entries after 11:30 ET. **Everything flat by 12:45 ET.** The final ranking uses that day's regular close, so we lock the result rather than gamble on it.

### 3.3 Sleeves

**Sleeve A: Opening-range breakout on stocks in play (intraday, primary alpha)**
- 09:35 ET: for each universe stock, relative volume = first 5-min volume ÷ 14-day average first-5-min volume. Keep the top 4 with RVOL ≥ 1.5 and an opening candle in the trade direction.
- Entry: stop-limit at the opening-range high (long) with a limit 0.1% beyond. Shorts mirror, only in DEFENSE.
- Stop: 10% of ATR14 from entry, floored at the opening-range midpoint distance so it is not inside the spread.
- Exit: stop, or market-on-schedule at 15:50 ET. No targets (the paper's edge comes from letting winners run to the close).
- Risk: 0.25% of equity per trade × regime multiplier. Max 4 concurrent. Notional per name ≤ 15%.
- If the smoke test shows stop orders are not supported: switch to a 15-minute range, enter with marketable limits at the 09:46 check, and the Guard polls stops every 5 minutes with the cheapest model (see 4.3).

**Sleeve B: Index intraday momentum (QQQ, SPY)**
- Noise band at time *t* = today's open × (1 ± mean absolute move from open to *t* over the last 14 sessions), shifted by the overnight gap as in the paper.
- Checked at :00 and :30. Long when price is above the upper band, short (via SQQQ or a direct short, whichever the gate prices cheaper) below the lower band, flat inside.
- Trailing exit: price back through max(upper band, VWAP) for longs.
- Size: target 0.5% daily portfolio volatility from this sleeve; notional = equity × 0.005 ÷ QQQ 14-day daily vol, capped at 35% notional.
- Flat by 15:55 ET.

**Sleeve C: Swing trend (2–5 day holds, small)**
- Eligibility: Minervini trend template + sector in the top 5 of the 11 SPDR sectors by the composite RS score (0.3·R12 + 0.3·R6 + 0.2·R3 + 0.2·R1 vs SPY).
- Ranking: Clenow slope × R² over 90 days.
- Setups: EMA Crossback, Base n' Break, VCP breakout (definitions in `docs/setups.md`).
- Entry: decided at 15:30 ET on a close-based trigger, limit order near the close.
- Stop: structural low or 1.5 × ATR14, whichever is tighter. Reward-to-risk at entry ≥ 2R to the measured target.
- Management: sell half at +2R and move the stop to breakeven; trail the rest on the 10 EMA. Exit before that name's earnings.
- Risk: 0.5% per trade × regime multiplier. Max 4 positions, ≤ 12% notional each, only in FULL.
- All swing positions closed by Wed 25 Nov 15:45 ET (no holding across Thanksgiving into a half day).

**Sleeve D: Post-earnings drift (event)**
- Wed 18 Nov: if NVDA gaps ≥ 1 ATR and holds its 5-minute opening range, treat it as a Sleeve A trade with the gap-day low as a hard stop, and allow carry into Sleeve C if it closes in the top 25% of the day's range. Gap down ≥ 1 ATR: no longs in semis that day; shorts only if regime is DEFENSE.
- Same rule for any universe name reporting during the window.

**Core beta (optional, small):** when posture is FULL at 15:45 ET, hold 15% SPY + 10% QQQ overnight. Zero in any other posture. This also guarantees the ≥ 3 distinct tickers rule from day one.

**Options:** not in v1. Fees ($1.99 minimum + per-contract), the volume × 20 fill rule and the auto-exercise risk outweigh the benefit for an 8-day Sharpe contest. Revisit on Thanksgiving Day with evidence, defined-risk debit spreads only, closed before 15:30 ET on expiry day.

### 3.4 Portfolio risk (all enforced in `scripts/risk_gate.py`)

| ID | Rule | Limit |
| :-- | :-- | :-- |
| R1 | Account pinned; US symbols only; no crypto, futures, non-US | hard |
| R2 | Price ≥ $1, market cap ≥ $500M (internal: ≥ $10, ≥ $5B) | hard |
| R3 | Single symbol notional | ≤ 20% internal, 38% absolute, competition cap 40% |
| R4 | Distinct tickers traded | ≥ 3 by end of day 1 |
| R5 | Executed orders per day | soft stop at 60, hard stop at 180 (cap 200) |
| R6 | Open positions | ≤ 12 (cap 100) |
| R7 | Risk per trade | A 0.25%, C 0.5%, × regime multiplier |
| R8 | Portfolio heat (sum of open risk to stops) | ≤ 3% |
| R9 | Gross exposure | intraday ≤ 120%, overnight ≤ 60%, no margin overnight |
| R10 | Daily loss | −1.0% halt new entries; −1.5% flatten intraday sleeves; LOCKDOWN until next session |
| R11 | Drawdown from peak | −3% halve all sizes; −5% CASH and human review |
| R12 | Losing streak | 3 consecutive losers halve size until 2 winners |
| R13 | Session | Extended hours: limit orders only, exits only. No new entries in the first 5 or last 10 minutes of RTH |
| R14 | Calendar | Event blackouts, Thanksgiving skip, half-day flatten, competition end |
| R15 | Data freshness | Quote older than 60 s or missing field ⇒ HOLD |
| R16 | Every entry has a stop | Resting broker stop if supported; otherwise registered in `state/stops.json` and polled |
| R17 | No averaging down; no re-entry in a name stopped out the same day | hard |
| R18 | Leveraged/inverse ETFs | intraday only, ≤ 10% notional |
| R19 | Friction check | Expected edge in $ must exceed 3 × round-trip cost ($1.98 fees + modelled slippage), else SKIP |
| R20 | Submitted ≠ filled | Order verified via deals/history before the ledger records a position |

The gate is a pure function: `proposal.json + account_state.json + policy.yaml → verdict.json`
(`APPROVE` / `DOWNSIZE` with new size / `VETO`, plus every rule ID evaluated and its value).
Exit code 0 only on APPROVE or DOWNSIZE. It has unit tests for every rule.

### 3.5 Evidence that the process adds value (rule 1 and 2 of slide 37)

- **Baseline 1:** SPY buy-and-hold from the first competition open.
- **Baseline 2 (shadow book):** every proposal the signal engine produced, executed on paper prices with no Red Team and no gate. The difference between VETO's equity and this book *is* the measured value of the veto layer. This replaces the invented "capital saved" numbers in the current dashboard.
- **Backtest:** `backtest/` on free data (yfinance: 60 days of 5-minute bars, 2 years daily). Parameters chosen on the first 40 days, evaluated once on the last 20. Costs: $0.99/order + 2 bps slippage per side. The report states plainly that 20 days out of sample proves little.

---

## 4. Agent architecture (QCA Forward Mode)

### 4.1 Roles

```
            cron (America/New_York)
                     │
            ┌────────▼─────────┐
            │  DESK CHIEF       │  coordinator; runs scripts/cycle.py first;
            │  (cheap model)    │  ends the session at once if NO_ACTION
            └──┬──────┬──────┬──┘
   proposals   │      │      │
        ┌──────▼─┐ ┌──▼─────┐│
        │ANALYST │ │RED TEAM││   different model families; read-only tools;
        │(Qwen)  │ │(DeepSk)││   order tools set to always_deny
        └──────┬─┘ └──┬─────┘│
               └──┬───┘      │
          scripts/risk_gate.py (deterministic)
                  │ verdict.json
            ┌─────▼──────────┐
            │  GUARD          │  the only template with sim_trade write tools;
            │  (cheap model)  │  never originates a trade; verifies fills
            └─────┬──────────┘
                  ▼
        ledger (JSONL) → git repo → dashboard
```

Start with two templates tonight (Desk Chief doing analysis + Guard), exactly as the slides
advise, then split Analyst and Red Team out once the loop is stable. Separation of duties is
enforced by tool permission, not by prompt wording.

### 4.2 One cycle

1. `python scripts/cycle.py --phase <phase>`: calendar check, account snapshot, regime, signals, stop checks. Emits `proposals.json` and an action code.
2. `NO_ACTION` → write one ledger line, stop. This is most cycles and costs almost nothing.
3. For each proposal (max 3): Analyst gathers dated evidence with the Moomoo skills (news, capital flow, technical anomalies, sentiment) and returns a fixed JSON thesis with three invalidation conditions.
4. Red Team tries to kill it: earnings date, sector weakness, crowded sentiment, adverse flow, extension. Returns `KEEP` or `KILL` with evidence. Jev scores are attached if available.
5. `risk_gate.py` rules on it.
6. Guard re-reads the quote, places the order, places or registers the stop, verifies the fill, reconciles positions.
7. Ledger append; compact cycle report to Slack.

### 4.3 Schedule (cron, `America/New_York`, Mon–Fri; the script itself refuses on 26 Nov and after the window)

| ET | SGT | Phase | Model tier |
| :-- | :-- | :-- | :-- |
| 09:15 | 22:15 | `premarket`: regime, calendar, watchlist, RVOL baselines | strong |
| 09:36 | 22:36 | `orb`: Sleeve A entries | strong |
| :00 / :30 from 10:00 to 15:30 | 23:00 – 04:30 | `monitor`: Sleeve B bands, stop checks, reconciliation | cheapest |
| 15:30 | 04:30 | `swing`: Sleeve C decisions | strong |
| 15:50 | 04:50 | `flatten`: close intraday sleeves, verify | cheap |
| 16:10 | 05:10 | `postmortem`: R stats, lessons, shadow book mark, daily report | cheap |

That is about 17 runs per session. If stop orders are unsupported, add a `stops` phase every
5 minutes that runs the script and exits without any LLM reasoning unless a stop is hit.
Set `timeout_ms` to 600000 for `premarket`, `orb` and `swing`; set a per-session
`budget.max_credit_cost`. Delete all schedules after Fri 27 Nov 13:15 ET.

### 4.4 Where state lives

The cloud sandbox is not your laptop. Attach the GitHub repo to the templates; each cycle
commits `runs/YYYY-MM-DD/*.jsonl` and `state/*.json`. The dashboard reads the repo (pull) for
decisions and the QCA API for fleet status. Whether sandboxes can push to the repo and reach
free market-data hosts has to be confirmed in the first cloud test; the fallback is to parse
the cycle report out of QCA session events.

---

## 5. Credits and model routing

Budget: 2,000 now + 1,500 free top-up = **3,500**. Ken's scheduled scout burned 3,313 in
105 hours, so an unmanaged loop would eat everything.

| Bucket | Credits | Notes |
| :-- | :-: | :-- |
| Tonight's build | ≤ 600 | Off-peak discounts make this go far |
| Runtime, 7.5 sessions | ≤ 1,700 | ~225/session; hard cap via session budgets |
| Nightly tuning + dashboard | ≤ 600 | |
| Deck, one-pager, packaging | ≤ 300 | |
| Reserve | 300 | Buy at 50% off only if runtime needs it |

Routing, using the multipliers in your screenshots (these are tonight's off-peak values and
change during the day; I do not know how good each of these models is, so run the
two-minute bake-off in prompt 01 before trusting one):

| Task | Model | Multiplier seen |
| :-- | :-- | :-: |
| Bulk coding overnight (engine, gate, tests, backtest) | **Qwen4-Max** | 0.1× (was 0.4×) |
| PRD, architecture decisions, hard debugging, final review of the gate | **Ultimate** | 0.4× (was 2×) |
| Docs, SKILL.md files, zip packaging, formatting, README | **Efficient** | 0× (free) |
| Cloud: Desk Chief `monitor` / `flatten` / `postmortem`, Guard | Qwen3.8-Flash or DeepSeek-Flash | ≤ 0.1× |
| Cloud: Analyst (`premarket`, `orb`, `swing`) | Qwen4-Max | 0.1× |
| Cloud: Red Team | **DeepSeek-V4-Pro** (different family from the Analyst) | 0.5× |
| Avoid | Sonus 8×, Cantus 4×, Kimi-K3.1-Pro 1× | |

Credit hygiene: scripts return compact JSON (never raw candles) to the model; `NO_ACTION`
cycles end in one tool call; Guard is invoked by delegation only; schedules are paused the
moment the session closes; check the multiplier table again at 22:00 SGT each day and re-pin
cloud templates if a discount has ended.

---

## 6. Jev (TypeSafe AI)

What it is: a "System 1" decision model released Sep 2026. It does not write text; it
returns structured judgments: `Noul` (is this true, 0–1), `Choice` (pick one of N with
probabilities), `Score` (rubric). Several questions in one call, reported latency 70–500 ms.

Access: **not in Qoder's model list.** Early access through `console.typesafe.ai`. Vendor
price is $42 per billion input tokens, so our whole competition would cost cents. A
third-party tutorial says new accounts get $5 of free credit and that approvals are
same-day; neither is confirmed by the vendor. SDK details (`pip install typesafe-sdk`,
`client.system_one(state=…, questions=…)`, `POST https://api.typesafe.ai/v1/systemone`,
OpenRouter id `typesafe/jev-latest`) also come from third-party posts: Qoder must read
`docs.typesafe.ai` before coding against it. You need to create the account yourself tonight.

Where it fits (called from Python inside the cycle script, key in an environment variable or Vault):

| Call | Type | Used for |
| :-- | :-- | :-- |
| `news_impact` | Score 0–3 per headline | Analyst evidence weighting; ≥ 2 negative ⇒ Red Team flag |
| `thesis_intact` | Noul per open swing position | < 0.35 ⇒ tighten stop to breakeven or exit at next check |
| `regime_tiebreak` | Choice {trend, chop, risk-off} | Only when deterministic regime sits on a boundary; may only pick the more defensive side |
| `red_flags` | 6 Nouls in one call (earnings within 2 days, extended, crowded, adverse flow, sector weak, stale catalyst) | Structured input for the Red Team, replaces a long LLM read |

Rules: state under 400 tokens, built only from data available at decision time; thresholds
live in `policy.yaml`; Jev can veto or downsize, never approve or upsize; timeout 2 s then
fall back to deterministic rules; every call logged as (state, answer, later outcome). Its
probabilities are confidence over options, not calibrated market probabilities, and eight
days is too short to calibrate them, so they never feed sizing.

Free fallback behind the same interface (`scripts/fastjudge.py`): Qwen3.8-Flash or
DeepSeek-Flash with a JSON-only prompt. Build the interface first so Jev is a drop-in.

---

## 7. Dashboard audit (from the code; I did not run it)

**What is good:** the three-node decision rail (Bull → Bear → CRO), the veto ledger concept,
thesis invalidation conditions per position, the contract inspector, clean visual language.

**What must change before a judge sees it**

| # | Problem (file) | Fix |
| :-: | :-- | :-- |
| 1 | Everything is mock: `public/data/cockpit_state.json` has a fake account, Sharpe 2.64, win rate, "$4,820 saved". `PortfolioChartPanel.tsx` hard-codes the equity curve in `KEY_MILESTONES`. Showing invented performance to judges is the single biggest risk in the repo. | Real data or an explicit `DEMO DATA` banner. Delete fabricated metrics. |
| 2 | SGX tickers and SGD (`page.tsx` presets, `SG.D05` logic at line ~594, `market: "US" \| "SG"` in `veto.ts`, `LIQUIDITY_FREEZE_SGX`) | US only; remove the market union and SGD |
| 3 | `route.ts` just reads two static files | Make it the server-side adapter: merge `runs/` + `state/` from the repo with QCA API calls (PAT in `.env.local`, never sent to the browser) |
| 4 | Risk sliders in the browser (`sectorCapOverridePct`, `dailyDdOverridePct`) look like they change policy | Make them a clearly labelled what-if, or show `policy.yaml` read-only with its version |
| 5 | Dates say Nov 16 – Dec 8, env says "OpenD Paper Sandbox" | Nov 17–27, "Moomoo MCP · paper" |
| 6 | No fleet view | Agent monitor: template IDs, last/next cycle, status, credits used, last error |
| 7 | No guardrail bar | Session (PRE / RTH / POST / CLOSED), orders today x/200, largest position vs 38/40%, heat vs 3%, daily loss vs −1%, flatten timer, next event |
| 8 | Only approved/vetoed debates | Full decision log incl. SKIP / HOLD / NO_ACTION with the rule ID that fired; filter by rule |
| 9 | No baseline | Equity vs SPY buy-and-hold vs shadow book, all from real marks |
| 10 | No friction | Fees paid, slippage vs decision price, partial fills, rejected orders |
| 11 | Sharpe shown as a point estimate | Daily-return Sharpe with *n* shown, plus expectancy in R, R-distribution histogram, max drawdown. With n ≤ 8 say so on the card |
| 12 | No reconciliation view | Broker positions vs ledger positions, open orders, stops (resting vs polled), last verified fill |
| 13 | No freshness | "Data as of" on every panel; stale state turns the panel amber |
| 14 | `page.tsx` is 1,072 lines with a chaos injector and pitch form | Keep chaos tests as a separate `/sandbox` route; the main page should be read-only truth |
| 15 | No paper-only badge | Persistent "PAPER TRADING · SIMULATED FUNDS" |

Add a `/playbook` route rendering `docs/risk-policy.v1.md` and `docs/setups.md` (Alwin
shows a dashboard *and* a playbook), and `public/one-pager.html`.

---

## 8. Timeline

| When (SGT) | What |
| :-- | :-- |
| **Tonight before bed (you, ~20 min)** | Section 9 checklist, then paste `prompts/01-overnight-build.md` into Qoder |
| Tonight → morning (Qoder, unattended) | Tool discovery, engine, gate + tests, backtest, practice-account smoke test during the live US session, agent templates, skills, docs |
| Tue 17 Nov daytime | You read `MORNING_REPORT.md`; run `prompts/02-deploy-qca.md`; one supervised dry cycle |
| Tue 17 Nov 22:15 | First live cycle on the competition account at **half size**, human approval on every order (autonomy stage 1) |
| Wed 18 | Bounded automation if Tuesday reconciled cleanly; NVDA post-earnings sleeve |
| Each night | `prompts/04-nightly-review.md`: post-mortem, one parameter change at most, policy version bump |
| Thu 26 (closed) | Dashboard polish, options decision, mid-competition audit |
| Fri 27 → 02:00 Sat | Flat by 12:45 ET, schedules deleted |
| Sat 28 – Mon 30 | Deck, one-pager, package, submit before 23:59 SGT |

---

## 9. Before you sleep tonight

1. Qoder Desktop → Extensions → Connectors: `moomoo OpenAPI` and `Qoder Cloud Agents` both Ready. OAuth scopes: Market Data + Watchlists only.
2. Ask Qoder: "List my paper trading accounts…". Note the competition account ID **and** a second practice paper account ID.
3. Create a private GitHub repo and push this project (Qoder needs somewhere to commit).
4. Sign up at `console.typesafe.ai` for Jev (optional; the build does not block on it).
5. Create a Qoder PAT (Settings → Personal Access Tokens) and put it in `.env.local` as `QODER_PAT=` (do not paste it in chat).
6. Keep the laptop awake and plugged in; disable sleep.
7. In Qoder, select **Qwen4-Max**, enable auto-run / auto-approve for terminal and file edits in this workspace, paste prompt 01.

---

## 10. Honest risks

- Eight sessions is noise. A sound process can still finish with a negative Sharpe; the plan maximises the 75% we control and keeps the 25% from hurting.
- The ORB and noise-band results are published backtests. Our own out-of-sample check is 20 days. Treat both as plausible, not proven.
- Paper fills (volume × 20 rule, possibly no resting stops) differ from the papers' assumptions.
- Cloud agent latency is seconds to minutes. Nothing here needs faster than a 1-minute reaction, and nothing should be added that does.
- Free data (yfinance) can lag or throttle. Orders always re-read the Moomoo quote first.
