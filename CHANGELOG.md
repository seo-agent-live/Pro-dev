# Changelog

All notable changes to PRO DEV are documented here.

## [0.1.0-pre] — 2026-12-29

- Established the platform-independent operating contract.
- Added ten specialist skill guides and Claude Code agent definitions.
- Added command playbooks, lifecycle workflows, and reusable templates.
- Added a dependency-free repository validator and unit tests.
- Added project governance and contribution documentation.

## [Unreleased] — 2026-12-30

- Added a previewable installer for Codex, Claude Code, or both, with collision refusal by default.
- Expanded validation to check specialist inventories, skill adapter parity, agent references, playbooks, workflows, and required templates.
- Added tests for installer preview, safe collision handling, selected-runtime installation, adapter drift, and missing playbooks.
- Clarified skill invocation and the distinction between portable playbooks and native client skills.
- Added a Python standard-library orchestration package and CLI for skill-backed specialist discovery, task handoffs, dependencies, execution/verification evidence, approvals, and status history.
- Added orchestration tests and documented the engine's provider-neutral, non-executing boundary.
- Added an OpenAI-compatible provider contract and opt-in HTTP adapter with environment credentials, response limits, timeout handling, cancellation checks, safe errors, and execution records.
- Added read-only project inventory for languages, dependency manifests, instruction files, relevant paths, secret-like filenames, and common secret values.
- Added provider and project intelligence tests; live provider connectivity remains unverified.
- Fixed validator workflow-name extraction and corrected the dependency readiness test expectations; the full suite and validator now pass under Python 3.13.17.
- Added validation that a task's stored specialist path matches its registry entry, preventing tampered project state from reading files outside the repository into provider context.
- Added regression checks for invalid provider results and interrupted executions; the PRO DEV suite now contains 33 tests.
- Built a separate Daymark mobile-first web app exercise with local storage, responsive navigation, input validation, and four Node tests; native-device and interactive browser checks remain unavailable in this environment.

This is a pre-release foundation. Client integration and real-world usability still require verification.

### Release preparation

- Corrected root ignore rules so source files remain trackable while caches, local secrets, and generated outputs are excluded.
- Limited GitHub Actions permissions to read-only repository contents.
- Added draft 0.3.0-pre release notes with verified scope and limitations.
