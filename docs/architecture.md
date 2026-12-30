# Architecture

## Design objective

Keep engineering knowledge reusable while isolating client-specific integration details. The first release is intentionally Markdown-first and does not require a hosted service, API key, database, or paid dependency.

## Layers

1. **Core contract** — `AGENTS.md` defines shared behaviour, approval boundaries, and completion reporting.
2. **Specialist knowledge** — `.agents/skills/` and `.claude/skills/` provide role-specific procedures.
3. **Runtime adapters** — `.claude/agents/` contains Claude Code agent definitions. Codex uses the repository-level operating contract and project skills directory; exact discovery must be verified in the installed client.
4. **Playbooks** — `commands/` describes user-invoked tasks without depending on one runtime's command syntax.
5. **Workflows** — `workflows/` defines ordered stages, inputs, outputs, and gates.
6. **Quality system** — `scripts/validate.py` and `tests/` check framework consistency. `scripts/install.py` copies selected adapter files into an application repository and refuses collisions unless explicitly forced.

## Orchestration model

`prodev_engine` is a local, provider-neutral coordination substrate. It discovers specialists from installed `SKILL.md` files, proposes a role from task text, stores tasks and history as JSON, tracks dependencies, records handoffs separately from execution, accepts implementation and verification evidence, and requires an explicit approval action before a verified task becomes complete.

The engine does not launch a native subagent or edit application code, and it cannot establish that submitted evidence is true. A coding assistant or developer performs the work and records the outcome. A failed verification remains failed; a rejected approval returns the task to `in_progress` so changes can be made and re-verified. State writes use an atomic file replacement protected by a cross-process lock. Each store also checks that the state file has not changed since it was loaded; stale writers receive an error instead of overwriting newer task history. After a conflict, reload the project state before retrying.

The provider boundary currently consists of specialist metadata and handoff records. Provider adapters that launch real agent processes, permissions, retries, and execution sandboxes remain future work.

## Task lifecycle

`Request → Task creation → Specialist assignment → Implementation record → Evidence-based verification → Human approval → Completion`

Not every task needs every role. The orchestrator should choose the smallest useful set and record not-applicable gates with a reason.

## Provider boundary

`prodev_engine.providers.AgentProvider` defines a synchronous provider contract with structured task input, result, and cancellation signal. `OpenAICompatibleProvider` implements chat-completions HTTP with environment-sourced credentials, request timeout, bounded response size, and safe error messages. `ProviderRegistry` enables additional adapters without changing task lifecycle code. No Codex CLI or Claude Code subprocess adapter is currently implemented or verified.

`AgentExecutionService` reads the assigned skill guide and a safe repository snapshot, records a provider execution, and returns provider content. Execution does not apply edits, does not mark a task implemented, and does not pass verification. The repository snapshot excludes common secret/generated paths, sends path and manifest metadata rather than source contents, and redacts common secret assignment patterns from project instruction files. This is a precaution, not a guarantee that all sensitive text is detected.

## Future runtime boundary

A future runtime may introduce:
- process adapters for Codex and Claude Code, with explicit permission and event handling;
- task and dependency records;
- a shared artefact store;
- permission-aware tool execution;
- event and audit logging;
- retry limits and human approval checkpoints.

These are future design directions, not v0.1 features.
