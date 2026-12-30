import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from threading import Event
from threading import Timer
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from prodev_engine.engine import EngineError, ProjectStore
from prodev_engine.execution import AgentExecutionService
from prodev_engine.intelligence import ProjectIntelligence
from prodev_engine.providers import (AgentResult, AgentTaskInput, ClaudeCodeProvider, CodexCLIProvider,
                                     OpenAICompatibleProvider, ProviderError, ProviderRegistry)
from prodev_engine.providers.cli import LocalCodingCLI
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

    def test_codex_status_checks_version_and_auth_without_leaking_output(self):
        provider = CodexCLIProvider(executable="codex-test")
        version = Mock(returncode=0, stdout="codex-cli 1.2.3\n", stderr="")
        auth = Mock(returncode=0, stdout="Logged in as private@example.test\n", stderr="")
        with patch("prodev_engine.providers.cli.subprocess.run", side_effect=[version, auth]) as run:
            status = provider.status()
        self.assertTrue(status.ready)
        self.assertEqual(status.version, "codex-cli 1.2.3")
        self.assertNotIn("private@example.test", status.message)
        self.assertEqual(run.call_args_list[1].args[0], ["codex-test", "login", "status"])

    def test_missing_claude_cli_reports_unavailable_without_execution(self):
        status = ClaudeCodeProvider(executable=Path("missing-claude-cli")).status()
        self.assertFalse(status.installed)
        self.assertFalse(status.ready)
        self.assertIn("not found", status.message)

    def test_claude_cli_uses_noninteractive_edit_mode_and_parses_json(self):
        task = AgentTaskInput("T-0002", "Demo", "qa-engineer", "Guide", "Review", "Review change",
                              project_root="C:/project")
        provider = ClaudeCodeProvider(executable="claude-test")
        command = provider.command(task, Path("last.txt"))
        self.assertIn("--print", command)
        self.assertIn("acceptEdits", command)
        self.assertNotIn("Review change", command)
        self.assertEqual(provider.parse_output(b'{"result":"Reviewed"}'), "Reviewed")

    def test_codex_command_uses_workspace_write_and_selected_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            task = AgentTaskInput("T-0001", "Demo", "qa-engineer", "Run focused checks", "Add a test", "Test it",
                                  project_root=tmp)
            command = CodexCLIProvider(executable="codex-test").command(task, Path(tmp) / "last.txt")
        self.assertIn("workspace-write", command)
        self.assertIn(str(Path(tmp).resolve()), command)
        self.assertIn("--output-last-message", command)


class LocalCLITests(unittest.TestCase):
    class ScriptedCLI(LocalCodingCLI):
        name = "scripted-cli"
        executable_name = "python"

        def __init__(self, script, timeout=5):
            self.script = script
            super().__init__(sys.executable, timeout=timeout)

        def auth_args(self):
            return ["-c", "pass"]

        def command(self, task, output_path):
            return [sys.executable, "-c", self.script, str(output_path)]

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        self.root.mkdir()
        self.task = AgentTaskInput("T-0001", "Demo", "backend-engineer", "Keep it safe.",
                                   "Change a file", "Write a marker file", project_root=str(self.root))

    def test_cli_process_edits_files_and_returns_change_evidence(self):
        (self.root / "existing.txt").write_text("before", encoding="utf-8")
        script = ("import pathlib,sys; sys.stdin.read(); pathlib.Path('existing.txt').write_text('after'); "
                  "pathlib.Path('created.txt').write_text('new'); pathlib.Path(sys.argv[1]).write_text('Done')")
        result = self.ScriptedCLI(script).execute(self.task, Event())
        self.assertEqual(result.content, "Done")
        self.assertEqual(result.changed_files, ("created.txt", "existing.txt"))
        self.assertEqual(result.exit_code, 0)

    def test_nonzero_cli_exit_keeps_detected_changes_as_failure_evidence(self):
        script = "import pathlib,sys; sys.stdin.read(); pathlib.Path('partial.txt').write_text('partial'); sys.exit(7)"
        with self.assertRaisesRegex(ProviderError, "exited with code 7") as caught:
            self.ScriptedCLI(script).execute(self.task, Event())
        self.assertEqual(caught.exception.changed_files, ("partial.txt",))
        self.assertEqual(caught.exception.exit_code, 7)

    def test_cli_timeout_terminates_process_and_reports_partial_changes(self):
        script = "import pathlib,sys,time; sys.stdin.read(); pathlib.Path('started.txt').write_text('yes'); time.sleep(5)"
        with self.assertRaisesRegex(ProviderError, "timed out") as caught:
            self.ScriptedCLI(script, timeout=0.3).execute(self.task, Event())
        self.assertIn("started.txt", caught.exception.changed_files)

    def test_cli_cancellation_terminates_process_and_reports_partial_changes(self):
        script = "import pathlib,sys,time; sys.stdin.read(); pathlib.Path('started.txt').write_text('yes'); time.sleep(5)"
        cancel = Event()
        timer = Timer(0.3, cancel.set)
        timer.start()
        self.addCleanup(timer.cancel)
        with self.assertRaisesRegex(ProviderError, "cancelled") as caught:
            self.ScriptedCLI(script, timeout=5).execute(self.task, cancel)
        self.assertIn("started.txt", caught.exception.changed_files)

    def test_existing_uncommitted_files_block_cli_execution(self):
        subprocess.run(["git", "init", "--quiet", str(self.root)], check=True, capture_output=True)
        (self.root / "keep.txt").write_text("existing user work", encoding="utf-8")
        provider = self.ScriptedCLI("import sys; sys.stdin.read()")
        with self.assertRaisesRegex(ProviderError, "uncommitted or untracked files"):
            provider.execute(self.task, Event())
        self.assertEqual((self.root / "keep.txt").read_text(encoding="utf-8"), "existing user work")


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
            return AgentResult("Drafted endpoint implementation plan.", "fake", "fake-123", ("src/api.py",), 0)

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
        self.assertEqual(task["executions"][0]["changed_files"], ["src/api.py"])
        self.assertEqual(task["executions"][0]["exit_code"], 0)

    def test_provider_failure_is_recorded_without_claiming_success(self):
        with self.assertRaisesRegex(ProviderError, "simulated timeout"):
            AgentExecutionService().execute(self.store, self.task_id, self.BrokenProvider())
        task = self.store.get_task(self.task_id)
        self.assertEqual(task["executions"][0]["status"], "failed")
        self.assertEqual(task["status"], "in_progress")

    def test_unavailable_cli_is_recorded_as_failed_execution(self):
        provider = ClaudeCodeProvider(executable=Path(self.temp.name) / "not-installed")
        with self.assertRaisesRegex(ProviderError, "executable was not found"):
            AgentExecutionService().execute(self.store, self.task_id, provider)
        task = self.store.get_task(self.task_id)
        self.assertEqual(task["executions"][0]["status"], "failed")
        self.assertEqual(task["executions"][0]["provider"], "claude-code")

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
