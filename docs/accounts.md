# Accounts — discovery rule and status

Status 2026-11-16 14:20 ET (`sim_trade_account_list`, read-only): 7 paper accounts, one US (5297175).
No competition account and no excluded account listed. `competition_id` = **PENDING_DISCOVERY**.

## Correction from the organisers (2026-11-17 SGT)
- Competition account title: **"Moomoo X Qoder AI Paper Trading Agent Challenge"**. It is a separate
  paper account still being set up and may not appear in the account list yet.
- The handbook title "Qoder AI Trading Agent Challenge Paper Trading Account" was not the real one.
- **"The 3rd Global Paper Trading Competition"** ($100,000) is a DIFFERENT competition. Never pin it,
  never trade on it. It is on the explicit exclusion list.

## Matching rule (`config/policy.yaml` → `accounts`)
```yaml
competition_match:
  market_ids: [100]                       # US paper
  title_contains_all: ["qoder", "challenge"]   # case-insensitive, whitespace-normalised
  require_exactly_one: true
excluded:
  - title_contains: "global paper trading competition"
    expected_title: "The 3rd Global Paper Trading Competition"
    account_id: null                      # add the id once it is listed
```
1. Exclusions are applied first (by id, then by title). An excluded account is never a candidate,
   even if its title also contains "Qoder" and "Challenge".
2. Candidates: US paper (market_id 100) and title contains both words.
3. Exactly one candidate → `FOUND`. Zero → `PENDING_DISCOVERY`. Two or more → `AMBIGUOUS`.
   A candidate equal to the practice id → `CONFLICT_PRACTICE`. Anything but FOUND keeps
   `competition_id: PENDING_DISCOVERY`.
4. Discovery **reports only**. A human pins `competition_id` in `config/policy.yaml`.

## Gate (R1, `scripts/risk_gate.py`)
- `PENDING_DISCOVERY` → VETO on every proposal (fail-closed), entries and exits.
- Pinned id on the exclusion list → VETO.
- If the account state carries `account_title`: an excluded title → VETO; in competition mode a title
  without "Qoder" + "Challenge" → VETO.
- Rehearsal mode pins only the practice account and refuses if it equals the competition id.

## Premarket preflight
- The premarket phase re-lists accounts: the chief calls `sim_trade_account_list`, saves the raw JSON,
  and runs `cycle.py --phase premarket --accounts <file>`.
- Output `accounts_preflight` = `{status, competition_id, matches, excluded, competition_account_exists}`.
  Also written to `state/accounts_discovery.json` and logged as an `ACCOUNTS_PREFLIGHT` decision.
- Without `--accounts` the status is `NOT_CHECKED`. Runs even outside the competition window.
- Ad hoc: `python3.11 scripts/risk_gate.py --discover-accounts <file>` (exit 0 only when FOUND).
- Tests: `tests/test_accounts.py` (old title, new title, Global Competition title, zero, two matches).

## Practice account
- 5297175 "US Margin Account [Paper Trading]", market_id 100, $1,000,000. Rehearsal and smoke tests
  only: SPY/QQQ, 1 share, flat at the end.

## Pinning procedure (human)
1. Preflight reports `FOUND` with one id; check the title in the moomoo app
   (Discover → Paper Trade → Competition → Ongoing).
2. Set `accounts.competition_id` to that id. Keep `trading_enabled: false` until stage-1 approval.
3. If the Global Competition account appears, copy its id into `accounts.excluded[0].account_id`.

## Funds → account_state mapping (for the gate)
`sim_trade_cash_info` → `{total_asset, balance, mv, long_mv, short_mv, max_power_long, hold}`.
`sim_trade_position_list` → `{symbol, qty, cost_price, cur_price, mv, profit}` (shapes: docs/broker-shapes.md).
These feed R3/R6/R7/R8/R9/R10/R11 (notional, count, heat, gross, daily loss, drawdown).
