# QCA (Qoder Cloud Agents) Forward Mode — API notes (M0c)

Source: official docs `https://docs.qoder.com/cloud-agents/api/forward/*` (read via WebFetch),
plus SLIDES_MASTER_GUIDE.md §1.3/§2.1 and WINNING_PLAN.md §4. Facts below are taken from the
docs; anything not found in the docs is marked **UNCONFIRMED**. The user subsequently supplied
QODER_PAT in `.env.local`; M7 queried the read-only model catalog. No templates, schedules or
orders were created. Payloads are schema-validated drafts, blocked until MCP tool names and
permissions, OAuth, accounts and sandbox persistence are verified.

## Base URL & auth
- Base: `https://api.qoder.com`
- Header: `Authorization: Bearer <QODER_PAT>` (or a SAT). PAT lives in `.env.local`, never in chat.
- Forward Mode path prefix: `/api/v1/forward/...`

## Endpoints used by VETO
| Purpose | Method + path |
| :-- | :-- |
| Create template (agent) | `POST /api/v1/forward/templates` |
| List templates | `GET /api/v1/forward/templates` |
| Create schedule | `POST /api/v1/forward/schedules` |
| Pause / unpause schedule | `POST /api/v1/forward/schedules/{id}/pause` … `/unpause` |
| Trigger manual run | `POST /api/v1/forward/schedules/{id}/run` |
| Poll a run | `GET /api/v1/forward/schedule_runs/{run_id}` |
| Upload skill package | `POST /api/v1/forward/skills` (multipart `files=.zip`) |
| Vaults / environments / files / github_repositories | referenced by ID inside template payload |

## Template create — required & optional fields (CONFIRMED)
Required:
- `name` — string, 1–256 chars, unique.
- `model` — string OR object `{id, effort, context_window, speed}`.
  - `effort` ∈ `none|low|medium|high|xhigh|max`
  - `speed` ∈ `standard|high`
- `environment_id` — string.

Optional:
- `system` — string ≤ 100000 chars (system prompt).
- `max_tool_rounds` — int.
- `tools` — array ≤ 128. Each: `{type, configs:[{name, enabled, permission_policy}], mcp_server_name?}`.
  - `type` ∈ `agent_toolset_20260401 | browser_toolset_20260714 | mcp_toolset | custom`.
  - `permission_policy` = `{type: always_allow | always_ask | always_deny}` ← **this is the
    mechanism that enforces separation of duties** (order tools `always_deny` on all but Guard).
  - Built-in tool names: `Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch, DeliverArtifacts`.
- `managed_tool_config` — `{enabled_tools: [schedule | drive | …]}`.
- `mcp_servers` — array ≤ 20. Each `{type: "http", name, url}`. For Moomoo:
  `{type:"http", name:"Moomoo", url:"https://mcp.moomoo.com/mcp"}`.
  Tools then appear as `mcp__Moomoo__<tool>`.
- `skills` — array ≤ 20. Each `{type: custom|qoder, skill_id, version, enabled}`.
- `multiagent` — `{type:"coordinator", agents:[ … ]}` where each entry is
  `{type:"agent", template_id, name}` OR `{type:"self"}` OR `{type:"advisor", model}`.
  Max 20 agents + 1 advisor. ← Desk Chief = coordinator; Analyst/RedTeam/Guard = roster.
- `vaults` — `{ <vault_id>: {enabled: true} }` (attach the Moomoo OAuth vault).
- `files` — `{ <file_id>: {enabled: true} }`.
- `github_repositories` — `{ <binding_key>: {url, authorization_token (write-only), mount_path} }`.
  Default mount_path `/data/workspace/<repo>`. ← lets the cloud agent read our repo.
- `environment_variables` — map.

**NOT FOUND in template create schema:** any `budget` / `max_credit_cost` field. See "Credits".

## Schedule create — fields (CONFIRMED)
Required: `identity_id`, `template_id`, `name`, `initial_events`, `environment_id`.
- `initial_events` = `[{type:"user.message", content:"<the phase prompt>"}]`.
- `trigger_policy` = `{type, expression, timezone}`.
  - `type` ∈ `cron | once | interval | manual`.
  - `cron` → `expression` = **5-field** cron (no seconds); `timezone` = IANA (REQUIRED for cron),
    e.g. `America/New_York`.
  - `interval` → `expression` = ISO-8601 duration, e.g. `PT15M`, **min 1 minute**.
  - `once` → `expression` = future ISO-8601 timestamp.
