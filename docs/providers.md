# Provider and execution setup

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
3. Run `python -m prodev_engine task execute T-0001`.
4. Review the returned content. The engine records provider, outcome, request ID and a short result excerpt; it does not apply code or mark the task implemented.
5. After changes are actually made, record implementation evidence, run the relevant checks, verify the task, and request human approval.

Timeouts are enforced by the HTTP client. The adapter checks cancellation before and after the request; an in-flight urllib request cannot be reliably cancelled through this interface. Ctrl+C records an interrupted execution where Python can deliver the interrupt. Codex and Claude Code process adapters are not included or verified.

## Provider extension contract

Implement `AgentProvider` from `prodev_engine.providers.base`. An adapter receives an `AgentTaskInput`, a cancellation event, and returns `AgentResult` or raises a safe `ProviderError`. Register it through `ProviderRegistry`. Provider calls are execution records only; task completion still requires separate implementation, verification and approval.
