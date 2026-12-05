"""Generic, Python, and Node.js project inspection without executing code."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class StackReport:
    profile: str
    signals: tuple[str, ...]
    commands: tuple[str, ...]
    findings: tuple[str, ...]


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
            scripts = data.get("scripts", {})
            if not isinstance(scripts, dict):
                findings.append("package.json scripts must be an object")
            else:
                for key in ("test", "lint", "build"):
                    if isinstance(scripts.get(key), str):
                        commands.append(f"npm run {key}")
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
