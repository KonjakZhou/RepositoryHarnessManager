"""Load and render bundled text assets without writing a destination repository."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from importlib import resources
import json
import re

from ..core.transaction import FileChange


class TemplateError(ValueError):
    pass


_PACKAGE = "repository_harness_manager.templates.base"
_TOKEN = re.compile(r"\{\{([A-Z_]+)\}\}")
_EDITABLE = {
    ".harness/project.json", ".harness/state.json", "docs/product/brief.md",
    "docs/architecture/overview.md", "docs/architecture/boundaries.md",
    "docs/operations/development.md",
}


@dataclass(frozen=True)
class TemplateBundle:
    version: str
    changes: tuple[FileChange, ...]


def render_base(
    project_name: str, profile: str = "generic", description: str = "", *, include_agents: bool = True,
) -> TemplateBundle:
    """Return proposed files, including a hash manifest for later safe updates."""
    if not isinstance(project_name, str) or not project_name.strip() or any(ord(c) < 32 for c in project_name):
        raise TemplateError("project name must be a nonempty single line")
    if profile not in ("generic", "python", "node", "mixed"):
        raise TemplateError(f"unsupported profile: {profile}")
    if not isinstance(description, str) or any(ord(c) < 32 and c not in "\t\n" for c in description):
        raise TemplateError("description contains control characters")
    root = resources.files(_PACKAGE)
    manifest = json.loads(root.joinpath("manifest.json").read_text(encoding="utf-8"))
    version = manifest["template_version"]
    names = manifest["files"]
    if len(names) != len(set(names)) or ".harness/managed-files.json" in names:
        raise TemplateError("invalid template manifest")
    replacements = {
        "PROJECT_NAME": project_name,
        "PROJECT_NAME_JSON": json.dumps(project_name, ensure_ascii=False),
        "PROFILE_JSON": json.dumps(profile),
        "DESCRIPTION_JSON": json.dumps(description, ensure_ascii=False),
        "TEMPLATE_VERSION_JSON": json.dumps(version),
    }
    changes = []
    for name in names:
        if name.startswith("/") or ".." in name.split("/") or not name:
            raise TemplateError(f"unsafe template path: {name}")
        if name == "AGENTS.md" and not include_agents:
            continue
        content = root.joinpath(*name.split("/")).read_text(encoding="utf-8")
        tokens = set(_TOKEN.findall(content))
        unknown = tokens - replacements.keys()
        if unknown:
            raise TemplateError(f"unknown placeholders in {name}: {sorted(unknown)}")
        for token in tokens:
            content = content.replace("{{" + token + "}}", replacements[token])
        if _TOKEN.search(content):
            raise TemplateError(f"unresolved placeholders in {name}")
        changes.append(FileChange(name, content.encode("utf-8")))
    managed = {
        "schema_version": 1,
        "template_version": version,
        "files": [{"path": item.path, "sha256": sha256(item.content).hexdigest(),
                   "mode": "editable" if item.path in _EDITABLE else "managed"} for item in changes],
    }
    changes.append(FileChange(".harness/managed-files.json", (json.dumps(managed, indent=2) + "\n").encode("utf-8")))
    return TemplateBundle(version, tuple(changes))
