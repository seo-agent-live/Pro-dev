# Provider and execution setup

## Check local providers

Run `python -m prodev_engine providers` to check the installed coding CLIs and OpenAI-compatible environment configuration. The check runs each CLI's version and authentication status commands; it never prints account details or makes a model request.

### Codex CLI

Install and authenticate the Codex CLI separately, then confirm `codex --version` and `codex login status` work in the same shell. PRO DEV uses the supported non-interactive `codex exec` command, sends the structured task through standard input, sets the selected project as the working directory, uses Codex's `workspace-write` sandbox, and reads the final message from a temporary file. The CLI is run ephemerally so PRO DEV does not retain a separate Codex session.

Before starting a local coding CLI, PRO DEV refuses a Git project with uncommitted or untracked files. Commit or stash existing changes first. After execution it hashes the project's regular files (excluding `.git`, `.pro-dev`, and generated directories) and records added, changed, and deleted paths with the exit code. Failed and cancelled executions also preserve detected file-change evidence. Execution does not mark the task implemented or complete; inspect the diff and run verification yourself.

### Claude Code

The `claude-code` adapter uses Claude Code's non-interactive print mode, JSON output, `acceptEdits` permission mode, and disabled session persistence. It checks `claude --version` and `claude auth status` before running. Install and authenticate Claude Code separately. This adapter was not live-tested here because no `claude` executable was installed; confirm these flags against your installed Claude Code release before relying on it.

Local CLI adapters give the agent write access inside the selected project through the provider's permissions. The task prompt prohibits credential access and consequential actions, but prompt instructions are not a hard read restriction for secret files inside the project. Do not keep secrets in a coding project while an agent is running. Codex `workspace-write` confines writes to the selected workspace; Claude's edit permission is not an operating-system sandbox.

## OpenAI-compatible adapter

PRO DEV includes a standard-library HTTP adapter for chat-completions compatible endpoints. It is an available integration path, not proof that an account or provider is connected. No provider request is made until `task execute` is explicitly run.

Set these variables in the local shell before execution:

| Variable | Required | Purpose |
|---|---:|---|
| `OPENAI_API_KEY` | yes | Bearer credential, read only from the environment |
| `PRODEV_MODEL` | yes | Model identifier accepted by the endpoint |
| `PRODEV_OPENAI_ENDPOINT` | no | Full chat-completions endpoint; defaults to the OpenAI endpoint |
| `PRODEV_PROVIDER_TIMEOUT` | no | Request timeout in seconds; defaults to 45 |

The adapter requires HTTPS, except for `localhost` test endpoints. It never writes credentials to project state or error output. It limits response bodies to 2 MB and validates the expected response shape. Check your provider's terms and endpoint before sending task text or project instructions to it.

Keep the key in your local environment or a secret manager. Do not put it in source files, task descriptions, screenshots, or chat messages.

## Execute one task

1. Inspect locally with `python -m prodev_engine inspect --task "payment API"`.
2. Create and assign a task, then mark it `in_progress`.
3. Check providers with `python -m prodev_engine providers`, then run `python -m prodev_engine task execute T-0001 --provider codex` (or `claude-code`). `--provider auto` selects the first authenticated coding CLI, then a configured OpenAI-compatible endpoint.
4. A coding CLI can edit project files. PRO DEV records the CLI exit code and changed paths. The OpenAI-compatible HTTP adapter returns text only and does not edit files.
5. Inspect the diff and provider output. Record implementation evidence only after confirming the actual changes. Run relevant checks, verify the task, and request human approval separately.

HTTP timeouts are enforced by the HTTP client; its in-flight request cannot be reliably cancelled. Local CLI adapters enforce process timeouts, terminate the provider process when cancelled, and compare project files before and after execution. Codex was live-tested in a disposable project in this environment. Claude Code was unavailable and has not been live-tested.

## Provider extension contract

Implement `AgentProvider` from `prodev_engine.providers.base`. An adapter receives an `AgentTaskInput`, a cancellation event, and returns `AgentResult` or raises a safe `ProviderError`. Register it through `ProviderRegistry`. Provider calls are execution records only; task completion still requires separate implementation, verification and approval.
