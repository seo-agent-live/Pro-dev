"""Command-line entry point for the local PRO DEV orchestration engine."""
import argparse
from pathlib import Path
import sys

from . import __version__
from .engine import EngineError, ProjectStore
from .execution import AgentExecutionService
from .intelligence import ProjectIntelligence
from .providers import (AgentProvider, ClaudeCodeProvider, CodexCLIProvider, OpenAICompatibleProvider,
                        ProviderError, ProviderRegistry, ProviderStatus)
from .registry import SpecialistRegistry


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(prog="prodev", description="Track specialist work with evidence and explicit approval.")
    cli.add_argument("--project", type=Path, default=Path.cwd(), help="Project root (default: current directory)")
    cli.add_argument("--version", action="version", version=f"PRO DEV {__version__}")
    sub = cli.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Initialize local orchestration state")
    init.add_argument("--name", default=None, help="Project name (default: project folder name)")
    sub.add_parser("specialists", help="List discovered specialist skills")
    sub.add_parser("providers", help="Check local provider installation and authentication status")
    inspect = sub.add_parser("inspect", help="Read a safe project inventory without contacting a provider")
    inspect.add_argument("--task", default="", help="Rank relevant file paths for this task")
    sub.add_parser("status", help="Show task progress, dependencies, and ready work")
    task = sub.add_parser("task", help="Manage tasks")
    actions = task.add_subparsers(dest="action", required=True)
    add = actions.add_parser("add", help="Create a task and propose a specialist")
    add.add_argument("--title", required=True)
    add.add_argument("--description", default="")
    add.add_argument("--specialist", help="Override automatic specialist selection")
    add.add_argument("--depends", action="append", default=[], metavar="TASK_ID")
    for action, help_text in (("assign", "Record specialist assignment (does not execute work)"),
                              ("start", "Mark assigned work as started"),
                              ("request-approval", "Request approval after successful verification")):
        command = actions.add_parser(action, help=help_text)
        command.add_argument("task_id")
    implementation = actions.add_parser("implement", help="Record actual implementation and evidence")
    implementation.add_argument("task_id")
    implementation.add_argument("--summary", required=True)
    implementation.add_argument("--evidence", action="append", required=True)
    execute = actions.add_parser("execute", help="Run an in-progress task through a configured provider")
    execute.add_argument("task_id")
    execute.add_argument("--provider", choices=("auto", "codex", "claude-code", "openai-compatible"),
                         default="auto", help="Provider to execute (default: first authenticated local provider)")
    verify = actions.add_parser("verify", help="Record verification evidence")
    verify.add_argument("task_id")
    outcome = verify.add_mutually_exclusive_group(required=True)
    outcome.add_argument("--passed", action="store_true")
    outcome.add_argument("--failed", action="store_true")
    verify.add_argument("--evidence", action="append", required=True)
    verify.add_argument("--notes", default="")
    approve = actions.add_parser("approve", help="Approve verified work and mark it complete")
    approve.add_argument("task_id")
    approve.add_argument("--by", required=True, dest="approver")
    approve.add_argument("--note", default="")
    reject = actions.add_parser("reject", help="Return work for changes")
    reject.add_argument("task_id")
    reject.add_argument("--by", required=True, dest="reviewer")
    reject.add_argument("--reason", required=True)
    reopen = actions.add_parser("reopen", help="Return a failed task to implementation with a reason")
    reopen.add_argument("task_id")
    reopen.add_argument("--reason", required=True)
    return cli


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "inspect":
            snapshot = ProjectIntelligence.inspect(args.project, args.task)
            print(f"Project: {snapshot.root}")
            print(f"Files inventoried: {len(snapshot.files)}" + (" (truncated)" if snapshot.truncated else ""))
            print("Languages: " + (", ".join(f"{name}={count}" for name, count in snapshot.languages.items()) or "none detected"))
            print("Dependency manifests: " + (", ".join(snapshot.dependency_manifests) or "none detected"))
            print("Relevant paths: " + (", ".join(snapshot.relevant_files) or "none detected"))
            print("Instruction files: " + (", ".join(snapshot.instructions) or "none found"))
            print("Secrets and generated directories are excluded; instruction values matching secret patterns are redacted.")
            return 0
        if args.command == "providers":
            statuses = [_cli_status(CodexCLIProvider()), _cli_status(ClaudeCodeProvider()), _openai_status()]
            for status in statuses:
                label = "ready" if status.ready else "unavailable"
                suffix = f" ({status.version})" if status.version else ""
                print(f"{status.name}: {label}{suffix} - {status.message}")
            return 0
        registry = SpecialistRegistry.discover(args.project)
        if args.command == "specialists":
            for name in registry.names():
                specialist = registry.get(name)
                print(f"{name}: {specialist.description} [{specialist.skill_path}]")
            return 0
        if args.command == "init":
            name = args.name or args.project.resolve().name
            store = ProjectStore.initialize(args.project, registry, name)
            print(f"Initialized {name} at {store.state_path}")
            return 0
        store = ProjectStore(args.project, registry)
        if args.command == "status":
            report = store.status_report()
            print(f"{report['project']} — {len(report['tasks'])} task(s)")
            print("Counts: " + ", ".join(f"{key}={value}" for key, value in report["counts"].items() if value))
            print("Ready: " + (", ".join(report["ready"]) or "none"))
            for task in report["tasks"]:
                deps = ", ".join(task["dependencies"]) or "none"
                runs = ", ".join(run["status"] for run in task.get("executions", [])) or "none"
                print(f"{task['id']} [{task['status']}] {task['title']} — {task['specialist']} "
                      f"(depends: {deps}; provider runs: {runs})")
            return 0
        action = args.action
        if action == "add":
            task = store.add_task(args.title, args.description, args.specialist, args.depends)
            print(f"Created {task['id']} for {task['specialist']} ({task['skill_path']}); status=pending")
            print("This is a task assignment recommendation; no specialist execution has occurred.")
        elif action == "assign":
            task = store.assign(args.task_id)
            print(f"Assigned {task['id']} to {task['specialist']}; status=assigned")
        elif action == "start":
            store.start(args.task_id)
            print(f"Started {args.task_id}; status=in_progress")
        elif action == "implement":
            store.implement(args.task_id, args.summary, args.evidence)
            print(f"Recorded implementation for {args.task_id}; status=implemented")
        elif action == "execute":
            provider = _select_provider(args.provider)
            providers = ProviderRegistry()
            providers.register(provider)
            provider = providers.get(provider.name)
            result = AgentExecutionService().execute(store, args.task_id, provider)
            print(f"Provider: {result.provider} (exit {result.exit_code})")
            print(result.content)
            print("Changed files: " + (", ".join(result.changed_files) or "none detected"))
            print("Provider execution recorded. Review changes, run verification, and explicitly record implementation before approval.")
        elif action == "verify":
            passed = bool(args.passed)
            store.verify(args.task_id, passed, args.evidence, args.notes)
            print(f"Verification for {args.task_id}: {'passed' if passed else 'failed'}")
        elif action == "request-approval":
            store.request_approval(args.task_id)
            print(f"{args.task_id} is awaiting human approval")
        elif action == "approve":
            store.approve(args.task_id, args.approver, args.note)
            print(f"Approved {args.task_id}; status=complete")
        elif action == "reject":
            store.reject(args.task_id, args.reviewer, args.reason)
            print(f"Returned {args.task_id} to in_progress with requested changes")
        elif action == "reopen":
            store.reopen(args.task_id, args.reason)
            print(f"Reopened {args.task_id} for implementation")
        return 0
    except (EngineError, ProviderError, ValueError, OSError) as exc:
        print(f"PRO DEV: {exc}", file=sys.stderr)
        return 2


def _cli_status(provider) -> ProviderStatus:
    return provider.status()


def _openai_status() -> ProviderStatus:
    try:
        provider = OpenAICompatibleProvider.from_environment()
    except ProviderError as exc:
        return ProviderStatus("openai-compatible", True, False, message=str(exc))
    return ProviderStatus(provider.name, True, True, message="HTTP provider is configured")


def _select_provider(name: str) -> AgentProvider:
    providers = {"codex": CodexCLIProvider(), "claude-code": ClaudeCodeProvider()}
    if name == "openai-compatible":
        return OpenAICompatibleProvider.from_environment()
    if name in providers:
        return providers[name]
    for provider in providers.values():
        if provider.status().ready:
            return provider
    try:
        return OpenAICompatibleProvider.from_environment()
    except ProviderError as exc:
        raise ProviderError("No authenticated coding CLI or configured OpenAI-compatible provider is available; run 'prodev providers' for details") from exc


if __name__ == "__main__":
    raise SystemExit(main())
