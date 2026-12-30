import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch
from urllib.error import HTTPError

from prodev_engine.engine import EngineError, ProjectStore
from prodev_engine.execution import AgentExecutionService
from prodev_engine.intelligence import ProjectIntelligence
from prodev_engine.providers import AgentResult, AgentTaskInput, OpenAICompatibleProvider, ProviderError, ProviderRegistry
from prodev_engine.registry import SpecialistRegistry

ROOT = Path(__file__).resolve().parents[1]


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit):
        return self.body


def chat_response(content="Reviewed the API contract.", request_id="req-test"):
    return json.dumps({"id": request_id, "choices": [{"message": {"content": content}}]}).encode()


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.task = AgentTaskInput("T-0001", "Sample", "backend-engineer", "Use safe APIs.",
                                   "Implement endpoint", "Create a read-only endpoint")
        self.provider = OpenAICompatibleProvider("https://provider.example/v1/chat/completions",
                                                  "test-model", "test-secret")

    def test_openai_compatible_request_and_response(self):
        with patch("prodev_engine.providers.openai_compatible.urlopen",
                   return_value=FakeResponse(chat_response())) as send:
            result = self.provider.execute(self.task, Event())
        self.assertEqual(result.content, "Reviewed the API contract.")
        self.assertEqual(result.request_id, "req-test")
        request = send.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret")
        self.assertEqual(json.loads(request.data)["model"], "test-model")

    def test_cancel_before_network_call(self):
        cancel = Event()
        cancel.set()
        with patch("prodev_engine.providers.openai_compatible.urlopen") as send:
            with self.assertRaisesRegex(ProviderError, "cancelled before request"):
                self.provider.execute(self.task, cancel)
        send.assert_not_called()

    def test_http_errors_do_not_echo_response_body_or_credentials(self):
        error = HTTPError(self.provider.endpoint, 401, "Unauthorized", {}, io.BytesIO(b"test-secret"))
        with patch("prodev_engine.providers.openai_compatible.urlopen", side_effect=error):
            with self.assertRaisesRegex(ProviderError, "HTTP 401") as caught:
                self.provider.execute(self.task, Event())
        self.assertNotIn("test-secret", str(caught.exception))

    def test_invalid_provider_response_is_rejected(self):
        with patch("prodev_engine.providers.openai_compatible.urlopen", return_value=FakeResponse(b"{}")):
            with self.assertRaisesRegex(ProviderError, "expected chat-completions format"):
                self.provider.execute(self.task, Event())

    def test_request_timeout_has_safe_error(self):
        with patch("prodev_engine.providers.openai_compatible.urlopen", side_effect=TimeoutError()):
            with self.assertRaisesRegex(ProviderError, "request timed out"):
                self.provider.execute(self.task, Event())

    def test_provider_registry_rejects_duplicate_names(self):
        registry = ProviderRegistry()
        registry.register(self.provider)
        with self.assertRaisesRegex(ProviderError, "already registered"):
            registry.register(self.provider)

    def test_plain_http_endpoint_is_only_allowed_for_loopback(self):
        with self.assertRaisesRegex(ProviderError, "HTTPS"):
            OpenAICompatibleProvider("http://localhost.attacker.example/api", "model", "secret")
        local = OpenAICompatibleProvider("http://127.0.0.1:8080/v1/chat/completions", "model", "secret")
        self.assertEqual(local.name, "openai-compatible")

    def test_environment_configuration_never_requires_key_in_arguments(self):
        env = {"OPENAI_API_KEY": "test-secret", "PRODEV_MODEL": "local-model",
               "PRODEV_OPENAI_ENDPOINT": "http://localhost:8000/v1/chat/completions",
               "PRODEV_PROVIDER_TIMEOUT": "3.5"}
        with patch.dict(os.environ, env, clear=True):
            configured = OpenAICompatibleProvider.from_environment()
        self.assertEqual(configured.model, "local-model")
        self.assertEqual(configured.timeout, 3.5)

    def test_non_numeric_timeout_has_safe_error(self):
        env = {"OPENAI_API_KEY": "test-secret", "PRODEV_MODEL": "model", "PRODEV_PROVIDER_TIMEOUT": "fast"}
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(ProviderError, "must be a number"):
                OpenAICompatibleProvider.from_environment()


