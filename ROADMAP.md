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
- [x] Run the Python validator and full unittest suite with Python 3.13.17 (47 tests passed after CLI execution coverage).
- [x] Validate specialist guide paths from stored task state before execution context reads.
- [x] Prevent stale orchestration stores from overwriting newer state with cross-process locking and conflict detection.
- [x] Add a Codex CLI adapter with authentication checks, workspace-scoped execution, timeout/cancellation handling, and file-change evidence.
- [x] Verify one real Codex coding task in a disposable project; no PRO DEV files were used as the test target.
- [ ] Verify a live Claude Code execution and inspect redaction against representative repositories.
- [ ] Validate installation and skill discovery in real Codex and Claude Code projects.

## v0.4 — Runtime integration
- [x] Add opt-in Codex CLI execution through the provider contract.
- [x] Add Claude Code CLI adapter and explicit unavailable-provider reporting.
- [ ] Verify Codex skill discovery against the supported client release.
- [ ] Verify Claude Code skill and agent discovery against the supported client release.
- [ ] Verify Claude Code CLI flags and live execution against an installed supported release.
- [ ] Add update and uninstall support with preview and collision handling.
- [ ] Add a sample project walkthrough.
- [ ] Add CI compatibility matrix.

## v0.5 — Evaluation and reliability
- [ ] Add scenario-based evaluations for planning, code review, and QA.
- [ ] Add machine-readable task and quality-gate schemas.
- [ ] Measure false completion claims and missed requirements.
- [ ] Add configurable project policy profiles.

## Future — Controlled AI application builder
- [ ] Automated sequential workflows across specialist tasks with dependency-aware handoffs.
- [ ] Stronger OS-level read isolation for secret files and durable execution logs.
- [ ] Retry and resume support for interrupted local CLI sessions.
- [ ] Optional deployment integrations.

Roadmap items are proposals, not implemented capabilities.
