"""Plan and safely apply a new or existing repository scaffold."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from ..adapters.stack import StackReport, inspect_stack
from ..core.filesystem import target_path
from ..core.git import GitStatus, inspect_git
from ..core.manifest import MANIFEST_PATH, parse_manifest
from ..core.reporting import Report
from ..core.transaction import FileChange, Transaction
from ..templates.renderer import render_base


class InstallError(ValueError):
    pass


@dataclass(frozen=True)
class InstallPlan:
    mode: str
    root: Path
    stack: StackReport
    git: GitStatus | None
    transaction: Transaction
    preserved_agents: bool = False

    def preview(self) -> Report:
        return self.transaction.preview()

    def apply(self) -> Report:
        return self.transaction.apply()

    def selected(self, choices: dict[str, str], *, hashes: dict[str, str] | None = None) -> Transaction:
        manifest_name = MANIFEST_PATH
        manifest_path = target_path(self.root, manifest_name)
        original = None
        template_manifest = next(change for change in self.transaction.changes if change.path == manifest_name)
        template_records = {item["path"]: item for item in json.loads(template_manifest.content)["files"]}
        if manifest_path.exists():
            if manifest_path.is_symlink() or not manifest_path.is_file():
                raise InstallError("管理清单不是普通文件，请先修复")
            original = manifest_path.read_bytes()
            manifest = parse_manifest(original)
            by_path = {item["path"]: item for item in manifest["files"]}
        else:
            manifest = json.loads(template_manifest.content)
            by_path = {}
        changes = []
        for change in self.transaction.changes:
            if change.path == manifest_name:
                continue
            if choices.get(change.path) == "skip":
                continue
            changes.append(change)
            if change.path in template_records:
                by_path[change.path] = template_records[change.path]
            elif change.path not in by_path:
                by_path[change.path] = {"path": change.path, "sha256": sha256(change.content).hexdigest(), "mode": "managed"}
        if not changes:
            return Transaction(self.root, [])
        if original is not None and manifest["files"] == list(by_path.values()):
            return Transaction(self.root, changes).with_choices(choices, hashes=hashes)
        manifest["files"] = list(by_path.values())
        content = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
        if original != content:
            changes.append(FileChange(manifest_name, content, sha256(original).hexdigest() if original else None))
        return Transaction(self.root, changes).with_choices(choices, hashes=hashes)


def plan_install(
    mode: str, root: Path, *, name: str | None = None,
    profile: str = "auto", description: str = "", keep_agents: bool = False,
) -> InstallPlan:
    if mode not in ("init", "adopt"):
        raise InstallError(f"unsupported mode: {mode}")
    if keep_agents and mode != "adopt":
        raise InstallError("keep_agents is only supported when adopting an existing project")
    root = Path(root).expanduser().resolve()
    if mode == "init":
        if root.exists() and not root.is_dir():
            raise InstallError("init target is not a directory")
        if root.exists() and any(child.name != ".git" for child in root.iterdir()):
            raise InstallError("init target must be empty (apart from .git); use adopt for existing work")
    elif not root.is_dir():
        raise InstallError("adopt target must be an existing directory")
    stack = inspect_stack(root)
    selected_profile = stack.profile if profile == "auto" else profile
    preserved_agents = keep_agents and target_path(root, "AGENTS.md").is_file()
    bundle = render_base(name or root.name, selected_profile, description, include_agents=not preserved_agents)
    git = inspect_git(root) if root.exists() else None
    return InstallPlan(mode, root, stack, git, Transaction(root, list(bundle.changes)), preserved_agents)
