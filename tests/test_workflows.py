import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from repository_harness_manager.adapters.stack import inspect_stack
from repository_harness_manager.core.filesystem import FileConflictError
from repository_harness_manager.workflows.health import inspect_repository
from repository_harness_manager.workflows.install import plan_install
from repository_harness_manager.workflows.sync import plan_sync


MODULE = "repository_harness_manager"


def cli(*args):
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    return subprocess.run([sys.executable, "-m", MODULE, *map(str, args)], capture_output=True, text=True, env=environment)


class WorkflowTests(unittest.TestCase):
    def test_init_doctor_status_sync_and_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new-project"
            preview = cli("init", root, "--json")
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertFalse(root.exists())
            self.assertFalse(json.loads(preview.stdout)["applied"])
            applied = cli("init", root, "--apply", "--json")
            self.assertEqual(applied.returncode, 0, applied.stderr)
            self.assertTrue((root / ".harness/project.json").is_file())
            self.assertEqual(cli("doctor", root).returncode, 0)
            self.assertEqual(json.loads(cli("doctor", root, "--json").stdout)["findings"], [])
            self.assertIn("new-project", cli("status", root).stdout)
            self.assertIn("No active task", cli("resume", root).stdout)
            config_path = root / ".harness/project.json"
            config = json.loads(config_path.read_text())
            config["modules"].append({"id": "identity", "name": "Identity", "path": "src/identity",
                                      "responsibility": "Identity records", "layer": "domain", "depends_on": [],
                                      "status": "proposed", "confidence": "inferred"})
            config_path.write_text(json.dumps(config))
            sync_preview = cli("sync", root, "--json")
            self.assertEqual(sync_preview.returncode, 0, sync_preview.stderr)
            self.assertEqual(json.loads(sync_preview.stdout)["results"][0]["outcome"], "update")
            self.assertNotIn("identity", (root / "docs/architecture/modules.md").read_text())
            self.assertEqual(cli("sync", root, "--apply").returncode, 0)
            self.assertIn("identity", (root / "docs/architecture/modules.md").read_text())
            self.assertEqual(cli("sync", root, "--apply").returncode, 0)
            self.assertEqual(cli("doctor", root).returncode, 0)
            self.assertFalse(any(item["code"] == "managed-modified" for item in json.loads(cli("doctor", root, "--json").stdout)["findings"]))
            state_path = root / ".harness/state.json"
            state = json.loads(state_path.read_text())
            state["active_task"] = "feature-1"
            state_path.write_text(json.dumps(state))
            (root / ".harness/tasks/feature-1.md").write_text("# Next step\nRun tests.\n")
            resumed = cli("resume", root, "--json")
            self.assertEqual(resumed.returncode, 0)
            self.assertIn("Run tests.", json.loads(resumed.stdout)["task"])

    def test_doctor_reports_unregistered_source_path(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan_install("adopt", root).apply()
            (root / "src" / "new_area").mkdir(parents=True)
            report = inspect_repository(root)
            self.assertTrue(report.healthy)
            self.assertTrue(any(item.code == "unregistered-path" for item in report.findings))

    def test_adopt_python_node_and_conflict_preserves_user_work(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "README.md").write_text("user readme")
            (root / "package.json").write_text('{"scripts":{"test":"node test.js"}}')
            self.assertEqual(inspect_stack(root).profile, "node")
            plan = plan_install("adopt", root)
            self.assertEqual(plan.stack.commands, ("npm run test",))
            self.assertEqual(plan.apply().results[0].outcome, "created")
            self.assertEqual((root / "README.md").read_text(), "user readme")
            self.assertEqual(json.loads((root / ".harness/project.json").read_text())["project"]["profile"], "node")
            self.assertEqual(cli("doctor", root).returncode, 0)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "pyproject.toml").write_text("[project]\nname='sample'\n")
            (root / "tests").mkdir()
            (root / "tests/test_sample.py").write_text("import unittest\nclass Sample(unittest.TestCase):\n    def test_ok(self): self.assertTrue(True)\n")
            self.assertEqual(inspect_stack(root).profile, "python")
            self.assertIn("python -m unittest", inspect_stack(root).commands[0])
            self.assertEqual(cli("adopt", root, "--apply").returncode, 0)
            self.assertEqual(json.loads((root / ".harness/project.json").read_text())["project"]["profile"], "python")
            self.assertEqual(cli("doctor", root).returncode, 0)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "pyproject.toml").write_text("[project]\nname='sample'\n")
            (root / "AGENTS.md").write_text("user instructions")
            self.assertEqual(inspect_stack(root).profile, "python")
            result = cli("adopt", root, "--apply")
            self.assertEqual(result.returncode, 3)
            self.assertEqual((root / "AGENTS.md").read_text(), "user instructions")
            self.assertFalse((root / ".harness/project.json").exists())

    def test_sync_rejects_user_modified_index(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan_install("adopt", root).apply()
            config_path = root / ".harness/project.json"
            config = json.loads(config_path.read_text())
            config["modules"].append({"id": "core", "name": "Core", "path": "src/core",
                                      "responsibility": "Core rules", "layer": "domain", "depends_on": [],
                                      "status": "proposed", "confidence": "inferred"})
            config_path.write_text(json.dumps(config))
            index = root / "docs/architecture/modules.md"
            index.write_text("user edited index")
            plan = plan_sync(root)
            self.assertTrue(plan.preview().has_conflicts)
            with self.assertRaises(FileConflictError):
                plan.apply()
            self.assertEqual(index.read_text(), "user edited index")

    def test_profile_detection_mixed_and_invalid_manifests(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "pyproject.toml").write_text("[project]\nname='sample'\n")
            (root / "package.json").write_text("not json")
            stack = inspect_stack(root)
            self.assertEqual(stack.profile, "mixed")
            self.assertTrue(stack.findings)
            plan_install("adopt", root).apply()
            report = inspect_repository(root)
            self.assertFalse(report.healthy)

    def test_python_and_node_dependency_drift_is_reported(self):
        for profile, marker, first_file, source in (
            ("python", ("pyproject.toml", "[project]\nname='sample'\n"), "a/use.py", "import b\n"),
            ("node", ("package.json", '{"name":"sample"}'), "a/use.js", "import value from '../b/index.js';\n"),
        ):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / marker[0]).write_text(marker[1])
                (root / "src/a").mkdir(parents=True)
                (root / "src/b").mkdir(parents=True)
                (root / "src" / first_file).write_text(source)
                plan_install("adopt", root).apply()
                config_path = root / ".harness/project.json"
                config = json.loads(config_path.read_text())
                for module_id in ("a", "b"):
                    config["modules"].append({"id": module_id, "name": module_id, "path": f"src/{module_id}",
                                              "responsibility": module_id, "layer": "domain", "depends_on": [],
                                              "status": "approved", "confidence": "confirmed"})
                config_path.write_text(json.dumps(config))
                report = inspect_repository(root)
                self.assertTrue(any(item.code == "dependency-drift" for item in report.findings))


if __name__ == "__main__":
    unittest.main()
