"""Read-only, secret-aware project inventory for agent task context."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re

IGNORED_DIRS = {".git", ".pro-dev", ".venv", "venv", "node_modules", "vendor", "dist", "build",
                "target", "__pycache__", ".next", ".pytest_cache", ".mypy_cache"}
INSTRUCTION_FILES = ("AGENTS.md", "CLAUDE.md", ".claude/CLAUDE.md", ".github/copilot-instructions.md")
MANIFEST_NAMES = {"package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "pyproject.toml",
                  "Pipfile", "poetry.lock", "Cargo.toml", "Cargo.lock", "go.mod", "go.sum", "pom.xml",
                  "build.gradle", "build.gradle.kts", "Gemfile", "Gemfile.lock", "composer.json", "Package.swift"}
LANGUAGES = {".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript",
             ".tsx": "TypeScript", ".java": "Java", ".kt": "Kotlin", ".go": "Go", ".rs": "Rust",
             ".cs": "C#", ".cpp": "C++", ".c": "C", ".rb": "Ruby", ".php": "PHP", ".swift": "Swift",
             ".html": "HTML", ".css": "CSS", ".sql": "SQL", ".sh": "Shell", ".ps1": "PowerShell"}
SECRET_NAME = re.compile(r"(^\.env(?:\..*)?$|secret|credential|token|private|id_rsa|id_ed25519|\.(?:pem|key|p12|pfx)$)", re.I)
SECRET_VALUE = re.compile(r"(?im)(^\s*[^\r\n]*(?:api[_-]?key|access[_-]?token|password|secret|authorization)\s*[:=]\s*)[^\r\n]*$")
TOKEN_VALUE = re.compile(r"(?i)\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})\b")


@dataclass(frozen=True)
class ProjectSnapshot:
    root: str
    files: tuple[str, ...]
    relevant_files: tuple[str, ...]
    languages: dict[str, int]
    dependency_manifests: tuple[str, ...]
    instructions: dict[str, str]
    truncated: bool

    def to_context(self) -> str:
        """Serialize only bounded paths, manifest names, and redacted instructions."""
        return json.dumps({"languages": self.languages, "dependency_manifests": self.dependency_manifests,
                           "relevant_files": self.relevant_files, "project_instructions": self.instructions,
                           "inventory_truncated": self.truncated}, indent=2, ensure_ascii=False)


class ProjectIntelligence:
    @staticmethod
    def inspect(project_root: Path, task: str = "", max_files: int = 2000) -> ProjectSnapshot:
        root = project_root.resolve()
        if not root.is_dir():
            raise ValueError(f"Project root is not a directory: {root}")
        files: list[str] = []
        languages: dict[str, int] = {}
        manifests: list[str] = []
        instructions: dict[str, str] = {}
        tokens = {part.casefold() for part in re.findall(r"[A-Za-z0-9_]+", task) if len(part) > 2}
        relevant: list[tuple[int, str]] = []
        truncated = False
        for current, dirs, names in os.walk(root, topdown=True, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS and not Path(current, d).is_symlink())
            for name in sorted(names):
                path = Path(current, name)
                rel = path.relative_to(root).as_posix()
                if path.is_symlink() or SECRET_NAME.search(name) or any(part.casefold() in {"secrets", "credentials"} for part in path.parts):
                    continue
                if len(files) >= max_files:
                    truncated = True
                    break
                files.append(rel)
                language = LANGUAGES.get(path.suffix.casefold())
                if language:
                    languages[language] = languages.get(language, 0) + 1
                if name in MANIFEST_NAMES or re.fullmatch(r"requirements(?:[-_.][\w-]+)?\.txt", name, re.I):
                    manifests.append(rel)
                stem_tokens = {part.casefold() for part in re.findall(r"[A-Za-z0-9_]+", rel) if len(part) > 2}
                score = len(tokens & stem_tokens)
                if score:
                    relevant.append((score, rel))
                if rel in INSTRUCTION_FILES:
                    try:
                        content = path.read_text(encoding="utf-8", errors="replace")[:12000]
                    except OSError:
                        content = "[Could not read this instruction file]"
                    instructions[rel] = TOKEN_VALUE.sub("[REDACTED]", SECRET_VALUE.sub(r"\1[REDACTED]", content))
            if truncated:
                break
        if not relevant:
            relevant = [(0, path) for path in files if Path(path).suffix.casefold() in LANGUAGES]
        ranked = tuple(path for _, path in sorted(relevant, key=lambda item: (-item[0], item[1]))[:20])
        return ProjectSnapshot(str(root), tuple(files), ranked, dict(sorted(languages.items())),
                               tuple(sorted(manifests)), instructions, truncated)
