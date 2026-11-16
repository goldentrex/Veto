# Accounts (M0a) — discovery status: PENDING

**No Moomoo connector or CLI is installed in this workspace and no OAuth has been completed, so
accounts CANNOT be enumerated tonight.** Per the brief's contingency: *if the competition account
cannot be identified with certainty, or there is no second US paper account, place NO orders at
all tonight.* → **No orders were placed. M0d and the order part of M10 are SKIPPED.**

## What we know (from handbook + slides, not live)
- Competition account name: **"Qoder AI Trading Agent Challenge Paper Trading Account"**
  (handbook §2). US, USD 100,000 start. Found in moomoo app: Discover → Paper Trade →
  Competition → Ongoing. **READ-ONLY tonight** — never place/modify/cancel on it.
- Practice account: any **other** US paper account. Test orders limited to **1 share, SPY or QQQ
  only**, cancelled/closed after each test.
- All trades must be in the dedicated competition account to count for ranking (handbook §2).

## Discovery procedure (run in the morning, once connector/CLI + OAuth are ready)
```bash
# CLI path
moomoo auth status --format json
moomoo check --format json
moomoo sim account list --format json
# → read accounts[].accountId + accountTitle + marketId
```
or MCP path: `mcp__Moomoo__sim_trade_account_list`.

Identify:
1. **Competition account** = the entry whose `accountTitle` contains
   "Qoder AI Trading Agent Challenge" (and market US). Pin its `accountId`.
2. **Practice account** = a *different* US sim account (market US, title NOT the competition one).

If exactly one US sim account exists, or the competition title cannot be matched with certainty:
**place no orders**; keep `TRADING_ENABLED=false`; record the ambiguity in QUESTIONS.md.

## Pinning into config (to be filled once discovered)
`config/policy.yaml` ships tonight with:
```yaml
accounts:
  competition_id: "PENDING_DISCOVERY"   # replace with the real accountId; READ-ONLY
  practice_id: "PENDING_DISCOVERY"      # replace with a different US paper accountId
  competition_title_match: "Qoder AI Trading Agent Challenge"
  market: "US"
trading_enabled: false                  # NEVER true tonight
stop_orders_supported: false            # CONFIRMED unsupported (market+limit only)
```
The risk gate R1 rejects any proposal whose `account_id != competition_id` once pinned, and any
non-US symbol. While `competition_id == "PENDING_DISCOVERY"`, the gate **vetoes all order
proposals** (fail-closed) — it cannot verify the account, so it must not send.

## Funds → account_state mapping (for the gate)
`sim_trade_cash_info` → `{totalAsset, balance, mv, unrealizedProfit, realizedProfit, maxPowerLong, hold}`.
`sim_trade_position_list` → open positions `{symbol, qty, costPrice, marketVal, plVal, plRatio}`.
These feed R3/R6/R7/R8/R9/R10/R11 (notional, count, heat, gross, daily loss, drawdown).