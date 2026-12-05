import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest

from repository_harness_manager.core.config import load_config
from repository_harness_manager.core.filesystem import FileConflictError
from repository_harness_manager.core.transaction import Transaction
from repository_harness_manager.templates.renderer import TemplateError, render_base


class TemplateTests(unittest.TestCase):
    def test_render_and_materialize_example_repository(self):
        bundle = render_base("example-project")
        self.assertEqual(bundle.version, "0.1.0")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            report = Transaction(root, list(bundle.changes)).preview()
            self.assertFalse(report.has_conflicts)
            self.assertEqual(len(report.results), len(bundle.changes))
            Transaction(root, list(bundle.changes)).apply()
            self.assertEqual(load_config(root / ".harness/project.json").name, "example-project")
            self.assertTrue((root / "AGENTS.md").is_file())
            self.assertTrue((root / ".agents/skills/implement/SKILL.md").is_file())
            self.assertTrue((root / "docs/architecture/overview.md").is_file())
            self.assertFalse((root / "CLAUDE.md").exists())
            manifest = json.loads((root / ".harness/managed-files.json").read_text())
            self.assertEqual(manifest["template_version"], bundle.version)
            self.assertEqual(len(manifest["files"]), len(bundle.changes) - 1)
            for item in manifest["files"]:
                self.assertEqual(hashlib.sha256((root / item["path"]).read_bytes()).hexdigest(), item["sha256"])
            for item in bundle.changes:
                if item.path.endswith(".md"):
                    for link in re.findall(r"\[[^]]+\]\(([^)]+)\)", item.content.decode("utf-8")):
                        self.assertTrue((root / item.path).parent.joinpath(link).exists(), f"broken link in {item.path}: {link}")
                if item.path.endswith("SKILL.md"):
                    self.assertTrue(item.content.startswith(b"---\nname: "))
            self.assertTrue(all(result.outcome == "unchanged" for result in Transaction(root, list(bundle.changes)).apply().results))

    def test_existing_user_file_blocks_bundle(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "AGENTS.md").write_text("user instructions")
            operation = Transaction(root, list(render_base("example").changes))
            self.assertTrue(operation.preview().has_conflicts)
            with self.assertRaises(FileConflictError):
                operation.apply()
            self.assertEqual((root / "AGENTS.md").read_text(), "user instructions")
            self.assertFalse((root / ".harness/project.json").exists())

    def test_project_name_is_json_escaped_and_invalid_name_rejected(self):
        bundle = render_base('A "quoted" project')
        config = next(item for item in bundle.changes if item.path == ".harness/project.json")
        self.assertEqual(json.loads(config.content)["project"]["name"], 'A "quoted" project')
        with self.assertRaises(TemplateError):
            render_base("bad\nname")


if __name__ == "__main__":
    unittest.main()
