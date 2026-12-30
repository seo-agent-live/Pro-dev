# PRO DEV Roadmap

## v0.1 — Engineering foundation
- [x] Shared operating contract.
- [x] Ten specialist role guides.
- [x] Portable command playbooks.
- [x] Planning, development, QA, and readiness workflows.
- [x] Reusable templates.
- [x] Repository validation for adapter parity, metadata, inventories, workflows, and links.
- [x] Safe local installer with preview, runtime selection, and collision protection.
- [x] Unit tests for validation regressions and installer safety.

## v0.2 — Local orchestration foundation
- [x] Discover specialists from installed skill guides.
- [x] Propose task ownership, create handoffs, and separate assignment from execution.
- [x] Track task dependencies, lifecycle status, evidence, verification, approvals, and event history.
- [x] Provide a provider-neutral command-line interface and persistent local project state.
- [x] Add orchestration tests for selection, dependencies, invalid transitions, failures, and approval.

## v0.3 — Provider and project intelligence foundation
- [x] Define a provider-neutral input, result, error, and registry contract.
- [x] Add opt-in OpenAI-compatible chat-completions HTTP execution with no automatic file writes.
- [x] Record provider execution outcomes without automatically marking tasks implemented or complete.
- [x] Add read-only project inventory, language and manifest detection, task-path ranking, and secret-aware context filtering.
- [x] Add mock-based provider, execution, and intelligence tests.
- [x] Run the Python validator and full unittest suite with Python 3.13.17 (37 tests passed after state-safety regressions).
- [x] Validate specialist guide paths from stored task state before execution context reads.
- [x] Prevent stale orchestration stores from overwriting newer state with cross-process locking and conflict detection.
- [ ] Verify a real provider call and inspect redaction against representative repositories.
- [ ] Validate installation and skill discovery in real Codex and Claude Code projects.

## v0.4 — Runtime integration
- [ ] Verify Codex skill discovery against the supported client release.
- [ ] Verify Claude Code skill and agent discovery against the supported client release.
- [ ] Add update and uninstall support with preview and collision handling.
- [ ] Add a sample project walkthrough.
- [ ] Add CI compatibility matrix.

## v0.5 — Evaluation and reliability
- [ ] Add scenario-based evaluations for planning, code review, and QA.
- [ ] Add machine-readable task and quality-gate schemas.
- [ ] Measure false completion claims and missed requirements.
- [ ] Add configurable project policy profiles.

## Future — Controlled AI application builder
- [ ] Codex and Claude Code process/runtime adapters.
- [ ] Sandboxed execution and audit logs.
- [ ] Provider-backed specialist execution and iterative implementation.
- [ ] Optional deployment integrations.

Roadmap items are proposals, not implemented capabilities.
