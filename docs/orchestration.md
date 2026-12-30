# Orchestration Protocol

## Local engine lifecycle

Initialize a project with `python -m prodev_engine init`, then create tasks with `task add`. The engine selects a specialist from installed skill metadata and task keywords; pass `--specialist` to override. Add dependencies with one or more `--depends T-0001` options.

The supported transitions are:

```text
pending → assigned → in_progress → implemented → verified → awaiting_approval → complete
                                                       ↘ failed → in_progress (reopen with reason)
awaiting_approval → in_progress (changes requested)
```

`assign` stores a handoff record and keeps `execution_claimed` false. `implement` records an execution summary and evidence. `verify` needs evidence and records a pass or fail. `approve --by NAME` is the explicit human checkpoint that allows completion. Dependencies must be complete before a dependent task can start. All state and event history are kept in `.pro-dev/progress.json`.

The engine records assignments separately from provider execution. An explicit `task execute` can run Codex or Claude Code in the selected project, or call the configured OpenAI-compatible text endpoint. Local CLI results include detected changed paths and exit status, but do not prove that tests passed and do not mark the task implemented. Review the diff, run verification, and record evidence before approval. See [provider setup](providers.md), [architecture](architecture.md), and [getting started](getting-started.md) for limits and commands.

## Role selection

Select roles based on the work:
- Product Architect: unclear problem, users, scope, or acceptance criteria.
- Software Architect: system boundaries, technology, data, API, or integration decisions.
- UI/UX Designer: user journeys, interaction, accessibility, or visual consistency.
- Frontend Engineer: client-side behaviour and presentation.
- Backend Engineer: APIs, business rules, auth, and server behaviour.
- Database Engineer: persistence, schema, migration, and query design.
- Security Engineer: trust boundaries, secrets, permissions, sensitive data, and attack surface.
- QA Engineer: test strategy, reproduction, regression, and evidence.
- Code Reviewer: independent inspection of changed code.
- DevOps Engineer: build, CI, configuration, deployment, monitoring, and rollback.

## Handoff record

For each stage, record:
- task ID and objective;
- owner role;
- input artefacts;
- assumptions and constraints;
- decisions made;
- output artefacts;
- unresolved questions;
- verification evidence;
- next owner and dependency.

## Execution honesty

A role can be performed by the primary assistant using the role guide. Do not represent this as a separate agent process. If native subagents are used, name the actual roles launched and summarise their outputs.
