"""Opt-in local coding CLI adapters with project-root execution and change evidence."""
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
from threading import Event

from .base import AgentResult, AgentTaskInput, ProviderCancelled, ProviderError

IGNORED_DIRS = {".git", ".pro-dev", ".venv", "venv", "node_modules", "__pycache__", "build", "dist",
                ".pytest_cache", ".mypy_cache", ".ruff_cache", ".next", "target"}
MAX_TRACKED_FILES = 10_000
MAX_MESSAGE_BYTES = 2_000_000


@dataclass(frozen=True)
class ProviderStatus:
    name: str
    installed: bool
    authenticated: bool
    version: str | None = None
    message: str = ""

    @property
    def ready(self) -> bool:
        return self.installed and self.authenticated


def _file_snapshot(root: Path) -> dict[str, str]:
    """Hash local project files without following links or entering generated state."""
    found: dict[str, str] = {}
    for current, dirs, names in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        dirs[:] = sorted(name for name in dirs if name.casefold() not in IGNORED_DIRS
                         and not (current_path / name).is_symlink())
        for name in sorted(names):
            path = current_path / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                found[relative] = "symlink"
                continue
            if not path.is_file():
                continue
            if len(found) >= MAX_TRACKED_FILES:
                raise ProviderError(f"Project has more than {MAX_TRACKED_FILES} files; refusing unbounded change tracking")
            digest = hashlib.sha256()
            try:
                with path.open("rb") as handle:
                    for block in iter(lambda: handle.read(1024 * 1024), b""):
                        digest.update(block)
            except OSError as exc:
                raise ProviderError(f"Cannot snapshot project file {relative}: {type(exc).__name__}") from None
            found[relative] = digest.hexdigest()
    return found


def _changed(before: dict[str, str], after: dict[str, str]) -> tuple[str, ...]:
    return tuple(sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path)))


def _argv_for_process(arguments: list[str]) -> list[str]:
    """Launch npm-installed Windows .cmd shims through cmd.exe with quoted arguments."""
    if os.name == "nt" and Path(arguments[0]).suffix.casefold() in {".cmd", ".bat"}:
        return [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/s", "/c", subprocess.list2cmdline(arguments)]
    return arguments


def _require_clean_git_worktree(root: Path) -> None:
    """Refuse to hand uncommitted user work to an editing agent."""
    try:
        probe = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root,
                               capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return
    if probe.returncode != 0 or probe.stdout.strip() != "true":
        return
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=root,
                            capture_output=True, text=True, timeout=5, check=False)
    if status.returncode != 0:
        raise ProviderError("Could not verify Git working tree state; refusing provider execution")
    if status.stdout.strip():
        raise ProviderError("Project has uncommitted or untracked files; commit or stash them before provider execution")


