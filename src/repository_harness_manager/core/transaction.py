"""Preview and apply a set of new files without overwriting user content."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from .filesystem import FileConflictError, atomic_create, atomic_replace_if_hash, compare_file, target_path
from .reporting import FileResult, Report


@dataclass(frozen=True)
class FileChange:
    path: str
    content: bytes
    expected_sha256: str | None = None


class Transaction:
    def __init__(self, root: Path, changes: list[FileChange]):
        self.root = Path(root).resolve()
        self.changes = changes
        paths = [change.path for change in changes]
        if len(paths) != len(set(paths)):
            raise ValueError("duplicate destination in transaction")
        for path in paths:
            target_path(self.root, path)

    def preview(self) -> Report:
        results = []
        for change in self.changes:
            target = target_path(self.root, change.path)
            outcome = compare_file(target, change.content)
            if outcome == "conflict" and change.expected_sha256 is not None and target.is_file() and not target.is_symlink():
                if sha256(target.read_bytes()).hexdigest() == change.expected_sha256:
                    outcome = "update"
            if outcome == "create" and change.expected_sha256 is not None:
                outcome = "conflict"
            results.append(FileResult(change.path, outcome))
        return Report(results)

    def apply(self) -> Report:
        preview = self.preview()
        if preview.has_conflicts:
            raise FileConflictError(preview.to_text())
        applied: list[tuple[Path, bytes | None, bytes]] = []
        try:
            for change, result in zip(self.changes, preview.results):
                if result.outcome == "create":
                    target = target_path(self.root, change.path)
                    atomic_create(target, change.content)
                    applied.append((target, None, change.content))
                elif result.outcome == "update":
                    target = target_path(self.root, change.path)
                    original = target.read_bytes()
                    atomic_replace_if_hash(target, change.content, change.expected_sha256)
                    applied.append((target, original, change.content))
        except Exception:
            for target, original, content in reversed(applied):
                if target.is_file() and not target.is_symlink() and target.read_bytes() == content:
                    if original is None:
                        target.unlink()
                    else:
                        atomic_replace_if_hash(target, original, sha256(content).hexdigest())
            raise
        return Report([
            FileResult(item.path, "created" if item.outcome == "create" else
                       "updated" if item.outcome == "update" else "unchanged")
            for item in preview.results
        ])

