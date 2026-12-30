"""Provider-neutral input and result contracts."""
from dataclasses import dataclass
from threading import Event
from typing import Protocol


class ProviderError(Exception):
    """Safe, user-facing provider or response error without credential details."""

    def __init__(self, message: str, *, changed_files: tuple[str, ...] = (), exit_code: int | None = None):
        super().__init__(message)
        self.changed_files = changed_files
        self.exit_code = exit_code


class ProviderCancelled(ProviderError):
    """Execution was cancelled before completion."""


@dataclass(frozen=True)
class AgentTaskInput:
    task_id: str
    project_name: str
    specialist: str
    specialist_instructions: str
    title: str
    description: str
    dependencies: tuple[str, ...] = ()
    project_context: str = ""
    project_root: str = ""


@dataclass(frozen=True)
class AgentResult:
    content: str
    provider: str
    request_id: str | None = None
    changed_files: tuple[str, ...] = ()
    exit_code: int | None = None


class AgentProvider(Protocol):
    """An adapter executes one task; local coding CLIs may edit the selected project."""

    @property
    def name(self) -> str: ...

    def execute(self, task: AgentTaskInput, cancel: Event) -> AgentResult: ...