def _stop_process(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        try:
            process.send_signal(signal.CTRL_BREAK_EVENT)
        except OSError:
            process.terminate()
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            process.kill()
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait(timeout=2)


class LocalCodingCLI:
    """Shared lifecycle for local, explicitly authenticated coding agents."""
    name = "local-coding-cli"
    executable_name = ""

    def __init__(self, executable: str | Path | None = None, timeout: float = 900):
        self.executable = str(executable) if executable else shutil.which(self.executable_name)
        self._explicit_path = isinstance(executable, Path) or (executable is not None and Path(executable).parent != Path("."))
        if not math.isfinite(timeout) or timeout <= 0:
            raise ProviderError("Provider timeout must be greater than zero")
        self.timeout = timeout

    def status(self) -> ProviderStatus:
        if not self.executable:
            return ProviderStatus(self.name, False, False, message=f"{self.executable_name} CLI was not found on PATH")
        if self._explicit_path and not Path(self.executable).is_file():
            return ProviderStatus(self.name, False, False, message=f"{self.name} CLI executable was not found")
        try:
            version_run = subprocess.run(_argv_for_process([self.executable, "--version"]), capture_output=True, text=True,
                                         timeout=10, check=False)
            if version_run.returncode != 0:
                return ProviderStatus(self.name, True, False, message=f"{self.name} CLI version check failed (exit {version_run.returncode})")
            version = (version_run.stdout or version_run.stderr).strip().splitlines()
            auth_run = subprocess.run(_argv_for_process([self.executable, *self.auth_args()]), capture_output=True, text=True,
                                      timeout=10, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ProviderStatus(self.name, True, False, message=f"{self.name} CLI check failed: {type(exc).__name__}")
        if auth_run.returncode != 0:
            return ProviderStatus(self.name, True, False, version[0] if version else None,
                                  f"{self.name} CLI is installed but not authenticated; run its login command")
        return ProviderStatus(self.name, True, True, version[0] if version else None,
                              f"{self.name} CLI is installed and authenticated")

    def auth_args(self) -> list[str]:
        raise NotImplementedError

    def command(self, task: AgentTaskInput, output_path: Path) -> list[str]:
        raise NotImplementedError

    def read_result(self, output_path: Path, stdout_path: Path) -> bytes:
        try:
            return output_path.read_bytes()
        except OSError:
            return stdout_path.read_bytes()

    def _prompt(self, task: AgentTaskInput) -> str:
        if not task.project_root:
            raise ProviderError("Provider task is missing its selected project root")
        root = Path(task.project_root).resolve()
        if not root.is_dir():
            raise ProviderError("Selected project root is not an existing directory")
        return (
            f"You are the {task.specialist} specialist for PRO DEV. Work only inside this project root: {root}\n"
            "Use the supplied role guide and project instructions. Make the requested changes directly to project files. "
            "Do not read or modify credentials, .env files, private keys, or secret stores. Do not publish, deploy, "
            "delete project data, or change permissions. Do not claim checks passed unless you ran them. Preserve "
            "unrelated existing changes. End with a concise summary, exact changed paths, checks actually run, and blockers.\n\n"
            f"Task: {task.task_id} — {task.title}\nDescription: {task.description}\n"
            f"Dependencies: {', '.join(task.dependencies) or 'none'}\n\n"
            f"SPECIALIST GUIDE\n{task.specialist_instructions}\n\nPROJECT SNAPSHOT\n{task.project_context}"
        )

    def execute(self, task: AgentTaskInput, cancel: Event) -> AgentResult:
        status = self.status()
        if not status.installed:
            raise ProviderError(status.message)
        if not status.authenticated:
            raise ProviderError(status.message)
        root = Path(task.project_root).resolve() if task.project_root else None
        if root is None or not root.is_dir():
            raise ProviderError("Provider task is missing a valid selected project root")
        if cancel.is_set():
            raise ProviderCancelled("Execution cancelled before starting")
        _require_clean_git_worktree(root)
        prompt = self._prompt(task)
        before = _file_snapshot(root)
        with tempfile.TemporaryDirectory(prefix="prodev-cli-") as temporary:
            output_path = Path(temporary) / "last-message.txt"
            command = self.command(task, output_path)
            stdout_path, stderr_path = Path(temporary) / "stdout.log", Path(temporary) / "stderr.log"
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
            try:
                with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
                    process = subprocess.Popen(_argv_for_process(command), cwd=root, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
                                               shell=False, creationflags=creationflags,
                                               start_new_session=os.name != "nt")
                    try:
                        assert process.stdin is not None
                        process.stdin.write(prompt.encode("utf-8"))
                        process.stdin.close()
                        deadline = time.monotonic() + self.timeout
                        while process.poll() is None:
                            if cancel.is_set():
                                _stop_process(process)
                                after = _file_snapshot(root)
                                raise ProviderCancelled("Execution cancelled; inspect the recorded project changes",
                                                        changed_files=_changed(before, after), exit_code=process.returncode)
                            if time.monotonic() >= deadline:
                                _stop_process(process)
                                after = _file_snapshot(root)
                                raise ProviderError("Provider execution timed out; inspect the recorded project changes",
                                                    changed_files=_changed(before, after), exit_code=process.returncode)
                            time.sleep(0.1)
                        return_code = process.returncode
                    except KeyboardInterrupt:
                        _stop_process(process)
                        after = _file_snapshot(root)
                        raise ProviderCancelled("Execution interrupted; inspect the recorded project changes",
                                                changed_files=_changed(before, after), exit_code=process.returncode) from None
                    except OSError as exc:
                        _stop_process(process)
                        after = _file_snapshot(root)
                        raise ProviderError(f"Provider process input failed: {type(exc).__name__}",
                                            changed_files=_changed(before, after), exit_code=process.returncode) from None
                after = _file_snapshot(root)
                changed_files = _changed(before, after)
                if return_code != 0:
                    raise ProviderError(f"{self.name} CLI exited with code {return_code}",
                                        changed_files=changed_files, exit_code=return_code)
                raw = self.read_result(output_path, stdout_path)
                if len(raw) > MAX_MESSAGE_BYTES:
                    raise ProviderError("Provider result exceeded the 2 MB safety limit",
                                        changed_files=changed_files, exit_code=return_code)
                content = self.parse_output(raw)
                if not content.strip():
                    raise ProviderError("Provider CLI completed without a final response",
                                        changed_files=changed_files, exit_code=return_code)
                return AgentResult(content.strip(), self.name, changed_files=changed_files, exit_code=return_code)
            except ProviderError:
                raise
            except (OSError, UnicodeError) as exc:
                raise ProviderError(f"Could not execute {self.name} CLI: {type(exc).__name__}") from None

    def parse_output(self, raw: bytes) -> str:
        return raw.decode("utf-8", errors="replace")


class CodexCLIProvider(LocalCodingCLI):
    name = "codex"
    executable_name = "codex"

    def auth_args(self) -> list[str]:
        return ["login", "status"]

    def command(self, task: AgentTaskInput, output_path: Path) -> list[str]:
        return [self.executable, "exec", "--cd", str(Path(task.project_root).resolve()),
                "--sandbox", "workspace-write", "--ephemeral", "--skip-git-repo-check", "--json", "--color", "never",
                "--output-last-message", str(output_path), "-"]


class ClaudeCodeProvider(LocalCodingCLI):
    name = "claude-code"
    executable_name = "claude"

    def auth_args(self) -> list[str]:
        return ["auth", "status"]

    def command(self, task: AgentTaskInput, output_path: Path) -> list[str]:
        return [self.executable, "--print", "--output-format", "json",
                "--permission-mode", "acceptEdits", "--no-session-persistence"]

    def parse_output(self, raw: bytes) -> str:
        text = raw.decode("utf-8", errors="replace")
        try:
            response = json.loads(text)
        except json.JSONDecodeError:
            return text
        if isinstance(response, dict) and isinstance(response.get("result"), str):
            return response["result"]
        return ""