- `execution` = `{session_mode, max_concurrent_runs, max_attempts, timeout_ms}`.
  - `session_mode` ∈ `new_session` (default) | `reuse_session`.
  - `max_concurrent_runs` default 1; `max_attempts` ∈ 1|2; `timeout_ms` default 300000.
    Plan uses `timeout_ms: 600000` for premarket/orb/swing.
- `sinks` — ≤ 1 `im_channel` (where results are delivered).

**NOT FOUND in schedule create schema:** any `budget.max_credit_cost` field. See "Credits".

Manual run + poll: `POST /schedules/{id}/run` → returns `run_id`; `GET /schedule_runs/{run_id}`.
Create schedules **MANUAL** (no automatic execution); there is no create-paused field.

## Skill package schema (CONFIRMED)
- Upload via multipart `files=.zip`.
- ZIP must contain a **single top-level directory whose name = the skill `name`**.
- Inside it, `SKILL.md` with YAML frontmatter:
  - `name` — matches `^[a-z0-9][a-z0-9_-]*$`, ≤ 64 chars, equals the top-level dir name.
  - `description` — ≤ 5120 chars.
- Package ≤ 50 MB. Bundled scripts/files allowed inside the dir.

## Credits / budget — RESOLVED (M7, from docs)
- `budget:{type:"limit", max_credit_cost:"100.00"}` (a decimal **string**) exists **only on
  `POST /api/v1/forward/sessions`** and on session update. It does **not** exist on templates or
  schedules, so the per-schedule budget in WINNING_PLAN §5 is not an API feature.
- Scheduled runs are capped instead by:
  - model choice;
  - `timeout_ms`;
  - `max_tool_rounds`;
  - `max_attempts: 1`;
  - `max_concurrent_runs: 1`.
  See agents/schedules.md.
- Spend visibility: `GET /api/v1/forward/identities/{identity_id}/agents` returns per-template
  session statistics. The QCA console shows the same.
- Live model catalog `GET /api/v1/forward/models` (snapshot in docs/qca-models.json, 17 models).
  The real IDs differ from the display names. Price factors:

  | Display name | ID | Price × |
  | :-- | :-- | --: |
  | Ultimate | `ultimate` | 0.4 |
  | Qwen4-Max | `qmodel_latest` | 0.4 |
  | Qwen4-Max-Preview | `qmodel_latest_preview` | 0.1 |
  | Qwen3.8-Max | `qmodel_38max` | 0.2 |
  | Qwen3.8-Flash | `qfmodel` | 0.04 |
  | DeepSeek-V4-Pro | `dmodel` | 0.5 (efforts high/max only) |
  | Efficient | `efficient` | 0 |
  | Sonus | `smodel` | 8 (avoid) |
  | Cantus | `cmodel` | 4 (avoid) |

  `efforts` vary per model and are validated by `scripts/qca_payloads.py`. No model lists `speed`,
  so standard speed is used.

## Schedules — RESOLVED (M7)
- **No "create paused" field.** A new schedule is `active` at once. VETO creates every schedule
  with `trigger_policy:{type:"manual"}` and goes live with `POST /api/v1/forward/schedules/{id}`.
  VERIFIED 2026-11-18: a trigger-only merge patch returns 200 (echoing cron) but does NOT persist;
  the cron must ride a full-body update (`template_id` + `initial_events` + `execution` +
  `metadata` + `trigger_policy`). `qca_release.py --activate-stage2` sends that full body.
- Lifecycle endpoints: `/pause`, `/unpause`, `/run`, `/archive`.

## Tool hiding — RESOLVED (M7, verified N5)
- `tools[].configs[] = {name, enabled, permission_policy}`. `enabled:false` hides **and** denies the
  tool. An MCP toolset has no deny-by-default, so every dangerous tool must be listed explicitly.
- CONFIRMED N5: config names are the server's **bare** names (`sim_trade_input_order`); sessions
  display them as `mcp__Moomoo__…`. All 104 tools are listed once per template; the 30 deny tools
  are `enabled:false` on all five templates; the 3 order tools are `always_ask` on veto-guard only
  (checked via `GET …/templates/{id}/effective`).
