"""Read-only Git repository inspection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess


class GitError(RuntimeError):
    pass


@dataclass(frozen=True)
class GitStatus:
    root: Path
    branch: str | None
    entries: tuple[str, ...]

    @property
    def clean(self) -> bool:
        return not self.entries


def inspect_git(path: Path) -> GitStatus | None:
    path = Path(path).resolve()
    try:
        probe = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=False,
        )
    except FileNotFoundError as error:
        raise GitError("Git executable is unavailable") from error
    if probe.returncode != 0:
        return None
    root = Path(probe.stdout.strip()).resolve()
    status = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain=v1", "--untracked-files=all", "-z"],
        capture_output=True, text=True, check=False,
    )
    branch = subprocess.run(
        ["git", "-C", str(root), "symbolic-ref", "--quiet", "--short", "HEAD"],
        capture_output=True, text=True, check=False,
    )
    if status.returncode != 0:
        raise GitError(status.stderr.strip() or "Git status failed")
    fields = status.stdout.split("\0")
    entries = []
    index = 0
    while index < len(fields) and fields[index]:
        entry = fields[index]
        if entry[:2] and ("R" in entry[:2] or "C" in entry[:2]):
            index += 1  # porcelain -z has an extra original path for rename/copy
            entry += " <- " + fields[index]
        entries.append(entry)
        index += 1
    return GitStatus(root, branch.stdout.strip() if branch.returncode == 0 else None,
                     tuple(entries))

