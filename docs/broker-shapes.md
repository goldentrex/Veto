# Broker response shapes (redacted to types) — captured 2026-11-16 12:40–12:47 ET

Competition account: **NOT VISIBLE** in `sim_trade_account_list` (7 paper accounts, none titled
"Qoder" + "Challenge"; see docs/accounts.md). Read-only checks on it were therefore NOT RUN. Shapes below come
from the practice account (US Margin paper, market_id 100); the competition account uses the same tools.
Envelope for every call: `{"ret_code": int (0=ok), "ret_msg": str, "data": {...}}`.

## sim_trade_account_list → data.accounts[]
`account_id: str, account_title: str, account_type: int, broker_id: int, intra_account_id: int, market_id: int`
(market_id: 100 US margin, 1 HK, 14 SG, 16 JP, 102 KR, 11 US futures, 12 SG futures)

## sim_trade_cash_info → data
`balance: str(decimal), hold: str(decimal; cash frozen by working orders incl. fee), long_mv: str, short_mv: str,
mv: str, max_power_long: str, total_asset: str, realized_profit: null, unrealized_profit: null`

## sim_trade_position_list → data.positions[]
`symbol: str (no "US." prefix), stock_name: str, market: int, pstn_id: str, pstn_type: int, qty: str, qty_avbl: str,
buy_avg_price: str, cost_price: str, cur_price: str, mv: str, profit: str, profit_ratio: str, today_turnover: str,
realized_profit|unrealized_profit|today_*: null`
Closed positions remain with `qty: "0"`.

## sim_trade_history_order_list → data.orders[], pagination
`order_id: str, symbol: str (no prefix), stock_name: str, market: int (2 = US), side: int (1 buy, 2 sell),
order_type: int (1 limit, 3 market), order_trade_time_type: int, price: str, aux_price: null, qty: str,
cum_qty: str, avg_fill_price: str ("0" when unfilled), status: int, text: str, time_in_force: int,
create_time: str (µs epoch), update_time: str (µs epoch)`
`pagination: {has_more: bool, next_key: str}`. Newest first. Includes working orders.
Status: 2 working, 4 filled, 5 cancelled (observed). 3 assumed partial (not observed); others → treat as REJECTED/unknown.
Market orders get a server-set protective `price` (sell SPY market showed 619.092 ≈ last − 16.7%).

## sim_trade_input_order / cancel_order → data
`{order_id: str}`. Validation failures come back as tool errors, not ret_code (e.g.
`params/order_type must be equal to one of the allowed values`, `params/text must NOT have more than 100 characters`).

## quote_market_snapshot → data.snapshot_list[]
`code: str ("US.SPY"), update_time: int (ms epoch), data_date: str, last_price, open_price, high_price, low_price,
prev_close_price, close_price_5min, avg_price, bid_price, ask_price, bid_vol, ask_vol, volume, turnover,
volume_ratio, total_market_val (market cap, float), circular_market_val, sec_status: str, suspension: bool,
pre_*/after_*/overnight_* (floats), lot_size: int` (+ ~60 option/warrant/trust fields).

## quote_stock_quote → data.quote_list[]
`code, data_time (ms, exchange), data_date, last/open/high/low/prev_close_price, volume, turnover, sec_status,
suspension, pre_market{}, after_market{}, overnight{}` — no market cap.

## quote_market_state → data.market_state_list[]
`code, market_state: str (AFTERNOON observed), time_date: int yyyymmdd, total_seconds: int, traded_seconds: int,
trade_section[]: {begin_timestamp: int s, end_timestamp: int s, trade_section_type: int}`