- An `always_ask` tool call shows `evaluated_permission:"ask"` and the session idles with
  `stop_reason.type:"requires_action"`; `scripts/qca_session.py` answers with
  `user.tool_confirmation {result:"deny"}`. Test runs: docs/cloud-test-runs.md rows 1–2.

## Sandbox capabilities — CONFIRMED N5 (runs 3–4, 14)
- Python 3.12.13, pip 26.2.1, `pip install -r requirements.txt` OK, outbound HTTPS OK (yfinance real
  SPY 5m bars, 0.15 s), `git ls-remote` on public GitHub OK. Home `/root`, 30 GB disk.
- **Nothing persists between sessions.** Only files attached to the template are mounted, under
  `/data/workspace/`.
- The private repo `goldentrex/Veto` cannot be cloned or pushed without a GitHub token, and VETO
  never handles secrets. Redesign around this:
  1. Code ships as a template file: `veto-src-<content-hash16>.b64.txt` (deterministic tar.gz of
     SRC_PATHS, base64; identity = sha256 of the tarball, NOT the git commit), id in
     `agents/qca-ids.json`. Every phase prompt starts with the idempotent bootstrap in
     `scripts/qca_payloads.py:BOOTSTRAP`. Re-upload and re-point templates on each release.
  2. State is rebuilt from the broker every run (Moomoo positions + order history → reconcile);
     no run trusts a file left by a previous run.
  3. The ledger (decisions, orders) returns in the run output and is pulled into `runs/` locally.
     To persist it in git from the cloud, the user adds a fine-grained token (contents:write,
     this repo only) to a QCA vault and attaches `github_repositories` to the templates. This is
     a user step; it is not done.
- Moomoo OAuth vault `vault_00volylzu6cqo7jtat7a` is scoped `accid:*`. Narrow it to the practice
  and competition account ids once the competition id is known.
- Official Moomoo skills were not uploaded (workspace download policy). User commands:
  1. `npx skills add -g MoomooOpen/moomoo-agent-hub#main --skill moomoo-sim-trading --skill moomoo-quote --skill moomoo-news-search --skill moomoo-stock-digest --skill moomoo-comment-sentiment --skill moomoo-unusual-capital-flows --skill moomoo-unusual-technical-signal-alerts`
  2. For each skill dir: `zip -r <name>.zip <name>` then
     `python3.11 scripts/qca_api.py POST /api/v1/forward/skills --file <name>.zip`
     (never `moomoo-trading` or `moomoo-crypto`).

## Multi-agent separation of duties (design)
- `veto-desk-chief`: `multiagent.type=coordinator`, roster = analyst, red-team, guard.
- Order tools (`mcp__Moomoo__sim_trade_*`) set `permission_policy: always_deny` on
  desk-chief / analyst / red-team; enabled with `always_ask` ONLY on guard in stage 1.
- Live-securities / crypto / futures tools are listed explicitly with `enabled:false` on every
  template (verified N5); `scripts/qca_payloads.py:validate()` fails the build otherwise.
- Red Team template uses a **different model family** from Analyst (plan §5).
## T3 durable cloud state — CONFIRMED (2026-11-17, probe 0.62 credits)

### (a) reuse_session persistence — TESTED, PERSISTS
- Probe: scripts/probe_reuse_session.py --apply; throwaway template tmpl_d049fc81685324075d407478 (Bash only, no MCP) + manual schedule sched_87ecf714b0de5eb37e71b684, execution.session_mode=reuse_session.
- Run 1 created /data/workspace/persistence_probe.txt (PROBE-ALIVE-7f3k); run 2 cat'ed it via Bash: {"persisted": true}. The sandbox filesystem survives between manual runs of the same schedule.
- Both runs shared one session (sess_00vqiuea5i3nkz02lhl1): reuse_session also continues the conversation, so context grows across runs and runs are not isolated.
- Credits: run 1 0.28 + run 2 0.34 = 0.62 measured; cumulative 14.97.
- Cleanup: DELETE returns 405 on both templates and schedules (host does not support deletion). Schedule paused (200); the throwaway template remains, inert (manual-only, no active schedule). Recorded as host-blocked, not retried.

