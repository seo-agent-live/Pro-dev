"""OpenAI Chat Completions compatible HTTP adapter using only the stdlib."""
import json
import math
import os
from threading import Event
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .base import AgentResult, AgentTaskInput, ProviderCancelled, ProviderError


class OpenAICompatibleProvider:
    """Use an explicitly configured endpoint, model and environment variable key."""

    def __init__(self, endpoint: str, model: str, api_key: str, timeout: float = 45,
                 name: str = "openai-compatible"):
        parsed = urlsplit(endpoint)
        local_http = parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if not parsed.hostname or (parsed.scheme != "https" and not local_http):
            raise ProviderError("Provider endpoint must use HTTPS (HTTP is allowed only for localhost)")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ProviderError("Provider endpoint must not contain credentials, query parameters, or a URL fragment")
        if not model.strip() or not api_key:
            raise ProviderError("Provider model and API key are required")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ProviderError("Provider timeout must be greater than zero")
        if not name.strip():
            raise ProviderError("Provider name must not be empty")
        self.endpoint, self.model, self._api_key = endpoint, model.strip(), api_key
        self.timeout, self._name = timeout, name.strip()

    @property
    def name(self) -> str:
        return self._name

    @classmethod
    def from_environment(cls) -> "OpenAICompatibleProvider":
        key = os.environ.get("OPENAI_API_KEY", "")
        model = os.environ.get("PRODEV_MODEL", "")
        endpoint = os.environ.get("PRODEV_OPENAI_ENDPOINT", "https://api.openai.com/v1/chat/completions")
        if not key:
            raise ProviderError("Set OPENAI_API_KEY in the environment before requesting provider execution")
        if not model:
            raise ProviderError("Set PRODEV_MODEL to a model supported by your configured endpoint")
        try:
            timeout = float(os.environ.get("PRODEV_PROVIDER_TIMEOUT", "45"))
        except ValueError as exc:
            raise ProviderError("PRODEV_PROVIDER_TIMEOUT must be a number of seconds") from exc
        return cls(endpoint, model, key, timeout)

    def execute(self, task: AgentTaskInput, cancel: Event) -> AgentResult:
        if cancel.is_set():
            raise ProviderCancelled("Execution cancelled before request")
        system = (f"You are the {task.specialist} specialist for PRO DEV.\n"
                  "Follow the supplied role guide and task. Return a concise result with: outcome, files or artefacts, "
                  "verification performed, and remaining risks. Do not claim execution or tests without evidence. "
                  "Do not deploy, publish, delete data, or change permissions. Propose such actions for human approval.\n\n"
                  f"ROLE GUIDE\n{task.specialist_instructions}")
        user = (f"Project: {task.project_name}\nTask: {task.task_id} — {task.title}\n"
                f"Description: {task.description}\nDependencies: {', '.join(task.dependencies) or 'none'}\n\n"
                f"Repository snapshot (paths and instructions only):\n{task.project_context}")
        payload = json.dumps({"model": self.model, "messages": [
            {"role": "system", "content": system}, {"role": "user", "content": user}
        ]}).encode("utf-8")
        request = Request(self.endpoint, data=payload, headers={
            "Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"
        }, method="POST")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read(2_000_001)
        except HTTPError as exc:
            raise ProviderError(f"Provider returned HTTP {exc.code}; check endpoint, model, and credentials") from None
        except (TimeoutError, URLError, OSError) as exc:
            reason = "request timed out" if isinstance(exc, TimeoutError) else "network request failed"
            raise ProviderError(f"Provider {reason}; no result was recorded") from None
        if len(raw) > 2_000_000:
            raise ProviderError("Provider response exceeded the 2 MB safety limit")
        if cancel.is_set():
            raise ProviderCancelled("Execution cancelled after provider response; returned content was discarded")
        try:
            body = json.loads(raw.decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            request_id = body.get("id")
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise ProviderError("Provider response did not match the expected chat-completions format") from exc
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("Provider returned empty or unsupported content")
        return AgentResult(content.strip(), self.name, request_id if isinstance(request_id, str) else None)
