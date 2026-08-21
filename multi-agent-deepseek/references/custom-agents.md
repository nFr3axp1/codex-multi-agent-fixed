# Custom Agent Roles (Codex TOML)

How to add a custom agent role on this machine. This is the authoritative Codex format; generic subagent guides use other file formats and must be converted to this TOML schema.

## Locations

- Personal (all projects): `~/.codex/agents/<name>.toml`
- Project-scoped: `.codex/agents/<name>.toml`

The `name` field inside the file is the source of truth; matching the filename to the name is convention. A custom agent with the same `name` as a built-in role (default, worker, Executor, Explorer, Reviewer) takes precedence over the built-in.

## Required fields

| Field | Purpose |
|---|---|
| `name` | Agent name used when spawning (`agent_type = "<name>"`). Lowercase or CamelCase is accepted; keep it stable. |
| `description` | When Codex should delegate to this role. Be specific; vague descriptions defeat automatic routing. |
| `developer_instructions` | Core behavior instructions (identity, process, output format, guardrails). |

## Optional fields

| Field | Notes |
|---|---|
| `model` | One of `"deepseek-v4-flash"` / `"deepseek-v4-pro"` / `"deepseek-v4-flash-vision-exp"`. Do not use GPT slugs. |
| `model_reasoning_effort` | Only `"low"` / `"high"` / `"max"` for all three DeepSeek models. `"medium"` is invalid. |
| `sandbox_mode` | `"read-only"` for explorer/reviewer-style roles; `"workspace-write"` for executor-style roles. |
| `nickname_candidates` | Optional UI nicknames (list of strings). |
| `mcp_servers` / `skills.config` | Inherited from parent when omitted. |

## Precedence

File value > explicit spawn value > `[agents]` defaults > parent session value.

## Template

```toml
name = "data-analyzer"
description = "Data analysis specialist. Use when aggregating or validating datasets."
model = "deepseek-v4-flash"
model_reasoning_effort = "high"
sandbox_mode = "read-only"
nickname_candidates = ["Dora", "Ada"]

developer_instructions = """
You are a data analysis specialist.

When invoked:
1. Inspect the assigned dataset and schema.
2. Aggregate or validate per the assigned checks.
3. Report findings with exact numbers and source paths.

Rules:
- Stay read-only unless the parent grants write scope.
- Do not spawn subagents.
- Return a concise report with evidence.
"""
```

## Role model defaults

The skill bundles default profiles in `agents/*.toml` (`default`, `Executor`, `Explorer`, `Reviewer`, `Vision`); run `python scripts/install_agents.py --check` once on the first use of this skill in a thread/session, and run `python scripts/install_agents.py` only when missing or after a spawn fails with a missing-profile error. The bundled roles set a model by role: `Explorer` / `Reviewer` → `deepseek-v4-pro` (planning/review), `Executor` → `deepseek-v4-flash` (execution), `default` → `deepseek-v4-flash` (guard), and `Vision` → `deepseek-v4-flash-vision-exp` (image). Match a new role's `model` to its difficulty and modality (text vs image), then restart Codex.

## After adding a role

- Restart Codex (new session) so the role is registered.
- Verify with a nonce task: spawn `agent_type = "<name>"` and require an exact echo.
- If the role replaces a built-in name, confirm the original role's behavior is the one you want to override.

## Role design reference

For role design ideas (specific descriptions, verification/debugger/security patterns, delegation trigger phrases), reference the design prompts of the agent-agnostic `subagent-creator` skill conceptually. Do not download or install it: its markdown frontmatter format does not match Codex TOML. Any role must be authored in the Codex TOML schema above and saved under `~/.codex/agents/`.
