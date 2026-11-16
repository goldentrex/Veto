# Order smoke test (M0d) — SKIPPED tonight

**Status: SKIPPED.** No Moomoo connector/CLI installed, no OAuth, accounts not enumerable
(see docs/accounts.md). Per the brief, when the competition account cannot be identified with
certainty or no second US paper account exists, **place no orders**. Nothing was sent tonight.
The competition account is read-only regardless.

## The resting-stop question — ANSWERED from official docs (not from a live test)
The sim-trading CLI reference (`moomoo-sim-trading/references/cli-parameters.md` +
`dictionaries.md`) supports **only `market` and `limit`** order types. No stop / stop-limit /
trailing / conditional / algo. The error dictionary explicitly directs "unsupported order type →
use market or limit."

→ **`STOP_ORDERS_SUPPORTED = false` (CONFIRMED).** R16 stops are **soft stops**: persist
`state/stops.json`, poll price in the `stops` phase every 5 min, exit with market/limit on breach.
This matches the playbook (limit+market) and overrides slide 69's resting-stop illustration.
Whether the MCP connector exposes more types than the CLI is UNCONFIRMED — assume not until tested.

## Morning smoke-test script (practice account ONLY, 1 share SPY/QQQ, then cancel/close)
Run only after: connector/CLI Ready, OAuth complete, BOTH accounts identified, competition ID
pinned, and a *different* US practice account confirmed. Keep `TRADING_ENABLED=false` for the
competition account; the smoke test targets the practice account explicitly.

```bash
ACC=<practice_account_id>          # NOT the competition account
# 0. health + state
moomoo auth status --format json
moomoo sim account funds --account $ACC --market US --format json
moomoo sim position --account $ACC --market US --format json
# 1. limit BUY 1 SPY well below market (rests, should NOT fill) — tests submission + cancel
moomoo sim order buy US.SPY 1 --account $ACC --market US --type limit --price 1.00 --text "veto-smoke-1" --format json
#    → capture orderId; confirm status=Submitted, cumQty=0 (submitted != filled, R20)
moomoo sim order list --account $ACC --market US --format json
moomoo sim order cancel <orderId> --account $ACC --market US --format json
# 2. market BUY 1 QQQ then immediately SELL 1 (round trip, flat by end) — tests fill verification
moomoo sim order buy US.QQQ 1 --account $ACC --market US --type market --text "veto-smoke-2" --format json
moomoo sim order history --account $ACC --market US --page-size 10 --format json   # verify cumQty==qty
moomoo sim order sell US.QQQ 1 --account $ACC --market US --type market --text "veto-smoke-2-close" --format json
# 3. confirm flat
moomoo sim position --account $ACC --market US --format json   # expect no QQQ position
```

Acceptance: orderId returned ≠ filled; cancel works; round trip leaves the practice account flat;
`order_list` PERMISSION_DENIED triggers the history+positions fallback (docs/moomoo-mcp-tools.md).
Record actual outputs, durations and any error codes here in the morning. **Do not run on the
competition account.** If any step is ambiguous, stop and leave `TRADING_ENABLED=false`.

## What tonight's build does instead
- The deterministic engine, risk gate (R1–R20) and tests run fully offline (M3/M4).
- M10 dry run exercises every phase against cached/synthetic data through `risk_gate.py`, writing
  `runs/<date>/dryrun.jsonl` with **no orders sent** (gate fail-closes on PENDING_DISCOVERY account).
- Backtest (M5) uses yfinance + a Moomoo-candle JSON adapter, never live trading tools.