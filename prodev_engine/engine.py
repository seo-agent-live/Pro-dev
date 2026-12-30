"""A provider-neutral, local-first task lifecycle and approval engine."""
from datetime import datetime, timezone
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Iterator
from uuid import uuid4

from .registry import SpecialistRegistry

SCHEMA_VERSION = 1
STATUSES = {"pending", "assigned", "in_progress", "implemented", "verified", "awaiting_approval", "complete", "failed"}


class EngineError(Exception):
    """A user-correctable project or task lifecycle error."""


@contextmanager
def _state_file_lock(path: Path) -> Iterator[None]:
    """Serialize state replacements across processes on Windows and POSIX."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ProjectStore:
    """JSON-backed state store. Use one writer process per project at a time."""

    def __init__(self, project_root: Path, registry: SpecialistRegistry):
        self.project_root = project_root.resolve()
        self.state_path = self.project_root / ".pro-dev" / "progress.json"
        self._lock_path = self.state_path.with_name("progress.lock")
        self.registry = registry
        try:
            raw_state = self.state_path.read_bytes()
            self.state = json.loads(raw_state.decode("utf-8"))
            self._loaded_digest = hashlib.sha256(raw_state).digest()
        except FileNotFoundError as exc:
            raise EngineError("PRO DEV is not initialized here. Run the 'init' command first.") from exc
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise EngineError(f"Cannot read project state: {exc}") from exc
        if not isinstance(self.state, dict):
            raise EngineError("Invalid PRO DEV state file: expected a JSON object")
        if self.state.get("schema_version") != SCHEMA_VERSION:
            raise EngineError("Unsupported or invalid PRO DEV state file")
        if (not isinstance(self.state.get("project"), dict)
                or not isinstance(self.state["project"].get("name"), str)
                or not isinstance(self.state.get("tasks"), list)
                or not isinstance(self.state.get("history"), list)):
            raise EngineError("Invalid PRO DEV state file: required project, tasks, or history data is missing")
        task_ids = set()
        for task in self.state["tasks"]:
            if not isinstance(task, dict) or task.get("status") not in STATUSES or not isinstance(task.get("id"), str):
                raise EngineError("Invalid PRO DEV state file: task record has invalid fields or status")
            if task["id"] in task_ids:
                raise EngineError(f"Invalid PRO DEV state file: duplicate task ID {task['id']}")
            task_ids.add(task["id"])
        for task in self.state["tasks"]:
            dependencies = task.get("dependencies")
            if (not isinstance(dependencies, list)
                    or any(not isinstance(dep, str) or dep not in task_ids for dep in dependencies)
                    or len(dependencies) != len(set(dependencies))
                    or task["id"] in dependencies):
                raise EngineError(f"Invalid PRO DEV state file: invalid dependencies for {task['id']}")
            specialist_name = task.get("specialist", "")
            if not isinstance(specialist_name, str):
                raise EngineError(f"Invalid PRO DEV state file: invalid specialist for {task['id']}")
            try:
                specialist = self.registry.get(specialist_name)
            except ValueError as exc:
                raise EngineError(f"Invalid PRO DEV state file: {exc}") from exc
            if task.get("skill_path") != specialist.skill_path:
                raise EngineError(
                    f"Invalid PRO DEV state file: skill path does not match specialist {specialist.name}"
                )
            task.setdefault("executions", [])

    @classmethod
    def initialize(cls, project_root: Path, registry: SpecialistRegistry, name: str) -> "ProjectStore":
        root = project_root.resolve()
        state_path = root / ".pro-dev" / "progress.json"
        if state_path.exists():
            raise EngineError(f"Project state already exists: {state_path}")
        if not name.strip():
            raise EngineError("Project name must not be empty")
        root.mkdir(parents=True, exist_ok=True)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state = {"schema_version": SCHEMA_VERSION, "project": {"name": name.strip(), "root": str(root)},
                 "created_at": now(), "tasks": [], "history": []}
        cls._atomic_write(state_path, state)
        return cls(root, registry)

    @staticmethod
    def _atomic_write(path: Path, value: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                             prefix=".progress-", suffix=".tmp", delete=False) as handle:
                temp_name = handle.name
                json.dump(value, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, path)
        finally:
            if temp_name and os.path.exists(temp_name):
                os.unlink(temp_name)

    def _save(self) -> None:
        with _state_file_lock(self._lock_path):
            try:
                current_digest = hashlib.sha256(self.state_path.read_bytes()).digest()
            except OSError as exc:
                raise EngineError("Project state changed or became unavailable; reload before saving") from exc
            if current_digest != self._loaded_digest:
                raise EngineError("Project state changed in another process; reload before saving to avoid overwriting work")
            self._atomic_write(self.state_path, self.state)
            self._loaded_digest = hashlib.sha256(self.state_path.read_bytes()).digest()

    def _task(self, task_id: str) -> dict[str, Any]:
        for task in self.state["tasks"]:
            if task["id"] == task_id:
                return task
        raise EngineError(f"Unknown task: {task_id}")

    def _event(self, event: str, task_id: str | None = None, **details: Any) -> None:
        self.state["history"].append({"at": now(), "event": event, "task_id": task_id, **details})

    def _transition(self, task: dict[str, Any], expected: str, target: str, event: str, **details: Any) -> None:
        if task["status"] != expected:
            raise EngineError(f"Task {task['id']} must be {expected}; current status is {task['status']}")
        task["status"] = target
        task["updated_at"] = now()
        self._event(event, task["id"], **details)
        self._save()

    def add_task(self, title: str, description: str = "", specialist: str | None = None,
                 dependencies: list[str] | None = None) -> dict[str, Any]:
        title = title.strip()
        if not title:
            raise EngineError("Task title must not be empty")
        dependencies = list(dict.fromkeys(dependencies or []))
        existing = {task["id"]: task for task in self.state["tasks"]}
        for dependency in dependencies:
            if dependency not in existing:
                raise EngineError(f"Unknown dependency: {dependency}")
        selected = self.registry.get(specialist) if specialist else self.registry.select(f"{title}\n{description}")
        task_id = f"T-{len(self.state['tasks']) + 1:04d}"
        stamp = now()
        task = {"id": task_id, "title": title, "description": description.strip(),
                "specialist": selected.name, "skill_path": selected.skill_path,
                "dependencies": dependencies, "status": "pending", "created_at": stamp,
                "updated_at": stamp, "implementation": None, "verification": None,
                "approval": None, "handoffs": [], "executions": []}
        self.state["tasks"].append(task)
        self._event("task_created", task_id, specialist=selected.name)
        self._save()
        return task

    def assign(self, task_id: str) -> dict[str, Any]:
        task = self._task(task_id)
        self.registry.get(task["specialist"])
        if task["status"] != "pending":
            raise EngineError(f"Task {task_id} must be pending; current status is {task['status']}")
        task["status"] = "assigned"
        task["updated_at"] = now()
        task["handoffs"].append({"at": now(), "specialist": task["specialist"],
                                 "input": {"title": task["title"], "description": task["description"],
                                           "dependencies": task["dependencies"], "skill_path": task["skill_path"]},
                                 "execution_claimed": False})
        self._event("task_assigned", task["id"], specialist=task["specialist"])
        self._save()
        return task

    def start(self, task_id: str) -> dict[str, Any]:
        task = self._task(task_id)
        incomplete = [dep for dep in task["dependencies"] if self._task(dep)["status"] != "complete"]
        if incomplete:
            raise EngineError(f"Dependencies must be complete before start: {', '.join(incomplete)}")
        self._transition(task, "assigned", "in_progress", "task_started")
        return task

    def implement(self, task_id: str, summary: str, evidence: list[str]) -> dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "in_progress":
            raise EngineError(f"Task {task_id} must be in_progress; current status is {task['status']}")
        if not summary.strip() or not evidence or any(not item.strip() for item in evidence):
            raise EngineError("Implementation requires a summary and at least one evidence item")
        task["implementation"] = {"summary": summary.strip(), "evidence": evidence, "recorded_at": now()}
        self._transition(task, "in_progress", "implemented", "implementation_recorded")
        return task

    def verify(self, task_id: str, passed: bool, evidence: list[str], notes: str = "") -> dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "implemented":
            raise EngineError(f"Task {task_id} must be implemented before verification")
        if not evidence or any(not item.strip() for item in evidence):
            raise EngineError("Verification requires evidence (or a specific not-applicable reason)")
        task["verification"] = {"passed": bool(passed), "evidence": evidence,
                                "notes": notes.strip(), "recorded_at": now()}
        target = "verified" if passed else "failed"
        self._transition(task, "implemented", target, "verification_passed" if passed else "verification_failed")
        return task

    def request_approval(self, task_id: str) -> dict[str, Any]:
        task = self._task(task_id)
        self._transition(task, "verified", "awaiting_approval", "approval_requested")
        return task

    def approve(self, task_id: str, approver: str, note: str = "") -> dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "awaiting_approval":
            raise EngineError(f"Task {task_id} must be awaiting_approval; current status is {task['status']}")
        if not approver.strip():
            raise EngineError("Approver name must not be empty")
        task["approval"] = {"decision": "approved", "by": approver.strip(), "note": note.strip(), "recorded_at": now()}
        self._transition(task, "awaiting_approval", "complete", "approval_granted", approver=approver.strip())
        return task

    def reject(self, task_id: str, reviewer: str, reason: str) -> dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "awaiting_approval":
            raise EngineError(f"Task {task_id} is not awaiting approval")
        if not reviewer.strip() or not reason.strip():
            raise EngineError("A reviewer and rejection reason are required")
        task["approval"] = {"decision": "changes_requested", "by": reviewer.strip(),
                            "note": reason.strip(), "recorded_at": now()}
        task["status"] = "in_progress"
        task["updated_at"] = now()
        self._event("approval_rejected", task_id, reviewer=reviewer.strip(), reason=reason.strip())
        self._save()
        return task

    def reopen(self, task_id: str, reason: str) -> dict[str, Any]:
        task = self._task(task_id)
        if task["status"] != "failed":
            raise EngineError(f"Task {task_id} must be failed before it can be reopened")
        if not reason.strip():
            raise EngineError("A reason is required to reopen a failed task")
        task["status"] = "in_progress"
        task["updated_at"] = now()
        self._event("task_reopened", task_id, reason=reason.strip())
        self._save()
        return task

    def get_task(self, task_id: str) -> dict[str, Any]:
        return self._task(task_id)

    def begin_execution(self, task_id: str, provider: str) -> str:
        task = self._task(task_id)
        if task["status"] != "in_progress":
            raise EngineError(f"Task {task_id} must be in_progress before provider execution")
        execution_id = uuid4().hex
        task["executions"].append({"id": execution_id, "provider": provider,
                                   "status": "running", "started_at": now(), "finished_at": None,
                                   "summary": None, "error": None, "provider_request_id": None,
                                   "changed_files": [], "exit_code": None})
        task["updated_at"] = now()
        self._event("provider_execution_started", task_id, execution_id=execution_id, provider=provider)
        self._save()
        return execution_id

    def finish_execution(self, task_id: str, execution_id: str, status: str, *,
                         summary: str | None = None, error: str | None = None,
                         provider_request_id: str | None = None,
                         changed_files: tuple[str, ...] = (), exit_code: int | None = None) -> dict[str, Any]:
        if status not in {"completed", "failed", "cancelled"}:
            raise EngineError(f"Invalid provider execution outcome: {status}")
        task = self._task(task_id)
        execution = next((item for item in task["executions"] if item["id"] == execution_id), None)
        if execution is None or execution["status"] != "running":
            raise EngineError(f"Execution is missing or no longer running: {execution_id}")
        execution.update({"status": status, "finished_at": now(), "summary": summary,
                          "error": error, "provider_request_id": provider_request_id,
                          "changed_files": list(changed_files), "exit_code": exit_code})
        task["updated_at"] = now()
        self._event(f"provider_execution_{status}", task_id, execution_id=execution_id)
        self._save()
        return execution

    def ready_tasks(self) -> list[dict[str, Any]]:
        return [task for task in self.state["tasks"] if task["status"] in {"pending", "assigned"}
                and all(self._task(dep)["status"] == "complete" for dep in task["dependencies"])]

    def status_report(self) -> dict[str, Any]:
        counts = {status: 0 for status in sorted(STATUSES)}
        for task in self.state["tasks"]:
            counts[task["status"]] = counts.get(task["status"], 0) + 1
        return {"project": self.state["project"]["name"], "counts": counts,
                "ready": [task["id"] for task in self.ready_tasks()],
                "tasks": self.state["tasks"], "history": self.state["history"]}
