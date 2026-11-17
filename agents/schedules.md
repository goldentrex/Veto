# VETO schedules — QCA Forward Mode (M7)

Payloads are generated, not hand-written: `python scripts/qca_payloads.py` builds them from
`config/calendar.yaml` and `agents/*.md` and validates them against `docs/qca-models.json`.
`tests/test_qca_payloads.py` fails if the generated files go stale. **Nothing here has been sent to
the API.** The deploy steps are manual for the human (MORNING_REPORT.md).

**DEPLOYMENT BLOCKED:** these are schema-validated drafts, not permission-verified templates.
Before attaching the Moomoo connector, enumerate its actual tools and hide every live-securities,
crypto and futures tool on ALL templates, including Guard. Verify exact config names and effective
permissions. Bash is not a security boundary: do not give non-Guard runtimes order-capable CLI
credentials. Keep the competition account read-only and all schedules manual until these checks pass.

## Phases (all `America/New_York`, Mon–Fri)

| Phase | Cron (go-live) | ET | Template | Model (price ×) | timeout_ms | Runs/day |
| :-- | :-- | :-- | :-- | :-- | --: | --: |
| premarket | `15 9 * * 1-5` | 09:15 | veto-desk-chief | ultimate/high (0.4) | 600000 | 1 |
| preclear | `36 9 * * 1-5` | 09:36 | veto-desk-chief | ultimate/high (0.4) | 600000 | 1 |
| orb | `51 9 * * 1-5` | 09:51 | veto-desk-chief-lite | qfmodel/medium (0.04) | 300000 | 1 |
| monitor | `0,30 10-15 * * 1-5` | :00/:30 | veto-desk-chief-lite | qfmodel/medium (0.04) | 300000 | 12 |
| swing | `30 15 * * 1-5` | 15:30 | veto-desk-chief | ultimate/high (0.4) | 600000 | 1 |
| flatten | `50 15 * * 1-5` | 15:50 | veto-desk-chief-lite | qfmodel/medium (0.04) | 300000 | 1 |
| postmortem | `10 16 * * 1-5` | 16:10 | veto-desk-chief-lite | qfmodel/medium (0.04) | 300000 | 1 |
| stops | `*/5 9-15 * * 1-5` | every 5 min 09:00-15:55 (cut, see docs/cloud-test-runs.md) | veto-desk-chief-lite | qfmodel/low | 120000 | 84 |

Roster templates are invoked by delegation, never by cron: veto-analyst (qmodel_latest_preview,
0.1), veto-red-team (dmodel, 0.5, different family) and veto-guard (qmodel_38max, 0.2). Slide 24
gives the reason: delegation cost 1.5 credits versus 3,313 for a scheduled fan-out.

**Holidays:** cron cannot skip Nov 26 or end at 13:00 on Nov 27. `cycle.py` reads
`config/calendar.yaml` and prints `NO_ACTION`, and the agent stops there. All schedules are archived
after `2026-11-27T13:15-05:00`.

**The stops schedule is the main cost risk** because it makes 96 runs a day. Every run starts a
session, even though `cycle.py` exits without needing judgment unless a soft stop is hit. Keep it
**manual (or paused)** unless `state/stops.json` holds an open position.

ORB is split (H3). `preclear` at 09:36 arms conditional intents (trigger, limit, size, stop, expiry
10:15) and is the only ORB fan-out; analyst and red team record verdicts with `scripts/preclear.py review`.
`orb` at 09:51 and the 5-min `stops` runs check closed bars only: the trigger is the first 5-min bar after
the 15-minute range (09:45 bar, closed 09:50), the backtest rule. Only TRIGGERED intents go to the Guard;
the rest are logged EXPIRED with a reason. No live schedule was changed.

## Why "create manual, then patch to cron"
The schedules API has **no create-paused field**, so a new schedule is `active` at once. Creating
it with `trigger_policy:{type:"manual"}` means it cannot fire. Test with `/run`, then go live with
`POST /api/v1/forward/schedules/{id}` (merge-patch) and the `<phase>.go-live.json` body. To roll
back, pause it or patch `trigger_policy` to `null` (manual).

## Budget (CONFIRMED absent on schedules)
`budget:{type:"limit",max_credit_cost:"<decimal string>"}` exists **only on
`POST /api/v1/forward/sessions`**. Templates and schedules do not have it. Scheduled runs are capped
in other ways:
- the cheap-tier model;
- `timeout_ms`;
- `max_tool_rounds` (chief 40, lite 20);
- `max_attempts: 1`;
- `max_concurrent_runs: 1`.

The daily target is still ~225 credits (calendar.yaml). Check actual spend in the QCA console or
with `GET /api/v1/forward/identities/{identity_id}/agents`, which lists per-template session
statistics. A running session's budget can also be patched with the session update endpoint.

## Stage-1 human approval inside unattended runs
On the Guard, the draft order tools are `always_ask`. Stage 1 requires explicit human approval
of the exact order. Verify unattended permission behavior in a cloud smoke test before enabling
cron; no approval must mean no order. `may_send` is deterministic eligibility, not human consent.
The Desk Chief surfaces `READY_FOR_HUMAN_APPROVAL`; this does not authorize the Guard to auto-send.

## Deploy commands (human, morning)
Load secrets without echoing them: `set -a; source .env.local; set +a`. Do not paste the PAT.

```bash
API=https://api.qoder.com/api/v1/forward
H=(-H "Authorization: Bearer $QODER_PAT" -H "Content-Type: application/json")

# 0. regenerate + validate
python3 scripts/qca_payloads.py

# 1. create roster templates first, then the coordinators (substitute <...> placeholders:
#    ENV_ID, MOOMOO_OAUTH_VAULT_ID, SKILL_ID:*, REPO_HTTPS_URL, GITHUB_TOKEN, TEMPLATE_ID:*)
for t in veto-analyst veto-red-team veto-guard veto-desk-chief veto-desk-chief-lite; do
  curl -s "${H[@]}" -X POST "$API/templates" -d @agents/payloads/$t.template.json | jq '{id,name}'
done

# 2. verify the real tool names exposed by the Moomoo connector, then re-check that the order
#    tools are hidden on every non-Guard template (bare vs mcp__Moomoo__ prefix is UNCONFIRMED)
curl -s "${H[@]}" "$API/identities/<IDENTITY_ID>/templates/<TEMPLATE_ID>/effective" | jq .

# 3. create each schedule (manual trigger, cannot fire)
for p in premarket orb monitor swing flatten postmortem stops; do
  curl -s "${H[@]}" -X POST "$API/schedules" -d @agents/payloads/schedules/$p.create.json | jq '{id,name,status}'
done

# 4. smoke-test one run manually, then poll it
curl -s "${H[@]}" -X POST "$API/schedules/<SCHEDULE_ID>/run" | jq .
curl -s "${H[@]}" "$API/schedule_runs/<RUN_ID>" | jq '{status}'

# 5. GO-LIVE (only after stage-1 approval + trading_enabled flipped by a human)
curl -s "${H[@]}" -X POST "$API/schedules/<SCHEDULE_ID>" -d @agents/payloads/schedules/<phase>.go-live.json

# 6. emergency stop / end of competition
curl -s "${H[@]}" -X POST "$API/schedules/<SCHEDULE_ID>/pause"
curl -s "${H[@]}" -X POST "$API/schedules/<SCHEDULE_ID>/archive"   # after 2026-11-27 13:15 ET
```