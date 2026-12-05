"""Read-only repository health, status, and task recovery."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import re

from ..adapters.stack import StackReport, inspect_stack
from ..adapters.dependencies import observed_dependencies
from ..core.config import ConfigError, ProjectConfig, load_config
from ..core.git import GitStatus, inspect_git
from ..core.filesystem import target_path, UnsafePathError


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    path: str
    message: str


@dataclass(frozen=True)
class HealthReport:
    root: Path
    stack: StackReport
    git: GitStatus | None
    config: ProjectConfig | None
    state: dict | None
    findings: tuple[Finding, ...]

    @property
    def healthy(self) -> bool:
        return not any(item.severity == "error" for item in self.findings)

    def to_dict(self) -> dict:
        return {
            "root": str(self.root), "healthy": self.healthy,
            "stack": asdict(self.stack),
            "git": None if self.git is None else {"root": str(self.git.root), "branch": self.git.branch, "clean": self.git.clean, "entries": self.git.entries},
            "project": None if self.config is None else {"name": self.config.name, "profile": self.config.project["profile"], "modules": len(self.config.modules)},
            "active_task": None if self.state is None else self.state.get("active_task"),
            "findings": [asdict(item) for item in self.findings],
        }


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def inspect_repository(root: Path) -> HealthReport:
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"repository directory does not exist: {root}")
    stack = inspect_stack(root)
    git = inspect_git(root)
    findings: list[Finding] = [Finding("error", "stack", "", message) for message in stack.findings]
    config = None
    try:
        config = load_config(target_path(root, ".harness/project.json"))
    except (ConfigError, OSError, UnsafePathError) as error:
        findings.append(Finding("error", "config", ".harness/project.json", str(error)))
    if config is not None:
        if config.project["profile"] != stack.profile and stack.profile != "generic":
            findings.append(Finding("warning", "profile-drift", ".harness/project.json", f"recorded {config.project['profile']}, detected {stack.profile}"))
        for module in config.modules:
            if module["status"] == "approved":
                try:
                    path = target_path(root, module["path"])
                    if not path.exists():
                        findings.append(Finding("error", "module-missing", module["path"], f"approved module {module['id']} path is missing"))
                except UnsafePathError as error:
                    findings.append(Finding("error", "module-path", module["path"], str(error)))
        observed, scan_errors = observed_dependencies(root, config.modules, stack.profile)
        declared = {(item["id"], dependency) for item in config.modules for dependency in item["depends_on"]}
        for source_id, target_id in sorted(observed - declared):
            findings.append(Finding("warning", "dependency-drift", ".harness/project.json", f"code in {source_id} references {target_id}, but the registry does not declare it"))
        for error in scan_errors:
            findings.append(Finding("warning", "dependency-scan", "", error))
    manifest_path = root / ".harness/managed-files.json"
    try:
        manifest_path = target_path(root, ".harness/managed-files.json")
        manifest = _read_json(manifest_path)
        if not isinstance(manifest, dict) or manifest.get("schema_version") != 1 or not isinstance(manifest.get("files"), list):
            raise ValueError("invalid managed-files schema")
        paths = set()
        for item in manifest["files"]:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("sha256"), str):
                raise ValueError("invalid managed file record")
            if item["path"] in paths or item.get("mode") not in (None, "managed", "editable"):
                raise ValueError("duplicate path or invalid file mode in manifest")
            paths.add(item["path"])
            try:
                target = target_path(root, item["path"])
                if not target.is_file():
                    findings.append(Finding("error", "managed-missing", item["path"], "managed file is missing"))
                elif item.get("mode") != "editable" and sha256(target.read_bytes()).hexdigest() != item["sha256"]:
                    findings.append(Finding("warning", "managed-modified", item["path"], "file differs from recorded template content"))
            except UnsafePathError as error:
                findings.append(Finding("error", "managed-path", item["path"], str(error)))
    except (OSError, ValueError, TypeError, UnsafePathError) as error:
        findings.append(Finding("error", "manifest", ".harness/managed-files.json", str(error)))
    state = None
    try:
        state = _read_json(target_path(root, ".harness/state.json"))
        if not isinstance(state, dict) or state.get("schema_version") != 1 or "active_task" not in state:
            raise ValueError("invalid task state schema")
        task = state["active_task"]
        if task is not None:
            if not isinstance(task, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", task):
                raise ValueError("active_task must be a safe task ID")
            if not (root / ".harness/tasks" / f"{task}.md").is_file():
                findings.append(Finding("error", "task-missing", f".harness/tasks/{task}.md", "active task record is missing"))
    except (OSError, ValueError, TypeError, UnsafePathError) as error:
        state = None
        findings.append(Finding("error", "state", ".harness/state.json", str(error)))
    for relative in ("AGENTS.md", "docs/index.md", "docs/product/brief.md", "docs/architecture/overview.md", "docs/operations/development.md"):
        if not (root / relative).is_file():
            findings.append(Finding("error", "required-missing", relative, "required repository document is missing"))
    if config is not None:
        registered = {module["path"].rstrip("/") for module in config.modules}
        source = root / "src"
        if source.is_dir() and not source.is_symlink():
            for child in source.iterdir():
                if child.is_dir() and not child.is_symlink() and not child.name.startswith(".") and child.name != "__pycache__":
                    relative = f"src/{child.name}"
                    if not any(path == relative or path.startswith(relative + "/") or relative.startswith(path + "/") for path in registered):
                        findings.append(Finding("warning", "unregistered-path", relative, "source directory has no module registry entry; review its role"))
    return HealthReport(root, stack, git, config, state, tuple(findings))


def resume_context(root: Path) -> dict:
    report = inspect_repository(root)
    if report.state is None:
        return {"active_task": None, "message": "Task state is unavailable", "repository": report.to_dict()}
    task_id = None if report.state is None else report.state.get("active_task")
    if not task_id:
        return {"active_task": None, "message": "No active task", "repository": report.to_dict()}
    task_path = report.root / ".harness/tasks" / f"{task_id}.md"
    if not task_path.is_file() or task_path.is_symlink():
        return {"active_task": task_id, "message": "Active task record is unavailable", "repository": report.to_dict()}
    return {"active_task": task_id, "task": task_path.read_text(encoding="utf-8"), "repository": report.to_dict()}
