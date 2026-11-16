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
  with `trigger_policy:{type:"manual"}` and goes live with `POST /api/v1/forward/schedules/{id}`
  (merge-patch, `trigger_policy` → cron). Setting `trigger_policy` to `null` reverts it to manual.
- Lifecycle endpoints: `/pause`, `/unpause`, `/run`, `/archive`.

## Tool hiding — RESOLVED (M7)
- `tools[].configs[] = {name, enabled, permission_policy}`. `enabled:false` hides **and** denies the
  tool. An MCP toolset has no deny-by-default, so every dangerous tool must be listed explicitly.
- Whether MCP config names are bare (`sim_trade_input_order`) or prefixed (`mcp__Moomoo__…`) is
  still **UNCONFIRMED**. Check after creation with
  `GET /api/v1/forward/identities/{identity_id}/templates/{template_id}/effective`.
- `github_repositories.<key>.authorization_token` is **required** (write-only).

## Sandbox capabilities — UNCONFIRMED (must test in cloud)
- Docs confirm `github_repositories` mounts the repo and `Bash` is a built-in tool.
- **NOT DOCUMENTED:** whether the cloud sandbox has outbound internet, `pip install`, or a
  persistent filesystem across runs. The 5-min stops phase and yfinance backtest assume these.
  → Morning test: run one manual session that does `pip --version`, `curl -I https://…`, and
  writes/reads a file under the repo mount; record results before trusting cron.

## Multi-agent separation of duties (design)
- `veto-desk-chief`: `multiagent.type=coordinator`, roster = analyst, red-team, guard.
- Order tools (`mcp__Moomoo__sim_trade_*`) set `permission_policy: always_deny` on
  desk-chief / analyst / red-team; enabled with `always_ask` ONLY on guard in stage 1.
- Draft payloads do not yet deny unenumerated live/crypto/futures tools. Do not attach the
  connector until those tools are explicitly hidden and effective permissions verified.
- Red Team template uses a **different model family** from Analyst (plan §5).