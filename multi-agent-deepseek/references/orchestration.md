# Orchestration Workflow

Adapted from team-mode for the DeepSeek backend. Subagents run one of `deepseek-v4-flash` / `deepseek-v4-pro` / `deepseek-v4-flash-vision-exp` by role (Explorer/Reviewer=pro, Executor=flash, Vision=vision-exp); `default` is a working read-only fallback, not a guard. Custom roles are supported: add a TOML in `~/.codex/agents/` and route to it by `agent_type = "<name>"`.

## Dispatch rules

- Pass an explicit `agent_type` (`worker`, `Executor`, `Explorer`, `Reviewer`, or `Vision`). Omitting routes to `default`, which works but is read-only; prefer explicit.
- Never use `task_name` to select a profile; it only labels the child thread.
- Never use `fork_turns="all"`: the child inherits the root identity and recursively spawns agents.
- If the intended profile is unavailable, keep the work in the main thread or repair the profiles; do not silently use a generic child.

## Required practices

- Run a brief decomposition pass for every substantial task before working locally.
- After unresolved decisions are fixed, run an execution checkpoint before the main thread starts substantial mutable work: route bounded, independently verifiable write slices to one or more `Executor`s; keep a slice in the main thread only when ownership cannot be isolated, verification depends on main-thread judgment, or delegation adds no value. Record why.
- Name one material benefit per spawn: useful parallelism, context isolation, lower-cost bounded execution, or independent judgment.
- Under standard routing, children never spawn descendants; treat recursive delegation as a separate scope expansion.
- Use `fork_turns="none"` by default and always for a new `Reviewer`.
- Assign one current writer to every file, shared artifact, interactive session, or mutable-system boundary. Parallel writers are allowed only with disjoint, stable ownership; tell every writer others are active and unrelated edits must be preserved. Stop the previous writer and state the handoff before ownership changes.
- Inspect the actual artifacts, sources, diffs, and verification output before accepting delegated work.
- If a child errors, times out, or is interrupted, inspect shared artifacts and trace evidence before retrying. Retry a transient failure at most once and only when no usable result exists; otherwise recover in the main thread.
- Treat the parent's live permission mode as the effective child permission; do not infer read-only isolation from TOML alone.

## Dispatch contract

Before every spawn, make the brief self-contained with labeled fields:

- `Outcome`: the independently finishable result the child must return.
- `Benefit`: the material advantage over keeping the slice in the main thread.
- `Sources`: every path, URL, dataset, or raw artifact required for factual work.
- `Scope`: allowed reads or writes, ownership, exclusions, and external-action authority.
- `Checks`: acceptance criteria and validation the child owns.
- `Stop when`: the bounded completion, blocker, or evidence threshold that ends the turn.
- `Return`: the concise report or artifact format expected by the parent.
- `NONCE`: a unique token the child must echo, proving the task was delivered.

Do not spawn while `Outcome`, required `Sources`, `Checks`, or `Stop when` is missing. For a parallel batch, compare the batch's combined wall-clock and context benefit against shared briefing, waiting, inspection, and possible rework.

For a `Reviewer`, also name one concrete `Unresolved risk`, the exact `Evidence` to inspect, `Checks already passed`, and `Do not repeat`. Require a usable partial verdict if the stop condition arrives before exhaustive review.

## Routing

The roles below are the bundled defaults, not a closed list. Route by the slice's capability, difficulty, and modality: match the role to the work, and keep unresolved decisions in the main thread. You can add custom roles in `~/.codex/agents/` and route to them by `agent_type = "<name>"`. Check bundled defaults with `scripts/install_agents.py --check` once on the first use of this skill in a thread/session; run `scripts/install_agents.py` only when the check reports missing profiles, and re-check after a spawn fails with a missing-profile or delivery error.

