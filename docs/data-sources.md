# Data sources

Decision (2026-11-16): **yfinance `Ticker.history`** through a browser-like session is the market-data source for the cycle and the backtest. Moomoo MCP stays the source of truth for **account, positions, orders and fills** only.

| Source | Use | Why / why not |
| :-- | :-- | :-- |
| yfinance `Ticker.history(auto_adjust=True, prepost=False)` | 5-min (60d) and daily (2y) bars, live quote metadata | Real bars in ~0.5 s per symbol; split/dividend adjusted; no token cost |
| Moomoo MCP `quote_history_kline` / `quote_cur_kline` | Fallback / spot check (adapter `veto.data.adapt_moomoo_candles`) | Every call goes through the LLM context, so each one costs tokens; it cannot refresh ~46 loads per cycle cheaply |
| Official `moomoo` CLI / OpenD SDK | Not installed | Not needed: yfinance meets the refresh budget, and the MCP connector already covers the broker side |
| Stooq | Not used | Daily-only; yfinance already covers daily |

## Refresh budget (target: under 60 s per cycle)

Measured on the live rehearsal, 2026-11-16, in `runs/2026-11-16/rehearsal.jsonl` (`wall_seconds`):
- `monitor` phase: about 4.0 s for 46 real loads, 0 synthetic.
- `stops` phase: about 0.5 to 0.8 s for 1 load.
- Cache TTL: 20 s for 5-min bars and 6 h for daily bars. A live quote is accepted only if its age is at most R15's 60 s. Otherwise the gate vetoes the order as stale.

## Cache (`data/cache/`, git-ignored)

Validate with `python3.11 scripts/validate_cache.py --json <out>`; the script exits non-zero on any failure.

Result on 2026-11-16 at 13:16 ET: **PASS**.

| Check | Result |
| :-- | :-- |
| Symbols cached | 30 (universe, sector ETFs, SPY/QQQ, VIX) |
| Complete 5-min sessions per symbol | at least 59 (required: 40); today's in-progress session excluded |
| ET session boundaries | every session opens with a 09:30 bar and ends with 15:55 (12:55 on half days); 78 bars, or 42 on half days |
| Gaps | 0 missing 5-min slots; 0 bars outside regular trading hours |
| Daily history | at least 728 calendar days per symbol (about 2y) |
| 5-min sessions also present in the daily file | all of them |
| Split adjustment | `auto_adjust=True`; the only daily moves above 35% are VIX index spikes (2024-12-18, 2025-04-04, 2025-04-09, 2026-11-05), which are real |
| Timestamp convention | the index is the bar **open** time in ET; the bar **closes** at index + 5 min, and the backtest acts only on closed bars |

## Limits

- yfinance offers only about 60 days of 5-min history. That caps the intraday backtest at about 59 sessions (39 train, 20 test).
- yfinance is an unofficial endpoint and may rate-limit (HTTP 429). When it does, the cycle marks loads `synthetic` and the gate vetoes them. In real mode the backtest never substitutes synthetic bars; it lists missing symbols in the report.
