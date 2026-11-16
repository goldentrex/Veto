# Moomoo market-data & paper-trading tools (M0a)

Two access paths exist. Both wrap the same Moomoo BFF / OpenAPI endpoints.

| Path | How | Used by | Status tonight |
| :-- | :-- | :-- | :-- |
| **MCP connector** | `mcp_servers: [{type:http, name:"Moomoo", url:"https://mcp.moomoo.com/mcp"}]` in the QCA template; tools appear as `mcp__Moomoo__<tool>`; OAuth via attached vault | SLIDES_MASTER_GUIDE.md, WINNING_PLAN.md §4, QCA cloud agents | **NOT installed** in this workspace; no vault/OAuth completed |
| **`moomoo` CLI** | local binary `moomoo sim …` / `moomoo quote …`; OAuth Bearer auto-attached | Official skills repo `MoomooOpen/moomoo-agent-hub` (v0.0.3) | **NOT installed**; installer needs explicit user consent (sleeping user) |

**Nothing below was executed live.** Tool names, flags and JSON schemas are transcribed from the
official skills repo (`skills/quote-trade-skills/moomoo-{sim-trading,quote}/SKILL.md` +
`references/cli-parameters.md` + `references/dictionaries.md`) and the organisers' slides. Items
that could only be confirmed against a live connector are marked **UNCONFIRMED**.

> The official repo migrated from OpenD / flat `sim-trade-*` endpoints to **merged CLI commands**.
> The underlying API/BFF IDs are still `sim_trade_*` / `quote_*`; those are the names exposed as
> `mcp__Moomoo__sim_trade_*` over the MCP connector. Both are documented so the Guard can use
> whichever path is available in its runtime.

## ⚠️ CONFIRMED: resting STOP orders are NOT supported

The sim-trading order-type table (`cli-parameters.md` and `dictionaries.md`) lists **only**:
- `market` (default) → API `order_type = 3`
- `limit` → API `order_type = 1` (needs `--price`)

There is **no stop, stop-limit, trailing, conditional or algo order type** in the current sim CLI.
The error dictionary even says: *"unsupported order type → use an order type supported by the
simulated market, commonly market or limit."*

→ **`STOP_ORDERS_SUPPORTED = false` (CONFIRMED from official reference, not merely unverified).**
→ R16 ("every entry has a stop") MUST be implemented as a **soft stop**: record the stop in
`state/stops.json` and have the `stops` phase poll price every 5 min and send a market/limit exit
when breached. An alert is not a stop order (slide 74). This resolves the slide-69-vs-playbook
tension in favour of the playbook (limit + market only).
→ Whether the **MCP connector** exposes additional order types beyond the CLI is **UNCONFIRMED**
(connector absent). Assume market+limit only until a live smoke test proves otherwise.

## Symbol format
`MARKET.CODE`, e.g. `US.AAPL`, `US.SPY`, `US.QQQ`. CLI uppercases and normalizes (`HK.700`→`HK.00700`).
Never pass bare `AAPL` or old suffix `700.HK`. US market string = `US` (request); response `market`
integer differs (examples show `2`) — rely on the `US.` symbol prefix, not the response integer.

## Sim-trading command ↔ API ↔ MCP map (CONFIRMED from cli-parameters.md)

