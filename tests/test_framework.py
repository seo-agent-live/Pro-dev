import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("pro_dev_validate", ROOT / "scripts" / "validate.py")
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)
INSTALL_SPEC = importlib.util.spec_from_file_location("pro_dev_install", ROOT / "scripts" / "install.py")
installer = importlib.util.module_from_spec(INSTALL_SPEC)
INSTALL_SPEC.loader.exec_module(installer)


class FrameworkTests(unittest.TestCase):
    def test_complete_framework_passes(self):
        report = validator.validate(ROOT)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.skill_count, 10)
        self.assertEqual(report.agent_count, 10)
        self.assertEqual(report.command_count, 9)
        self.assertEqual(report.workflow_count, 4)

    def test_skill_adapter_drift_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            copied = Path(temp) / "pro-dev"
            shutil.copytree(ROOT, copied, ignore=shutil.ignore_patterns("__pycache__", ".git"))
            target = copied / ".claude/skills/product-architect/SKILL.md"
            target.write_text(target.read_text(encoding="utf-8") + "\nDrift.\n", encoding="utf-8")
            report = validator.validate(copied)
            self.assertIn("Skill adapters have drifted: product-architect", report.errors)

    def test_missing_playbook_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            copied = Path(temp) / "pro-dev"
            shutil.copytree(ROOT, copied, ignore=shutil.ignore_patterns("__pycache__", ".git"))
            (copied / "commands/security.md").unlink()
            report = validator.validate(copied)
            self.assertTrue(any("Command playbooks must match" in error for error in report.errors))

    def test_installer_dry_run_does_not_write(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "app"
            code, messages = installer.install(ROOT, target, "codex", dry_run=True)
            self.assertEqual(code, 0)
            self.assertFalse(target.exists())
            self.assertIn("Would copy", messages[0])

    def test_installer_excludes_generated_bytecode_and_caches(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"
            (source / "prodev_engine/__pycache__").mkdir(parents=True)
            (source / "prodev_engine/__init__.py").write_text("", encoding="utf-8")
            (source / "prodev_engine/__pycache__/__init__.cpython-313.pyc").write_bytes(b"cache")
            files = {path.as_posix() for path in installer.collect_files(source, "codex")}
            self.assertIn("prodev_engine/__init__.py", files)
            self.assertFalse(any("__pycache__" in path or path.endswith(".pyc") for path in files))

    def test_installer_refuses_collisions_without_partial_copy(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "app"
            target.mkdir()
            (target / "AGENTS.md").write_text("existing user instructions", encoding="utf-8")
            code, messages = installer.install(ROOT, target, "codex")
            self.assertEqual(code, 1)
            self.assertEqual(list(target.iterdir()), [target / "AGENTS.md"])
            self.assertEqual((target / "AGENTS.md").read_text(encoding="utf-8"), "existing user instructions")
            self.assertIn("No files were copied", messages[0])

    def test_installer_copies_selected_runtime(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "app"
            code, _ = installer.install(ROOT, target, "codex")
            self.assertEqual(code, 0)
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertTrue((target / ".agents/skills/product-architect/SKILL.md").is_file())
            self.assertTrue((target / "prodev_engine/__main__.py").is_file())
            self.assertFalse((target / ".claude/agents/product-architect.md").exists())

    def test_installer_reports_file_directory_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "app"
            target.mkdir()
            (target / ".agents").write_text("blocks skill directory", encoding="utf-8")
            code, messages = installer.install(ROOT, target, "codex", force=True)
            self.assertEqual(code, 1)
            self.assertIn(".agents", messages[1])

    def test_shared_contract_has_approval_boundaries(self):
        contract = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Approval boundaries", contract)
        self.assertIn("pushing commits", contract)


if __name__ == "__main__":
    unittest.main()
