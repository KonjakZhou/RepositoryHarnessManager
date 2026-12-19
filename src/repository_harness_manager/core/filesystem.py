"""Path validation, comparison, and atomic create primitives."""

from __future__ import annotations

import difflib
from hashlib import sha256

import os
from pathlib import Path, PurePath
import stat
import tempfile


class UnsafePathError(ValueError):
    """A requested path escapes the root or passes through a symlink."""


class FileConflictError(RuntimeError):
    """A destination exists with different content."""


def target_path(root: Path, relative: str | Path) -> Path:
    root = Path(root).resolve()
    name = PurePath(relative)
    if name.is_absolute() or not name.parts or any(part in ("", ".", "..") for part in name.parts):
        raise UnsafePathError(f"not a safe relative path: {relative}")
    target = root.joinpath(*name.parts)
    for part in (root, *[root.joinpath(*name.parts[:i]) for i in range(1, len(name.parts) + 1)]):
        if part.is_symlink():
            raise UnsafePathError(f"symlink in destination path: {part}")
    return target


def compare_file(path: Path, content: bytes) -> str:
    if path.is_symlink():
        return "conflict"
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            return "conflict"
        return "unchanged" if path.read_bytes() == content else "conflict"
    except FileNotFoundError:
        return "create"
    except (IsADirectoryError, NotADirectoryError, PermissionError):
        return "conflict"


def diff_file(path: Path, content: bytes) -> str:
    """Show a text diff against an existing file; binary input is unsupported."""
    before = path.read_text(encoding="utf-8").splitlines(keepends=True) if path.exists() else []
    after = content.decode("utf-8").splitlines(keepends=True)
    return "".join(difflib.unified_diff(before, after, fromfile=str(path), tofile="proposed"))


def atomic_create(path: Path, content: bytes) -> None:
    """Publish a complete new file without replacing an existing destination."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError as error:
            raise FileConflictError(f"destination already exists: {path}") from error
    finally:
        os.unlink(temporary)


def atomic_copy(source: Path, destination: Path) -> None:
    """Copy a source snapshot into a new destination without replacement."""
    atomic_create(destination, Path(source).read_bytes())


def atomic_replace_if_hash(path: Path, content: bytes, expected_sha256: str) -> None:
    """Replace a regular file only when its current content matches the baseline."""
    if path.is_symlink() or not path.is_file():
        raise FileConflictError(f"not a regular file: {path}")
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != expected_sha256:
            raise FileConflictError(f"file changed since preview: {path}")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

