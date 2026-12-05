"""Versioned JSON project configuration."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from .transaction import FileChange, Transaction


CONFIG_VERSION = 1


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class ProjectConfig:
    schema_version: int
    project: dict[str, str]
    architecture: dict[str, Any]
    modules: list[dict[str, Any]]

    @property
    def name(self) -> str:
        return self.project["name"]

    @classmethod
    def from_dict(cls, value: object) -> "ProjectConfig":
        if not isinstance(value, dict):
            raise ConfigError("config must be a JSON object")
        if value.get("schema_version") != CONFIG_VERSION or isinstance(value.get("schema_version"), bool):
            raise ConfigError(f"unsupported schema version; expected {CONFIG_VERSION}")
        project = value.get("project")
        if not isinstance(project, dict) or not isinstance(project.get("name"), str) or not project["name"].strip():
            raise ConfigError("project.name must be a nonempty string")
        for field in ("description", "type", "profile", "agent"):
            if not isinstance(project.get(field), str):
                raise ConfigError(f"project.{field} must be a string")
        architecture = value.get("architecture")
        if not isinstance(architecture, dict) or not isinstance(architecture.get("style"), str) or not isinstance(architecture.get("status"), str):
            raise ConfigError("architecture must include string style and status")
        if architecture.get("approved_at") is not None and not isinstance(architecture.get("approved_at"), str):
            raise ConfigError("architecture.approved_at must be a string or null")
        modules = value.get("modules")
        if not isinstance(modules, list):
            raise ConfigError("modules must be a list")
        ids = set()
        for module in modules:
            if not isinstance(module, dict):
                raise ConfigError("each module must be an object")
            for field in ("id", "name", "path", "responsibility", "layer", "status", "confidence"):
                if not isinstance(module.get(field), str) or not module[field].strip():
                    raise ConfigError(f"module.{field} must be a nonempty string")
            if module["id"] in ids:
                raise ConfigError(f"duplicate module id: {module['id']}")
            ids.add(module["id"])
            path = Path(module["path"])
            if path.is_absolute() or ".." in path.parts:
                raise ConfigError(f"unsafe module path: {module['path']}")
            if not isinstance(module.get("depends_on"), list) or not all(isinstance(item, str) for item in module["depends_on"]):
                raise ConfigError("module.depends_on must be a list of IDs")
        for module in modules:
            if any(dependency not in ids for dependency in module["depends_on"]):
                raise ConfigError(f"unknown dependency in module {module['id']}")
            if len(module["depends_on"]) != len(set(module["depends_on"])):
                raise ConfigError(f"duplicate dependency in module {module['id']}")
        graph = {module["id"]: module["depends_on"] for module in modules}
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(module_id: str) -> None:
            if module_id in visiting:
                raise ConfigError(f"module dependency cycle at {module_id}")
            if module_id in visited:
                return
            visiting.add(module_id)
            for dependency in graph[module_id]:
                visit(dependency)
            visiting.remove(module_id)
            visited.add(module_id)

        for module_id in graph:
            visit(module_id)
        return cls(CONFIG_VERSION, project, architecture, modules)


def load_config(path: Path) -> ProjectConfig:
    try:
        return ProjectConfig.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
    except (json.JSONDecodeError, UnicodeError) as error:
        raise ConfigError(f"invalid JSON config: {path}") from error


def config_change(relative: str, config: ProjectConfig) -> FileChange:
    ProjectConfig.from_dict(asdict(config))
    content = (json.dumps(asdict(config), indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return FileChange(relative, content)


def save_config(root: Path, relative: str, config: ProjectConfig):
    return Transaction(root, [config_change(relative, config)]).apply()