class IntelligenceTests(unittest.TestCase):
    def test_snapshot_detects_languages_and_redacts_secret_like_instruction_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src/payments.py").write_text("# source", encoding="utf-8")
            (root / "src/web.ts").write_text("// source", encoding="utf-8")
            (root / "pyproject.toml").write_text("[project]", encoding="utf-8")
            (root / "AGENTS.md").write_text("OPENAI_API_KEY=test-secret-value\nKeep code readable.", encoding="utf-8")
            (root / ".env").write_text("SECRET=hidden-value", encoding="utf-8")
            (root / "secrets.txt").write_text("hidden-value", encoding="utf-8")
            snapshot = ProjectIntelligence.inspect(root, "payments API")
        self.assertEqual(snapshot.languages, {"Python": 1, "TypeScript": 1})
        self.assertEqual(snapshot.dependency_manifests, ("pyproject.toml",))
        self.assertIn("src/payments.py", snapshot.relevant_files)
        context = snapshot.to_context()
        self.assertIn("[REDACTED]", context)
        self.assertNotIn("test-secret-value", context)
        self.assertNotIn(".env", context)
        self.assertNotIn("secrets.txt", context)


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        self.root.mkdir()
        import shutil
        shutil.copytree(ROOT / ".agents/skills", self.root / ".agents/skills")
        (self.root / "AGENTS.md").write_text("Use local coding conventions.", encoding="utf-8")
        self.registry = SpecialistRegistry.discover(self.root)
        self.store = ProjectStore.initialize(self.root, self.registry, "Execution test")
        task = self.store.add_task("Implement API endpoint", specialist="backend-engineer")
        self.store.assign(task["id"])
        self.store.start(task["id"])
        self.task_id = task["id"]

    class SuccessfulProvider:
        name = "fake"

        def execute(self, task, cancel):
            self.task = task
            return AgentResult("Drafted endpoint implementation plan.", "fake", "fake-123")

    class BrokenProvider:
        name = "broken"

        def execute(self, task, cancel):
            raise ProviderError("simulated timeout")

    class InvalidProvider:
        name = "invalid"

        def execute(self, task, cancel):
            return {"content": "this is not an AgentResult"}

    class InterruptedProvider:
        name = "interrupted"

        def execute(self, task, cancel):
            raise KeyboardInterrupt

    def test_execution_records_result_but_does_not_mark_task_implemented(self):
        provider = self.SuccessfulProvider()
        result = AgentExecutionService().execute(self.store, self.task_id, provider)
        task = self.store.get_task(self.task_id)
        self.assertIn("AGENTS.md", provider.task.project_context)
        self.assertEqual(result.provider, "fake")
        self.assertEqual(task["status"], "in_progress")
        self.assertEqual(task["executions"][0]["status"], "completed")
        self.assertEqual(task["executions"][0]["provider_request_id"], "fake-123")

    def test_provider_failure_is_recorded_without_claiming_success(self):
        with self.assertRaisesRegex(ProviderError, "simulated timeout"):
            AgentExecutionService().execute(self.store, self.task_id, self.BrokenProvider())
        task = self.store.get_task(self.task_id)
        self.assertEqual(task["executions"][0]["status"], "failed")
        self.assertEqual(task["status"], "in_progress")

    def test_execution_requires_in_progress_task(self):
        other = self.store.add_task("Write UI", specialist="frontend-engineer")
        with self.assertRaisesRegex(EngineError, "must be in_progress"):
            AgentExecutionService().execute(self.store, other["id"], self.SuccessfulProvider())

    def test_invalid_provider_result_is_recorded_as_failure(self):
        with self.assertRaisesRegex(ProviderError, "invalid or empty"):
            AgentExecutionService().execute(self.store, self.task_id, self.InvalidProvider())
        task = self.store.get_task(self.task_id)
        self.assertEqual(task["executions"][0]["status"], "failed")
        self.assertEqual(task["status"], "in_progress")

    def test_interruption_records_cancelled_execution(self):
        with self.assertRaises(KeyboardInterrupt):
            AgentExecutionService().execute(self.store, self.task_id, self.InterruptedProvider())
        task = self.store.get_task(self.task_id)
        self.assertEqual(task["executions"][0]["status"], "cancelled")

    def test_specialist_guide_resolution_cannot_escape_project(self):
        guide = self.root / ".agents/skills/backend-engineer/SKILL.md"
        external = Path(self.temp.name) / "private-guide.md"
        external.write_text("private context", encoding="utf-8")
        original_resolve = Path.resolve

        def resolve_guide(path, *args, **kwargs):
            if path == guide:
                return external.resolve()
            return original_resolve(path, *args, **kwargs)

        with patch.object(Path, "resolve", resolve_guide):
            with self.assertRaisesRegex(EngineError, "resolves outside the project"):
                AgentExecutionService().execute(self.store, self.task_id, self.SuccessfulProvider())


if __name__ == "__main__":
    unittest.main()