| CLI command | BFF ID | REST API | MCP tool (likely) |
| :-- | :-- | :-- | :-- |
| `moomoo sim account list` | `sim_trade.account_list` | `GET /api/v1.0/sim-trade/accounts` | `mcp__Moomoo__sim_trade_account_list` |
| `moomoo sim account funds` | `sim_trade.cash_info` | `GET …/{acc_id}/cash-info` | `…sim_trade_cash_info` |
| `moomoo sim position` | `sim_trade.position_list` | `GET …/{acc_id}/positions` | `…sim_trade_position_list` |
| `moomoo sim order list` | `sim_trade.order_list` | `GET …/{acc_id}/orders` | `…sim_trade_order_list` |
| `moomoo sim order history` | `sim_trade.history_order_list` | `GET …/{acc_id}/history-orders` | `…sim_trade_history_order_list` |
| `moomoo sim order max-qty <sym>` | `sim_trade.max_buy_sell` | `GET …/{acc_id}/max-buy-sell` | `…sim_trade_max_buy_sell` |
| `moomoo sim order buy <sym> <qty>` | `sim_trade.input_order` | `POST …/{acc_id}/orders` | `…sim_trade_input_order` |
| `moomoo sim order sell <sym> <qty>` | `sim_trade.input_order` | `POST …/{acc_id}/orders` | `…sim_trade_input_order` |
| `moomoo sim order place <qty> --symbol --side` | `sim_trade.input_order` | `POST …/{acc_id}/orders` | `…sim_trade_input_order` |
| `moomoo sim order modify <id> --qty --price` | `sim_trade.modify_order` | `POST …/{acc_id}/orders/{id}/modify` | `…sim_trade_modify_order` |
| `moomoo sim order cancel <id>` | `sim_trade.cancel_order` | `POST …/{acc_id}/orders/{id}/cancel` | `…sim_trade_cancel_order` |

MCP tool names in the right column are **UNCONFIRMED** (inferred from the BFF IDs + slides'
`mcp__Moomoo__*` convention); the CLI commands and BFF/REST IDs are CONFIRMED from the repo.
`sim_trade_order_list` is the one tool name explicitly named in the slides.

### Order flags (CONFIRMED)
- `--account, -a <acc_id>` (required in practice; default = first sim account — **always pass explicitly**).
- `--market, -m US` (default HK! **must pass `US`** for our accounts).
- `--type, -t market|limit` (default market).
- `--price <p>` (required for limit).
- `--session RTH|EXTENDED` (EXTENDED = US pre/post; omit → backend default). **Pre/after-hours: limit + EXTENDED only.**
- `--text <note>` (order remark — we put the rule-ID / proposal-id here for audit).
- `modify` requires **both** `--qty` and `--price`.
- history pagination: `--next-key <pagination.next_key>`, `--page-size 50`, `--start/--end` microsecond Unix ts.
- Always append `--format json` when parsing. (Skills also append hidden `--source skill`; internal only.)

### Auth / health (CONFIRMED)
- `moomoo auth status --format json`, `moomoo check --format json`.
- OAuth Bearer attached automatically; **never read/print token files**.
- `PERMISSION_DENIED` = server-side permission/entitlement denial, **not** a missing token header.

## JSON response schemas (CONFIRMED examples)

**account list** → identify the competition account by `accountTitle`:
```json
{"accounts":[{"accountId":"1234567890123456789","accountTitle":"模拟交易账户",
  "accountType":1,"brokerId":1,"intraAccountId":"88888888","marketId":2}]}
```

**cash_info** (→ risk-gate `account_state`):
```json
{"cash_info":{"balance":"1000000","hold":"0","maxPowerLong":"1000000",
  "totalAsset":"1000000","mv":"0","unrealizedProfit":"0","realizedProfit":"0"}}
```

**positions**:
```json
{"positions":[{"symbol":"US.AAPL","stockName":"Apple","market":2,"qty":"2",
  "costPrice":"180.5","marketVal":"365.0","plVal":"4.0","plRatio":"0.011"}]}
```

**orders** (→ R20 submitted≠filled: compare `cumQty` vs `qty`, interpret `status` conservatively):
```json
{"orders":[{"orderId":"900000001","symbol":"US.AAPL","stockName":"Apple","market":2,
  "side":1,"orderType":1,"qty":"2","price":"180.5","cumQty":"0","avgFillPrice":"0",
  "status":1,"createTime":1760227200000000,"updateTime":1760227200000000,"text":"paper test"}]}
```
- `side`: 1=BUY, 2=SELL. `orderType`: 1=limit, 3=market.
- `status` meanings (raw integer preserved): Waiting/submitting, Submitted, Partially filled,
  Fully filled, Canceled, Failed/disabled/deleted. **"Do not classify unknown statuses as filled
  or canceled without evidence."** → treat filled only when `cumQty == qty` and status=fully-filled;
  otherwise verify via `order history` / deals. Numeric status codes not enumerated in the doc → UNCONFIRMED.

**place/modify/cancel** → `{"orderId":"900000001"}` (an order ID means **submission, not execution** — slide 74).

