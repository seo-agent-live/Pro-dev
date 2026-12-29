#!/usr/bin/env python3
"""Dependency-free structural validator for the PRO DEV repository."""
from pathlib import Path
import re
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
SPECIALISTS = {
    "backend-engineer", "code-reviewer", "database-engineer", "devops-engineer",
    "frontend-engineer", "product-architect", "qa-engineer", "security-engineer",
    "software-architect", "ui-ux-designer",
}
COMMANDS = {
    "architect", "build", "deploy", "design", "plan", "review", "security", "status", "test",
}
WORKFLOWS = {
    "application-development", "application-planning", "production-readiness", "quality-assurance",
}
REQUIRED = {
    "README.md", "AGENTS.md", ".pro-dev/.gitignore", "LICENSE", "CONTRIBUTING.md", "SECURITY.md", "ROADMAP.md",
    "CHANGELOG.md", "scripts/install.py", "docs/architecture.md", "docs/getting-started.md",
    "docs/compatibility.md", "docs/quality-gates.md", "docs/providers.md", "templates/product-requirements/PRD.md",
    "templates/architecture/ARCHITECTURE.md", "templates/test-plans/TEST-PLAN.md",
    "templates/technical-decisions/ADR.md", "prodev_engine/__init__.py",
    "prodev_engine/registry.py", "prodev_engine/engine.py", "prodev_engine/__main__.py",
    "prodev_engine/intelligence.py", "prodev_engine/execution.py", "prodev_engine/providers/base.py",
    "prodev_engine/providers/registry.py", "prodev_engine/providers/openai_compatible.py",
    "prodev_engine/providers/__init__.py", "tests/test_orchestration.py", "tests/test_providers.py",
}


class Report(NamedTuple):
    errors: list[str]
    skill_count: int
    agent_count: int
    command_count: int
    workflow_count: int


def frontmatter(path: Path) -> dict[str, str] | None:
    """Read simple single-line YAML keys from a Markdown frontmatter block."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return None
    closing = text.find("\n---", 4)
    if closing < 0:
        return None
    fields: dict[str, str] = {}
    for line in text[4:closing].splitlines():
        match = re.fullmatch(r"([A-Za-z][A-Za-z0-9_-]*):\s*(.*?)\s*", line)
        if match:
            fields[match.group(1)] = match.group(2).strip("\"'")
    return fields


def validate(root: Path = ROOT) -> Report:
    errors: list[str] = []
    root = root.resolve()
    for rel in sorted(REQUIRED):
        if not (root / rel).is_file():
            errors.append(f"Missing required file: {rel}")

    skill_root = root / ".agents/skills"
    claude_skill_root = root / ".claude/skills"
    skills = {p.parent.name: p for p in skill_root.glob("*/SKILL.md")} if skill_root.exists() else {}
    claude_skills = {p.parent.name: p for p in claude_skill_root.glob("*/SKILL.md")} if claude_skill_root.exists() else {}
    for adapter, found in (("Codex", skills), ("Claude Code", claude_skills)):
        missing = SPECIALISTS - found.keys()
        extra = found.keys() - SPECIALISTS
        if missing:
            errors.append(f"{adapter} skills missing: {', '.join(sorted(missing))}")
        if extra:
            errors.append(f"Unexpected {adapter} skills: {', '.join(sorted(extra))}")

    for name in sorted(SPECIALISTS & skills.keys() & claude_skills.keys()):
        codex_path, claude_path = skills[name], claude_skills[name]
        codex_meta, claude_meta = frontmatter(codex_path), frontmatter(claude_path)
        for label, path, metadata in (("Codex", codex_path, codex_meta), ("Claude Code", claude_path, claude_meta)):
            rel = path.relative_to(root).as_posix()
            if not metadata or not metadata.get("name") or not metadata.get("description"):
                errors.append(f"Invalid skill frontmatter: {rel}")
            elif metadata["name"] != name:
                errors.append(f"Skill name must match directory ({name}): {rel}")
            if len(path.read_text(encoding="utf-8").strip()) < 400:
                errors.append(f"Skill guide appears incomplete: {rel}")
        if codex_path.read_bytes() != claude_path.read_bytes():
            errors.append(f"Skill adapters have drifted: {name}")

    agents_root = root / ".claude/agents"
    agents = {p.stem: p for p in agents_root.glob("*.md")} if agents_root.exists() else {}
    if agents.keys() != SPECIALISTS:
        errors.append("Claude agent definitions must match the 10 specialist names exactly")
    for name, path in agents.items():
        metadata = frontmatter(path)
        rel = path.relative_to(root).as_posix()
        if not metadata or not metadata.get("name") or not metadata.get("description"):
            errors.append(f"Invalid agent frontmatter: {rel}")
        elif metadata["name"] != name:
            errors.append(f"Agent name must match filename ({name}): {rel}")
        guide = f".claude/skills/{name}/SKILL.md"
        if guide not in path.read_text(encoding="utf-8"):
            errors.append(f"Agent does not point to its specialist guide: {rel}")

    command_root = root / "commands"
    commands = {p.stem for p in command_root.glob("*.md")} if command_root.exists() else set()
    if commands != COMMANDS:
        errors.append("Command playbooks must match the documented nine commands exactly")
    for name in sorted(commands & COMMANDS):
        path = command_root / f"{name}.md"
        if len(path.read_text(encoding="utf-8").strip()) < 250:
            errors.append(f"Command playbook appears incomplete: commands/{name}.md")

    workflow_root = root / "workflows"
    workflows = {p.parent.name for p in workflow_root.glob("*/WORKFLOW.md")} if workflow_root.exists() else set()
    if workflows != WORKFLOWS:
        errors.append("Workflow files must match the four documented workflows exactly")

    link_pattern = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    for path in root.rglob("*.md"):
        if any(part in {".git", ".venv", "__pycache__"} for part in path.parts):
            continue
        for target in link_pattern.findall(path.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_path = target.split("#", 1)[0]
            if not target_path:
                continue
            resolved = (path.parent / target_path).resolve()
            try:
                resolved.relative_to(root)
            except ValueError:
                errors.append(f"Link escapes repository in {path.relative_to(root)}: {target}")
                continue
            if not resolved.exists():
                errors.append(f"Broken local link in {path.relative_to(root)}: {target}")

    return Report(errors, len(skills), len(agents), len(commands), len(workflows))


def main() -> int:
    report = validate()
    if report.errors:
        print("PRO DEV validation: FAIL")
        for error in report.errors:
            print(f"- {error}")
        return 1
    print("PRO DEV validation: PASS")
    print(f"- Specialist guides: {report.skill_count} in both adapters")
    print(f"- Claude agent definitions: {report.agent_count}")
    print(f"- Command playbooks: {report.command_count}")
    print(f"- Workflows: {report.workflow_count}")
    print("- Required files and local Markdown links: checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
