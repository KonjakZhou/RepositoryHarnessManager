"""Propose and safely refresh the derived module index."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from ..core.filesystem import target_path
from ..core.manifest import MANIFEST_PATH, parse_manifest
from ..core.reporting import Report
from ..core.transaction import FileChange, Transaction
from .health import HealthReport, inspect_repository


INDEX_PATH = "docs/architecture/modules.md"


def module_index(modules: list[dict]) -> bytes:
    if not modules:
        return ("# Module index\n\nThis is a derived view of the `modules` array in `.harness/project.json`. The initial registry is empty. Regenerate or update this index from the registry after approved changes; do not define modules independently here.\n").encode()
    rows = ["# Module index", "", "Derived from `.harness/project.json`. Edit the registry before updating this index.", "", "| ID | Path | Responsibility | Status | Dependencies |", "| --- | --- | --- | --- | --- |"]
    for module in sorted(modules, key=lambda item: item["id"]):
        cells = [module["id"], module["path"], module["responsibility"], module["status"], ", ".join(module["depends_on"]) or "—"]
        rows.append("| " + " | ".join(str(cell).replace("|", "\\|").replace("\n", " ") for cell in cells) + " |")
    return ("\n".join(rows) + "\n").encode("utf-8")


@dataclass(frozen=True)
class SyncPlan:
    root: Path
    health: HealthReport
    transaction: Transaction

    def preview(self) -> Report:
        return self.transaction.preview()

    def apply(self) -> Report:
        return self.transaction.apply()


def plan_sync(root: Path) -> SyncPlan:
    health = inspect_repository(root)
    if health.config is None:
        raise ValueError("project configuration is invalid")
    root = health.root
    manifest_path = target_path(root, MANIFEST_PATH)
    try:
        original_manifest = manifest_path.read_bytes()
        manifest = parse_manifest(original_manifest)
        records = manifest["files"]
        record = next(item for item in records if item["path"] == INDEX_PATH)
        baseline = record["sha256"]
    except (OSError, StopIteration) as error:
        raise ValueError(f"请检查 {MANIFEST_PATH} 是否可读取且包含模块索引记录") from error
    desired = module_index(health.config.modules)
    index_path = target_path(root, INDEX_PATH)
    if index_path.is_file() and index_path.read_bytes() == desired and baseline == sha256(desired).hexdigest():
        changes: list[FileChange] = []
    else:
        record["sha256"] = sha256(desired).hexdigest()
        revised = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        changes = [
            FileChange(INDEX_PATH, desired, baseline if index_path.exists() else None),
            FileChange(MANIFEST_PATH, revised, sha256(original_manifest).hexdigest()),
        ]
    return SyncPlan(root, health, Transaction(root, changes))
