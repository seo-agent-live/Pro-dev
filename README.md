# PRO DEV

**A structured, quality-first AI software engineering framework.**

PRO DEV helps AI coding assistants work through software projects with clearer roles, repeatable workflows, explicit quality gates, and evidence-based reporting.

> Status: local provider execution foundation — 0.3.0-pre. Authenticated Codex CLI tasks can make project-file changes; Claude Code has an adapter that requires a local CLI install. The OpenAI-compatible HTTP adapter returns text only. Every provider call is opt-in, and results still require separate implementation, verification, and approval steps.

## Why PRO DEV?

AI coding tools can generate code quickly, but reliable software requires more than code generation. PRO DEV provides a repeatable engineering process:

1. Understand the problem and define requirements.
2. Design an appropriately simple architecture.
3. Plan the user experience and implementation.
4. Build in small, reviewable increments.
5. Test and inspect the result.
6. Review security and operational readiness.
7. Report what is done, what was tested, and what remains.

## Core principles

- **Evidence over confidence:** never report a test as passed unless it was actually run.
- **Small, reviewable changes:** prefer incremental implementation over large speculative rewrites.
- **Human approval for consequential actions:** do not deploy, publish, delete, overwrite, or expose secrets without explicit approval.
- **Platform-aware, not platform-locked:** reusable engineering guidance lives separately from coding-agent adapters.
- **No theatre:** a role file is guidance, not proof that an independent agent executed.

## Repository map

```text
.
├── AGENTS.md
├── README.md
├── LICENSE
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── SECURITY.md
├── CHANGELOG.md
├── ROADMAP.md
├── .agents/skills/                 # Codex-compatible project skills
├── .claude/agents/                 # Claude Code specialist definitions
├── .claude/skills/                 # Claude Code skills
├── commands/                       # Portable command playbooks
├── workflows/                      # End-to-end engineering workflows
├── templates/                      # Reusable engineering artefacts
├── docs/                           # Product and architecture documentation
├── scripts/                        # Local validation utilities
├── prodev_engine/                  # Provider-neutral local orchestration engine and CLI
├── tests/                          # Framework tests
└── .github/workflows/              # CI
```

## Quick start

### 1. Install into a project

From this repository, preview the files for a project, then install only the adapter you use:

```bash
python scripts/install.py --target ../my-app --runtime codex --dry-run
python scripts/install.py --target ../my-app --runtime codex
```

Choose `--runtime claude` or `--runtime both` when appropriate. The installer refuses to replace existing files. Review a dry run before using `--force` to replace collisions. You can also open this repository directly with your coding assistant without installing it elsewhere.

### 2. Start with the project instructions

Read `AGENTS.md`, then use the playbook in `commands/plan.md` to turn an idea into a requirements brief.

### 3. Select relevant specialist guidance

In Codex, invoke a relevant repository skill with `$product-architect`, `$frontend-engineer`, or another name under `.agents/skills/`. In Claude Code, invoke a skill with `/product-architect` or another name under `.claude/skills/`. Choose only the roles needed for the task. Client discovery has not yet been verified in a live session.

### 4. Follow the workflow

Use `workflows/application-development/WORKFLOW.md` for implementation and `workflows/quality-assurance/WORKFLOW.md` before reporting completion.

### Run the orchestration engine

The engine records work in `.pro-dev/progress.json` under the target project. From the PRO DEV repository or an installed project:

```bash
python -m prodev_engine specialists
python -m prodev_engine providers
python -m prodev_engine inspect --task "API endpoint"
python -m prodev_engine init --name "My application"
python -m prodev_engine task add --title "Define the API" --description "Specify endpoint contracts"
python -m prodev_engine task assign T-0001
python -m prodev_engine task start T-0001
python -m prodev_engine task execute T-0001 --provider codex
python -m prodev_engine task implement T-0001 --summary "Documented the contract" --evidence docs/api.md
python -m prodev_engine task verify T-0001 --passed --evidence "API contract reviewed"
python -m prodev_engine task request-approval T-0001
python -m prodev_engine task approve T-0001 --by "Project owner"
python -m prodev_engine status
```

Task creation proposes a specialist and records a handoff; it does not claim the specialist ran. `inspect` reads a local snapshot without provider access. `providers` checks CLI installation/authentication and OpenAI-compatible configuration. `task execute` can invoke Codex or Claude Code to edit files in a clean project, or call an OpenAI-compatible endpoint for text output. Local CLI execution records its exit code and detected changed paths; it does not mark a task implemented. Review the diff, run verification, record evidence, and request approval separately. Failed verification can be reopened with a reason; approval rejection returns work for changes. Tasks that depend on unfinished tasks cannot start. See [provider setup](docs/providers.md). Use `python -m prodev_engine --help` and `python -m prodev_engine task --help` for commands.

## Available capabilities

| Capability | Location | Purpose |
|---|---|---|
| Project-wide operating rules | `AGENTS.md` | Shared instructions for coding agents |
| Specialist skills | `.agents/skills/` | Product, architecture, design, engineering, QA and operations guidance |
| Claude Code agents | `.claude/agents/` | Specialist agent definitions for Claude Code |
| Portable playbooks | `commands/` | Task procedures for plan, architect, design, build, review, test, security, deploy and status; ask the assistant to follow the relevant file |
| Workflows | `workflows/` | Repeatable multi-stage processes |
| Templates | `templates/` | PRD, architecture, test plan and decision record templates |
| Installer | `scripts/install.py` | Previews and installs selected runtime files without replacing existing files by default |
| Validation | `scripts/validate.py` | Checks adapter parity, required content, metadata, inventories and internal links |
| Orchestration | `prodev_engine/` | Local specialist discovery, task/dependency lifecycle, evidence, history and approval CLI |
| Project intelligence | `prodev_engine/intelligence.py` | Read-only file inventory, language/manifest detection, instruction loading and secret-path exclusion |
| Provider adapters | `prodev_engine/providers/` | OpenAI-compatible HTTP, Codex CLI, and Claude Code CLI adapters |

## Validation

Requires Python 3.10+ and no third-party packages.

```bash
python scripts/validate.py
python -m unittest discover -s tests -v
```

The validator checks required files, exact specialist and workflow inventories, skill frontmatter and parity between the Codex and Claude skill copies, Claude agent metadata and guide references, playbook presence, and local Markdown links. The unit tests also cover adapter drift, installer safety, registry selection, task dependencies, lifecycle transitions, verification evidence, approval, and invalid state. These checks do **not** prove that an AI agent integration is functioning or that a target application is secure.

## Release status

The current candidate is **0.3.0-pre**, a foundation release. The draft scope and known limitations are recorded in [release notes](docs/release-notes/0.3.0-pre.md). No public release has been published from this working copy.

## Compatibility

The reusable core is Markdown-first. Codex and Claude Code conventions are provided as separate adapters. Compatibility should be verified against the exact installed client version; do not assume that a file being present means the client has loaded it.

## Safety and permissions

PRO DEV must not:
- commit secrets or private credentials;
- run destructive commands without explaining their impact and obtaining approval;
- push to a remote repository or publish a release without explicit approval;
- deploy to a real service without explicit approval;
- claim security certification or production readiness without appropriate evidence.

See [Security](SECURITY.md), [Architecture](docs/architecture.md), and [the roadmap](ROADMAP.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Contributions should include tests or a clear explanation of why tests are not applicable.

## License

MIT. See [LICENSE](LICENSE).
