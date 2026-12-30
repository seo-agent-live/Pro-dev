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

The engine does not launch separate native specialist subagents. An explicitly selected local coding CLI may edit application files, while the orchestration engine records the result and does not establish that submitted verification evidence is true. A failed verification remains failed; a rejected approval returns the task to `in_progress` so changes can be made and re-verified. State writes use an atomic file replacement protected by a cross-process lock. Each store also checks that the state file has not changed since it was loaded; stale writers receive an error instead of overwriting newer task history. After a conflict, reload the project state before retrying.

The provider boundary consists of specialist metadata and handoff records plus opt-in local CLI execution. Tasks are still dispatched one at a time by the user; the engine does not autonomously build a multi-specialist workflow or run parallel agents.

## Task lifecycle

`Request → Task creation → Specialist assignment → Implementation record → Evidence-based verification → Human approval → Completion`

Not every task needs every role. The orchestrator should choose the smallest useful set and record not-applicable gates with a reason.

## Provider boundary

`prodev_engine.providers.AgentProvider` defines a synchronous provider contract with structured task input, result, and cancellation signal. `OpenAICompatibleProvider` implements chat-completions HTTP with environment-sourced credentials, request timeout, bounded response size, and safe error messages. `CodexCLIProvider` invokes the installed Codex CLI's non-interactive `exec` command in `workspace-write` mode; `ClaudeCodeProvider` invokes Claude Code's non-interactive print mode with edit permission. Both check installation and authentication before execution and are selected explicitly or through `--provider auto`. `ProviderRegistry` enables additional adapters without changing task lifecycle code. Codex was live-tested in an isolated temporary project. Claude Code is not installed in the verification environment, so its adapter has unit coverage only.

`AgentExecutionService` reads the assigned skill guide and a safe repository snapshot, records a provider execution, and returns provider content. HTTP execution does not apply edits. A local coding CLI can edit project files; PRO DEV records exit status and before/after changed paths. A local CLI is refused when the Git worktree contains uncommitted or untracked files. Execution never marks a task implemented or passes verification. The project snapshot excludes common secret/generated paths, sends path and manifest metadata rather than source contents, and redacts common secret assignment patterns from project instruction files. Local coding agents still have access to files under their permitted project root, so prompt instructions cannot guarantee that every secret file is unread.

## Future runtime boundary

A future runtime may introduce:
- provider-native specialist delegation and sequential workflow orchestration;
- stronger OS-level read isolation for secret files;
- durable provider logs and retry/resume controls;
- a shared artefact store and machine-readable quality gates.

These are future design directions, not v0.1 features.