- `Explorer` (`deepseek-v4-pro`) — non-trivial read-only discovery/planning. Give separate Explorers independent evidence slices and do not repeat their work in the main thread.
- `Executor` (`deepseek-v4-flash`) — bounded execution after the main thread has fixed architecture, product, safety, scope, and acceptance decisions. Split independent modules, tests, migrations, documentation, or artifact production across multiple Executors with disjoint ownership.
- `Reviewer` (`deepseek-v4-pro`) — fresh read-only context for one concrete unresolved risk.
- `Vision` (`deepseek-v4-flash-vision-exp`) — read-only inspection of images, screenshots, diagrams, or visual evidence.
- `default` (`deepseek-v4-flash`) — dispatch guard when no `agent_type` is given; use only as a fallback.
- Main thread — keep the critical slice when it needs novel architecture, weak or visual verification, export/compiler design, security or rollback judgment, or when a plausible false success would be costly.

Do not wait for all discovery to finish before dispatching already-bounded independent slices.

## Simplify review for substantial code changes

Run a Simplify-style review when any of these apply:

- production code changed across multiple modules or three or more files;
- shared APIs, state, persistence, concurrency, performance-sensitive paths, or cross-cutting behavior changed;
- the diff is large enough that one linear review could miss reuse, dead code, or regression risks;
- the user explicitly asks for review, cleanup, simplification, or high confidence.

Cover three independent lenses: code quality, performance, and reuse. Launch one fresh `Reviewer` per lens in the same batch when parallel capacity is useful; otherwise use the smallest number that keeps the lenses distinct.

Reviewers only report severity-ordered findings with paths, evidence, and the smallest behavior-preserving fix. They do not edit, format, commit, or repeat checks that already passed. The main thread validates and aggregates findings, applies accepted targeted fixes, and reruns the relevant checks. Skip broad refactors, public API changes, or speculative cleanup and report why.

## Coordination

- Start with the smallest useful parallel batch, not automatically one agent. Do not duplicate work merely to keep agents occupied.
- For coding tasks, test these split points before choosing serial work: independent modules, implementation versus tests, code versus documentation, separate platform targets, and separate verification surfaces.
- Before execution, state plainly what the result should be, what may be touched, what must remain unchanged, and how completion will be checked. Revise if new evidence conflicts.
- Verify in proportion to risk. Use independent review for complex, consequential, or difficult-to-check results.
- Reuse passed checks as evidence; do not ask another agent to repeat broad validation unless its integrity or relevance is the unresolved risk.

## Context and reuse

- Give each new subagent a compact, self-contained brief with objective, sources, scope, authority, exclusions, intended result, required checks, and return format. Never copy credentials into it.
- With `fork_turns="none"`, assume the child knows nothing from the parent conversation. Name every source artifact; if a source is missing, provide its path, narrow the child to collecting that evidence, or keep the slice in the main thread.
- Reuse an existing `Explorer` or `Executor` when new work belongs to the same task, topic, subsystem, artifact, or workstream and prior context remains useful; send only the new objective and changed constraints.
- Start fresh when prior context is stale or noisy, the role or authority changes, or independent judgment matters.
- Reuse a `Reviewer` only to clarify its existing report; use a fresh `Reviewer` for new reviews or revised work.
- Do not give an `Explorer` an expected conclusion. Do not tell a `Reviewer` the prior debate, author, suspected findings, or desired verdict.

## Handle findings

- Validate findings against the underlying sources, artifact, and intended outcome before acting.
- Let the main thread apply accepted repairs directly or delegate them by scope, context, cost, and risk.
- After consequential repairs, use a fresh `Reviewer` with only the updated artifact and neutral requirements.
- If a `Reviewer` crosses its `Stop when` condition without a usable return, request a partial verdict once, then interrupt it. Inspect the trace and existing evidence; do not automatically start another `Reviewer`.

## Guardrails

- Preserve unrelated user work and obey applicable project, domain, and tool instructions.
- Delegation does not expand authority. Do not commit, publish, deploy, send messages, change external state, or handle sensitive data beyond the user's request.
- For current or factual research, prefer primary sources, record relevant dates, cite evidence, and distinguish fact from inference.
- Keep private-data exploration narrow and return only the minimum evidence needed.
- Resolve conflicting claims against the strongest available evidence and return one coherent result.
