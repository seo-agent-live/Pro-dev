"""Discover and select specialist definitions from installed skill guides."""
from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class Specialist:
    name: str
    description: str
    skill_path: str


ROLE_TERMS = {
    "product-architect": ("product", "requirements", "user story", "feature", "idea", "acceptance criteria"),
    "software-architect": ("architecture", "technical design", "system design", "technology selection"),
    "ui-ux-designer": ("ux", "ui", "usability", "visual design", "accessibility", "user interface"),
    "frontend-engineer": ("frontend", "front-end", "web page", "component", "browser"),
    "backend-engineer": ("backend", "back-end", "api", "server", "endpoint", "service"),
    "database-engineer": ("database", "schema", "sql", "migration", "query", "persistence"),
    "security-engineer": ("security", "authentication", "authorization", "secret", "vulnerability", "threat"),
    "qa-engineer": ("test", "testing", "regression", "reproduce", "quality assurance", "verification"),
    "code-reviewer": ("review", "diff", "maintainability", "code quality", "pull request"),
    "devops-engineer": ("deploy", "deployment", "ci", "pipeline", "release", "infrastructure"),
}


def _frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"Skill is missing YAML frontmatter: {path}")
    end = text.find("\n---", 4)
    if end < 0:
        raise ValueError(f"Skill frontmatter is not closed: {path}")
    values = {}
    for line in text[4:end].splitlines():
        key, sep, value = line.partition(":")
        if sep:
            values[key.strip()] = value.strip().strip("\"'")
    return values


class SpecialistRegistry:
    """Registry backed by skill files; adding a valid skill adds a role."""

    def __init__(self, specialists: dict[str, Specialist]):
        self._specialists = dict(specialists)

    @classmethod
    def discover(cls, project_root: Path) -> "SpecialistRegistry":
        root = project_root / ".agents/skills"
        if not root.is_dir():
            root = project_root / ".claude/skills"
        if not root.is_dir():
            raise ValueError("No .agents/skills or .claude/skills directory found")
        specialists = {}
        for guide in sorted(root.glob("*/SKILL.md")):
            fields = _frontmatter(guide)
            name, description = fields.get("name", ""), fields.get("description", "")
            if not re.fullmatch(r"[a-z0-9-]+", name) or not description:
                raise ValueError(f"Invalid specialist metadata: {guide}")
            if name in specialists:
                raise ValueError(f"Duplicate specialist name: {name}")
            specialists[name] = Specialist(name, description, guide.relative_to(project_root).as_posix())
        if not specialists:
            raise ValueError(f"No specialist SKILL.md files found under {root}")
        return cls(specialists)

    def get(self, name: str) -> Specialist:
        try:
            return self._specialists[name]
        except KeyError as exc:
            raise ValueError(f"Unknown specialist '{name}'. Available: {', '.join(self.names())}") from exc

    def names(self) -> list[str]:
        return sorted(self._specialists)

    def select(self, text: str) -> Specialist:
        """Pick the strongest keyword match, with product architecture as a safe fallback."""
        haystack = text.casefold()
        scores = {
            name: sum(1 for term in terms if re.search(
                r"\b" + r"\s+".join(re.escape(part) for part in term.split()) + r"\b", haystack
            ))
            for name, terms in ROLE_TERMS.items() if name in self._specialists
        }
        if scores:
            best_name, best_score = max(scores.items(), key=lambda item: (item[1], item[0]))
            if best_score:
                return self._specialists[best_name]
        fallback = "product-architect" if "product-architect" in self._specialists else self.names()[0]
        return self._specialists[fallback]
