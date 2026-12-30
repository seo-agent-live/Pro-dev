from pathlib import Path
import shutil
import tempfile
import unittest

from prodev_engine.engine import EngineError, ProjectStore
from prodev_engine.registry import Specialist, SpecialistRegistry

ROOT = Path(__file__).resolve().parents[1]


class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "app"
        self.project.mkdir()
        shutil.copytree(ROOT / ".agents/skills", self.project / ".agents/skills")
        self.registry = SpecialistRegistry.discover(self.project)
        self.store = ProjectStore.initialize(self.project, self.registry, "Test app")

    def test_registry_discovers_guides_and_selects_relevant_role(self):
        self.assertEqual(len(self.registry.names()), 10)
        self.assertEqual(self.registry.select("Add a SQL database schema migration").name, "database-engineer")
        self.assertEqual(self.registry.select("A new product idea").name, "product-architect")
        self.assertEqual(self.registry.select("Latest UI design review").name, "ui-ux-designer")

    def test_registry_is_extensible_from_skill_directories(self):
        custom = self.project / ".agents/skills/accessibility-engineer"
        custom.mkdir()
        (custom / "SKILL.md").write_text(
            "---\nname: accessibility-engineer\ndescription: Improve accessibility.\n---\n",
            encoding="utf-8",
        )
        found = SpecialistRegistry.discover(self.project)
        self.assertIn("accessibility-engineer", found.names())

    def test_handoff_does_not_claim_execution(self):
        task = self.store.add_task("Review accessibility", "Check keyboard access", "ui-ux-designer")
        self.store.assign(task["id"])
        loaded = ProjectStore(self.project, self.registry)._task(task["id"])
        self.assertEqual(loaded["status"], "assigned")
        self.assertFalse(loaded["handoffs"][0]["execution_claimed"])
        self.assertIsNone(loaded["implementation"])

    def test_dependencies_and_explicit_approval_gate(self):
        first = self.store.add_task("Design API", specialist="software-architect")
        second = self.store.add_task("Implement API", specialist="backend-engineer", dependencies=[first["id"]])
        self.store.assign(first["id"])
        self.store.assign(second["id"])
        with self.assertRaisesRegex(EngineError, "Dependencies must be complete"):
            self.store.start(second["id"])
        self.store.start(first["id"])
        self.store.implement(first["id"], "Defined endpoint contract", ["docs/api.md"])
        self.store.verify(first["id"], True, ["Contract review passed"])
        self.store.request_approval(first["id"])
        with self.assertRaisesRegex(EngineError, "Dependencies must be complete"):
            self.store.start(second["id"])
        self.store.approve(first["id"], "Project owner", "Approved contract")
        self.assertEqual(self.store.status_report()["ready"], [second["id"]])
        self.store.start(second["id"])
        self.assertEqual(self.store.get_task(second["id"])["status"], "in_progress")
        self.assertEqual(self.store.status_report()["ready"], [])

    def test_verification_needs_evidence_and_failure_does_not_complete(self):
        task = self.store.add_task("Add tests", specialist="qa-engineer")
        self.store.assign(task["id"])
        self.store.start(task["id"])
        self.store.implement(task["id"], "Added test cases", ["tests/test_feature.py"])
        with self.assertRaisesRegex(EngineError, "requires evidence"):
            self.store.verify(task["id"], True, [])
        failed = self.store.verify(task["id"], False, ["test command returned 1"], "One assertion failed")
        self.assertEqual(failed["status"], "failed")
        self.assertIsNone(failed["approval"])
        self.store.reopen(task["id"], "Fixed the assertion")
        self.store.implement(task["id"], "Corrected the test fixture", ["tests/test_feature.py"])
        self.store.verify(task["id"], True, ["test command returned 0"])
        self.store.request_approval(task["id"])
        self.store.approve(task["id"], "Maintainer")
        self.assertEqual(task["status"], "complete")

    def test_rejection_returns_work_for_changes_and_persists_history(self):
        task = self.store.add_task("Review code", specialist="code-reviewer")
        self.store.assign(task["id"])
        self.store.start(task["id"])
        self.store.implement(task["id"], "Refactored parser", ["parser.py"])
        self.store.verify(task["id"], True, ["unit tests passed"])
        self.store.request_approval(task["id"])
        self.store.reject(task["id"], "Maintainer", "Handle empty input")
        self.assertEqual(task["status"], "in_progress")
        state = ProjectStore(self.project, self.registry).state
        self.assertEqual(state["history"][-1]["event"], "approval_rejected")

    def test_invalid_task_inputs_are_rejected(self):
        with self.assertRaisesRegex(EngineError, "title must not be empty"):
            self.store.add_task("   ")
        with self.assertRaisesRegex(EngineError, "Unknown dependency"):
            self.store.add_task("Task", dependencies=["T-9999"])
        with self.assertRaisesRegex(ValueError, "Unknown specialist"):
            self.store.add_task("Task", specialist="unknown-role")

    def test_invalid_transition_is_rejected(self):
        task = self.store.add_task("Implement a page", specialist="frontend-engineer")
        with self.assertRaisesRegex(EngineError, "must be assigned"):
            self.store.start(task["id"])

    def test_corrupt_state_fails_with_actionable_error(self):
        self.store.state_path.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(EngineError, "expected a JSON object"):
            ProjectStore(self.project, self.registry)

    def test_tampered_skill_path_is_rejected_before_provider_context_load(self):
        task = self.store.add_task("Review API security", specialist="security-engineer")
        self.store.state["tasks"][0]["skill_path"] = "../../private/credentials.txt"
        self.store._save()
        with self.assertRaisesRegex(EngineError, "skill path does not match specialist"):
            ProjectStore(self.project, self.registry)

    def test_stale_store_cannot_overwrite_newer_project_state(self):
        stale = ProjectStore(self.project, self.registry)
        self.store.add_task("First writer")
        with self.assertRaisesRegex(EngineError, "changed in another process"):
            stale.add_task("Stale writer")
        reloaded = ProjectStore(self.project, self.registry)
        self.assertEqual([task["title"] for task in reloaded.state["tasks"]], ["First writer"])

    def test_malformed_dependency_types_fail_with_state_error(self):
        task = self.store.add_task("Validate state")
        self.store.state["tasks"][0]["dependencies"] = [[task["id"]]]
        self.store._atomic_write(self.store.state_path, self.store.state)
        with self.assertRaisesRegex(EngineError, "invalid dependencies"):
            ProjectStore(self.project, self.registry)


if __name__ == "__main__":
    unittest.main()
