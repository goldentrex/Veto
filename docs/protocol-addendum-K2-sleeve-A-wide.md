# Protocol addendum K2: Sleeve A on a wider universe (pre-registered)

Written and committed before any wide-universe code ran and before any wide-universe number was seen.
It extends docs/backtest-protocol.md (frozen at 734d4e3) and does not change that file.
Harness: backtest/a_wide_run.py. It is run once with `--segment all`. Output: backtest/a_wide_results.json.

## Universe
- Base list: the S&P 100 constituents as listed on Wikipedia ("S&P 100", components as of 2026-09-21), plus the 20 current leaders.
  - GOOG is dropped as a duplicate share class of GOOGL.
  - BRK.B is fetched as BRK-B.
  - TSM is the only leader outside the S&P 100.
  - Result: 101 names, pinned below.
- Pinned list:
  - AAPL ABBV ABT ACN ADBE AMAT AMD AMGN AMT AMZN ANET AVGO AXP BA BAC BKNG BLK BMY BNY BRK.B
  - C CAT CMCSA COF COP COST CRM CSCO CVS CVX DE DELL DHR DIS DUK EMR FDX GD GE GEV GILD GM
  - GOOGL GS HD IBM INTC INTU ISRG JNJ JPM KO LIN LLY LMT LOW LRCX MA MCD MDLZ MDT META MMM MO MRK
  - MS MSFT MU NEE NFLX NOW NVDA ORCL PANW PEP PFE PG PLTR PM QCOM RTX SBUX SCHW SNDK SO T TMO
  - TMUS TSLA TXN UBER UNH UNP UPS USB V VZ WFC WMT XOM TSM
- Price floor, the policy internal floor: prior daily close ≥ $10, checked each session.
- Market-cap floor, the policy internal floor: ≥ $5B.
  - Caps are one yfinance snapshot taken at fetch time and recorded in the results.
  - A name with no cap reported fails the floor.
- Bias disclosed: membership and caps are as of today, so the list has survivorship and look-ahead bias. Over 60 sessions this is small but not zero.

## Everything else identical to live Sleeve A
- Ranking: top 4 by relative volume (RVOL), with RVOL ≥ 1.5.
- RVOL: first 5-minute bar volume divided by the 14-session average of first-bar volume.
- Opening range: 15 minutes, because there are no resting stops.
- Opening candle: must be in the direction of the trade.
- Shorts: only in DEFENSE.
- Stop: max(0.1·ATR14, distance to the opening-range midpoint).
- Sizing and caps: 0.25% risk × regime, capped at 15% notional per name.
- Flatten: at the close.
- Signal time: the frozen harness cutoff, `upto_check(day, "09:46")`.
  - This includes 5-minute bars starting at or before 09:45, so the last bar used closes at 09:50.
  - That matches the live orb run moved to 09:51 ET.
  - Entry is at that bar's close. Exits are evaluated on the bars after it.
- Regime: computed from the frozen DAILY_SYMS set only (20 leaders + SPY QQQ VIX + 7 sector ETFs), so postures equal the frozen run.
  - The added names do not change breadth.

## Fill model
- Primary: gap-adjusted, following the Prompt 04 decision for C.
  - If a bar opens through the stop, the exit fills at that bar's open.
  - Otherwise the exit fills at the stop when the bar trades through it.
- Context: the frozen stop-price model, where the exit always fills at the stop.
- Costs: as in the main protocol.

## Sessions and split
- Sessions: the frozen A sessions, i.e. the QQQ 5-minute sessions with at least 70 bars from 2026-08-24 to 2026-11-16 (60 sessions).
- Split: the same 70/30 split, giving 42 in-sample (IS) sessions and 18 out-of-sample (OOS) sessions.
- Missing data: a name with no 5-minute data on a session is not a candidate that day.
  - New 5-minute fetches are taken today with period=60d. They can start a session later than the frozen cache.
  - Coverage per name is reported.
- Reference: the 20-leader universe is re-run under the same primary fill model, on the same sessions, in the same harness.

## Statistics and decision
- Per universe and segment:
  - Trade count and expectancy in R.
  - Trade-level t statistic, for context.
  - Long/short split (count and expectancy).
  - Trades per day.
- Day-clustered statistic:
  - One observation per session with at least one trade, equal to the sum of that day's trade R.
  - t = mean / (sd / √n_days), with ddof = 1.
  - With n_days < 2 the t statistic is undefined and is treated as < 1.
- Weight rule on the day-clustered OOS result:

  | Day-clustered OOS result | Weight |
  |---|---|
  | mean > 0 and t ≥ 1 | 1.0 |
  | mean > 0 and t < 1 | 0.5 |
  | otherwise | 0 |

- Adoption:
  - If the wide universe's weight is greater than 0, it is adopted, and Sleeve A's v1.3 weight is that weight.
  - If not, the 20 leaders stay, and A's v1.3 weight is the rule applied to the 20-leader day-clustered OOS result.
- If adopted:
  - Update config/universe.yaml with an `orb_wide` group used as the ORB candidate list.
  - Update preclear.max_armed and the data refresh budget.
  - Re-measure cycle seconds for the orb and preclear phases on cached data.
