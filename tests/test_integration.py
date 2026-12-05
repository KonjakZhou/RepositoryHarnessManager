import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from repository_harness_manager.core.git import inspect_git
from repository_harness_manager.core.transaction import FileChange, Transaction


class IntegrationTests(unittest.TestCase):
    def test_cli_help_and_version(self):
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        module = "repository_harness_manager"
        for flag, expected in [("--help", "usage:"), ("--version", "0.1.0")]:
            result = subprocess.run([sys.executable, "-m", module, flag], capture_output=True, text=True, env=environment)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(expected, result.stdout)

    def test_git_status_after_transaction(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            initial = inspect_git(root)
            self.assertIsNotNone(initial)
            self.assertTrue(initial.clean)
            Transaction(root, [FileChange("docs/new.md", b"content")]).apply()
            changed = inspect_git(root / "docs")
            self.assertFalse(changed.clean)
            self.assertTrue(any("docs/new.md" in entry for entry in changed.entries))

    def test_git_status_handles_newline_in_filename(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "two\nlines.txt").write_text("content")
            status = inspect_git(root)
            self.assertEqual(len(status.entries), 1)
            self.assertIn("two\nlines.txt", status.entries[0])


if __name__ == "__main__":
    unittest.main()

