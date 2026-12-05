"""Plan and safely apply a new or existing repository scaffold."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..adapters.stack import StackReport, inspect_stack
from ..core.git import GitStatus, inspect_git
from ..core.reporting import Report
from ..core.transaction import Transaction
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

    def preview(self) -> Report:
        return self.transaction.preview()

    def apply(self) -> Report:
        return self.transaction.apply()


def plan_install(
    mode: str, root: Path, *, name: str | None = None,
    profile: str = "auto", description: str = "",
) -> InstallPlan:
    if mode not in ("init", "adopt"):
        raise InstallError(f"unsupported mode: {mode}")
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
    bundle = render_base(name or root.name, selected_profile, description)
    git = inspect_git(root) if root.exists() else None
    return InstallPlan(mode, root, stack, git, Transaction(root, list(bundle.changes)))
