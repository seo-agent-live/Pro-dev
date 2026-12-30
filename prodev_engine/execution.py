"""Run a specialist through a provider while keeping task state and approval separate."""
from threading import Event

from .engine import EngineError, ProjectStore
from .intelligence import ProjectIntelligence
from .providers.base import AgentProvider, AgentResult, AgentTaskInput, ProviderCancelled, ProviderError


class AgentExecutionService:
    def execute(self, store: ProjectStore, task_id: str, provider: AgentProvider,
                cancel: Event | None = None) -> AgentResult:
        task = store.get_task(task_id)
        if task["status"] != "in_progress":
            raise EngineError(f"Task {task_id} must be in_progress before provider execution")
        guide_path = store.project_root / task["skill_path"]
        try:
            resolved_guide = guide_path.resolve(strict=True)
            resolved_guide.relative_to(store.project_root)
            if not resolved_guide.is_file():
                raise ValueError("not a regular file")
            guide = resolved_guide.read_text(encoding="utf-8")
        except (OSError, ValueError) as exc:
            raise EngineError("Specialist guide is missing or resolves outside the project") from exc
        snapshot = ProjectIntelligence.inspect(store.project_root, f"{task['title']} {task['description']}")
        agent_input = AgentTaskInput(task_id=task_id, project_name=store.state["project"]["name"],
                                     specialist=task["specialist"], specialist_instructions=guide,
                                     title=task["title"], description=task["description"],
                                     dependencies=tuple(task["dependencies"]),
                                     project_context=snapshot.to_context(),
                                     project_root=str(store.project_root))
        execution_id = store.begin_execution(task_id, provider.name)
        try:
            result = provider.execute(agent_input, cancel or Event())
            if not isinstance(result, AgentResult) or not isinstance(result.content, str) or not result.content.strip():
                raise ProviderError("Provider returned an invalid or empty task result")
        except KeyboardInterrupt:
            store.finish_execution(task_id, execution_id, "cancelled", error="Interrupted by user")
            raise
        except ProviderCancelled as exc:
            store.finish_execution(task_id, execution_id, "cancelled", error=str(exc),
                                   changed_files=exc.changed_files, exit_code=exc.exit_code)
            raise
        except ProviderError as exc:
            store.finish_execution(task_id, execution_id, "failed", error=str(exc),
                                   changed_files=exc.changed_files, exit_code=exc.exit_code)
            raise
        except Exception as exc:
            safe_error = f"Provider adapter failed with {type(exc).__name__}"
            store.finish_execution(task_id, execution_id, "failed", error=safe_error)
            raise ProviderError(safe_error) from None
        store.finish_execution(task_id, execution_id, "completed", summary=result.content[:500],
                               provider_request_id=result.request_id, changed_files=result.changed_files,
                               exit_code=result.exit_code)
        return result
