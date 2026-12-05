import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from repository_harness_manager.core.config import (
    ConfigError, ProjectConfig, load_config, save_config,
)
from repository_harness_manager.core.filesystem import (
    FileConflictError, UnsafePathError, atomic_copy, atomic_create, diff_file, target_path,
)
from repository_harness_manager.core.reporting import FileResult, Report
from repository_harness_manager.core.transaction import FileChange, Transaction


class CoreTests(unittest.TestCase):
    def test_transaction_preview_apply_and_idempotence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            operation = Transaction(root, [FileChange("docs/a.md", b"hello")])
            self.assertEqual(operation.preview().results[0].outcome, "create")
            self.assertEqual(operation.apply().results[0].outcome, "created")
            self.assertEqual((root / "docs/a.md").read_bytes(), b"hello")
            self.assertEqual(operation.apply().results[0].outcome, "unchanged")

    def test_conflict_prevents_all_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "existing").write_bytes(b"user work")
            operation = Transaction(root, [FileChange("new", b"new"), FileChange("existing", b"replacement")])
            self.assertTrue(operation.preview().has_conflicts)
            with self.assertRaises(FileConflictError):
                operation.apply()
            self.assertFalse((root / "new").exists())
            self.assertEqual((root / "existing").read_bytes(), b"user work")

    def test_atomic_create_does_not_replace(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "file"
            atomic_create(path, b"first")
            with self.assertRaises(FileConflictError):
                atomic_create(path, b"second")
            self.assertEqual(path.read_bytes(), b"first")

    def test_copy_and_diff(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "source").write_text("old\n")
            atomic_copy(root / "source", root / "destination")
            self.assertEqual((root / "destination").read_text(), "old\n")
            self.assertIn("+new", diff_file(root / "destination", b"new\n"))
            with self.assertRaises(FileConflictError):
                atomic_copy(root / "source", root / "destination")

    def test_later_write_failure_rolls_back_created_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            operation = Transaction(root, [FileChange("first", b"one"), FileChange("second", b"two")])
            real_create = atomic_create
            def fail_second(path, content):
                if path.name == "second":
                    raise OSError("simulated write failure")
                real_create(path, content)
            with patch("repository_harness_manager.core.transaction.atomic_create", side_effect=fail_second):
                with self.assertRaises(OSError):
                    operation.apply()
            self.assertFalse((root / "first").exists())

    def test_hash_guarded_update(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "managed.md"
            path.write_bytes(b"original")
            baseline = hashlib.sha256(b"original").hexdigest()
            operation = Transaction(root, [FileChange("managed.md", b"revised", baseline)])
            self.assertEqual(operation.preview().results[0].outcome, "update")
            self.assertEqual(operation.apply().results[0].outcome, "updated")
            self.assertEqual(path.read_bytes(), b"revised")
            self.assertEqual(operation.apply().results[0].outcome, "unchanged")
            path.write_bytes(b"user edit")
            with self.assertRaises(FileConflictError):
                operation.apply()

    def test_failed_second_update_restores_first(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "first").write_bytes(b"old one")
            (root / "second").write_bytes(b"old two")
            operation = Transaction(root, [
                FileChange("first", b"new one", hashlib.sha256(b"old one").hexdigest()),
                FileChange("second", b"new two", hashlib.sha256(b"old two").hexdigest()),
            ])
            from repository_harness_manager.core.filesystem import atomic_replace_if_hash
            def fail_second(path, content, expected):
                if path.name == "second":
                    raise OSError("simulated failure")
                atomic_replace_if_hash(path, content, expected)
            with patch("repository_harness_manager.core.transaction.atomic_replace_if_hash", side_effect=fail_second):
                with self.assertRaises(OSError):
                    operation.apply()
            self.assertEqual((root / "first").read_bytes(), b"old one")
            self.assertEqual((root / "second").read_bytes(), b"old two")

    def test_config_rejects_dependency_cycle(self):
        base = {"schema_version": 1,
                "project": {"name": "x", "description": "", "type": "unspecified", "profile": "generic", "agent": "codex"},
                "architecture": {"style": "undecided", "status": "unreviewed", "approved_at": None},
                "modules": []}
        for name, dependency in (("one", "two"), ("two", "one")):
            base["modules"].append({"id": name, "name": name, "path": f"src/{name}", "responsibility": name,
                                    "layer": "domain", "depends_on": [dependency], "status": "proposed", "confidence": "inferred"})
        with self.assertRaises(ConfigError):
            ProjectConfig.from_dict(base)

    def test_rejects_escape_symlink_and_duplicate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(UnsafePathError):
                target_path(root, "../outside")
            (root / "link").symlink_to(root.parent, target_is_directory=True)
            with self.assertRaises(UnsafePathError):
                target_path(root, "link/file")
            with self.assertRaises(ValueError):
                Transaction(root, [FileChange("same", b"a"), FileChange("same", b"b")])

    def test_config_version_validation_and_save(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = ProjectConfig(1, {"name": "Example", "description": "", "type": "unspecified", "profile": "generic", "agent": "codex"},
                                   {"style": "undecided", "status": "unreviewed", "approved_at": None}, [])
            save_config(root, "project.json", config)
            self.assertEqual(load_config(root / "project.json"), config)
            (root / "project.json").write_text('{"schema_version": 99, "project": {"name": "X"}}')
            with self.assertRaises(ConfigError):
                load_config(root / "project.json")
            with self.assertRaises(FileConflictError):
                save_config(root, "project.json", config)

    def test_report_serialization(self):
        report = Report([FileResult("a", "conflict", "exists")])
        self.assertTrue(report.has_conflicts)
        self.assertEqual(json.loads(report.to_json())["results"][0]["path"], "a")
        self.assertIn("conflict: a", report.to_text())