### (b) GitHub route — code complete and tested, no-op until the user attaches a token
- scripts/cloud_sync.py: copies runs/<date>/{decisions,dryrun,shadow,marks}.jsonl + attribution.json, state/lessons.md, state/preclear/<date>*.json into the mounted repo, commits, pushes origin HEAD. Never reads, prints or stores a token (platform mounts github_repositories with credentials configured).
- Wired into cycle.py postmortem (--github-mount, default /data/workspace/veto-repo); without a mount it logs {"event":"cloud_sync","status":"NO_OP"} to runs/<date>/sync.jsonl.
- Tests: tests/test_cloud_sync.py — no-mount no-op, full push to a local bare repo (ledger+lessons+preclear verified in the remote tree), no-change no-op, push failure recorded not raised.
- User step (not done): fine-grained token (contents:write, goldentrex/Veto only) in a QCA vault + github_repositories binding on the templates.

### (c) cron-safe phases with broker-only recovery today
- execution.rebuild_from_broker recovers entries, exits AND soft stops from order-history remarks alone (stop price rides in the remark); cycle.recover folds in any local ledger and reconciles.
- Safe from cron today (new_session, broker-only recovery): premarket, orb, monitor, stops, swing, flatten — they need only the recovered book + fresh market/account data.
- NOT safe without (a) or (b): preclear -> orb. The 09:36 preclear ARMED intents live in state/preclear/<date>.json, exist before any order, and are invisible to broker recovery; a fresh 09:51 orb session cannot see them. This hand-off is the critical one.
- postmortem runs but degrades: attribution/scorecards/lessons need the shadow book and decision history, which only (a) reuse_session or (b) git sync carry across runs.
- Recommendation: keep schedules manual until (a) is adopted for preclear+orb (same schedule chain) or (b) is attached; never cron the hand-off on new_session.

## T4 stage-2 cloud autopilot (2026-11-18) — 24/7 without the local Mac
- ONE cron schedule `veto-autopilot` (*/5 9-16 * * 1-5, America/New_York, reuse_session, strong chief, timeout 600s, max_concurrent_runs 1). Every tick: bootstrap -> scripts/autopilot.py (pure dispatcher) -> execute the due phase prompts in order -> `--done <key>` after success. NO_OP ticks stop immediately (no broker calls).
- reuse_session keeps ONE sandbox+conversation for the whole day chain: preclear ARMED intents survive into orb; postmortem sees the day's ledgers (T3(a) route). Once-daily markers live in state/autopilot/<date>.json; stops poll every tick 09:00-close; monitor once per :00/:30 slot; flatten time suppresses entry phases; half day uses flat_by_et 12:45 scope all.
- The 9 per-phase schedules stay MANUAL forever (fallback only). qca_release.py sets cron ONLY on veto-autopilot and ONLY with --activate-stage2 (user-only; requires trading_enabled true + autonomy_stage 2 + pinned account). Stage-2 apply skips live test runs and the synthetic fanout probe (no human to deny); only the order-free lesson check runs.
- Guard order tools become always_allow in stage 2 (payload code already supported it): the deterministic gate R1-R20, Jev veto/downsize, daily-loss halt/flatten and R5 order caps are the only brakes. No clean stage-1 session had run before the user requested stage 2 — recorded as a user decision.
- Kill switch: python3.11 scripts/qca_schedules.py --stop-all --apply (pauses every schedule incl. autopilot, cancels active turns; never touches broker orders). Flat-now: scripts/panic_flatten.py.
- Known limits: ticks skip while a phase runs (stops gap up to ~10 min during a long preclear); reuse_session context grows (platform compaction; disk markers prevent double-fire); no schedule-level credit cap exists — watch runs/cloud/ledger.jsonl.
- INCIDENT 2026-11-18 (fixed): a release that changes the autopilot tick prompt bumps the schedule's
  `initial_events_version`, but `reuse_session` keeps injecting it into the live session, which rejects
  the new version ("send schedule initial events failed: cas error 400"). All 43 ticks from 13:25 ET to
  close failed; the 15:30 sleeve-E swing never ran (account stayed flat, no orders, no loss). Fix: archive
  the reused session (`POST /sessions/{id}/archive`) so the next run creates a fresh one — verified with a
  manual tick (fresh session, flatten+postmortem, reconcile CLEAN). `qca_release.py --apply --activate-stage2`
  now archives the prior autopilot session automatically after the schedule update. Apply releases outside
  market hours when possible: archiving drops the sandbox's intraday state (preclear intents, day markers).
