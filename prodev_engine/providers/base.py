"""Provider-neutral input and result contracts."""
from dataclasses import dataclass
from threading import Event
from typing import Protocol


class ProviderError(Exception):
    """Safe, user-facing provider or response error without credential details."""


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


@dataclass(frozen=True)
class AgentResult:
    content: str
    provider: str
    request_id: str | None = None


class AgentProvider(Protocol):
    """An adapter executes one task and returns text; it never edits files itself."""

    @property
    def name(self) -> str: ...

    def execute(self, task: AgentTaskInput, cancel: Event) -> AgentResult: ...
