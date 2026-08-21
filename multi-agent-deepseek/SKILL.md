---
name: multi-agent-deepseek
description: Use when delegating work to Codex subagents on this machine with the DeepSeek backend (deepseek-v4-flash / deepseek-v4-pro / deepseek-v4-flash-vision-exp behind the local 127.0.0.1:8787 Responses proxy). Triggers on multi-agent workflows and orchestration including spawn_agent, followup_task, send_message, subagent delegation, decomposition, parallel execution, fresh review, adding custom agent roles, 子代理, 多agent, 委派, 传话, 并行拆解, 拆任务给子代理, 评审, 并行, 新增agent角色, 创建子代理. Covers the required collaboration tool calls, the DeepSeek-backed agent_type choices (worker, Executor, Explorer, Reviewer, Vision), fork_turns=none, the dispatch contract, and the known failure modes (empty task payload when the proxy is down, recursive nesting, unsupported models).
---

# Multi-Agent on DeepSeek

## Prerequisites

- `~/.codex/config.toml` has `[model_providers.deepseek]` with `base_url = "http://127.0.0.1:8787/"` and `wire_api = "responses"`.
- The 8787 proxy is running. Verify once on the first use of this skill in a thread/session:

```powershell
python scripts/check_proxy.py
```

- Default agent profiles are installed. Check once on the first use of this skill in a thread/session (no writes):

```powershell
python scripts/install_agents.py --check
```

- Run `python scripts/install_agents.py` only when the check reports missing profiles. Do not re-run the check on every delegation; re-check only when a spawn fails with a missing-profile or delivery error, then install and retry once.

```powershell
python scripts/install_agents.py
```

- Do not re-run either check on every delegation. Re-check only when a spawn or call fails with a proxy, missing-profile, or delivery error, then fix and retry once.
- Do not assume a task is delivered until the subagent echoes it. If the proxy is down, subagents reply "no task" / standby and never execute.

## Spawn rules (mandatory)

