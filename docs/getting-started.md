# Getting Started

## Requirements

- A coding assistant that can read and edit repository files.
- Python 3.10+ for the included validator and tests.
- No third-party Python packages are required.
- Git is recommended for change tracking.

## First session

1. To install into an application repository, preview the change from a PRO DEV checkout with `python scripts/install.py --target PATH_TO_PROJECT --runtime codex --dry-run`. Replace `codex` with `claude` or `both` if needed, inspect the listed paths, then rerun without `--dry-run`. Existing files are preserved by default; `--force` replaces collisions.
2. In that project, run `python -m prodev_engine specialists`, then `python -m prodev_engine init --name "My application"`.
3. Create a task with `python -m prodev_engine task add --title "Plan the first release" --description "Define requirements and acceptance criteria"`.
4. Open the application repository in your coding assistant and ask it to read `AGENTS.md`.
5. Ask it to follow `commands/plan.md`, then review the requirements and architecture.
6. Use `task assign`, `task start`, and `task implement` to track the work. Assignment does not run an agent; record the actual implementation and evidence after the work happens.
7. Run relevant tests and record them with `task verify`. A successful verification still needs `task request-approval` and `task approve --by NAME` before the task becomes complete.
8. Run `python -m prodev_engine status` to see the task states and ready work.

## Do not start with all specialists

Use only the roles relevant to the current task. For a small UI copy change, a product architect, database engineer, and DevOps engineer are usually unnecessary.

## Verify client discovery

The presence of a skill or agent file does not prove the client loaded it. Check the client's own skill/agent listing or ask it to identify the exact instruction file it loaded. Record the client version during integration testing.