**max-qty**:
```json
{"maxCashBuyQtyRoundLot":"500","maxMarginBuyQtyRoundLot":"500","maxSellQtyRoundLot":"100",
 "maxSellShortQty":"0","maxBuyBackQty":"0","requiredImLong":"0","requiredImShort":"0"}
```

## order_list Unauthorized / PERMISSION_DENIED fallback (slides 26 + dictionaries)
If `sim_trade_order_list` (or `moomoo sim order list`) returns Unauthorized / `PERMISSION_DENIED`:
1. It is an entitlement/scope denial, not a missing token. Do **not** retry blindly or assume flat.
2. Fall back to `sim_trade_history_order_list` + `sim_trade_position_list` to reconstruct state.
3. If state still cannot be evidenced → **HOLD** (R15/R20: missing evidence ⇒ no new risk).
4. Log the denial in the ledger; surface it in the morning report (likely an OAuth-scope issue —
   see the scope tension in QUESTIONS.md / competition-rules.md).

## Needs → tool map (M0a requirement; CONFIRMED from moomoo-quote/references/cli-parameters.md)

| Need | CLI command | BFF ID | Notes |
| :-- | :-- | :-- | :-- |
| Intraday candles (latest N) | `moomoo kline <sym> --ktype <int> --num <1-370>` | `quote.cur_kline` | `--ktype` default 2; `--extended-time` 0/2 for pre/post; `--autype` 1 |
| Historical candles (date range) | `moomoo history-kline <sym> --start --end --ktype --num --next-time` | `quote.history_kline` | paginate `--next-time` (NOT next-key); max num 370 |
| Snapshot quote | `moomoo snapshot <sym...>` | `quote.market_snapshot` | batch |
| Real-time quote (+US pre/after/overnight rows) | `moomoo quote <sym...>` | `quote.stock_quote` | last_price, prev_close_price, volume, turnover |
| Market cap / static info | `moomoo basicinfo <sym...>` ; `moomoo valuation <sym> --view detail` | `quote.stock_basicinfo` / `quote.valuation_*` | exact market-cap field UNCONFIRMED → read full JSON (R2 needs ≥$500M) |
| Watchlists | `moomoo watchlist [sym...] --action list/groups/add/delete/move-out` | `quote.user_security*` | add/delete mutate → confirm |
| News | `moomoo search <keyword> --type news/community/feed --size N` | `quote.news_search` … | also official skill moomoo-news-search |
| Capital flow | `moomoo capital <sym> --view intraday/history/distribution` | `quote.capital_flow*` | history paginates `--next-time` |
| Tick-by-tick / market deals | `moomoo ticker <sym> --num <1-750> --period NORMAL/BEFORE/AFTER/OVERNIGHT` | `quote.rt_ticker` | market trades, not our fills |
| Order book depth | `moomoo order-book <sym> --num <1-60>` (alias `depth`) | `quote.order_book` | depth limited by entitlement |
| Intraday time-share | `moomoo rt-data <sym> --section NORMAL/FULL/PREMARKET/AFTERHOURS/OVERNIGHT` | `quote.rt_data` | |
| Ranking / screen "in play" | `moomoo rank gainers --market US --count 30` ; `moomoo stock-screen --screen-queries …` | `quote.stock_screen` | universe RVOL/gainers筛选 |
| Trading calendar (holidays/half-days) | `moomoo trading-days --market US --start --end` | `quote.trading_days` | **use to verify Nov 26 closed / Nov 27 half-day** |
| Market session state | `moomoo market-state <sym...>` | `quote.market_state` | R13/R14 session gating |
| Economic events (FOMC/CPI/PCE) | `moomoo economic-calendar [kw] --view hot/search` | `quote.economic_calendar_*` | regime event overlay |
| Earnings history / move (sleeve D) | `moomoo financials <sym> --view earnings-history/earnings-move` | `quote.financials_earnings_*` | NVDA post-earnings drift |
| Short interest / volume | `moomoo short <sym> --type interest/volume` | `quote.short_*` | |
| Account funds | `moomoo sim account funds --account <id> --market US` | `sim_trade.cash_info` | → account_state |
| Positions | `moomoo sim position --account <id> --market US` | `sim_trade.position_list` | |
| Place / modify / cancel paper order | `moomoo sim order buy/sell/place/modify/cancel` | `sim_trade.input_order/modify_order/cancel_order` | Guard only |
| Open orders | `moomoo sim order list --account <id> --market US` | `sim_trade.order_list` | Unauthorized fallback above |
| Order history | `moomoo sim order history --account <id> --market US --next-key` | `sim_trade.history_order_list` | |
| Our deals / fills | `sim order history` → `cumQty`, `avgFillPrice`, `status` | — | **no separate sim "deals" command documented**; verify fills via cumQty==qty (R20). A `sim_trade_deals` MCP tool is UNCONFIRMED. |

