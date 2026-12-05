"""Conservative static evidence for dependencies between registered modules."""

from __future__ import annotations

import ast
from pathlib import Path
import re


_JS_IMPORT = re.compile(r"(?:\bfrom\s*|\bimport\s*|\brequire\s*\(\s*)['\"]([^'\"]+)['\"]")


def observed_dependencies(root: Path, modules: list[dict], profile: str) -> tuple[set[tuple[str, str]], list[str]]:
    """Return only references that can be mapped to known module paths."""
    root = Path(root).resolve()
    module_paths = {item["id"]: root / item["path"] for item in modules}
    python_names = {item["id"]: Path(item["path"]).name for item in modules}
    found: set[tuple[str, str]] = set()
    errors: list[str] = []
    for source in modules:
        source_id = source["id"]
        directory = module_paths[source_id]
        if not directory.is_dir() or directory.is_symlink():
            continue
        if profile in ("python", "mixed"):
            for file in directory.rglob("*.py"):
                if file.is_symlink() or "__pycache__" in file.parts:
                    continue
                try:
                    tree = ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
                except (SyntaxError, UnicodeError, OSError) as error:
                    errors.append(f"could not inspect {file.relative_to(root)}: {error}")
                    continue
                imports: set[str] = set()
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        imports.update(alias.name for alias in node.names)
                    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                        imports.add(node.module)
                for target_id, target_name in python_names.items():
                    if target_id != source_id and any(name == target_name or name.startswith(target_name + ".") or name == "src." + target_name or name.startswith("src." + target_name + ".") for name in imports):
                        found.add((source_id, target_id))
        if profile in ("node", "mixed"):
            for file in directory.rglob("*"):
                if file.suffix not in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs") or file.is_symlink():
                    continue
                try:
                    text = file.read_text(encoding="utf-8")
                except (UnicodeError, OSError) as error:
                    errors.append(f"could not inspect {file.relative_to(root)}: {error}")
                    continue
                for specifier in _JS_IMPORT.findall(text):
                    if not specifier.startswith("."):
                        continue
                    destination = (file.parent / specifier).resolve()
                    for target_id, target_path in module_paths.items():
                        if target_id != source_id and (destination == target_path or target_path in destination.parents):
                            found.add((source_id, target_id))
    return found, errors
