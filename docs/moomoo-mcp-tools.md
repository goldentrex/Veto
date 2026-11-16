# Moomoo MCP tool inventory (REAL, enumerated 2026-11-16 12:40 ET)

Source: live `mcp_list(server="moomoo")` in the Qoder Desktop session = **104 tools**,
prefix `mcp__moomoo__`. Schemas below are copied from `mcp_get` for every tool VETO uses.
Official `moomoo` CLI: not installed on this machine (`which moomoo` → not found).

Classes: **R** = read (allowed) · **PW** = paper-write (guard only) · **DENY** = live securities,
crypto, futures or account-state mutation (denied to every agent; see config/tool_permissions.yaml).

## Paper trading (sim_trade_*) — the only order path VETO may use
| tool | class | params (required*) |
|---|---|---|
| sim_trade_account_list | R | none |
| sim_trade_cash_info | R | acc_id* (string) |
| sim_trade_position_list | R | acc_id*, market* (int, 100=US margin) |
| sim_trade_history_order_list | R | acc_id*, market*, next_key, page_size (default 50), time_begin/time_end (µs) |
| sim_trade_max_buy_sell | R | acc_id*, market*, symbol*, order_type* (1/3), price, order_id |
| sim_trade_input_order | PW | acc_id*, market*, symbol*, order_type* ∈ {1=Limit, 3=Market}, order_side* ∈ {1=Buy, 2=Sell}, qty* (string), price (string, limit), order_trade_time_type ∈ {0,1=RTH,2=ext}, text (≤100 chars) |
| sim_trade_cancel_order | PW | acc_id*, market*, order_id* |
| sim_trade_modify_order | PW | acc_id*, market*, order_id*, new_qty*, new_price* (both always required) |

Facts proven on the practice account (docs/order-smoke-test.md):
- There is **no open-orders tool and no deals/fills tool** for paper accounts. `sim_trade_history_order_list`
  returns working orders too (status 2) and carries `cum_qty` + `avg_fill_price`; it is the fill source.
- Order status codes observed: 2 = submitted/working, 4 = filled, 5 = cancelled.
- `order_type` enum is enforced client-side: stop, stop-limit and trailing are rejected before reaching the broker.
- `sim_trade_input_order` is **non-idempotent** (tool description); `text` is stored verbatim and returned
  in history → used as the idempotency key.
- `sim_trade_position_list` keeps a zero-qty row after a position is closed; reconcile filters qty > 0.

## Quotes and research — R (allowed)
| tool | key params | notes |
|---|---|---|
| quote_market_snapshot | code_list* (≤400) | `update_time` ms epoch, last/open/high/low/prev_close, `close_price_5min`, bid/ask, volume, **`total_market_val` (market cap)**, pre/after/overnight sections |
| quote_stock_quote | code_list* | `data_time` ms (exchange), `data_date`; leaner, no market cap |
| quote_market_state | code_list*, is_contain_ba, is_contain_overnight | `market_state` (e.g. AFTERNOON), trade_section begin/end epoch s, traded_seconds |
| quote_history_kline | symbol*, end* (yyyy-MM-dd), start, ktype (2=day, 6=5m, 1=1m, …), num ≤370, autype (1=forward adj), extended_time | paginates toward earlier data |
| quote_cur_kline | symbol*, num* ≤370, ktype, autype, extended_time | latest N bars only |
| quote_rt_data, quote_rt_ticker, quote_order_book | symbol/code | intraday detail |
| quote_capital_flow, quote_capital_flow_history, quote_capital_distribution | symbol | flow |
| quote_trading_days | market, start, end | calendar |
| news_search, quote_community_search | query | news / sentiment |
| quote_stock_basicinfo, quote_stock_screen, quote_plate_list, quote_plate_stock, quote_owner_plate | | universe/sector |
| quote_user_security, quote_user_security_group | | watchlist read |
| quote_company_* (4), quote_corporate_actions_* (4), quote_financials_* (4), quote_research_* (3), quote_shareholders_* (4), quote_insider_* (2), quote_daily_short_volume, quote_short_interest, quote_top_ten_brokers(_history), quote_valuation_* (4), quote_economic_calendar_hot/search | | fundamentals/events |
| quote_option_chain, quote_option_expiration_date, quote_option_volatility, quote_option_exercise_probability, quote_option_screen, quote_option_strategy, quote_option_strategy_spread, quote_combo_option_quote, quote_warrant_screen | | options read; options sleeve is OFF |
| quote_ipo_list_us/cn/hk/my/sg | | unused |

## DENY — live securities (real brokerage accounts), even read-only
trading_order_place, trading_order_replace, trading_order_cancel, trading_order_confirm,
account_authorized_trd_accs, account_funds, account_positions, account_trading_info,
account_orders_active, account_orders_history, account_orders_detail, account_order_fills_today,
account_fills_history, account_cash_logs, account_combo_trading_info, account_order_fees,
trading_margin_ratio (17).
Note: `trading_order_place` is the only tool exposing STOP/STOP_LIMIT/TRAILING_STOP — it targets
live business accounts, so resting stops remain unavailable to VETO.

## DENY — crypto
crypto_account_active_orders, crypto_account_cancel_order, crypto_account_create_order,
crypto_account_fills, crypto_account_fills_history, crypto_account_modify_order,
crypto_account_order_detail, crypto_account_order_history, crypto_account_purchasing_power,
crypto_account_total_balance (10).

## DENY — futures and account-state mutation
quote_future_info, quote_referencefuture_list (futures); quote_modify_user_security (writes the
user's watchlist) (3).

Totals: 8 sim_trade (5 R + 3 PW) + 66 quote/news R + 30 DENY = 104.
