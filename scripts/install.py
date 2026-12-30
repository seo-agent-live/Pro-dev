#!/usr/bin/env python3
"""Install PRO DEV guidance into an existing project without clobbering files."""
import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
COMMON_FILES = [Path("AGENTS.md"), Path(".pro-dev/.gitignore")]
COMMON_DIRS = [Path("commands"), Path("workflows"), Path("templates"), Path("prodev_engine")]
RUNTIME_DIRS = {
    "codex": [Path(".agents/skills")],
    "claude": [Path(".claude/skills"), Path(".claude/agents")],
}
GENERATED_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
                  "node_modules", "build", "dist"}
GENERATED_SUFFIXES = {".pyc", ".pyo"}


def _is_installable(path: Path, source: Path) -> bool:
    relative = path.relative_to(source)
    return (not path.is_symlink()
            and not any(part in GENERATED_DIRS for part in relative.parts[:-1])
            and path.suffix.casefold() not in GENERATED_SUFFIXES)


def collect_files(source: Path, runtime: str) -> list[Path]:
    """Return sorted framework-relative files for the requested runtime."""
    selected = [runtime] if runtime != "both" else ["codex", "claude"]
    files = list(COMMON_FILES)
    for directory in COMMON_DIRS:
        files.extend(path.relative_to(source) for path in (source / directory).rglob("*")
                     if path.is_file() and _is_installable(path, source))
    for name in selected:
        for directory in RUNTIME_DIRS[name]:
            files.extend(path.relative_to(source) for path in (source / directory).rglob("*")
                         if path.is_file() and _is_installable(path, source))
    return sorted(set(files), key=lambda path: path.as_posix())


def install(source: Path, target: Path, runtime: str, *, force: bool = False,
            dry_run: bool = False) -> tuple[int, list[str]]:
    """Plan or copy framework files. Refuse all writes if a collision exists."""
    if runtime not in {"codex", "claude", "both"}:
        return 2, [f"Unsupported runtime: {runtime}"]
    source, target = source.resolve(), target.resolve()
    files = collect_files(source, runtime)
    missing = [rel.as_posix() for rel in files if not (source / rel).is_file()]
    if missing:
        return 2, [f"Framework source is incomplete: {name}" for name in missing]
    blocked = []
    for rel in files:
        destination = target / rel
        if destination.exists() and not destination.is_file():
            blocked.append(rel.as_posix())
            continue
        parent = destination.parent
        while parent != target and target in parent.parents:
            if parent.exists() and not parent.is_dir():
                blocked.append(parent.relative_to(target).as_posix())
                break
            parent = parent.parent
    if blocked:
        return 1, ["Cannot install because these required file paths are directories or block a destination:"] + [f"- {name}" for name in sorted(set(blocked))]
    collisions = [rel for rel in files if (target / rel).exists()]
    if collisions and not force:
        return 1, ["No files were copied because these paths already exist:"] + [f"- {p.as_posix()}" for p in collisions] + ["Review the files or rerun with --force to replace them."]
    if dry_run:
        return 0, [f"Would copy {len(files)} files to {target}:"] + [f"- {p.as_posix()}" for p in files]
    for rel in files:
        destination = target / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / rel, destination)
    return 0, [f"Copied {len(files)} files to {target} for {runtime}."]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=Path.cwd(), help="Project directory (default: current directory)")
    parser.add_argument("--runtime", choices=("codex", "claude", "both"), default="both")
    parser.add_argument("--dry-run", action="store_true", help="Show the files that would be copied")
    parser.add_argument("--force", action="store_true", help="Replace colliding files after reviewing the dry run")
    args = parser.parse_args(argv)
    code, messages = install(ROOT, args.target, args.runtime, force=args.force, dry_run=args.dry_run)
    print("\n".join(messages))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