### Candle JSON schema (CONFIRMED — this is what the M4 data adapter parses)
```json
{"kline_list":[{"time_key":1760227200000,"open_price":190.1,"high_price":191.2,
  "low_price":188.9,"close_price":190.8,"volume":61234567}]}
```
`time_key` = **milliseconds** Unix. Adapter normalizes to `{ts, o, h, l, c, v}`.
`--ktype` is an **integer** (default 2; example uses `--ktype 1`). The exact ktype→interval map
(1m/5m/15m/30m/60m/1d/1w…) lives in `moomoo-quote/references/dictionaries.md` (K-line types) —
**numeric mapping UNCONFIRMED here**; ORB needs 5-min bars and swing needs daily bars, both
available via ktype. Verify the integer for 5m and 1d against dictionaries.md before live use.

### Quote freshness / timestamp (R15)
`kline` carries `time_key`; `quote`/`snapshot` return last_price/prev_close/volume/turnover but the
exact **update-time field name is UNCONFIRMED** (likely `update_time`/`time_key`) — read full
`--format json` live. R15: if the quote timestamp is >60 s old or a required field is missing ⇒ HOLD.

### Pagination & streaming
- `history-kline`, `capital --view history`, `ticker`-style time series → `--next-time` (`extra.next_time`).
- Other paginated calls → `--next-key` (`pagination.next_key`, opaque; follow `has_more`).
- Live streaming is **not** OpenD: WebSocket `wss://webapi-quote.moomoo.com/ws` (auth, subscribe,
  broker queue `BROKER_QUEUE`). Cloud sandbox likely can't hold a WS → engine uses one-off
  REST/CLI candles + yfinance for backtest.
- Aggregate REST wrapper shape: `{"data":{"items":[]},"pagination":{"next_key":"…"},"skipped":[]}`.

## HARD BOUNDARIES (brief + skills, enforced)
- **Paper/sim only.** NEVER `moomoo order …`, `moomoo position`, `moomoo account funds` (real
  securities), NEVER `moomoo crypto …`, NEVER futures. Not even to read.
- Competition account ("Qoder AI Trading Agent Challenge …") = **READ-ONLY tonight**. No place/
  modify/cancel on it. Test orders (1 share SPY/QQQ, then cancel/close) only on a *different* US
  paper account — and only if both accounts can be identified with certainty. Tonight: neither
  connector nor accounts are available → **NO orders at all** (see docs/accounts.md, order-smoke-test.md).
- Separation of duties: order tools `always_deny` on desk-chief/analyst/red-team; only Guard holds them.

## Official skills available for packaging (M8) — repo `MoomooOpen/moomoo-agent-hub@main`
`skills/quote-trade-skills/`: moomoo-quote, moomoo-sim-trading, moomoo-trading (real — **exclude**),
moomoo-crypto (**exclude**). `skills/search-skills/`: moomoo-comment-sentiment, moomoo-news-search,
moomoo-stock-digest. `skills/strategy-skills/`: moomoo-grid-strategy.
`skills/unusual-skills/`: moomoo-unusual-capital-flows, moomoo-unusual-derivatives-activity,
moomoo-unusual-technical-signal-alerts. Each has `SKILL.md` + `references/`. Install via
`npx skills add -y -g MoomooOpen/moomoo-agent-hub --skill <name>` (needs consent/network) or
download the folder and ZIP it (single top-level dir = skill name) for QCA upload.