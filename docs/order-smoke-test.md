# Order smoke test — practice account 5297175 (US Margin paper), 2026-11-16 ET

Account: "US Margin Account [Paper Trading]", market_id 100, start total_asset 1,000,000.00.
It is not the competition account: title mismatch and $1,000,000 vs the challenge's $100,000.
All orders 1 share US.SPY via `mcp__moomoo__sim_trade_input_order`, order_trade_time_type 1 (RTH).

| # | test | order_id | result |
|---|---|---|---|
| 1 | limit buy 600.00 (last 743.08) | 3378488 | accepted; history status 2 (working); hold rose; text echoed exactly |
| 1b | cancel 3378488 | 3378488 | cancel ok; history status 5 (cancelled) within 14 s |
| 2 | marketable limit buy 746.00 | 3378489 | status 2 at +0 s, status 4 filled at +11 s, cum_qty 1, avg_fill_price 743.71 |
| 2b | position check | — | SPY qty 1, cost 743.71 |
| 3 | stop-limit (order_type 11) | — | REJECTED client-side: `params/order_type must be equal to one of the allowed values` |
| 4 | stop-market (order_type 10) | — | REJECTED client-side, same message |
| 5 | trailing-stop (order_type 14) | — | REJECTED client-side, same message |
| 6 | market sell 1 (order_type 3) | 3378491 | filled at +13 s, avg 742.76; server set protective price 619.092 |
| 6b | flat check | — | position row qty 0; cash 999,997.06, hold 0 |

Round trip cost: −$2.94 = −$0.95 price + $1.99 fees ($0.99 per order + $0.01 activity fee on the sell).

## Answers
- stop_orders_supported: **false**. The paper tool's schema allows only 1=Limit and 3=Market. STOP/STOP_LIMIT/
  TRAILING_STOP exist only on `trading_order_place`, which is a live-securities tool on the deny list.
  Protective stops stay soft (polled every 5 minutes by the stops phase).
- Remark/idempotency field: `text`, ≤100 characters, schema-enforced (101+ rejected before sending), stored
  and returned verbatim in `sim_trade_history_order_list`. Colons and hyphens preserved. Keys use
  `veto:<intent_id>` (≤40 chars). Note: the Qoder host blocks remarks that look like long hex strings,
  so intent ids are base32-free short slugs, not hex hashes.
- Permission errors: none. All paper calls returned ret_code 0; no OAuth scope message seen.
- Fill latency: ~11–13 s for marketable orders. No partial fill observed (1 share).
- Fills source: no deals tool for paper accounts; `cum_qty` / `avg_fill_price` on the history row.
- End state: flat (verified 12:47 ET).

## Quote freshness (N1e)
- `quote_market_snapshot.update_time` and `quote_stock_quote.data_time` are ms epoch exchange times.
- Lag vs system clock at 12:40:48 ET: snapshot update_time 1794850850516 vs local 1794850848 s before the call →
  under 3 s including call latency.
- Market cap: yes, `total_market_val` in the snapshot (not in stock_quote).
- `quote_market_state` returns AFTERNOON during RTH plus the session end epoch (1794862800 = 16:00 ET).
