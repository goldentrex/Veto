# Competition rules — verbatim copy (M0b)

Source: participant handbook `https://moomoo-qoder-challenge-rgkelnyuzbm.qoder.website/`
(read via WebFetch; full readable text recovered from the saved page source). Numeric rules
below are quoted **verbatim** from the handbook's "Terms & Conditions" tab, sections 1–11.
Day-by-day session details (Thanksgiving closure, half-day) come from the organisers' slides
(SLIDES_MASTER_GUIDE.md §2.3, slides 46–49) because the handbook rules tab does not list them.

Status: handbook reached and read. Connector NOT installed, so account-level facts
(actual account ID, balance) are unverified — see docs/accounts.md.

## Differences from internal plan (WINNING_PLAN.md §1) — read first

1. **Activity fee cap (NEW).** Handbook: stock transaction activity fee is
   "USD 0.000166 per share sold, **capped at USD 8.30 per trade**." The plan omitted the cap.
   → `config/policy.yaml` friction model must cap the sell-side activity fee at $8.30/trade.
2. **≥3 distinct tickers (SOURCE MISMATCH).** The "at least 3 distinct tickers" rule appears
   in the slides (§2.2, slides 40/57) but is **NOT in the handbook rules tab**. We keep it as
   R4 (slides are organiser material too) but flag that the handbook does not state it.
3. **40% cap exception (BROADER).** Handbook: the 40% limit "will not apply where it is
   exceeded solely due to price movements **or option exercise**." Plan said price moves only.
4. **Weekly marking (NEW).** "Weekly return figures are based on prices as of **10:00 PM ET
   each Friday**." (Not the 16:00 regular close.) Final ranking still uses the final day's
   regular-market close.
5. **Options fees (MORE DETAIL).** Handbook gives full option fee schedule (below); plan/slides
   only said "$1.99 min + $0.30/contract".
6. **OAuth scope tension (FLAG).** Handbook §4.1 says "Market Data and Watchlists are selected
   by default"; slides §2.2 say check ONLY Market Data + Watchlists and that extra permissions
   "are not needed for MCP access to paper trading accounts." But the Moomoo MCP marketplace
   description says trade calls need `trade:write` + a trading password. Whether SIM order
   placement requires Accounts & Orders / Trade Execution is **UNCONFIRMED** — verify at OAuth
   time. See QUESTIONS.md.
7. **Trading window.** Handbook Timeline: "17–28 Nov 2026 Development and Trading window."
   Slides give the day-by-day (26 Nov closed, 27 Nov 13:00 ET close). Consistent; the handbook
   rules tab itself does not enumerate the holiday/half-day.

No other numeric differences found. Margin, 200/day, 100 positions, $1 price, $500M cap,
$100,000 start, partial-fill ×20, final-day after-hours exclusion, submission deadline all match.

---

## Verbatim numeric rules (handbook Terms & Conditions)

### 1. Eligible Products and Trading Hours
> - Only **U.S.-listed stocks, ETFs, and options** may be traded. All other instruments are excluded.
> - Trading is available during U.S. **pre-market, regular, and after-hours sessions**, from **4:00 AM to 8:00 PM ET**.

### 2. Account, Margin and Short Selling
> - Each participant starts with **USD 100,000** in virtual funds.
> - Margin trading and short selling are available.
> - Margin requirements:
>   - **Long positions:** 50% initial margin; 40% maintenance margin.
>   - **Short positions:** 60% initial margin; 50% maintenance margin.
> - Interest is charged daily after market close:
>   - Margin financing interest: **4.8% per annum**
>   - Short-selling interest: **6.0% per annum**

(Slides §2.2 add: "Interest is applied daily after market close (**intraday round-trips pay $0 interest**).")

### 3. Trading and Position Limits
> - Stocks priced below **USD 1** are not eligible for trading.
> - Stocks and options of companies with a market capitalisation below **USD 500 million** are not eligible for trading.
> - A maximum of **200 executed orders per day** is permitted. Cancelled or amended orders are not included.
> - Participants may hold a maximum of **100 positions** at any one time.
> - Exposure to any single stock may not exceed **40% of total account assets**. This limit will not apply where it is exceeded solely due to price movements or option exercise.

### 4. Risk Controls
> - If remaining account liquidity falls below zero during trading hours, the system may initiate **forced liquidation**.
> - Participants are responsible for monitoring their positions, liquidity and margin requirements at all times.

### 5. Option Expiry and Exercise
> - All in-the-money (**ITM**) options expiring on a given day will be automatically exercised after market close.
> - Where sufficient funds are available, the corresponding underlying securities will be bought or sold.
> - If funds are insufficient, the system will execute all possible transactions and may forcibly liquidate positions as necessary to meet margin requirements.
> - Out-of-the-money (**OTM**) options will expire worthless.
> - Index and stock options will be settled using the market closing price on the expiry date.

