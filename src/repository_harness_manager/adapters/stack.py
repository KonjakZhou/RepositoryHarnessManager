"""Generic, Python, and Node.js project inspection without executing code."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import tomllib


_NODE_LOCKFILES = {
    "npm": ("package-lock.json", "npm-shrinkwrap.json"),
    "pnpm": ("pnpm-lock.yaml",),
    "yarn": ("yarn.lock",),
    "bun": ("bun.lock", "bun.lockb"),
}


@dataclass(frozen=True)
class StackReport:
    profile: str
    signals: tuple[str, ...]
    commands: tuple[str, ...]
    findings: tuple[str, ...]


def _node_package_manager(root: Path, data: dict, signals: list[str]) -> str:
    declared = data.get("packageManager")
    manager = declared.partition("@")[0] if isinstance(declared, str) else ""
    if manager in _NODE_LOCKFILES:
        signals.append(f"packageManager:{manager}")
    detected = []
    for candidate, lockfiles in _NODE_LOCKFILES.items():
        present = [name for name in lockfiles if (root / name).is_file()]
        if present:
            signals.extend(present)
            detected.append(candidate)
    if manager in _NODE_LOCKFILES:
        return manager
    return detected[0] if len(detected) == 1 else "npm"


def inspect_stack(root: Path) -> StackReport:
    root = Path(root)
    signals: list[str] = []
    commands: list[str] = []
    findings: list[str] = []
    python = False
    node = False
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        python = True
        signals.append("pyproject.toml")
        try:
            tomllib.loads(pyproject.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError) as error:
            findings.append(f"invalid pyproject.toml: {error}")
    for name in ("requirements.txt", "setup.py"):
        if (root / name).is_file():
            python = True
            signals.append(name)
    if (root / "tests").is_dir() and python:
        commands.append("python -m unittest discover -s tests")
    package = root / "package.json"
    if package.is_file():
        node = True
        signals.append("package.json")
        try:
            data = json.loads(package.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("root must be a JSON object")
            manager = _node_package_manager(root, data, signals)
            for name in ("tsconfig.json", "pnpm-workspace.yaml"):
                if (root / name).is_file():
                    signals.append(name)
            for name in ("electron", "react", "typescript", "vite"):
                if any(isinstance(deps, dict) and name in deps for deps in
                       (data.get("dependencies"), data.get("devDependencies"))):
                    signals.append(f"dependency:{name}")
            scripts = data.get("scripts", {})
            if not isinstance(scripts, dict):
                findings.append("package.json scripts must be an object")
            else:
                for key in ("test", "lint", "check", "build"):
                    if isinstance(scripts.get(key), str):
                        commands.append(f"{manager} run {key}")
        except (ValueError, UnicodeError) as error:
            findings.append(f"invalid package.json: {error}")
    if python and node:
        profile = "mixed"
    elif python:
        profile = "python"
    elif node:
        profile = "node"
    else:
        profile = "generic"
    return StackReport(profile, tuple(signals), tuple(commands), tuple(findings))
