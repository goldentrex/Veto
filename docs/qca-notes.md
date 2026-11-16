# QCA (Qoder Cloud Agents) Forward Mode — API notes (M0c)

Source: official docs `https://docs.qoder.com/cloud-agents/api/forward/*` (read via WebFetch),
plus SLIDES_MASTER_GUIDE.md §1.3/§2.1 and WINNING_PLAN.md §4. Facts below are taken from the
docs; anything not found in the docs is marked **UNCONFIRMED**. No QCA connector / PAT is
installed in this workspace, so **none of these calls were executed tonight** — they are
ready-to-send payloads for the morning, validated against the documented schema only.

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
Create schedules **PAUSED** (do not unpause tonight) per the brief.

## Skill package schema (CONFIRMED)
- Upload via multipart `files=.zip`.
- ZIP must contain a **single top-level directory whose name = the skill `name`**.
- Inside it, `SKILL.md` with YAML frontmatter:
  - `name` — matches `^[a-z0-9][a-z0-9_-]*$`, ≤ 64 chars, equals the top-level dir name.
  - `description` — ≤ 5120 chars.
- Package ≤ 50 MB. Bundled scripts/files allowed inside the dir.

## Credits / budget — UNCONFIRMED
- WINNING_PLAN.md §5 claims a per-schedule `budget.max_credit_cost` (~225/day). This field is
  **NOT documented** on `templates/create` or `schedules/create`. It may live on
  `sessions/create` or the environment, or may not exist at all.
- **Do not fabricate it.** In agents/schedules.md the budget is recorded as a *target*, with the
  field marked UNCONFIRMED and a note to verify against `sessions/create` + the QCA console.
- There is **no live credit meter available in this runtime**; PROGRESS.md credits are estimates.
- Model routing (plan §5): Qwen4-Max 0.1×, Ultimate 0.4×, Efficient ~free, DeepSeek-V4-Pro 0.5×;
  avoid Sonus 8× / Cantus 4×. Effort/speed are set per-template via the `model` object.

## Sandbox capabilities — UNCONFIRMED (must test in cloud)
- Docs confirm `github_repositories` mounts the repo and `Bash` is a built-in tool.
- **NOT DOCUMENTED:** whether the cloud sandbox has outbound internet, `pip install`, or a
  persistent filesystem across runs. The 5-min stops phase and yfinance backtest assume these.
  → Morning test: run one manual session that does `pip --version`, `curl -I https://…`, and
  writes/reads a file under the repo mount; record results before trusting cron.

## Multi-agent separation of duties (design)
- `veto-desk-chief`: `multiagent.type=coordinator`, roster = analyst, red-team, guard.
- Order tools (`mcp__Moomoo__sim_trade_*`) set `permission_policy: always_deny` on
  desk-chief / analyst / red-team; `always_allow` (or `always_ask` for stage-1) ONLY on guard.
- Red Team template uses a **different model family** from Analyst (plan §5).