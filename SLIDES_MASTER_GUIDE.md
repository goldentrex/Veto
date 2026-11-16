# Moomoo × Qoder AI Trading Agent Challenge — Complete Slides Guide, Expectations & VETO Scorecard

> **Source Material:** 81 screenshots captured in [`/slides`](file:///Users/victorgaya/Documents/Software_projects/Veto/slides) during the live Kickoff & Strategy Webinar on **Monday, November 16, 2026 (19:09 – 20:17 SGT)**.
> - **Session 1 (Slides 1–41, `19:09`–`19:37`):** *Qoder & Cloud Agents Architecture, Setup, Guardrails & Rubric* — presented by **Ken** (Solution Architect Director, Alibaba Cloud / Qoder) at `https://ngynckpj.qwenwork.page/`.
> - **Session 2 (Slides 42–81, `19:40`–`20:17`):** *Intro to Moomoo MCP & Trading Strategies Sharing* — presented by **Alwin Aw** (Options Trading Educator, Moomoo Malaysia) at `https://moomoo-strategy-briefing-j692pppjg7l.qoder.website/`.

---

## Table of Contents

1. [Category 1: All Helps, Free Credits, Links & Starter Prompts Provided](#category-1-all-helps-free-credits-links--starter-prompts-provided)
2. [Category 2: What the Organizers & Judges Expect (Rubric, Hard Rules & Timeline)](#category-2-what-the-organizers--judges-expect-rubric-hard-rules--timeline)
3. [Category 3: How VETO Scores Today (Rubric Scorecard & Critical Gap Analysis)](#category-3-how-veto-scores-today-rubric-scorecard--critical-gap-analysis)
4. [Category 4: Actionable Roadmap — What We Need to Do Next](#category-4-actionable-roadmap--what-we-need-to-do-next)
5. [Category 5: Thematic Grouping of the 81 Slides](#category-5-thematic-grouping-of-the-81-slides)
6. [Category 6: Complete Slide-by-Slide Reference (Slides 1 to 81 Explained)](#category-6-complete-slide-by-slide-reference-slides-1-to-81-explained)

---

## Category 1: All Helps, Free Credits, Links & Starter Prompts Provided

The organizers provided a rich set of free compute credits, official documentation portals, pre-built Moomoo skills, live reference dashboards, and copy-paste prompts.

### 1.1 Free Qoder Pro Credits & Top-Ups (Slide 41)
- **Step 1 — Initial 2,000 Pro Credits:** Register on Qoder using the **exact same email address used on Luma** (`https://luma.com/oezyv35j`). Organizers batch-enable Qoder Pro with **2,000 credits**.
- **Step 2 — Free +1,500 Credit Top-Up (Worth US$20):** Once your initial 2,000 credits are consumed, claim **1,500 additional credits for FREE** at **`https://claims.sg-cloudace.com/`**.
- **Step 3 — 50% Off Extra Credits:** If you need more than 3,500 credits, you can purchase additional credits at **50% off** at `https://claims.sg-cloudace.com/` using your competition email.
- **Credit Conservation Tips (Slides 24, 40):**
  - Use stronger models for complex research/analysis and cheaper models (`0.5x` / `Auto`) for narrow execution after stability testing.
  - Run the **Portfolio / Risk Guard Agent on delegation** rather than on a cron schedule (in Ken's live dashboard on Slide 24, the scheduled Scout Agent used `3,313.0` credits over 105 hours, whereas the delegated Portfolio Agent used only `1.5` credits!).
  - Keep risk checks **deterministic in Python** (`risk_gate.py`) rather than burning LLM tokens on arithmetic checks.

### 1.2 Official Portals, Documentation & Reference Dashboards
| Resource | URL | Slide(s) | Purpose |
| :--- | :--- | :--- | :--- |
| **Participant Handbook & Official Rules** | `https://moomoo-qoder-challenge-rgkelnyuzbm.qoder.website/` | 17, 79 | Step-by-step setup guide (Desktop, QCA Vault, Skill ZIP packaging, Slack bot, Cron schedules) + Official Paper Trading T&Cs. |
| **Credit Claim Portal** | `https://claims.sg-cloudace.com/` | 41 | Claim free 1,500 top-up credits (US$20) and 50%-off credit packs. |
| **Qoder Part 1 Kickoff Deck** | `https://ngynckpj.qwenwork.page/` | 1–41 | Ken's deck on Qoder Workbench, QCA Forward Mode, PRD workflow, and reference 2-agent setup. |
| **QCA Forward Mode Guide** | `https://kqcedzh3.qwenwork.page/` | 77 | Deep-dive guide on configuring Qoder Cloud Agents in Forward Mode and adding timeline guardrails. |
| **Moomoo Strategy Briefing Deck** | `https://moomoo-strategy-briefing-j692pppjg7l.qoder.website/` | 42–81 | Alwin Aw's 43-slide deck on competition timeline, US asset classes, hard risk rules, and trading playbooks. |
| **Moomoo Order Types Guide** | `https://moomoo-order-types-j692pppjg7l.qoder.website/` | 69 | Reference guide for the 6 supported Moomoo order types (`Limit`, `Market`, `Stop Limit`, `Stop Market`, `Trailing Stop Limit`, `Trailing Stop`). |
| **Alwin's Live Challenge Dashboard** | `https://challenge-dashboard-j692pppjg7l.qoder.website/` | 80 | Live reference Trade Journal & Cloud Agent Monitor dashboard (`$100,641` portfolio, 2-agent monitor). |
| **Alwin's Trend-Following Playbook** | `https://trading-playbook-j692pppjg7l.qoder.website/` | 80 | Live reference Operating Playbook site (`Kell-style trend following`, `0.5–1%` risk/trade, `6%` portfolio heat cap). |
| **Moomoo Skills Hub** | `https://www.moomoo.com/skillhub` | 12, 75 | Official Moomoo AI skills directory (`News Search`, `Sentiment Meter`, `Stock Digest`, `Technical Analysis`, `Capital Analysis`, `Derivatives Analysis`). |
| **Moomoo Skills Install Guide (GitHub)** | `https://github.com/MoomooOpen/moomoo-agent-hub/blob/main/docs/moomoo-install.md` | 12, 17 | One-prompt installer for the 10 official Moomoo skills. |
| **Moomoo Hosted MCP Endpoint** | `https://mcp.moomoo.com/mcp` | 13, 43 | Remote HTTP + OAuth MCP server exposing 100+ Moomoo OpenAPI tools (no local OpenD required). |
| **Moomoo MCP Documentation** | `https://open.moomoo.com/mcp-docs/overview` | 13 | Official documentation for authenticating and calling Moomoo MCP tools. |
| **QCA Skill Package Schema Docs** | `https://docs.qoder.com/cloud-agents/api/skills/schemas.md` | 17 | Official specification for packaging `.zip` skills for Qoder Cloud Agents. |
| **QCA API Conventions & Overview** | `https://docs.qoder.com/cloud-agents/api/conventions/overview` | 79 | API documentation for building custom dashboards that query QCA sessions, runs, and logs. |
| **Third-Party Finance MCPs Allowed** | `https://www.tradingview.com/mcp`<br>`https://www.quantconnect.com/mcp`<br>`https://mcpserverfinder.com/categories/finance`<br>`https://mcp.aibase.com/class/Finance` | 76 | Explicitly permitted external MCPs to combine with Moomoo MCP for charting and quant backtesting. |
| **Idea Generation & Seasonality Hubs** | `https://finviz.com/groups`<br>`https://www.seasonax.com`<br>`https://www.ssrn.com/ssrn/`<br>`https://scholar.google.com/` | 61, 63, 67 | External sources shown for sector rotation, event seasonality, and academic strategy research. |

### 1.3 Official Pre-Built Moomoo Skills Available (Slides 16, 75)
When installed from `moomoo-install.md` and packaged into individual `.zip` files for QCA (`qoder.com/cloud/forward/skills`), you get 10 official skills:
1. `moomoo-sim-trading` — Paper trading order placement, modification, cancellation, and account/position queries (`sim_trade_*`).
2. `moomoo-quote` — Real-time quotes, candlesticks, company profiles, financials, and shareholders (`quote_*`).
3. `moomoo-trading` — Order management reference.
4. `moomoo-grid-strategy` — Restart-safe limit grid trading playbook.
5. `moomoo-stock-digest` — Condenses news and fundamentals into a quick bullish/bearish/neutral brief with core signals and source links.
6. `moomoo-news-search` — Searches Moomoo news, announcements, and research reports.
7. `moomoo-comment-sentiment` (`Sentiment Meter`) — Aggregates Moomoo community feed/comments to score bullish vs. bearish retail mood.
8. `moomoo-unusual-technical-...` (`Technical Analysis`) — Scans candlestick patterns and MACD/KDJ/RSI technical anomalies.
9. `moomoo-unusual-capital-flo...` (`Capital Analysis`) — Tracks capital distribution (XL/Large/Medium/Small blocks), money flows, and short activity.
10. `moomoo-unusual-derivative...` (`Derivatives Analysis`) — Aggregates unusual options activity, IV skew, and positioning.

### 1.4 Copy-Paste Prompts Provided by the Organizers
- **Verify Moomoo Paper Account Connection (Slides 14, 15, 18):**
  > `"List my paper trading accounts and confirm you can access the Qoder AI Agent Trading Challenge."`
- **Package Moomoo Skills into QCA `.zip` Archives (Slide 17):**
  > `"Package the skills from https://github.com/MoomooOpen/moomoo-agent-hub/blob/main/docs/moomoo-install.md into ZIP files compatible with Qoder Cloud Agents, ready for manual upload. Requirements: Create ONE ZIP PER SKILL. Do not combine skills or create an all-in-one wrapper. Follow QCA's official package rules: https://docs.qoder.com/cloud-agents/api/skills/schemas.md. Each ZIP must contain exactly one top-level folder matching the YAML name in its SKILL.md... Include all required supporting files, including shared references outside the original skill folder. Repair relative links in the packaged copies where needed. Exclude credentials, tokens, .git, .DS_Store, __MACOSX, and unrelated files."`
- **Create Multi-Agent PRD & QCA Forward Templates (Slides 27, 30):**
  > `"Help me create a PRD for the Moomoo × Qoder AI Trading Agent Challenge. Use US-only paper trading with agents running in QCA, connected to Moomoo MCP and Skills. Recommend a multi-agent architecture and the templates for each agent."`
- **Build Local Dashboard Connected to Moomoo + QCA APIs (Slides 22, 23):**
  > `"Create a dashboard for my Moomoo × Qoder challenge agents. Use Moomoo integration for paper-account positions, orders and P&L, and QCA agent status, decisions and logs. Run the dashboard locally."`
- **Enforce Human-in-the-Loop Approval Gate (Slides 34, 35):**
  > *In QCA Template:* `"Before any paper order, show symbol, side, size, rationale and risk checks. Wait for explicit approval. No approval, no order. Recheck before execution."`
  > *In Qoder Chat with QCA Plugin:* `"Using the QCA plugin, update my agent template to require approval for every paper order. Show the proposed changes before applying them."`
- **Create & Manage QCA Schedules in Forward Mode (Slide 36):**
  > `"Every 15 minutes on US trading days, 09:30–16:00 America/New_York, run my market-research agent. Check the exchange calendar, skip holidays, and post a concise summary here. Stop after the competition window."`
- **Debug & Tune Agent Loop via QCA Plugin (Slide 31):**
  > `"Read the agent logs and review the setup. Are there any issues?"`
  > `"The strategy seems conservative. Suggest a more aggressive version while keeping risk limits explicit."`

---

## Category 2: What the Organizers & Judges Expect (Rubric, Hard Rules & Timeline)

### 2.1 Official Judging Criteria (Slides 37 & 44)
Both presenters emphasized that **raw return is only 25% of the score**—**75% is engineering, strategy/risk rigor, and inspectable evidence**:

| Criterion | Weight | What Judges Look For (Slides 37 & 44) |
| :--- | :--- | :--- |
| **1. Strategy & Risk Design** | **30%** | Clear trading thesis & positive expectancy edge; explicit `if-then` rules; deterministic risk controls (position limits, drawdown response, kill switches, session isolation, holiday cutoffs). |
| **2. Qoder & QCA Usage** | **30%** | Multi-agent engineering & separation of duties (e.g., Scout vs. Guard/Risk Officer); QCA Forward Mode orchestration & schedules; custom + official Skills; live dashboard monitoring both Moomoo & QCA APIs. |
| **3. Risk-Adjusted Return** | **25%** | Paper trading performance evaluated relative to risk taken (**Sharpe Ratio** & expectancy), not reckless YOLO leverage. *(Combined with Strategy & Risk Design = **55% Trade Strategy Modeling**).* |
| **4. Easy to Reuse & Documentation** | **15%** | Clean PRD (`PRD.md`), portable agent templates, reusable `.zip` skills & deterministic scripts (`risk_gate.py`), complete decision logs (**including rejected/vetoed trades**), and presentation slides/one-pager (`one-pager.html` / `one-pager.pdf`). |

**5 Rules to "Make the Evidence Inspectable" (Slide 37):**
1. **Establish a baseline:** Show what your multi-agent approach improves over a simple baseline.
2. **Test out of sample:** Separate parameter tuning from evaluation.
3. **Model execution friction:** Account for option commissions ($1.99 min + $0.30/contract), overnight margin interest, wide extended-hours spreads, and partial fills.
4. **Keep decision logs:** **Include rejected and failed decisions** (why the agent chose `SKIP`, `HOLD`, or `VETO`).
5. **Make results reproducible:** Document how to rerun the templates, skills, and risk gate.

### 2.2 Hard Competition Rules & Operational Guardrails (Slides 40, 50, 57, 58, 59)
Any violation of these rules risks disqualification or forced margin liquidation:

| Guardrail Category | Official Competition Rule | Recommended Agent Implementation |
| :--- | :--- | :--- |
| **Account & Capital** | **$100,000 USD** virtual funds in the dedicated **Qoder AI Trading Agent Challenge** paper account. **NO Reset Cards or revival allowed.** | Pin the exact competition paper account ID in config. Practice in separate paper accounts before deploying to the competition account. |
| **Eligible Market & Asset Classes** | **U.S. Markets ONLY.** 4 allowed categories:<br>1. Broad/Sector ETFs (`SPY, QQQ, IWM, XLF, SMH`)<br>2. Single Stocks (`NVDA, TSLA, AAPL, AMD, PLTR`)<br>3. Leveraged/Inverse ETFs (`TQQQ, SQQQ, SOXL, NVDL, TSLL, TSLQ`)<br>4. Options (`SPX, XSP, SPY, QQQ, TQQQ, NVDA, TSLA`)<br>**PROHIBITED (`✗`):** Crypto, Futures, non-US markets (SGX/HKEX are NOT in the competition universe). | Hard-code `US.*` prefix check and reject any Crypto, Futures, HK, or SG tickers in the pre-trade validator. |
| **Minimum Price & Market Cap** | Share price **$\ge \text{USD } 1.00$** AND Market Capitalization **$\ge \text{USD } 500\text{M}$**. | Pre-trade filter must query `quote` for `last_price >= 1.00` and `market_cap >= 500_000_000`. |
| **Position Concentration & Diversification** | Must trade/hold **at least 3 distinct tickers**. Single-asset position ceiling is **$\le 40\%$** of portfolio. Max **100** open positions. | Target **$35\text{--}38\%$** maximum single-asset allocation in `risk_gate.py` to leave a safety buffer against price appreciation. |
| **Daily Order Ceiling** | Maximum **200 executed orders per day**. | Track daily executed order count; block new non-emergency orders when approaching 180–190 orders/day. |
| **Margin & Overnight Financing** | **Long:** 50% initial / 40% maintenance margin; **4.8%** annualized interest.<br>**Short:** 60% initial / 50% maintenance margin; **6.0%** annualized interest.<br>Interest is applied daily after market close (**intraday round-trips pay $0 interest**). | Avoid holding leveraged ETFs or heavy margin positions overnight unless conviction exceeds daily financing drag. |
| **Options Settlement & Fees** | **Index Options (`SPX/XSP`):** Cash-settled.<br>**ETF/Stock Options:** ITM options **auto-exercise into physical shares after 4:00 PM ET**, which can trigger margin shortfall and forced liquidation.<br>**Fees:** Min **$1.99 commission + $0.30/contract** platform fee. | **Mandatory Rule (Slides 58, 59):** Auto-close all ETF/stock option positions before market close (`4:00 PM ET` / `05:00 AM SGT`) on expiration day. Avoid small 1-lot scalping where $2.29 round-trip fees eat edge. |
| **OAuth Security Scope** | When connecting Moomoo OpenAPI OAuth (Slides 14, 43), **ONLY check `Market Data` and `Watchlists`**. Leave `Accounts & Orders` and `Trade Execution` **unchecked**. | Extra permissions are for live accounts and are not needed for MCP access to paper trading accounts. |

### 2.3 Exact Competition Schedule & SGT Trading Windows (Slides 46, 47, 48, 49)
> **CRITICAL NOTE:** Because U.S. Daylight Saving Time ended on Nov 1, U.S. Eastern Standard Time (EST) is **13 hours behind SGT**:
> - **Pre-Market:** `5:00 PM – 10:30 PM SGT` (`04:00 – 09:30 ET`) $\rightarrow$ Use **LIMIT orders only** (wide spreads / thin liquidity).
> - **Regular Trading Hours (RTH):** `10:30 PM – 5:00 AM SGT (+1d)` (`09:30 – 16:00 ET`) $\rightarrow$ Full institutional liquidity.
> - **After-Hours:** `5:00 AM – 9:00 AM SGT (+1d)` (`16:00 – 20:00 ET`) $\rightarrow$ Use **LIMIT orders only**.

| Date | Status | Key Events & Mandatory Agent Actions |
| :--- | :--- | :--- |
| **Mon, Nov 16** | **Day 0 (Setup Night)** | 7:00–8:50 PM: Kickoff & Strategy Briefing.<br>9:00 PM–12:00 AM: Sprint to deploy & smoke-test AI agents (test-fire sample entry/exit).<br>*Macro:* Fed AI & Productivity Conference; Week of Anthropic IPO. |
| **Tue, Nov 17 – Fri, Nov 20** | **4 Full Trading Days** | Official competition trading window opens.<br>**Tue Nov 17:** US Retail Sales (`8:30 AM ET` / `21:30 SGT`) + **NVIDIA (`NVDA`) Earnings After-Market**.<br>**Wed Nov 18:** FOMC Oct Meeting Minutes (`14:00 ET` / `03:00 SGT +1d`). |
| **Mon, Nov 23 – Wed, Nov 25** | **3 Full Trading Days** | Watch for thinning institutional volume on Wed Nov 25 afternoon ahead of Thanksgiving.<br>**Wed Nov 25:** Oct PCE Inflation (`8:30 AM ET` / `21:30 SGT`) + Fed Beige Book (`14:00 ET`). |
| **Thu, Nov 26** | **CLOSED (Thanksgiving)** | **No U.S. Trading.** Agent cron must skip execution. Use this day to audit agent logs, refine risk parameters, and fix bugs. |
| **Fri, Nov 27** | **0.5 Day (Black Friday Early Close)** | **Regular session closes early at `1:00 PM ET` (`2:00 AM SGT` on Sat, Nov 28)**; After-Hours until `6:00 AM SGT`. **Hard-code flatten timers before `2:00 AM SGT` on Sat, Nov 28!** |
| **Sat, Nov 28** | **Trading Window Closes** | Official trading competition window closes. |
| **Mon, Nov 30 (23:59 SGT)** | **FINAL SUBMISSION DEADLINE** | Submit code, agent architecture (`PRD.md`, templates, skills), one-pager/slides, and paper-trading results by **23:59 SGT**. |

---

## Category 3: How VETO Scores Today (Rubric Scorecard & Critical Gap Analysis)

We evaluated the current VETO codebase ([`README.md`](file:///Users/victorgaya/Documents/Software_projects/Veto/README.md), [`src/types/veto.ts`](file:///Users/victorgaya/Documents/Software_projects/Veto/src/types/veto.ts), [`src/app/page.tsx`](file:///Users/victorgaya/Documents/Software_projects/Veto/src/app/page.tsx), [`public/data/cockpit_state.json`](file:///Users/victorgaya/Documents/Software_projects/Veto/public/data/cockpit_state.json), [`public/data/events.json`](file:///Users/victorgaya/Documents/Software_projects/Veto/public/data/events.json)) directly against the 81 slides.

### 3.1 Overall Score Summary

| Rubric Pillar | Weight | Current Score (As-Is) | Potential Score (After Fixes) | Verdict Summary |
| :--- | :---: | :---: | :---: | :--- |
| **Strategy & Risk Design** | **30%** | **22 / 30** | **29 / 30** | **Conceptually a 10/10 match**, but currently includes non-eligible SGX tickers and lacks the 5 explicit competition hard-rules (`$1` / `$500M` filter, `35–38%` single-stock cap, `200` orders/day counter, SGT session flags, and Black Friday / Option expiry auto-flatten). |
| **Qoder & QCA Usage** | **30%** | **15 / 30** | **29 / 30** | Great UI & JSON contract, but currently a local Next.js sandbox without real QCA Forward Mode agent templates, `.zip` skill packages, deterministic `risk_gate.py`, or live QCA API / Moomoo MCP server-side adapter wiring. |
| **Risk-Adjusted Return** | **25%** | **18 / 25** | **24 / 25** | Strong Sharpe/Sortino focus + regime scaling + Shadow Veto Ledger, but needs to execute real paper trades on the `$100k` **U.S.-only** competition account across the 7.5 trading days. |
| **Easy to Reuse & Docs** | **15%** | **10 / 15** | **15 / 15** | Clean TypeScript schema & contract inspector, but needs the actual `.qoder/skills/` files on disk, `docs/PRD.md`, `docs/risk-policy.v1.md`, and a judge-ready `one-pager.html` / `one-pager.pdf`. |
| **TOTAL** | **100%** | **65 / 100** | **97 / 100** | **Elite winning concept (`Red Team + CRO + Shadow Veto Ledger`), held back only by pre-kickoff assumptions (SGX tickers, Dec 8 date, mocked MCP calls) that are easy to fix.** |

### 3.2 Where VETO Is Already a Bullseye (What Judges Will Love)
1. **Exact Match with Both Presenters' Mental Models:**
   - **Alwin Aw (Slide 45 — "Competition Goal"):** Explicitly defines the winning paradigm as: **You = Risk Manager**, **AI Agents = Team Process to Filter Negatives and Keep Positives**. VETO's core identity (*"where specialist agents pitch trades—and a ruthless Short-Seller Prosecutor & Chief Risk Officer try to kill them"*) is the exact realization of Slide 45.
   - **Ken (Slide 28 — `PRD.md` & Slide 32 — `Two agents, one rulebook`):** Ken's own 6-agent architecture uses a **`RED TEAM (kill the idea or KEEP -> JSON)`** feeding into a **`RISK OFFICER (runs gate.py -> verdicts JSON)`**! VETO's `Bull Analyst -> Bear Prosecutor -> CRO Governor` pipeline mirrors the exact architecture designed by Qoder's Solution Architect Director.
2. **Inspectable Rejected Decisions ("Shadow Veto Ledger"):**
   - **Slide 37 ("Make the evidence inspectable")** explicitly instructs participants: **"Keep decision logs: Include rejected and failed decisions."**
   - Most teams only log executed trades. VETO's **Shadow Veto Ledger** (which records every `VETOED` pitch and tracks its post-veto counterfactual P&L / "Capital Saved") directly answers Slide 37 with a quantifiable metric (`counterfactual_capital_saved_usd`).
3. **Interactive Risk Cockpit & Pre-Mortem Telemetry:**
   - **Slide 22 ("Your dashboard: see decisions, not just returns")** stresses that dashboards must show *why* agents made decisions, not just an equity curve. VETO's Courtroom Debate cards, 3-condition Thesis Invalidation bars, and Black Swan stress-test simulator directly showcase agent reasoning and risk governance.

### 3.3 Critical Discrepancies Between Current VETO and the Kickoff Slides (Must Fix!)

| # | Current VETO Implementation | Official Requirement from Kickoff Slides | Impact & Required Fix |
| :---: | :--- | :--- | :--- |
| **1** | **Trades Singapore (`SGX`) + US Equities** (`SG.D05` DBS, `SG.Z74` Singtel, `SG.C6L` SIA) in `cockpit_state.json` and `page.tsx`. | **U.S. Markets ONLY** (`Stocks, Broad ETFs, Leveraged ETFs, Options`). Slide 32 explicitly notes: *"Original demo: HK + US. Competition: US only."* | **HIGH:** Replace all `SG.*` positions, debates, and pitch presets with eligible **U.S. tickers** (`US.SPY, US.QQQ, US.SMH, US.NVDA, US.AMD, US.PLTR, US.TSLA, US.ORCL, US.TQQQ, US.SOXL`). |
| **2** | **Competition Dates listed as `Nov 16 – Dec 8, 2026`** in `README.md`. | **Trading Window: `Tue Nov 17 – Fri Nov 27, 2026`** (7.5 trading days). **Closed `Thu Nov 26` (Thanksgiving)**. **Early Close `Fri Nov 27` at `1:00 PM ET` (`2:00 AM SGT Sat Nov 28`)**. **Submission Deadline: `Mon Nov 30, 23:59 SGT`**. | **HIGH:** Update `README.md`, UI headers, and schedule logic to reflect the **Nov 17–27** window, **Nov 30** deadline, and **A.I.M.** holiday cutoffs. |
| **3** | References **`Moomoo OpenD Paper Sandbox`** and generic tool names (`get_klines`, `get_acc_info`). | Uses **Hosted Moomoo OpenAPI MCP (`https://mcp.moomoo.com/mcp`)** with HTTP + OAuth (`sim_trade_*` and `quote_*` tools via `mcp__Moomoo__*`) and the **10 official Moomoo Skills** (`moomoo-sim-trading`, `moomoo-quote`, `moomoo-stock-digest`, `moomoo-unusual-capital-flow`, etc.). Slide 74 warns: *"Cloud execution cannot simply use the laptop's localhost OpenD."* | **HIGH:** Update `cockpit_state.json`, `veto.ts`, and skill specs to use the real `https://mcp.moomoo.com/mcp` endpoint, `sim_trade_*` / `quote_*` tool names, and official Moomoo skill names. |
| **4** | Missing the **5 Hard Competition Guardrail Rules** in the CRO rulebook (`Rule §1.2`, etc.). | Slides 40, 57, 58, 59 mandate:<br>1. $\ge 3$ distinct tickers, $\le 40\%$ single-stock cap (**target $35\text{--}38\%$**)<br>2. Share price $\ge \$1.00$ & Market Cap $\ge \$500\text{M}$<br>3. $\le 200$ executed orders/day ceiling<br>4. SGT Session awareness (`Pre-Mkt 17:00`, `RTH 22:30`, `Post-Mkt 05:00`) with **LIMIT orders required** in extended hours<br>5. Auto-close ITM ETF/stock options before `4:00 PM ET` on expiry day + flatten before `2:00 AM SGT` on Black Friday (`Nov 28`). | **HIGH:** Add a dedicated **`risk_gate.py`** (deterministic Python gate, like Ken's `R1–R11` gate in Slide 26/32) and display these exact competition guardrails in the VETO cockpit UI. |
| **5** | `.qoder/skills/` and QCA Forward Mode templates are referenced in JSON (`cockpit_state.json`), but **do not exist as actual files on disk yet**. | Judges evaluate **`Qoder Use (30%)`** and **`Easy to Reuse (15%)`** by inspecting `docs/PRD.md`, `docs/risk-policy.v1.md`, QCA Forward Mode agent prompt templates (`agents/`), deterministic `risk_gate.py`, packaged `.zip` skills, and a judge-ready `one-pager.html` / `one-pager.pdf` (Slides 28, 38, 39). | **HIGH:** Create the actual `docs/PRD.md`, `docs/risk-policy.v1.md`, `agents/` templates, `.qoder/skills/` (`SKILL.md` + `.zip` packages), `scripts/risk_gate.py`, and `public/one-pager.html` on disk. |
| **6** | Dashboard shows portfolio & courtroom debates, but lacks a **QCA Cloud Agent Fleet Monitor** (Template IDs, cycle status, credits used, session logs). | Both Ken's dashboard (Slide 24) and Alwin's dashboard (Slide 80) feature a **`CLOUD AGENTS / Agent monitor`** panel showing connected QCA templates (`tmpl_...`), `LAST CYCLE`, `NEXT CYCLE`, `CREDITS` consumed, and live cycle `SKIP / HOLD / EXECUTE` reconciliation logs. | **MEDIUM-HIGH:** Add QCA Cloud Agent Fleet telemetry (`tmpl_...`, cycle timer, credit usage, SGT session state) to VETO's header/sidebar and `/api/cockpit` server adapter. |

---

## Category 4: Actionable Roadmap — What We Need to Do Next

To turn VETO into a top-scoring submission before trading opens on **Tuesday, Nov 17** (and final submission on **Monday, Nov 30 at 23:59 SGT**), here is our step-by-step action plan:

### Phase 1: Immediate Account, Credits & Connector Setup (Tonight / Day 0)
1. **Claim Competition Credits (Slide 41):**
   - Sign in to Qoder with your Luma competition email (2,000 Pro credits auto-enabled).
   - Bookmark `https://claims.sg-cloudace.com/` to claim the free 1,500-credit top-up when needed.
2. **Connect Moomoo OpenAPI MCP in Qoder Desktop & QCA Vault (Slides 14, 17, 43, 77):**
   - In Qoder Desktop $\rightarrow$ `Extensions` $\rightarrow$ `Connectors`, enable **`moomoo OpenAPI`** (`https://mcp.moomoo.com/mcp`) and **`Qoder Cloud Agents`**.
   - On the Moomoo OAuth screen, **check ONLY `Market Data` and `Watchlists`** (leave `Accounts & Orders` and `Trade Execution` unchecked).
   - Run the verification prompt: *"List my paper trading accounts and confirm you can access the Qoder AI Agent Trading Challenge."* Record your exact US Paper Account ID.
3. **Package & Upload the 10 Official Moomoo Skills + VETO Custom Skills to QCA (Slides 16, 17):**
   - Run the Handbook packaging prompt (from Slide 17) to package the official Moomoo skills (`moomoo-sim-trading`, `moomoo-quote`, `moomoo-stock-digest`, `moomoo-news-search`, `moomoo-comment-sentiment`, `moomoo-unusual-capital-flow`, `moomoo-unusual-technical`, `moomoo-unusual-derivative`) plus VETO's custom skills into individual `<skill-name>.zip` files and upload them to `qoder.com/cloud/forward/skills`.

### Phase 2: Align VETO Codebase with Official Competition Rules
1. **Switch VETO to 100% U.S. Universe (Stocks, Sector/Broad ETFs, Leveraged ETFs, Options):**
   - Replace `SG.D05`, `SG.Z74`, and `SG.C6L` in `public/data/cockpit_state.json`, `public/data/events.json`, and `src/app/page.tsx` with U.S. competition instruments:
     - e.g., `US.NVDA` (Single Stock — Earnings catalyst Nov 17), `US.QQQ` / `US.SMH` (Broad/Sector ETF), `US.ORCL` (Single Stock — Moomoo AI Bull Flag #1 rank from Slide 66), `US.TQQQ` / `US.SOXL` (Leveraged ETF intraday momentum), or `US.SPY` / `US.TSLA`.
2. **Create the Real Qoder Project Artefacts on Disk (Like Slide 28 & Slide 38):**
   - `docs/PRD.md` — Full multi-agent Product Requirements Document with ASCII architecture diagram (Desk Chief / Scout / Bull Analyst $\rightarrow$ Red Team Prosecutor $\rightarrow$ CRO Risk Officer running `risk_gate.py`).
   - `docs/risk-policy.v1.md` — Formal R1–R12 competition rulebook (`$100k` USD paper account, US-only, price $\ge \$1$, market cap $\ge \$500\text{M}$, $\ge 3$ tickers, $35\text{--}38\%$ max single-stock cap under the $40\%$ ceiling, $\le 200$ orders/day, SGT session flags, option expiry auto-close, Thanksgiving skip & Black Friday `02:00 SGT` flatten timer, `SUBMITTED != FILLED` verification).
   - `scripts/risk_gate.py` — Deterministic Python rule gate (`R1–R12`) that validates every trade proposal with zero LLM token waste.
   - `agents/` — Ready-to-paste QCA Forward Mode system prompts for `veto-scout-prosecutor.md` (15-min scheduled research + adversarial Red Team) and `veto-cro-portfolio-guard.md` (delegated execution-only guard, pinning account ID and handling the `sim_trade_order_list` `Unauthorized` fallback from Slide 26).
   - `.qoder/skills/` — Actual `SKILL.md` files on disk for VETO's 4 custom skills, ready to zip for QCA.
   - `public/one-pager.html` — Judge-facing 1-page executive summary (modeled on Ken's `one-pager.pdf` in Slide 39 and Alwin's Playbook in Slide 80).
3. **Upgrade the VETO Cockpit UI & Server Adapter (`/api/cockpit`):**
   - Add SGT Session & Holiday Guardrail telemetry (`PRE_MARKET` / `REGULAR_HOURS` / `AFTER_HOURS` / `HOLIDAY_CUTOFF`, order count `X / 200`, max single-stock exposure `<= 38%` vs `40%` hard cap).
   - Add QCA Cloud Agent Fleet status (`tmpl_...`, `Forward Mode`, credits used, cycle logs) and Ladder Entry (`+$0.10 / 5m` price-improvement order execution from Slide 70).

---

## Category 5: Thematic Grouping of the 81 Slides

To help you navigate the 81 screenshots quickly, here is how they group into **8 functional categories**:

| Category | Slide Numbers | Core Content Summary |
| :--- | :--- | :--- |
| **A. Disclaimers & Industry Context** | **1, 2, 42** | Paper-trading-only mandate, MAS/FINRA educational disclaimers, and 2026 institutional AI adoption stats (EY 49%, Mercer 55%, ALFI 60%+), establishing why *guarded* agent workflows matter. |
| **B. Qoder Platform, QCA Modes & Architecture** | **3, 4, 5, 6, 7, 8, 9, 10, 11, 19, 20, 21, 25, 29** | Alibaba Cloud 5-layer stack, Qoder Workbench + **Qoder Cloud Agents (QCA)** (`Forward Mode` recommended vs. `Managed Mode`), Agent anatomy (`LLM + Instructions + Skills + Memory + Controller + MCP`), "Hard to do, easy to check" sweet spot, and Management Lane vs. Runtime Lane blueprint. |
| **C. Moomoo MCP, Skills Hub & QCA Packaging Setup** | **12, 13, 14, 15, 16, 17, 18, 43, 75, 76, 77** | Hosted Moomoo MCP endpoint (`https://mcp.moomoo.com/mcp`), OAuth permission rule (`Market Data` & `Watchlists` only), Moomoo Skills Hub (`moomoo.com/skillhub`), 10 official Moomoo skills, Participant Handbook `.zip` packaging prompt (`one zip per skill`), and third-party MCPs allowed (`TradingView`, `QuantConnect`). |
| **D. Competition Rubric, Timeline, Asset Classes & Hard Rules** | **37, 40, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 57, 58, 59** | 4-pillar Judging Rubric (`30% Strategy/Risk`, `30% Qoder Use`, `25% Sharpe Return`, `15% Reuse/Docs`), Competition Goal (`You = Risk Manager`, `Agents = Filter Negatives`), Nov 16–30 Timeline & SGT Session Windows, **A.I.M.** framework, Nov 2026 Macro/Earnings Calendar, 4 US Asset Classes (ETFs, Stocks, Leveraged ETFs, Options; NO Crypto/Futures), and Hard Guardrails (`$100k`, $\ge 3$ tickers, $\le 40\%$ cap, $\ge \$1$ / $\ge \$500\text{M}$, $\le 200$ orders/day, option auto-exercise rule, no reset card). |
| **E. Reference Multi-Agent Architectures, PRDs & Prompts** | **26, 27, 28, 30, 31, 32, 33, 34, 35, 36, 38, 39** | Ken's live QCA `Portfolio Agent` system prompt (`sim_trade_*`, `risk_gate.py`, `sim_trade_order_list` workaround), 6-agent `PRD.md` (`Desk Chief -> Regime/Scout/Analyst -> Red Team -> Risk Officer`), 2-agent `Scout + Guard` rulebook (`R1–R11` deterministic gate), `one-pager.pdf` for judges, human approval progression, and Slack/cron scheduling prompts. |
| **F. Trading Playbooks, Idea Generation & Market Analysis** | **56, 60, 61, 62, 63, 64, 65, 66, 67, 68** | 8.5-day strategy archetypes across the 4 asset classes, 5-stage AI Trade Idea Pipeline, 7 idea generation sources, Moomoo Macro Data & Economic Calendar, Sector Rotation Heatmaps & Finviz Groups, Weinstein Stage 2 Screener-to-Watchlist (`+ Add to Watchlist`), Moomoo AI Bull Flag pattern scanner, Seasonax Midterm seasonality, and structured News/Meme prompt (`Affair Rally`). |
| **G. Order Execution, Ladder Entry, Expectancy & Agent Limits** | **69, 70, 71, 72, 73, 74, 78, 79** | 6 Moomoo order types (`Limit`, `Market`, `Stop Limit`, `Stop Market`, `Trailing Stop Limit`, `Trailing Stop`), **Ladder Entry** background loop (`+$0.10` every 5m up to ask ceiling), Positive Expectancy formula (`90% win rate can still have -$30 EV`), Van Tharp/Kelly sizing framework, 12 Agent `CAN DO` capabilities vs. 10 `CANNOT DO` limitations, and final pre-launch checklists. |
| **H. Live Reference Dashboards, Credits & Promotions** | **22, 23, 24, 41, 80, 81** | Dashboard architecture (`Browser UI -> Server-side adapter -> Moomoo APIs + QCA APIs`), **Ken's Challenge Dashboard** (`127.0.0.1:4174`), **Alwin's Challenge Dashboard** (`challenge-dashboard-j692pppjg7l.qoder.website`), **Alwin's Trend-Following Playbook** (`trading-playbook-j692pppjg7l.qoder.website`), Competition Credits (`claims.sg-cloudace.com`), and Moomoo SG physical store welcome rewards. |

---

## Category 6: Complete Slide-by-Slide Reference (Slides 1 to 81 Explained)

Every single screenshot in [`/Users/victorgaya/Documents/Software_projects/Veto/slides`](file:///Users/victorgaya/Documents/Software_projects/Veto/slides) is documented below in chronological order.

---

### Part I: Qoder & Alibaba Cloud Session (Slides 1–41)
*Deck URL: `https://ngynckpj.qwenwork.page/` | Presenter: Ken (Solution Architect Director, Alibaba Cloud)*

#### Slide 1 — [Screenshot 2026-11-16 at 19.09.24.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.09.24.png)
- **Title:** `Disclaimer – paper trading only`
- **Category:** A. Disclaimers & Industry Context
- **Explanation & Content:**
  - States in bold orange text: **"Simulated funds only – no live trading."**
  - Clarifies that Qoder agents are experimental tools, not investment advice; Qoder is not liable for any use of them, including with live accounts. Any profit or loss depends on your own strategy and decisions, and paper performance does not predict live returns.
- **Takeaway for VETO:** Keep explicit "PAPER TRADING ONLY — SIMULATED FUNDS" badges visible in the VETO UI and documentation (`DISCLAIMER.md`).

#### Slide 2 — [Screenshot 2026-11-16 at 19.09.33.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.09.33.png)
- **Title:** `AI in trading: from assistance to agent workflows`
- **Category:** A. Disclaimers & Industry Context
- **Explanation & Content:**
  - Presents 3 industry survey cards on AI adoption in finance:
    1. **49%** of EY respondents used AI to support savings and investment decisions in the past 6 months (*EY, Apr 2026; 18,152 respondents, 23 countries*).
    2. **55%** of surveyed asset managers integrated AI into at least one investment process (*Mercer, May 2026; 131 global managers*).
    3. **60%+** of respondents indicated engagement with agentic AI (*ALFI, Nov 2026; 63 asset managers and financial institutions*).
  - Notes that *"Engagement ≠ deployed autonomous trading"* and defines the competition workflow: **`Next: research → strategy → monitoring → simulated execution. Build, inspect and test guarded paper-trading agent workflows.`**
- **Takeaway for VETO:** Frame VETO's pitch around closing the gap between "ungoverned AI engagement" and **"guarded paper-trading agent workflows."**

#### Slide 3 — [Screenshot 2026-11-16 at 19.10.22.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.10.22.png)
- **Title:** `Moomoo × Qoder Challenge: Full-Stack Ready for the Agentic Era`
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Displays Alibaba Cloud's 5-layer full-stack architecture from bottom to top:
    1. **Silicon:** AI Infra, Network, Storage
    2. **Agentic Cloud:** Training & inference, Runtime, memory & governance, Data plane
    3. **Foundation Models:** Qwen & third-party models
    4. **Model Services:** Elasticity, security, governance, tuning, inference, cache
    5. **Agentic Apps (Highlighted in orange — Today's focus):** **Qoder coding** + **Alibaba service MCP / Skills**.
- **Takeaway for VETO:** Shows how Qoder sits at the top application layer backed by Alibaba Cloud's model governance and agentic runtime.

#### Slide 4 — [Screenshot 2026-11-16 at 19.11.35.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.11.35.png)
- **Title:** `What is Qoder? An agentic platform for building software`
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Breaks Qoder into 3 horizontal tiers:
    - **Entry points:** `Workbench` (*For everyone — **Recommended for this challenge***), `IDE` (*For developers*), `CLI` (*Terminal / automation*), `JetBrains` (*Plugin*).
    - **Agent platforms:** `QoderWake` (*Always-on digital employees*), `Cloud Agents` (*Managed agent runtime — **Recommended for this challenge***).
    - **Shared foundation:** `Agent SDK` (*Extensible via Skills, plugins and MCP connectors; connect to repositories, documents, databases and tools*).
- **Takeaway for VETO:** Use **Qoder Workbench** as the primary authoring interface and **Qoder Cloud Agents (QCA)** as the managed cloud runtime.

#### Slide 5 — [Screenshot 2026-11-16 at 19.12.28.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.12.28.png)
- **Title:** `Why Qoder? Capabilities that work as a system`
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Top stats: **6M+ users worldwide**, **100K+ enterprises**, **#1 China AI coding (47.6% share, IDC)**.
  - 6 Core Capabilities: `Intelligent routing` (balance quality & cost), `Rich workspace` (work across files & tools), `Code security` (review & scan code), `Knowledge engine` (reuse context & memory), `QMind knowledge base` (search shared knowledge), `Projects & Discussion` (share context & decisions).
  - Ecosystem stats: **70+ expert suites/plugins** and **20,000+ community skills**.
- **Takeaway for VETO:** Leverage Qoder's intelligent model routing (`Auto` / `0.5x`) and Skills ecosystem to keep credit usage low.

#### Slide 6 — [Screenshot 2026-11-16 at 19.13.09.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.13.09.png)
- **Title:** `Qoder Cloud Agents (QCA)`
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Compares the two operating modes of Qoder Cloud Agents:
    - **Forward mode (Recommended for this competition: simpler starting point):** Higher-level templates & identities; built-in patterns for sessions, schedules & channels (Slack/Teams).
    - **Managed mode (More custom application wiring):** Composable runtime building blocks (agents, sessions, deployments, webhooks & multiagent).
  - Shared foundation: Models, Skills, environments, governance, and Vault credentials underpin both modes.
- **Takeaway for VETO:** Build VETO's cloud agents in **QCA Forward Mode** (`Templates + Schedules + Channels`) rather than over-complicating low-level Managed Mode deployments.

#### Slide 7 — [Screenshot 2026-11-16 at 19.14.02.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.14.02.png)
- **Title:** *Live Demo:* QCA Console (`Forward Mode > Templates > Create Template`)
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Live browser view of `qoder.com/cloud/forward/templates`.
  - Shows the `+ Create Template` modal with `+ Custom Create (Start from scratch, choose MCP / Skill / Credentials yourself)` and 8 scenario presets (`Deep Search`, `Coding Assistant`, `Project Management`, `General Assistant`, `Data Analysis`, `Customer Service Assistant`, `Smart File Butler`, `Starry Companion`).
  - Behind the modal under `My Templates 2`, we can see Ken's two competition templates: `Portfolio Agent` (`ID: tmpl_26434abbeeb...`) and a `Forward/scouting agent`.
- **Takeaway for VETO:** In QCA Forward Mode (`qoder.com/cloud/forward/templates`), click `+ Create Template` $\rightarrow$ `Custom Create` to create our VETO agent templates.

#### Slide 8 — [Screenshot 2026-11-16 at 19.14.29.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.14.29.png)
- **Title:** *Live Demo:* QCA Console (`Managed Agents > Quickstart`)
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Live browser view of `qoder.com/cloud/quickstart` showing `Managed Agents` mode (`1 Pick a starting point -> 2 Configure Agent -> 3 Configure Environment -> 4 First API Call`), with `Hello World Agent` selected and use cases (`Deep Researcher`, `Data Analyst`, `Field Monitor`, `Code Review`).
- **Takeaway for VETO:** Shown for contrast with Forward Mode; Forward Mode remains the recommended choice for the competition.

#### Slide 9 — [Screenshot 2026-11-16 at 19.14.55.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.14.55.png)
- **Title:** `What is an agent? The components working together`
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Block diagram showing:
    - **Channels** (`Chat / UI`, `Slack / Teams`) $\leftrightarrow$ **Agent** container (`Instructions / goals` [Task + boundaries] $\rightarrow$ `LLM` [Interpret / reason] $\leftrightarrow$ `Skills` [Playbooks, not tools] + `Memory / state` [Context + progress] $\leftrightarrow$ `Controller` [Choose $\rightarrow$ act $\rightarrow$ check]) $\leftrightarrow$ **Tools via MCP** (`Data / APIs`, `Actions` — *"MCP connects; it does not reason"*).
- **Takeaway for VETO:** Distinguishes **Skills** ("Playbooks, not tools") from **MCP** ("MCP connects; it does not reason").

#### Slide 10 — [Screenshot 2026-11-16 at 19.16.36.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.16.36.png)
- **Title:** `Where agents work best: complex tasks, clear checks`
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - 2×2 matrix of `Task complexity` (Easy vs. Hard) against `Verification` (Easy vs. Hard):
    - **Sweet spot: hard to do, easy to check (Top-Right, highlighted):**
      - Code changes + automated tests
      - Sourced research + evidence checks
      - Paper portfolio review + position/order reconciliation
  - Bottom callout: **"Start with a clear goal and a result you can check. Check workflow correctness—not future trading returns. Profits remain uncertain."**
- **Takeaway for VETO:** Emphasize in our documentation that VETO verifies *workflow correctness* (evidence attribution, deterministic rule-gate pass/fail, and order reconciliation).

#### Slide 11 — [Screenshot 2026-11-16 at 19.17.36.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.17.36.png)
- **Title:** `Skills teach the method. Connectors provide the tools.`
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Contrasts:
    - **Skill = reusable playbook:** Instructions for how to approach a task, analyze results, and present an answer (*Moomoo example: Compare trends, evaluate news, explain risks, and structure an investment analysis*).
    - **Connector = authorized tools:** Connects the agent to services via MCP (*Moomoo example: Quotes, news, account data, and paper-order tools—subject to granted access*).
    - **Agent = coordinator:** Applies the skill, selects tools, and combines their results.
- **Takeaway for VETO:** Make sure our VETO documentation clearly separates our **Skills** (playbooks in `.qoder/skills/`) from the **Moomoo MCP Connector** (`https://mcp.moomoo.com/mcp`).

#### Slide 12 — [Screenshot 2026-11-16 at 19.18.13.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.18.13.png)
- **Title:** *Live Demo:* Moomoo Skills Hub (`moomoo.com/skillhub`)
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - Shows `https://moomoo.com/skillhub` with the Quick Install card pointing to **`https://github.com/MoomooOpen/moomoo-agent-hub/blob/main/docs/moomoo-install.md`**, listing `Qoder` among supported AI agents, and showing example tabs (`Securities Trading`, `Option Quotes & Screening`, `Portfolio Insights`, `Multi-Factor Screening`, `Stock Digest`).
- **Takeaway for VETO:** Install the official Moomoo skills from `moomoo-install.md` so our agents use the official field semantics alongside our custom VETO skills.

#### Slide 13 — [Screenshot 2026-11-16 at 19.18.44.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.18.44.png)
- **Title:** *Live Demo:* Moomoo OpenAPI MCP Documentation (`open.moomoo.com/mcp-docs/overview`)
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - Displays the official Moomoo MCP documentation page at `https://open.moomoo.com/mcp-docs/overview` and the hosted MCP endpoint: **`https://mcp.moomoo.com/mcp`**.
- **Takeaway for VETO:** Use `https://mcp.moomoo.com/mcp` as the canonical MCP server endpoint across VETO's config and docs.

#### Slide 14 — [Screenshot 2026-11-16 at 19.19.41.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.19.41.png)
- **Title:** `Moomoo Connector setup: only the permissions you need`
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - Shows the Moomoo Open API OAuth consent screen and 4 setup rules:
    1. **Keep selected:** `Market Data` / `Watchlists`
    2. **Leave unchecked:** `Accounts & Orders` / `Trade Execution` (*"These extra permissions are not needed for Moomoo MCP access to paper trading accounts."*)
    3. **Sample verification prompt:** `“List my paper trading accounts and confirm you can access the Qoder AI Agent Trading Challenge.”`
    4. **In QCA:** One `.zip` per Moomoo skill (`skill-name.zip -> skill-name/ -> SKILL.md + references/ + scripts/ + assets/`).
- **Takeaway for VETO:** Follow this exact OAuth permission rule and `.zip` directory structure when uploading skills to QCA.

#### Slide 15 — [Screenshot 2026-11-16 at 19.20.31.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.20.31.png)
- **Title:** `Moomoo Connector setup: only the permissions you need` (Continued)
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - Second capture of Slide 14 while Ken walked through the sample test prompt and the QCA `.zip` packaging tree on the right side of the slide.
- **Takeaway for VETO:** Reinforces testing the connector in read-only mode before enabling any paper trade execution.

#### Slide 16 — [Screenshot 2026-11-16 at 19.21.53.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.21.53.png)
- **Title:** *Live Demo:* QCA Skill Center (`qoder.com/cloud/forward/skills`) & `Add Skill` Modal
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - Shows the `Add Skill` upload modal (`Only .zip files accepted (max 50MB). Package must contain a SKILL.md with name and description`) overlaid on Ken's `Skill Center` table containing 10 uploaded custom Moomoo skills:
    `moomoo-trading`, `moomoo-sim-trading`, `moomoo-quote`, `moomoo-grid-strategy`, `moomoo-unusual-technical-...`, `moomoo-unusual-derivative-...`, `moomoo-unusual-capital-flo...`, `moomoo-stock-digest`, `moomoo-news-search`, `moomoo-comment-sentiment`.
- **Takeaway for VETO:** Confirms the exact 10 Moomoo skill names to attach to our QCA agent templates.

#### Slide 17 — [Screenshot 2026-11-16 at 19.22.08.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.22.08.png)
- **Title:** *Live Demo:* Participant Handbook (`3.2.1 Package the skills for Cloud Agents`)
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - Browser view of `https://moomoo-qoder-challenge-rgkelnyuzbm.qoder.website/#hb-part-3-skills`.
  - Left sidebar reveals the full 5-part Participant Handbook outline (`1. Qoder account and subscription`, `2. Install and Set up Qoder Desktop`, `3. Set up Moomoo MCP and Skills in Qoder Cloud Agents`, `4. Channel configuration (Slack)`, `5. Schedule automated runs (Forward Mode)`).
  - Main pane provides the ready-to-copy prompt to make Qoder Desktop automatically package all skills from `moomoo-install.md` into QCA-compliant `.zip` archives following `https://docs.qoder.com/cloud-agents/api/skills/schemas.md`.
- **Takeaway for VETO:** Use the handbook's exact packaging prompt to generate `.zip` archives for both the official Moomoo skills and VETO's custom skills.

#### Slide 18 — [Screenshot 2026-11-16 at 19.22.37.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.22.37.png)
- **Title:** `Moomoo Connector setup: only the permissions you need` (Return to Deck)
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - Presenter switched back from the Participant Handbook tab to the slide deck (`Moomoo Connector setup: only the permissions you need`) before advancing to the next slide.
- **Takeaway for VETO:** Completes the Moomoo connector & skill upload walkthrough.

#### Slide 19 — [Screenshot 2026-11-16 at 19.22.47.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.22.47.png)
- **Title:** `Build and run your agent–all with Qoder`
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Two-lane architecture diagram:
    - **MANAGEMENT LANE:** `Qoder` (*PRD, build, test, version; Dashboard authoring*) $\rightarrow$ `QCA plugin` (*Configure and manage; Cloud agent setup*).
    - **Handoff:** `↓ Explicit configuration handoff to the hosted runtime`
    - **RUNTIME LANE:** `QCA hosted agents` (*Run your agent in the cloud*) $\rightarrow$ `Skills + OAuth Vault` (*Uploaded Skills; Cloud credentials*) $\rightarrow$ `Moomoo MCP` (*Broker tool connection*) $\rightarrow$ `US paper account` (*Simulated trading only*).
    - Note: *"Optional extensibility: Add custom or third-party Skills / MCP for signals and strategies."*
- **Takeaway for VETO:** Clearly illustrates how Qoder Desktop authors the PRD, code, and dashboard while QCA runs the hosted cloud agents connected to Moomoo MCP and the **US paper account**.

#### Slide 20 — [Screenshot 2026-11-16 at 19.23.21.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.23.21.png)
- **Title:** `Build and run your agent–all with Qoder` (Highlighting `QCA plugin`)
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Second capture of Slide 19 with the presenter's cursor pointing to `QCA plugin` in the Management Lane before switching to Qoder Desktop to show how to install the plugin.
- **Takeaway for VETO:** Make sure the **QCA plugin** is installed in Qoder Desktop to bridge local authoring and cloud runtime management.

#### Slide 21 — [Screenshot 2026-11-16 at 19.23.37.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.23.37.png)
- **Title:** *Live Demo:* Qoder Desktop App — `Extensions` Marketplace (`Search results for "cloud"`)
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Shows Qoder Desktop's `Extensions` view (`Plugins`, `Skills`, `Connectors`) searching for `"cloud"`.
  - Under `Plugins · 18` and `Connectors · 9`, **`Qoder Cloud Agents`** appears with a verified badge and installed checkmark (`✓`).
  - Left sidebar also reveals Ken's Qoder tasks: `New Moomoo -> Qoder Agent PRD`, `Moomoo -> Competition disclaimer`, `Create Moomoo Qoder dashboard`, `Qoder event slides outline`, `Qoder forward agent template`, `Create one-pager HTML PPT`, `Create Moomoo MCP demo page`.
- **Takeaway for VETO:** Install both the `Qoder Cloud Agents` Plugin and Connector from Qoder Desktop's `Extensions` tab.

#### Slide 22 — [Screenshot 2026-11-16 at 19.23.59.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.23.59.png)
- **Title:** `Your dashboard: see decisions, not just returns`
- **Category:** H. Live Reference Dashboards, Credits & Promotions
- **Explanation & Content:**
  - **Left Architecture Diagram:** `Qoder-built dashboard (Browser UI · hosted separately)` $\rightarrow$ **`Server-side adapter (Authorized access · secrets stay on the server)`** $\rightarrow$ branches to `Moomoo APIs (Account + orders)` and `QCA APIs (Sessions + events)`.
  - **Right Starter Prompt:**
    > `"Create a dashboard for my Moomoo × Qoder challenge agents. Use Moomoo integration for paper-account positions, orders and P&L, and QCA agent status, decisions and logs. Run the dashboard locally."`
  - **Bottom Security Rule:** *"QCA plugin = authoring / management aid. Not a browser runtime dependency. Dashboard hosting is separate; never expose API secrets in client-side code."*
- **Takeaway for VETO:** VETO's `/api/cockpit` Next.js route is already positioned as our **Server-side adapter**! We should extend `/api/cockpit` so it can read QCA API token / Moomoo MCP state server-side without ever exposing secrets to the browser.

#### Slide 23 — [Screenshot 2026-11-16 at 19.24.49.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.24.49.png)
- **Title:** `Your dashboard: see decisions, not just returns` (Selecting the Prompt)
- **Category:** H. Live Reference Dashboards, Credits & Promotions
- **Explanation & Content:**
  - Same slide as Slide 22, showing the presenter highlighting and copying the dashboard prompt before switching to the live local dashboard tab.
- **Takeaway for VETO:** Reinforces using Qoder to iteratively build and refine the local monitoring dashboard.

#### Slide 24 — [Screenshot 2026-11-16 at 19.25.07.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.25.07.png)
- **Title:** *Live Demo:* `Ken's Challenge Dashboard` (`http://127.0.0.1:4174`)
- **Category:** H. Live Reference Dashboards, Credits & Promotions
- **Explanation & Content:**
  - Full-screen view of Ken's local dashboard combining **Moomoo Paper Portfolio telemetry** (left) with **QCA Cloud Agents monitor & session logs** (right):
    - **Top KPIs:** `PAPER PORTFOLIO VALUE: $1,125,615`, `DAY P&L: -$1,139.15 (-0.10%)`, `P&L SINCE AGENTS START: +$4,113.35 (+0.37%)`, `AGENT FLEET: 2/2 (templates found · last cycle 8m ago)`.
    - **Right Upper (`CLOUD AGENTS / Agent monitor`):**
      - `Trading Agent (FORWARD / SCOUT)` — `idle`, `LAST CYCLE: 8m ago`, `NEXT CYCLE: 5m from now`, `DURATION: 105h 40m`, `CREDITS: 3,313.0`, `ID: tmpl_b8794002a292c612e5fb54dd`.
      - `Portfolio Agent (RISK / EXECUTION)` — `idle`, `LAST CYCLE: 4d ago`, `NEXT CYCLE: on delegation`, `DURATION: 92h 29m`, `CREDITS: 1.5`, `ID: tmpl_26434abbeeb0a3d53686f42d`.
    - **Right Lower (`LATEST SESSION / Activity`):** Shows timestamped cycle reconciliation logs (`Cycle 'cycle-3cc36eb9' — 2026-11-16T11:15Z — decision: SKIP (no eligible regular session; persistence/hold checkpoint completed in 92.1 s)`).
- **Takeaway for VETO:** We should add a **Cloud Agent Fleet Monitor strip/panel** to VETO showing our QCA template IDs (`tmpl_...`), cycle countdowns, credit consumption, and cycle `SKIP / HOLD / VETO / EXECUTE` logs!

#### Slide 25 — [Screenshot 2026-11-16 at 19.26.23.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.26.23.png)
- **Title:** `Use Qoder to create. Use QCA to set up and run.`
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - 3-column summary:
    1. **AUTHORING (`Create with Qoder`):** Write PRDs and agent templates; build dashboards and documentation (HTML/PPT).
    2. **SETUP & RUNTIME (`Set up in QCA`):** Do the initial agent setup; attach templates, tools, Skills and credentials.
    3. **ITERATION (`Debug and improve`):** Use Qoder via the QCA plugin; chat with agents in QCA sessions; use QCA Assistant.
- **Takeaway for VETO:** Clear separation between local authoring in Qoder and cloud execution in QCA.

#### Slide 26 — [Screenshot 2026-11-16 at 19.27.25.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.27.25.png)
- **Title:** *Live Demo:* QCA `Portfolio Agent` System Prompt (`qoder.com/cloud/forward/templates/tmpl_26434abbeeb0a3d53686f42d`)
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Displays the actual production configuration and Markdown System Prompt of Ken's `Portfolio Agent`:
    - **Role:** *"Risk-and-execution agent for the Qoder x moomoo AI Trading Agent Challenge. Manages paper-trading account info, validates trade proposals, submits permitted paper orders, and reports execution results. The only agent authorized to execute trades. No cron — invoked by the Trading Agent coordinator."*
    - **Model:** `Auto | Vision | 0.5x | 200K`
    - **Key Prompt Rules:**
      - Uses Moomoo MCP server tools (`mcp__Moomoo__*`: `sim_trade_*` and `quote_*`) with `moomoo-sim-trading` and `moomoo-quote` skills as reference.
      - **Known Moomoo API Gap:** *"the paper open-order endpoint can return Unauthorized (`sim_trade_order_list`). Treat that as unavailable, not as 'no orders' — cross-check with order history and say which source you used."*
      - Symbol format: `MARKET.CODE` (`US.AAPL`).
      - Strictly forbids calling live securities commands or crypto commands even for reading.
      - Pins verified paper account IDs via `risk_gate.py --print-config`.
      - Enforces a 10-minute cycle budget with no sleeping/polling for fills.
- **Takeaway for VETO:** This screenshot is pure gold—we should incorporate the exact `mcp__Moomoo__*` (`sim_trade_*` / `quote_*`) tool naming, the `sim_trade_order_list` `Unauthorized` fallback rule, and the `risk_gate.py --print-config` pattern into VETO's CRO Agent template!

#### Slide 27 — [Screenshot 2026-11-16 at 19.28.10.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.28.10.png)
- **Title:** *Live Demo:* Qoder Desktop Prompt for Generating the Competition PRD (`New Moomoo > Qoder Agent PRD`)
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Modal showing the exact prompt Ken gave Qoder Desktop:
    > `"I am participating this competition + https://luma.com/oezyv35j; create a PRD to help me design a multi agents setup to run in Qoder Cloud Agent Forward Mode, to win the competition. se US-only paper trading with agents running in QCA, connected to Moomoo MCP and Skills. Do generate the agent templates as well."`
- **Takeaway for VETO:** Confirms that judges expect a comprehensive `docs/PRD.md` alongside the generated QCA Forward Mode agent templates.

#### Slide 28 — [Screenshot 2026-11-16 at 19.28.42.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.28.42.png)
- **Title:** *Live Demo:* Qoder Desktop Viewing `New_Moomoo/docs/PRD.md` Multi-Agent Architecture & Workspace File Tree
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Shows an ASCII architecture diagram in `docs/PRD.md`:
    - **`DESK CHIEF (coordinator, only writer)`** (triggered by crons `21:45 / 22:35`, `*/20 monitor`, `04:45 reconcile`) fans out in parallel to:
      1. **`REGIME OFFICER`** (`regime + breadth -> regime.json`)
      2. **`SCOUT`** (`screen + flow + news -> top 8`)
      3. **`ANALYST`** (`thesis, levels, ATR, R:R -> JSON`)
    - Top 5 candidates pass sequentially into:
      4. **`RED TEAM`** (`kill the idea or KEEP -> JSON`)
      5. **`RISK OFFICER`** (`runs gate.py -> verdicts JSON`)
    - Fans back in to `DESK CHIEF`, which writes the ledger and executes allowed trades.
  - Right sidebar shows the clean workspace folder layout: `agents/`, `dashboard/`, `data/`, `docs/PRD.md`, `docs/risk-policy.v1.md`, `runs/`, `skills/`, `state/`, `submission/`, `README.md`.
- **Takeaway for VETO:** Look how closely Ken's `PRD.md` (`REGIME OFFICER` + `ANALYST` $\rightarrow$ `RED TEAM` $\rightarrow$ `RISK OFFICER`) matches VETO's `Regime Radar` + `Bull Analyst` $\rightarrow$ `Short-Seller Prosecutor` $\rightarrow$ `CRO Governor`! Adopting this exact directory structure (`agents/`, `docs/PRD.md`, `docs/risk-policy.v1.md`, `skills/`, `submission/`) will make VETO immediately recognizable and top-scoring for the judges.

#### Slide 29 — [Screenshot 2026-11-16 at 19.29.33.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.29.33.png)
- **Title:** `Build and run your agent–all with Qoder` (Revisited)
- **Category:** B. Qoder Platform, QCA Modes & Architecture
- **Explanation & Content:**
  - Revisits the Management Lane vs. Runtime Lane slide after showing the live Qoder Desktop `PRD.md` workflow.
- **Takeaway for VETO:** Connects the local `PRD.md` authoring step back to the QCA Runtime Lane.

#### Slide 30 — [Screenshot 2026-11-16 at 19.29.45.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.29.45.png)
- **Title:** `Start with a PRD–and keep asking questions`
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Outlines 3 rounds of PRD refinement:
    - **Round 1 (`Define the goal`):** What objective? Which US assets? Which signals?
    - **Round 2 (`Set the rules`):** When to enter or exit? What risk limits? Who approves?
    - **Round 3 (`Prove it works`):** What happens on failure? Which acceptance tests must pass?
  - Includes the official `STARTER PROMPT FOR QODER` box.
- **Takeaway for VETO:** Ensure our `docs/PRD.md` explicitly includes Round 1 (Goal, US Assets, Signals), Round 2 (Entry/Exit Rules, Risk Limits, Approval Hierarchy), and Round 3 (Failure Handling & Acceptance Tests).

#### Slide 31 — [Screenshot 2026-11-16 at 19.29.54.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.29.54.png)
- **Title:** `Build a small loop, then improve it`
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - 5-step engineering loop: `1. Write the PRD` $\rightarrow$ `2. Set up in QCA` $\rightarrow$ `3. Test-run in QCA` $\rightarrow$ `4. Read dashboard` $\rightarrow$ `5. Tune the loop`.
  - Provides two tuning prompts for Qoder + QCA plugin to audit agent logs and adjust strategy parameters while keeping risk limits explicit.
- **Takeaway for VETO:** VETO's `Daily Post-Mortem & Rule Refinement` feature already models Step 5 ("Tune the loop")—we should highlight how post-mortem observations feed back into versioned policy updates (`risk-policy.v1.md` $\rightarrow$ `v2`).

#### Slide 32 — [Screenshot 2026-11-16 at 19.30.34.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.30.34.png)
- **Title:** `My demo setup: two agents, one rulebook`
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Diagram of Ken's 2-agent baseline architecture:
    - **`Trading Agent / Scout`:** Researches news, flow, technicals, and sentiment; dated evidence produces a `BUY / SELL / HOLD` proposal; **NEVER places orders**.
    - **`Deterministic R1–R11 rule gate` (`Guard-owned checks`)**
    - **`Portfolio Agent / Guard`:** Owns accounts, positions, and orders; validates proposals; sole execution path; **NEVER originates trades**.
  - Cycle workflow (`Every 15 minutes`): `Check -> Scan (up to 8) -> Research -> Decide -> Gate / execute`.
  - Summary bar: **`Paper · long · cash | 3.5% starter | Missing evidence -> HOLD | Submitted != filled`**.
  - Footer note: **`Original demo: HK + US. Competition: US only. Illustrative setup.`**
- **Takeaway for VETO:** Enforce strict separation of duties in VETO's agent definitions: the Bull/Prosecutor agents **never place orders**, and the CRO/Portfolio Guard agent **never originates trades** and only executes proposals that pass the deterministic rule gate (`exit 0`).

#### Slide 33 — [Screenshot 2026-11-16 at 19.31.17.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.31.17.png)
- **Title:** `My demo setup: two agents, one rulebook` (Continued)
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Second capture of Slide 32 while Ken explained the 15-minute cycle and why `Missing evidence -> HOLD` and `Submitted != filled` prevent hallucinated trades.
- **Takeaway for VETO:** Include explicit `Missing evidence -> HOLD` and `Submitted != filled` rules in VETO's risk policy.

#### Slide 34 — [Screenshot 2026-11-16 at 19.32.08.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.32.08.png)
- **Title:** `Human approval first. Earn greater autonomy.`
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - 3-stage autonomy progression:
    1. **Human review:** Approve every paper order. No approval, no order.
    2. **Bounded automation:** After tests: small orders only. Approve exceptions.
    3. **Proven autonomy:** Stay inside proven limits. Outside limits: stop or review.
  - Provides copy-paste prompts for adding human order approval in QCA templates.
- **Takeaway for VETO:** Add an Autonomy Mode selector (`1: Human Review` | `2: Bounded Automation` | `3: Proven Autonomy`) or highlight how VETO supports human override/approval alongside autonomous guardrails.

#### Slide 35 — [Screenshot 2026-11-16 at 19.32.29.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.32.29.png)
- **Title:** `Human approval first. Earn greater autonomy.` (Continued)
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Second capture of Slide 34 focusing on the Qoder chat prompt to update QCA agent templates via the QCA plugin.
- **Takeaway for VETO:** Shows how the QCA plugin can update cloud agent templates directly from Qoder Desktop chat.

#### Slide 36 — [Screenshot 2026-11-16 at 19.33.50.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.33.50.png)
- **Title:** `Make automation deliberate: schedules and channels`
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Gives exact natural-language prompts for QCA Forward Mode schedules:
    - **Create a schedule:** `“Every 15 minutes on US trading days, 09:30–16:00 America/New_York, run my market-research agent. Check the exchange calendar, skip holidays, and post a concise summary here. Stop after the competition window.”`
    - **Inspect runs:** `“Show my schedules and the latest run status, errors and outputs.”`
    - **Stop future triggers:** `“Delete this schedule to stop future triggers; show any runs still active.”`
  - Notes that creating the schedule from a configured Slack/Teams channel routes agent replies directly to that channel.
- **Takeaway for VETO:** Use `America/New_York` (`09:30–16:00`) or explicit SGT session schedules with holiday checks and competition end-date cutoffs.

#### Slide 37 — [Screenshot 2026-11-16 at 19.34.06.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.34.06.png)
- **Title:** `Compete on evidence, control and clarity` (Published Provisional Rubric)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Donut chart of the **100% Judging Rubric**:
    - **`Qoder / QCA usage`: 30%**
    - **`Strategy / risk`: 30%**
    - **`Risk-adjusted return`: 25%**
    - **`Reuse / documentation`: 15%**
  - Right column (`Make the evidence inspectable`):
    1. **Establish a baseline:** Show what your approach improves.
    2. **Test out of sample:** Separate tuning from evaluation.
    3. **Model execution friction:** Include costs and partial fills.
    4. **Keep decision logs:** **Include rejected and failed decisions.**
    5. **Make results reproducible:** Document how to rerun the work.
- **Takeaway for VETO:** Directly validates VETO's **Shadow Veto Ledger** (which logs rejected decisions and tracks their counterfactual outcome) and tells us to also include execution friction modeling (fees, spreads, slippage) in our telemetry.

#### Slide 38 — [Screenshot 2026-11-16 at 19.34.43.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.34.43.png)
- **Title:** *Live Demo:* Qoder Desktop Generating `one-pager.html` and `one-pager.pdf` (`Moomoo > Create one-pager HTML PPT`)
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Shows Qoder Desktop generating a single-page HTML/PDF presentation (`one-pager.html` and `one-pager.pdf`) for the competition judges, plus the workspace file tree containing `.qoder`, `agents`, `dashboard`, `dist`, `skill-packages`, `slides`, `DISCLAIMER.md`, `one-pager.html`, and `one-pager.pdf`.
- **Takeaway for VETO:** We should generate a polished `one-pager.html` inside VETO so judges can open it in full-screen (`press F for fullscreen`) to review our entire architecture and rulebook at a glance!

#### Slide 39 — [Screenshot 2026-11-16 at 19.34.56.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.34.56.png)
- **Title:** *Live Demo:* Fullscreen View of Ken's `one-pager.pdf` (`Two agents. One rulebook. Paper money only.`)
- **Category:** E. Reference Multi-Agent Architectures, PRDs & Prompts
- **Explanation & Content:**
  - Full-screen preview of `one-pager.pdf` organized into 3 clean columns:
    1. **THE DESK / separation of duties:** `Trading Agent (SCOUT)` (*Never places an order; Output -> Gated Proposal*) + `Portfolio Agent (GUARD)` (*Runs deterministic R1–R11 gate; Never originates a trade; Output -> Confirmed Fill*).
    2. **ONE CYCLE / every 15 minutes:** `01 Check STATE` $\rightarrow$ `02 Scan CANDIDATES (up to 8)` $\rightarrow$ `03 Research EVIDENCE` $\rightarrow$ `04 Decide ONE SIGNAL` $\rightarrow$ `05 Gate + execute`.
    3. **THE STRATEGY / what earns an order:**
       - `SIGNAL (evidence, not momentum)`: Dated, attributable reading across `NEWS & FILINGS`, `CAPITAL FLOW`, `TECHNICALS`, `SENTIMENT`. Price momentum alone is not a signal.
       - `SIZE (starter)`: `3.5% of assets` (Max 3 new/cycle, 8 open, 35% book).
       - `STOP (at structure)`: `6–10%` capped by `min(10%, 2×ATR14)`, chase cap `1×ATR14`.
       - `EXIT (close-based)`: `Next open` on close through stop/target; no new BUYs in last 15 min.
       - `FLOOR (conviction)`: `0.50 confidence`; no averaging down—ever.
- **Takeaway for VETO:** Serves as the gold-standard template for our own VETO One-Pager HTML/PDF deliverable.

#### Slide 40 — [Screenshot 2026-11-16 at 19.35.15.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.35.15.png)
- **Title:** `Stay inside the competition guardrails`
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Top 4 stat cards: **`$100k` USD virtual funds**, **`200` Executed orders/day**, **`100` Maximum positions**, **`<=40%` Single-stock exposure**.
  - Left column:
    - **Eligible universe:** *"US-listed stocks, ETFs and options only. Exclude stocks below $1 and companies below $500m."*
    - **Build a conservative MVP:** *"Account for simulator costs, partial fills and instrument availability. No reset or revival."*
  - Right column (`Save tokens and model cost`): Use stronger models for complex analysis, cheaper models for narrow execution after testing, send compact state/logs, and keep risk checks deterministic.
  - Bottom banner: **`Qoder AI Trading Agent Challenge Paper Trading Account`** — *"Practice in other paper accounts; use the challenge account for competition trading."*
- **Takeaway for VETO:** Hard-code `$100k`, `200 orders/day`, `100 max positions`, `<=40% single-stock cap`, `US-only`, `price >= $1`, and `mkt_cap >= $500M` into VETO's rule gate and UI.

#### Slide 41 — [Screenshot 2026-11-16 at 19.37.26.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.37.26.png)
- **Title:** `Keep building: your competition credits`
- **Category:** H. Live Reference Dashboards, Credits & Promotions
- **Explanation & Content:**
  - 3 steps to get credits:
    1. **Register Qoder** with the same Luma competition email $\rightarrow$ Organizers batch-enable Pro with **2,000 credits**.
    2. **Claim your free top-up** $\rightarrow$ After the first 2,000 credits are used, claim **1,500 extra credits FREE (US$20)**.
    3. **Need more? Pay half price** $\rightarrow$ Buy further credits at **50% off** using your competition email.
  - QR code and link: **`https://claims.sg-cloudace.com/`**.
- **Takeaway for VETO:** Gives you 3,500 free Qoder Pro credits (2,000 initial + 1,500 top-up) plus 50% off any additional packs.

---

### Part II: Moomoo Strategy Briefing & MCP Session (Slides 42–81)
*Deck URL: `https://moomoo-strategy-briefing-j692pppjg7l.qoder.website/` | Presenter: Alwin Aw (Options Trading Educator, Moomoo Malaysia)*

#### Slide 42 — [Screenshot 2026-11-16 at 19.40.49.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.40.49.png)
- **Title:** `DISCLAIMER` (Slide `03 / 43` of Alwin Aw's Strategy Briefing Deck)
- **Category:** A. Disclaimers & Industry Context
- **Explanation & Content:**
  - Educational and regulatory disclaimer for Alwin Aw's session, noting that every ticker, strike, premium, and dollar figure shown is a hypothetical illustration for the paper-trading challenge, not financial advice, alongside MAS/FINRA/SC Malaysia entity disclosures.
- **Takeaway for VETO:** Sets up the educational strategy session.

#### Slide 43 — [Screenshot 2026-11-16 at 19.40.53.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.40.53.png)
- **Title:** `GETTING STARTED` (Slide `04 / 43`, `CH 03 The Challenge`)
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - 3 onboarding steps:
    1. **Moomoo Account Sign Up** (Verified with ID and Address).
    2. **Submit Moomoo ID to Moomoo Representative**.
    3. **Qoder Desktop > Extension:** Provide permission to access Moomoo MCP (`moomoo OpenAPI v1.0.0`, HTTP/OAuth endpoint `https://mcp.moomoo.com/mcp` exposing 100+ tools) & prompt for your Competition Account No (with Paper Trading Account enabled).
- **Takeaway for VETO:** Confirms the exact Moomoo extension setup inside Qoder Desktop.

#### Slide 44 — [Screenshot 2026-11-16 at 19.41.25.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.41.25.png)
- **Title:** `JUDGING CRITERIA` (Slide `05 / 43`, `CH 03 The Challenge`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Highlights **`55% Trade Strategy Modeling (More than half the score)`** on the left, broken down on the right as:
    - **25% — Risk-adjusted Return:** Trading performance evaluated relative to the risks taken (**Sharpe Ratio**).
    - **30% — Strategy & Risk Design:** Clear trading thesis and edge, if-then rules, risk controls (i.e., position limits, drawdown response, and kill switches).
    - **30% — Qoder Use:** Multi-agents engineering, orchestration, automation, dashboards, and reusable skills.
    - **15% — Easy to reuse:** Agent templates, reusable skills and scripts, presentation slides/reports.
- **Takeaway for VETO:** Notice how Slide 44 explicitly calls out **"Clear trading thesis and edge, if-then rules, risk controls (ie. Position limits, drawdown response and kill switches)"** for 30% of the score—which is the exact centerpiece of VETO!

#### Slide 45 — [Screenshot 2026-11-16 at 19.42.16.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.42.16.png)
- **Title:** `COMPETITION GOAL` (Slide `06 / 43`, `CH 03 The Challenge`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - **Speed Trading:** Find & Trade Your Edge in 2 Weeks.
  - **Edge:** `Quantity of Trades x Quality of Setups`.
  - **Role:**
    - **You:** `Risk Manager (+ Trader if Require)`
    - **AI Agents:** `Team Process to Filter Negatives and Keep Positives`
- **Takeaway for VETO:** **Quote this slide directly in VETO's README and One-Pager!** VETO literally means *"to filter out the Negatives and keep the Positives while empowering the human as Chief Risk Manager."*

#### Slide 46 — [Screenshot 2026-11-16 at 19.43.22.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.43.22.png)
- **Title:** `COMPETITION TIMELINE` (Slide `07 / 43`, `CH 03 The Challenge`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Full schedule table from **Mon, Nov 16 (Day 0 Setup)** to **Mon, Nov 30 (23:59 SGT Final Submission Deadline)**:
    - **SGT Daily Windows:** Pre-Market `5:00 PM – 10:30 PM`, Regular `10:30 PM – 5:00 AM (+1d)`, After-Hours `5:00 AM – 9:00 AM (+1d)`.
    - **Tue, Nov 17 – Fri, Nov 20:** 4 Full Trading Days.
    - **Mon, Nov 23 – Wed, Nov 25:** 3 Full Trading Days (watch for thinning institutional volume Wed afternoon).
    - **Thu, Nov 26:** **CLOSED** (*No U.S. Trading — Thanksgiving*). Good day to audit agent logs, refine risk parameters, and fix bugs.
    - **Fri, Nov 27:** **0.5 Day (Early Close)** — Regular session closes at `1:00 PM ET` (`2:00 AM SGT` Sat Nov 28); After-Hours until `6:00 AM SGT`. Flatten intraday positions early.
    - **Sat, Nov 28:** **CLOSED** (*Official trading window closes*).
    - **Mon, Nov 30 (`23:59 SGT`):** Final submission deadline for code, agent architecture, and paper-trading results.
- **Takeaway for VETO:** Gives us the exact 7.5-day trading calendar and SGT session hours to hard-code into VETO.

#### Slide 47 — [Screenshot 2026-11-16 at 19.44.14.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.44.14.png)
- **Title:** `COMPETITION TIMELINE` (Slide `07 / 43`, Continued)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Second capture of Slide 46 while Alwin highlighted the Thanksgiving closure (`Thu, Nov 26`) and Black Friday early close (`Fri, Nov 27` at `2:00 AM SGT +1d`).
- **Takeaway for VETO:** Reinforces that agents must be schedule-aware for Thanksgiving and Black Friday.

#### Slide 48 — [Screenshot 2026-11-16 at 19.44.45.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.44.45.png)
- **Title:** `MOOMOO X QODER: 3 KEY TAKEAWAYS (A.I.M.)` (Slide `08 / 43`, `CH 03 The Challenge`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - **A — Automate & Iterate (20-Hr Setup + 8.5 Days):**
    - *DO:* Ship a simple baseline fast (ORB at 10:30 PM SGT, momentum, or mean reversion) and let your Qoder agent do the heavy lifting on optimization.
    - *DON'T:* Don't waste setup hours hunting for a "perfect" strategy.
  - **I — Isolate Sessions (3 Daily Market Windows):**
    - *DO:* Code explicit SGT session flags for Pre-Market (`5:00 PM`), Regular Hours (`10:30 PM`), and After-Hours (`5:00 AM`) to adjust positions, order types, and sizing.
    - *DON'T:* Don't run one blind logic 24/7. Thin extended-hours volume causes wide spreads, partial fills, and stranded limit orders.
  - **M — Manage Holiday Cutoffs (`Nov 26 Closed | Nov 27 Half-Day`):**
    - *DO:* Hard-code flatten timers before `2:00 AM SGT` on Sat, Nov 28 (Black Friday 1:00 PM ET early close) and skip Thu, Nov 26 (Thanksgiving).
    - *DON'T:* Don't leave positions open into the holiday break. **No Reset Cards are allowed**—unmanaged weekend/holiday gaps can trigger forced liquidation.
- **Takeaway for VETO:** We should add an explicit **A.I.M. Session & Holiday Guardrail status bar** in VETO (`Session: REGULAR (22:30–05:00 SGT)` | `Holiday Flatten Timer: ARMED (Nov 28 02:00 SGT)`).

#### Slide 49 — [Screenshot 2026-11-16 at 19.45.38.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.45.38.png)
- **Title:** `NOV'S MUST-KNOW FINANCIAL EVENTS` (Slide `09 / 43`, `CH 04 Risk × Return`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Moomoo calendar graphic of November 2026 macro & earnings events:
    - `11/16`: Fed AI and productivity conference + **Week of Nov 16: Anthropic IPO**.
    - `11/17`: `08:30 ET` U.S. retail sales (OCT) + **NVIDIA (`NVDA`) Earnings After Market**.
    - `11/18`: `14:00 ET` Fed releases October monetary policy meeting minutes.
    - `11/25`: `08:30 ET` PCE (OCT) + `14:00 ET` Fed Beige Book.
    - `11/26`: Thanksgiving (U.S. stock markets closed all day).
    - `11/27`: `13:00 ET` U.S. stock markets close early.
- **Takeaway for VETO:** **NVIDIA (`US.NVDA`) reports earnings after market on Tue, Nov 17!** Having `US.NVDA` as our primary active thesis and earnings-shock scenario in VETO is ultra-topical for this exact competition week.

#### Slide 50 — [Screenshot 2026-11-16 at 19.46.11.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.46.11.png)
- **Title:** `RISK × RETURN: THE U.S. ASSET-CLASS SPECTRUM` (Slide `10 / 43`, `CH 04 Risk × Return`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Shows the allowed vs. prohibited products:
    - **`✓ BROAD ETFs • STOCKS • LEVERAGED ETFs • OPTIONS`** (Green)
    - **`✗ CRYPTO/FUTURES`** (Red)
- **Takeaway for VETO:** Explicitly ban `CRYPTO` and `FUTURES` in VETO's pre-trade rule gate.

#### Slide 51 — [Screenshot 2026-11-16 at 19.47.00.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.47.00.png)
- **Title:** `AUDIENCE CHALLENGE: Where would you place each product?` (Slide `11 / 43`, `CH 04 Risk × Return`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Interactive audience quiz plotting `POTENTIAL RETURN` (Y-axis) vs. `RISK / DOWNSIDE` (X-axis) for `SPY • NVDA • TQQQ • SPX OPTIONS`.
- **Takeaway for VETO:** Introduces the 4 asset classes on the risk-return spectrum.

#### Slide 52 — [Screenshot 2026-11-16 at 19.47.59.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.47.59.png)
- **Title:** `PROGRESSIVE REVEAL — Reveal 3: Leveraged & Inverse ETFs` (Slide `14 / 43`, `CH 04 Risk × Return`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Plots the first 3 categories on the Risk × Return grid:
    - **`01 BROAD & SECTOR ETFs`:** Lower–moderate volatility (`SPY • QQQ • IWM • XLF • SMH`).
    - **`02 SINGLE STOCKS`:** Moderate–higher volatility (`NVDA • TSLA • AAPL • AMD • PLTR`).
    - **`03 LEVERAGED / INVERSE ETFs`:** High volatility • 1.5×–3× daily reset (`TQQQ • SQQQ • SOXL • NVDL • TSLL`).
  - Note: *"Daily reset leverage (1.5×–3×) can compound differently over multi-day holding periods."*
- **Takeaway for VETO:** Include tickers from these exact lists in VETO's watchlist and warn against multi-day volatility decay on `TQQQ / SQQQ / SOXL / NVDL / TSLL`.

#### Slide 53 — [Screenshot 2026-11-16 at 19.48.30.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.48.30.png)
- **Title:** `PROGRESSIVE REVEAL — Reveal 4: Index, ETF & Stock Options` (Slide `15 / 43`, `CH 04 Risk × Return`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Adds **`04 OPTIONS (Index • ETF • Stock)`** as a wide vertical range bar on the right side of the Risk × Return chart.
  - Note: *"Options have non-linear payoffs: buyers risk the premium paid; uncovered sellers may face substantial downside."*
- **Takeaway for VETO:** In VETO's risk policy, restrict options to **defined-risk structures** (long calls/puts or vertical debit/credit spreads) and forbid uncovered/naked short options.

#### Slide 54 — [Screenshot 2026-11-16 at 19.48.53.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.48.53.png)
- **Title:** `MOOMOO × QODER: U.S. ASSET CLASSES: RISK × RETURN SPECTRUM` (Slide `16 / 43`, `CH 04 Risk × Return`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Complete summary diagram of the 4 tradable U.S. product categories (`01 BROAD & SECTOR ETFs`, `02 SINGLE STOCKS`, `03 LEVERAGED & INVERSE ETFs`, `04 OPTIONS`) with an upward risk-return trendline and the distinction between defined-risk option buyers and uncovered option sellers.
- **Takeaway for VETO:** Shows how a multi-asset U.S. portfolio can blend low-beta ETFs (`SPY, QQQ, XLF`), catalyst stocks (`NVDA, PLTR`), tactical intraday leveraged ETFs (`TQQQ, SOXL`), and defined-risk options.

#### Slide 55 — [Screenshot 2026-11-16 at 19.49.33.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.49.33.png)
- **Title:** `Paper trading: Four categories. Different risk mechanics.` (Slide `17 / 43`, `CH 05 Playbook & Guardrails`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - 2×2 reference grid summarizing the risk mechanics and benchmark tickers for all 4 categories:
    1. **Broad & Sector ETFs:** `SPY • QQQ • IWM • XLF • SMH`
    2. **Single Stocks:** `NVDA • TSLA • AAPL • AMD • PLTR`
    3. **Leveraged & Inverse ETFs:** `TQQQ • SQQQ • SOXL • NVDL • TSLL • TSLQ`
    4. **Index, ETF & Stock Options:** `SPX • XSP • SPY • QQQ • TQQQ • NVDA • TSLA`
- **Takeaway for VETO:** Use this exact ticker universe as VETO's default U.S. watchlist!

#### Slide 56 — [Screenshot 2026-11-16 at 19.51.07.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.51.07.png)
- **Title:** `SIMULATION PLAYBOOK: Strategy Considerations for the 8.5-day window` (Slide `18 / 43`, `CH 05 Playbook & Guardrails`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - Lists recommended strategies for each of the 4 product categories over the 8.5-day sprint:
    - **`01 ETFs`:** Macro / index trend-following • opening-range breakouts (ORB) • long/short sector pairs.
    - **`02 Stocks`:** Catalyst reactions • intraday mean-reversion • directional short-selling on overextended equities.
    - **`03 Leveraged / inverse ETFs`:** Short-term intraday directional momentum • tactical hedging without stock-borrow fees.
    - **`04 Options`:** Defined-risk vertical spreads • high-IVR iron condors • intraday directional debit spreads.
- **Takeaway for VETO:** Notice how **`03 Leveraged / inverse ETFs`** (`SQQQ`, `TSLQ`) can be used for **tactical hedging without paying the 6.0% short-selling overnight interest**! That is a great rule to encode into VETO's Prosecutor/CRO logic.

#### Slide 57 — [Screenshot 2026-11-16 at 19.52.53.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.52.53.png)
- **Title:** `RISK CONTROLS: Competition rules & operational guardrails` (Slide `19 / 43`, `CH 05 Playbook & Guardrails`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Lists the 5 core competition rules:
    1. **Position concentration:** At least 3 distinct tickers; single-asset position cap **40%**. Target **35–38%** to leave a buffer.
    2. **Eligible universe:** Share price **$\ge \text{USD } 1.00$** and market capitalisation **$\ge \text{USD } 500\text{M}$**.
    3. **Financing:** **4.8% long / 6.0% short** annualised interest, applied daily after market close; intraday round-trips incur no overnight interest.
    4. **Margin & liquidation:** Long: **50% initial / 40% maintenance**. Short: **60% initial / 50% maintenance**. Leveraged products plus margin increase liquidation risk.
    5. **Execution ceiling:** Maximum **200 executed orders per day**. Pre-market and after-hours: use limit orders to manage wider spreads and partial fills.
- **Takeaway for VETO:** Every single one of these 5 rules must be checked in `scripts/risk_gate.py` and surfaced in the VETO UI.

#### Slide 58 — [Screenshot 2026-11-16 at 19.53.44.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.53.44.png)
- **Title:** `DERIVATIVES: Options: settlement, exercise & fees` (Slide `20 / 43`, `CH 05 Playbook & Guardrails`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - **Index Options (`SPX / XSP`):** Cash-settled. No delivery of ETF or stock shares at settlement.
  - **ETF / Stock Options:** In-the-money contracts **auto-exercise into shares after 4:00 PM ET**. Insufficient margin can trigger forced liquidation.
  - **Fee Structure:** Minimum **USD 1.99 commission + USD 0.30 per-contract platform fee**. Fees can affect small-lot trading frequency.
  - **Bottom Operational Control Banner:** **`Operational control: include an automated position-closing rule before market close on expiration day.`**
- **Takeaway for VETO:** Add an explicit `Option Expiry Auto-Close` rule (`Close all ITM/near-ATM ETF & stock options 30 mins before 4:00 PM ET on expiry day`) to VETO's CRO guardrail list.

#### Slide 59 — [Screenshot 2026-11-16 at 19.54.24.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.54.24.png)
- **Title:** `TECHNICAL & RISK GUARDRAILS: AI agent design: preserve capital first` (Slide `21 / 43`, `CH 05 Playbook & Guardrails`)
- **Category:** D. Competition Rubric, Timeline, Asset Classes & Hard Rules
- **Explanation & Content:**
  - Summarizes the 4 technical guardrails every AI agent must implement:
    1. **Pre-trade filters:** Exclude securities below USD 1.00 or market cap below USD 500M. Target 35–38% sizing under the 40% ceiling.
    2. **Order discipline:** Keep execution within 200 orders/day; use limit orders in Pre-Market (`5:00 PM – 10:30 PM SGT`) and After-Hours (`5:00 AM – 9:00 AM SGT`).
    3. **Expiration automation:** Close ETF / stock option positions before expiry-day market close to avoid unintended share delivery and margin shortfalls.
    4. **No reset card:** Reset Cards are not permitted. Use maximum daily drawdown limits, position-level stop-losses, and minimum liquidity buffers.
- **Takeaway for VETO:** Directly maps to VETO's pre-trade CRO checks and circuit breaker architecture.

#### Slide 60 — [Screenshot 2026-11-16 at 19.54.48.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.54.48.png)
- **Title:** `AI Trade Idea Generation & Research Pipeline` (Slide `22 / 43`, `CH 05 Playbook & Guardrails`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - 5-stage horizontal pipeline diagram:
    1. **`1 THESIS (Define Your Edge)`:** Market hypothesis & strategy theme.
    2. **`2 MULTI-FACTOR INPUTS (Scan the Landscape)`:** Macroeconomic, Fundamental (Filter), Technical Analysis, Sentiment & Flow, Seasonality & Earnings.
    3. **`3 OUTLOOK (Form a View)`:** `↑ Bullish`, `↓ Bearish`, `~ Neutral / Range-Bound`.
    4. **`4 VEHICLE & EDGE (Choose the Best Product)`:** `ETFs`, `Stocks (L/S)`, `Options`.
    5. **`5 Edge / Expectancy`:** $(\text{Win\%} \times \text{Avg Win}) - (\text{Loss\%} \times \text{Avg Loss})$.
  - Bottom execution bar: **`EXECUTION & TRADE MANAGEMENT (Sizing • Bracket/Trailing Orders • Rolling)`**.
- **Takeaway for VETO:** Shows the exact multi-factor research pipeline expected before an order reaches the execution engine.

#### Slide 61 — [Screenshot 2026-11-16 at 19.56.29.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.56.29.png)
- **Title:** `TRADE IDEA GENERATION` (Slide `23 / 43`, `CH 06 Idea Generation`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - Lists 7 concrete sources of trade ideas:
    1. **Macroeconomics cycles:** CPI, PPI, Fed announcements.
    2. **Fundamental (sector level):** Sector rotation.
    3. **Technical:** Bull flag chart pattern for S&P 500 stocks (screener to watchlist).
    4. **Sentiment:** Earnings, seasonal patterns.
    5. **Playbook:** Opening range breakout (ORB), trend following, mean reversion (generated from Qoder).
    6. **Copy a winning trader** (video, image, book, social media) and innovate (e.g., Moomoo's official **Options Playbook** community account `ID: 106809606`, shown in the mobile screenshot on the right).
    7. **Academic hubs:** `https://www.ssrn.com/ssrn/` and `https://scholar.google.com/`.
- **Takeaway for VETO:** Shows how diverse signal sources can feed into VETO's `Bull Analyst (alpha-proposer)` agent.

#### Slide 62 — [Screenshot 2026-11-16 at 19.58.12.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.58.12.png)
- **Title:** `MACROECONOMIC NEWS` (Slide `24 / 43`, `CH 06 Idea Generation`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - 5 mobile screenshots of the Moomoo app (`Markets -> US -> Macroeconomic Data / Economic Calendar`) showing US CPI YoY vs. Core CPI, FOMC Target Rate probabilities, the **Fed Dot Plot** (median expected rate ~4.125% end of 2026), the **US Buffett Indicator** vs. S&P 500, and the **Economic Calendar** with 3-star macro release timestamps and consensus vs. previous figures.
- **Takeaway for VETO:** Our `Regime Radar` skill can reference macro release windows (e.g.,Retail Sales Nov 17, FOMC Minutes Nov 18, PCE Nov 25) to automatically tighten risk multipliers ahead of high-impact macro prints.

#### Slide 63 — [Screenshot 2026-11-16 at 19.58.39.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.58.39.png)
- **Title:** `FUNDAMENTAL` — Sector Heat Map & Performance (Slide `25 / 43`, `CH 06 Idea Generation`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - Left: Moomoo Desktop **Heat Map** (`United States -> Industry & Stock`) showing sector blocks (`Technology +2.58%`, `Financial Services +2.50%`, `Communication Services +3.19%`).
  - Right: **`https://finviz.com/groups`** bar charts comparing **1 Day Performance** vs. **1 Week Performance** across all 11 US sectors.
- **Takeaway for VETO:** Use sector relative strength (comparing 1-day vs. 1-week sector performance) to ensure Bull pitches align with leading sectors and avoid lagging sectors.

#### Slide 64 — [Screenshot 2026-11-16 at 19.59.24.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2019.59.24.png)
- **Title:** `FUNDAMENTAL` — Sector Rotation & Economic Cycle (Slide `26 / 43`, `CH 06 Idea Generation`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - 4-stage Moomoo infographic (`Sector Rotation: Economic cycle and sector performance`):
    1. **Recovery (Cyclical Sectors):** Financials/Banks, Real Estate, Consumer Discretionary, Industrials (*Low rates, growth picking up*).
    2. **Expansion (High-Growth Sectors):** Technology (AI Stocks), Communication Services (*Capex expanding, risk appetite rising*).
    3. **Late-Cycle (Value Sectors):** Energy, Materials (*Growth slows, inflation rising, CB tightening*).
    4. **Recession (Defensive Sectors):** Consumer Staples, Healthcare, Utilities (*Activity contracting, risk-off sentiment rising*).
- **Takeaway for VETO:** Provides the macro-to-sector mapping for VETO's `Regime Radar` and sector exposure caps.

#### Slide 65 — [Screenshot 2026-11-16 at 20.00.14.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.00.14.png)
- **Title:** `TECHNICALS` — Screener to Watchlist Workflow (Slide `27 / 43`, `CH 06 Idea Generation`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - Moomoo Desktop Stock Screener (`Stage 2` saved screen on `United States`, `Index: S&P 500`, `Options: Yes`) filtering for:
    - Weekly Price > 30-week MA
    - Daily RSI(14) > 50
    - Weekly 30 MA > Weekly 200 MA
  - Returns `211 matches found` (`AAPL`, `AMZN`, `TSLA`, `LLY`, `BRK.B`, etc.) with a red highlight box around **`+ Add to Watchlist`**.
  - Caption: `Source: Moomoo (Screener to Watchlist for Qoder Agent)`.
- **Takeaway for VETO:** Demonstrates a super clean trick: run a complex technical screen in Moomoo Desktop, click **`+ Add to Watchlist`**, and since we granted the `Watchlists` OAuth permission to Moomoo MCP, our Qoder agent can immediately fetch that curated watchlist via MCP!

#### Slide 66 — [Screenshot 2026-11-16 at 20.01.12.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.01.12.png)
- **Title:** `TECHNICALS` — Moomoo AI Chart Pattern Scanner (Slide `28 / 43`, `CH 06 Idea Generation`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - Screenshot of **Moomoo AI (`Expert` mode)** responding to the prompt:
    `Visualise S&P 500 stocks daily charts for bull flag patterns with support & resistance`
  - Identifies 11 bull-flag formations among 24 large-cap S&P 500 stocks, ranking `1. Oracle (ORCL.US)` (Confidence `100.0`, Support `$137.43`, Resistance `$143.07`, Latest close `$142.30`), followed by `AMD.US`, `MSFT.US`, and `NVDA.US`.
- **Takeaway for VETO:** Adding `US.ORCL` or `US.AMD` bull-flag breakout pitches to VETO's Courtroom Debate stream directly echoes Alwin's technical pattern demo.

#### Slide 67 — [Screenshot 2026-11-16 at 20.01.43.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.01.43.png)
- **Title:** `MARKET SENTIMENT` — Post Mid-Term Election Seasonality (Slide `29 / 43`, `CH 06 Idea Generation`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - Screenshot from `Seasonax.com` showing the historical trend of the S&P 500 (`GSPC`) around US Midterm Elections (`-10` to `+10` days across 24 observations over 98 years), showing a post-election consolidation (`45.83%` win rate, `-0.52%` avg return in days `0` to `+10`).
- **Takeaway for VETO:** Demonstrates using historical event seasonality statistics as an input factor or Prosecutor risk flag.

#### Slide 68 — [Screenshot 2026-11-16 at 20.02.29.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.02.29.png)
- **Title:** `SENTIMENT/NEWS` — `'Affair Rally' example prompt` (Slide `30 / 43`, `CH 06 Idea Generation`)
- **Category:** F. Trading Playbooks, Idea Generation & Market Analysis
- **Explanation & Content:**
  - Left: Satirical chart comparing stock returns after tech CEO affair headlines (Bezos/Amazon +213%, Gates/Microsoft +114%, Chey/SK hynix +3,563%, Brin/Alphabet +1,244%, Huang/NVIDIA -13.3%).
  - Right: Shows how to turn an unconventional sentiment narrative into a disciplined Qoder prompt:
    > `"For NVDA, analyse the 'Affair Rally' thesis and identify potential pullback opportunities based on predefined technical criteria, including a candlestick close above the previous day's high and supporting trading volume. Evaluate suitable instruments (stock, leveraged ETF or options) for a simulated trade based on predefined risk limits and virtual portfolio parameters."`
- **Takeaway for VETO:** Even narrative/news theses must be gated by objective technical criteria (close above prior day's high + volume) and strict portfolio risk parameters.

#### Slide 69 — [Screenshot 2026-11-16 at 20.03.26.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.03.26.png)
- **Title:** `ORDER MANAGEMENT AGENT` (Slide `31 / 43`, `CH 07 Execution & Edge`)
- **Category:** G. Order Execution, Ladder Entry, Expectancy & Agent Limits
- **Explanation & Content:**
  - 5 mobile screenshots of Moomoo Paper Trading (`SG moomoo API 模拟交易大赛内测`) on `NVDA`, illustrating the 6 supported order types:
    1. **Limit** (*Buy/Sell at a limit price*)
    2. **Market** (*Buy or sell order at the current market price*)
    3. **Stop Limit** (*Auto-place a limit order when the price reaches the specific trigger price*)
    4. **Stop Market** (*Auto-place a market order when the price reaches the specific trigger price*)
    5. **Trailing Stop Limit `NEW`** (*Auto-place a limit order based on trailing amount or percentage + limit offset*)
    6. **Trailing Stop `NEW`** (*Auto-place a market order based on trailing amount or percentage*)
  - Companion URL: **`https://moomoo-order-types-j692pppjg7l.qoder.website`**.
- **Takeaway for VETO:** In VETO's execution telemetry, specify the exact Moomoo order type (`LIMIT`, `STOP_LIMIT`, `TRAILING_STOP_LIMIT`) rather than generic market orders.

#### Slide 70 — [Screenshot 2026-11-16 at 20.04.40.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.04.40.png)
- **Title:** `LADDER ENTRY (BEST FILL PRICE)` (Slide `32 / 43`, `CH 07 Execution & Edge`)
- **Category:** G. Order Execution, Ladder Entry, Expectancy & Agent Limits
- **Explanation & Content:**
  - Shows a Qoder Agent executing a **Ladder Entry** algorithm in the background to get price improvement inside the bid-ask spread:
    - **Order:** `3235887 (US.XXX)`
    - **Cycle 0:** `$57.65 → $57.75 — modified OK`
    - **Step:** `+$0.10 every 5 minutes`
    - **Ceiling:** `$59.30 (the current ask) — never exceeded`
    - **Cycles:** `15 (~70 min), reaching $59.15`
    - **Stop conditions:** `filled, cancelled, or ceiling reached`
- **Takeaway for VETO:** **Add a `Ladder Entry` execution mode to VETO's CRO / Order Management skill!** Walking a limit order up by `+$0.10` every 5 minutes capped at the ask is a textbook example of "Modeling execution friction" (Slide 37) and smart agentic order management.

#### Slide 71 — [Screenshot 2026-11-16 at 20.05.31.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.05.31.png)
- **Title:** `EXPECTANCY FORMULA (EDGE)` (Slide `33 / 43`, `CH 07 Execution & Edge`)
- **Category:** G. Order Execution, Ladder Entry, Expectancy & Agent Limits
- **Explanation & Content:**
  - Subtitle: **"Win rate feels good. Positive Expectancy is what matters."**
  - Bar chart of 10 trades: 9 wins of `+$100` each (`90%` Win Rate) + 1 loss of `-$1,200` = **`-$300` Net P&L** (**`-$30 / trade` Expectancy**).
  - Formula: $\text{EXPECTANCY} = (90\% \times \$100) - (10\% \times \$1,200) = -\$30\text{ per trade}$.
- **Takeaway for VETO:** Explains mathematically why VETO exists: preventing that single `-$1,200` tail loss via the Short-Seller Prosecutor & hard 1.5x ATR stop turns a negative-expectancy strategy into a positive-expectancy (`+EV`) strategy!

#### Slide 72 — [Screenshot 2026-11-16 at 20.06.21.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.06.21.png)
- **Title:** `RISK MANAGEMENT FRAMEWORK` (Slide `34 / 43`, `CH 07 Execution & Edge`)
- **Category:** G. Order Execution, Ladder Entry, Expectancy & Agent Limits
- **Explanation & Content:**
  - Venn diagram intersecting **`MARKET`** (*Direction, Timing, Volatility — Cut losers, hold & close winners*) and **`ACCOUNT (RISK)`** (*Entry & exit rules, Max loss, Position size — Strategy first, risk management second*) to produce **`POSITIVE EXPECTANCY (+EV) / ACCOUNT GROWTH`**.
  - Right callout: *"Rules tell you when. Max loss tells you how much. Size tells you whether you survive the streak."*
  - Bottom callout:
    1. **Simple:** Fixed dollar / `%` risk per trade.
    2. **Advanced:** **Van Tharp (R Multiples), Kelly Criterion**.
- **Takeaway for VETO:** Notice that Slide 72 explicitly names **Van Tharp (R Multiples)** and **Kelly Criterion** as advanced position sizing—and VETO already has `kelly-atr-guardrail` and `2.0R` minimum asymmetry checks!

#### Slide 73 — [Screenshot 2026-11-16 at 20.08.46.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.08.46.png)
- **Title:** `TRADING AGENT CAPABILITIES (CAN DO)` (Slide `35 / 43`, `CH 08 Agent Capabilities`)
- **Category:** G. Order Execution, Ladder Entry, Expectancy & Agent Limits
- **Explanation & Content:**
  - 12-row capability table covering: `Market research`, `Stock and sector screening`, `Technical analysis`, `Options research` (*"Data availability does not establish trading eligibility"*), `Portfolio monitoring`, `Position sizing` (*"not automatically broker-enforced limits"*), `Trade preparation`, `Paper-order execution`, `Scheduled work`, `Trading journal`, `Strategy testing`, and `Specialist agents` (*"**Several agents agreeing is not independent proof that a trade is good.**"*).
- **Takeaway for VETO:** Look at the final bold warning on Slide 73: **"Several agents agreeing is not independent proof that a trade is good."** That is why VETO uses an *adversarial falsification* model (where the Prosecutor tries to disprove the Bull using hard Moomoo capital-flow and order-book data, followed by a deterministic Python `risk_gate.py`) rather than naive LLM majority voting!

#### Slide 74 — [Screenshot 2026-11-16 at 20.09.55.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.09.55.png)
- **Title:** `TRADING AGENT CAPABILITIES (CANNOT DO)` (Slide `36 / 43`, `CH 08 Agent Capabilities`)
- **Category:** G. Order Execution, Ladder Entry, Expectancy & Agent Limits
- **Explanation & Content:**
  - 10-row limitations table warning participants what agents **CANNOT** do:
    1. Guarantee profits or competition rankings.
    2. Assume Desktop access carries into the cloud (QCA needs its own authenticated connection).
    3. **Reach a laptop's local OpenD automatically** (Cloud execution cannot use `localhost`).
    4. **Promise continuous protection** (*"Scheduled checks leave gaps... **An alert is not a stop order.**"*).
    5. Promise instant execution (reasoning and tool calls add latency).
    6. **Guarantee order fills** (*"An order ID means submission—not execution."*).
    7. Assume every quote is fresh (check timestamps and entitlements).
    8. Offer every Moomoo app feature through MCP.
    9. Treat paper results as live-trading proof.
    10. **Know the competition's rules or leaderboard automatically** (no built-in competition rule tool in MCP; you must encode the rules yourself).
- **Takeaway for VETO:** Incorporate these exact engineering realities into VETO:
  - Place real **broker-side conditional `STOP_LIMIT` / `STOP_MARKET` orders** at entry because *"An alert is not a stop order."*
  - Verify fills by querying order status/deals because *"An order ID means submission—not execution."*
  - Encode all competition rules in `docs/risk-policy.v1.md` and `scripts/risk_gate.py`.

#### Slide 75 — [Screenshot 2026-11-16 at 20.11.54.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.11.54.png)
- **Title:** `MOOMOO SKILLS HUB UPDATES` (Slide `37 / 43`, `CH 08 Agent Capabilities`)
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - Shows `https://www.moomoo.com/skillhub` featuring the 6 live analytical skills:
    - Top row: `News Search`, `Sentiment Meter`, `Stock Digest`.
    - Multi-Dimensional Signal Analysis row: `Technical Analysis`, `Capital Analysis`, `Derivatives Analysis`.
- **Takeaway for VETO:** Map VETO's Bull Analyst and Short-Seller Prosecutor directly to these 6 official Moomoo analytical skills!

#### Slide 76 — [Screenshot 2026-11-16 at 20.12.26.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.12.26.png)
- **Title:** `MULTIPLE MCPs ALLOWED` (Slide `38 / 43`, `CH 08 Agent Capabilities`)
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  - Explicitly confirms that participants can connect multiple MCP servers:
    - `https://www.tradingview.com/mcp` — Charting Capabilities
    - `https://www.quantconnect.com/mcp` — Quantitative Trading
    - `https://botspot.trade/compare/botspot-vs-trendspider`
    - `https://mcpserverfinder.com/categories/finance`
    - `https://mcp.aibase.com/class/Finance`
- **Takeaway for VETO:** Optional enhancement—we can combine Moomoo MCP (for brokerage quotes, capital flows, and paper execution) with TradingView or QuantConnect MCPs if desired.

#### Slide 77 — [Screenshot 2026-11-16 at 20.13.09.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.13.09.png)
- **Title:** `FINAL CHECKLISTS` (Items 1–3, Slide `39 / 43`, `CH 09 Checklists & Dashboards`)
- **Category:** C. Moomoo MCP, Skills Hub & QCA Packaging Setup
- **Explanation & Content:**
  1. **Ensure QoderCloud and MoomooMCP Connected:** `Qoder > Extension > Installed > Connectors` (screenshot shows `moomoo OpenAPI • Ready` and `Qoder Cloud Agents • Ready`).
  2. **Learn Qoder Cloud 'Forward Mode':** `https://kqcedzh3.qwenwork.page/` (*Add Timeline Guardrails to Trade under Competition Timeline*).
  3. **Role:** Set your Agent Teams `.MD` file with basic skills, tools, connectors (*start with first 2 Agents before scaling further*).
- **Takeaway for VETO:** Follow this exact 3-step launch sequence: verify connectors $\rightarrow$ configure QCA Forward Mode with timeline guardrails $\rightarrow$ start with 2 core agents (`Scout/Prosecutor` + `CRO/Portfolio Guard`).

#### Slide 78 — [Screenshot 2026-11-16 at 20.14.04.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.14.04.png)
- **Title:** `FINAL CHECKLISTS` (Items 4–5: Trading Strategy & Portfolio Review, Slide `40 / 43`)
- **Category:** G. Order Execution, Ladder Entry, Expectancy & Agent Limits
- **Explanation & Content:**
  - **4. Trading Strategy:** Add a trading strategy as your 'baseline' with entry/exit rules (get feedback on potential number of trades per session and test-fire entry/exit for a sample trade).
  - **5. Trade & Portfolio Review:** 4 mobile screenshots showing how to check your competition ranking, Net Assets, Positions, Orders, History, and Performance (`Cash`, `Stocks`, `ETFs`, `Options` breakdown vs. `S&P 500`) inside the Moomoo app (`Paper Trade -> Competition`).
- **Takeaway for VETO:** Test-fire a sample paper trade tonight to verify end-to-end execution and check it in the Moomoo Paper Trade Competition tab.

#### Slide 79 — [Screenshot 2026-11-16 at 20.15.39.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.15.39.png)
- **Title:** `FINAL CHECKLISTS` (Item 6: API Docs, Rules & Continuous Optimization, Slide `41 / 43`)
- **Category:** G. Order Execution, Ladder Entry, Expectancy & Agent Limits
- **Explanation & Content:**
  - **Refer Qoder API document to build dashboard/monitor trades:** `https://docs.qoder.com/cloud-agents/api/conventions/overview`
  - **Read Paper Trading Rules to ensure you Understand the T&C:** `https://moomoo-qoder-challenge-rgkelnyuzbm.qoder.website/`
  - **Continuous strategy optimisation with `.MD` version update and good luck with the competition!**
- **Takeaway for VETO:** Maintain versioned `.MD` policy/agent updates (`v1`, `v2`, etc.) throughout the 7.5-day competition window to demonstrate continuous optimization to the judges.

#### Slide 80 — [Screenshot 2026-11-16 at 20.16.34.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.16.34.png)
- **Title:** `API GENERATED DASHBOARD EXAMPLES` (Slide `42 / 43`, `CH 09 Checklists & Dashboards`)
- **Category:** H. Live Reference Dashboards, Credits & Promotions
- **Explanation & Content:**
  - Showcases two live websites built by Alwin Aw with Qoder:
    1. **Trade Journal Dashboard (`Alwin's Challenge Dashboard`):** `https://challenge-dashboard-j692pppjg7l.qoder.website/`
       - Tracks `PAPER PORTFOLIO VALUE: $100,641 (+0.64% vs $100K start · 5 positions · 8 open orders)`, `DAY P&L: +$3.33`, `LARGEST POSITION: 35.5% ($35.7K long · Cash 64%)` (right inside the `35–38%` target buffer!), and `AGENT FLEET: 2/2` (`AA Trading Agent` + `AA Portfolio Agent`).
    2. **Trend Following Playbook Dashboard (`The Playbook`):** `https://trading-playbook-j692pppjg7l.qoder.website/`
       - Interactive operating manual documenting `Overview & regime`, `Entry checklist`, `Setup library`, `Sector strength`, `Exits & protection`, `Options overlay`, `Team responsibilities`, `Rules to reconcile`, with KPI cards for `INITIAL RISK / TRADE: 0.5–1%`, `PORTFOLIO HEAT CAP: 6%`, and `MARKET REGIME: QQQ / 20 EMA`.
- **Takeaway for VETO:** Notice how Alwin has **both** a live Trade/Agent Dashboard AND an Operating Playbook view—and notice his `LARGEST POSITION: 35.5%` KPI card and `PORTFOLIO HEAT CAP: 6%` card! Adding `Largest Single-Stock Position (Cap <= 38% / 40%)` and `Portfolio Heat Cap (<= 6%)` to VETO's top telemetry bar will directly resonate with the judges.

#### Slide 81 — [Screenshot 2026-11-16 at 20.17.04.png](file:///Users/victorgaya/Documents/Software_projects/Veto/slides/Screenshot%202026-11-16%20at%2020.17.04.png)
- **Title:** `Store Exclusive Welcome Rewards — Deposit & Unlock up to S$1,800* Rewards!` (Slide `43 / 43`, `CH 10 Welcome Rewards`)
- **Category:** H. Live Reference Dashboards, Credits & Promotions
- **Explanation & Content:**
  - Promotional closing slide for Moomoo Singapore's physical stores (`Bugis`, `313@somerset`, `Jem`, `Parkway Parade`) offering up to S$1,800 in welcome rewards (Trading Cash Coupons, NVDA shares, and Fund Yield Coupons) for new live-account depositors.
- **Takeaway for VETO:** Marketing promo only; not part of the paper-trading competition rubric.