### 6. Corporate Actions
> - Supported corporate actions are limited to: Dividends; Stock splits; Reverse stock splits; Ticker-symbol changes.
> - If a company is delisted, trading in that security will no longer be available. On the second business day after delisting, the system will credit virtual funds equal to the security's last closing price to the participant's competition account.

### 7. Order Matching
> - The paper-trading system simulates actual market trade-by-trade volume.
> - An order will not be filled merely because its price condition is met; matching market volume must also be available.
> - Where actual market trade volume multiplied by 20 is less than the order quantity, the order may be partially filled. Any unfilled balance will remain pending until matched or cancelled.

### 8. Virtual Fees
> All fees are simulated only and do not represent actual charges.

**Stocks**
> - Commission: **USD 0**
> - Platform fee: **USD 0.99 per order**
> - Transaction activity fee: **USD 0.000166 per share sold**, capped at **USD 8.30 per trade**

**Options**
> - Commission: Option premium above USD 0.10: **USD 0.65 per contract**; Option premium of USD 0.10 or below: **USD 0.15 per contract**; Minimum commission: **USD 1.99 per order**
> - Platform fee: **USD 0.30 per contract**
> - Transaction activity fee: **USD 0.00279 per contract**
> - Regulatory fee: **USD 0.015 per contract**

### 9. Competition Settlement
> - Final results will be calculated using **regular-market closing prices on the final competition day**.
> - The value of options exercised on the final day will be included in the final ranking.
> - Trades executed during after-hours trading on the final day will not be included in competition results.
> - Weekly return figures are based on prices as of **10:00 PM ET each Friday**.

### 10. Reset Card Prohibition and Disqualification
> - The use of any **Reset Card**, revival feature, or equivalent mechanism to restore virtual funds is **strictly prohibited** during the competition.
> - Any participant found to have used, attempted to use, or circumvented this restriction will be **automatically disqualified**.

### 11. Fair Play and System Integrity
> - Participants who obtain profits through cheating, manipulation, unauthorised activity, or exploitation of system vulnerabilities will be disqualified.
> - Where there is any discrepancy between simulated market data or results and the actual market, the **simulation system records and results will prevail**.

### Account rule (handbook §2, verbatim)
> **All trades must be placed in the dedicated competition paper trading account.** Trades made in any other paper trading account do not count toward your challenge ranking.

Account name (handbook §2, corrected by organisers 2026-11-17): **"Moomoo X Qoder AI Paper Trading Agent Challenge"** (handbook said "Qoder AI Trading Agent Challenge Paper Trading Account"),
found in the moomoo app under Discover → Paper Trade → Competition → Ongoing.

### Judging criteria (handbook, verbatim)
> - **Risk-adjusted return (25%)** — Trading performance evaluated relative to the risks taken.
> - **Qoder & Qoder Cloud Agent usage (30%)** — multi-agent orchestration and automation, dashboards, reports, reusable skills.
> - **Strategy & risk design (30%)** — clear thesis and edge, invalidation conditions, robust risk controls (position limits, drawdown responses, kill switches).
> - **Reusability & documentation (15%)** — reference-ready templates, reusable skills/scripts, presentation slides or report.

### Submission / timeline (handbook, verbatim)
> - 17–28 Nov 2026: Development and Trading window.
> - 30 Nov 2026, 11:59 PM SGT: Submission deadline.
> - 8 Dec 2026: Top 10 finalists presentation.
> - Submit … a Qoder-generated presentation deck together with a runnable trading-agent package … strategy explanation, risk limits, a log of trading decisions, trade fills and results, and a demo showing what worked, what failed, and why.

---

## Session calendar (from slides §2.3 — EST is 13 h behind SGT after Nov 1 DST end)

| Session | ET | SGT |
| :-- | :-- | :-- |
| Pre-market | 04:00–09:30 | 17:00–22:30 |
| Regular (RTH) | 09:30–16:00 | 22:30–05:00 (+1d) |
| After-hours | 16:00–20:00 | 05:00–09:00 (+1d) |

| Date | Status | Events / mandatory actions |
| :-- | :-- | :-- |
| Mon 16 Nov | Day 0 setup | Kickoff; smoke-test on practice account |
| Tue 17 Nov | Full day | 08:30 ET Retail Sales; **NVDA earnings after close** |
| Wed 18 Nov | Full day | 14:00 ET FOMC minutes |
| Thu 19–Fri 20 Nov | Full days | — |
| Mon 23–Tue 24 Nov | Full days | — |
| Wed 25 Nov | Full day | 08:30 ET PCE; 14:00 ET Beige Book; volume thins PM |
| Thu 26 Nov | **CLOSED** (Thanksgiving) | cron must skip |
| Fri 27 Nov | **Half day, closes 13:00 ET** (02:00 SGT Sat 28) | flatten before close |
| Sat 28 Nov | Window closes | — |
| Mon 30 Nov 23:59 SGT | Submission deadline | — |

Pre-market / after-hours: **limit orders only** (slides §2.3, 57, 59).