| Parameter | Value |
|---|---|
| `agent_type` | `"worker"` (default choice), or `"Executor"` / `"Explorer"` / `"Reviewer"` / `"Vision"`; omitting routes to the `"default"` fallback (all DeepSeek-backed) |
| `model` | omit (agent files set the role's model), or pass one of `"deepseek-v4-flash"` / `"deepseek-v4-pro"` / `"deepseek-v4-flash-vision-exp"` |
| `fork_turns` | `"none"` — never `"all"` |
| `reasoning_effort` | omit (agent files set it: `high` for Executor/Explorer/Reviewer, `low` for default); valid values are `"low"` / `"high"` / `"max"` |

- All three DeepSeek models are available: `deepseek-v4-flash` (fast, text), `deepseek-v4-pro` (text), and `deepseek-v4-flash-vision-exp` (text + image). Do not use GPT slugs.
- `default`, `Executor`, `Explorer`, `Reviewer`, and `Vision` are custom agents in `~/.codex/agents/` (default.toml, Executor.toml, Explorer.toml, Reviewer.toml, Vision.toml), with models split by role: `Explorer` and `Reviewer` use `deepseek-v4-pro` (planning/review), `Executor` uses `deepseek-v4-flash` (execution), `default` uses `deepseek-v4-flash` (guard), and `Vision` uses `deepseek-v4-flash-vision-exp` (image tasks). Explorer, Reviewer, default, and Vision run read-only (original sandbox settings preserved); Executor runs workspace-write. Do not point them back at GPT models.
- Prefer an explicit `agent_type`; omitting it routes to the `default` fallback (DeepSeek-backed, read-only) and still works.
- `fork_turns="all"` makes the child inherit the root identity and recursively spawn more agents; interrupt and avoid.
- With `fork_turns="none"` the child has no thread context. Always write a concrete, self-contained task.

## Available DeepSeek models

| Model | Modalities | Reasoning levels | Notes |
|---|---|---|---|
| `deepseek-v4-flash` | text | `low` / `high` / `max` | Execution (Executor) and the dispatch guard (default). |
| `deepseek-v4-pro` | text | `low` / `high` / `max` | Planning and review (Explorer, Reviewer). |
| `deepseek-v4-flash-vision-exp` | text + image | `low` / `high` / `max` | Image tasks (Vision role); experimental. |

All three are listed in `models.json` with `multi_agent_version = "v2"`, so any of them can be used as a subagent model.

## Role → model

| Role | Model | Notes |
|---|---|---|
| `Explorer` | `deepseek-v4-pro` | Read-only discovery / planning. |
| `Reviewer` | `deepseek-v4-pro` | Independent critical review. |
| `Executor` | `deepseek-v4-flash` | Bounded execution; fastest. |
| `default` | `deepseek-v4-flash` | Dispatch guard; does not do real work. |
| `Vision` | `deepseek-v4-flash-vision-exp` | Read-only image inspection. |

`deepseek-v4-flash-vision-exp` accepts text + image, so it can also be passed explicitly for any image-bearing subagent task. To add or adjust a role, edit `~/.codex/agents/<name>.toml` and restart Codex.

## Default agent profiles

The skill bundles the default roles as `agents/*.toml` in the skill directory (`default`, `Executor`, `Explorer`, `Reviewer`, `Vision`). They are defaults, not a closed set.

- Run `python scripts/install_agents.py --check` once on the first use of this skill in a thread/session; it only reads and reports missing profiles. Run `python scripts/install_agents.py` only when the check reports missing profiles, so the installer does not run on every delegation. Re-check only when a spawn fails with a missing-profile or delivery error, then install and retry once. Existing profiles are preserved unless `--force` is used, so user customization is never overwritten.
- Add your own roles in `~/.codex/agents/<name>.toml`; the bundled ones are a starting point you can extend or replace.

## Adding custom agent roles

- Create `~/.codex/agents/<name>.toml` (personal) or `.codex/agents/<name>.toml` (project-scoped); one agent per file.
- Required fields: `name`, `description`, `developer_instructions`. Optional: `model`, `model_reasoning_effort`, `sandbox_mode`, `nickname_candidates`.
- Set `model` to one of `"deepseek-v4-flash"` / `"deepseek-v4-pro"` / `"deepseek-v4-flash-vision-exp"` and `model_reasoning_effort` to `low` / `high` / `max` only. A custom agent with the same `name` as a built-in role overrides it.
- Full schema, template, and precedence rules: references/custom-agents.md.
- Restart Codex (new session) after adding or changing a role.

## Quick start

```text
spawn_agent(
  agent_type = "worker",            # or Executor / Explorer / Reviewer
  model = "deepseek-v4-flash",      # optional; omit to use the role's model (Explorer/Reviewer=pro, Executor/default=flash, Vision=vision-exp)
  fork_turns = "none",
  task_name = "slice_1",
  message = "OUTCOME: <finishable result>; SOURCES: <paths or artifacts>; SCOPE: <reads/writes, ownership>; CHECKS: <acceptance criteria>; STOP WHEN: <boundary>; RETURN: <report format>. Reply with exactly: NONCE-<random>"
)
```

The `NONCE` echo verifies the task reached the child. Do not omit the nonce on the first delivery to a new child.

## Tool usage

- `spawn_agent` — create a child with an initial task. Include a unique nonce and an echo instruction so delivery is verifiable.
- `followup_task` — relay a new task to an existing child; triggers a turn.
- `send_message` — queue a message without triggering a turn.
- `wait_agent` — wait for a child final answer.
- `list_agents` / `interrupt_agent` — inspect and stop children.
- At most 4 agents run concurrently, including the root.

## Task template

```text
NONCE-<random>: reply with exactly: NONCE-<random>. Do not use tools.
```

Expect an exact echo. Anything else (standby greeting, "no task", recursion) means delivery failed; see references/troubleshooting.md.

## Orchestration

Lead the task in the main thread. Use the smallest useful parallel set of subagents to isolate noisy work, reduce expensive main-agent context, run independent work in parallel, or obtain a fresh review. Do not turn the roles into a mandatory pipeline.

- Decompose substantial tasks before working locally. Dispatch slices together when they can finish independently with disjoint write ownership or read-only access.
- Before each spawn, name one material benefit (parallelism, context isolation, lower-cost bounded execution, or independent judgment). Count briefing, inspection, rework, and waiting as coordination cost, but do not use coordination cost as a generic reason to serialize independent work.
- Keep all routing and fan-out in the main thread. Children return evidence, artifacts, or blockers; they do not spawn descendants unless the parent explicitly asks.
- Keep unresolved user intent, architecture, product, safety, and scope decisions, plus final acceptance, in the main thread.
- Dispatch contract: every brief must be self-contained with `Outcome`, `Benefit`, `Sources`, `Scope`, `Checks`, `Stop when`, `Return`, and a verification nonce. Do not spawn while `Outcome`, `Benefit`, required `Sources`, `Checks`, or `Stop when` is missing.
- Routing: `Explorer` for non-trivial read-only discovery; `Executor` for bounded execution after decisions are fixed; `Reviewer` for one concrete unresolved risk. Keep the critical slice in the main thread when novel architecture, weak or visual verification, or costly false success is involved.
- Simplify review: after substantial code changes, run three independent review lenses (code quality, performance, reuse) with fresh `Reviewer`s. Reviewers report severity-ordered findings with evidence and do not edit; the main thread validates and applies accepted fixes.
- Verify in proportion to risk and reuse passed checks as evidence.
- Full workflow in references/orchestration.md (coordination, context reuse, handling findings, guardrails).

## References

- references/orchestration.md — full orchestration workflow (adapted from team-mode)
- references/custom-agents.md — adding and configuring custom agent roles
- references/troubleshooting.md — task delivery failures and environment notes
- scripts/check_proxy.py — proxy health check
- scripts/install_agents.py — install bundled default agent profiles
