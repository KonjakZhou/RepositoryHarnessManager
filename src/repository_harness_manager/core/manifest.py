"""Validate the managed-file records before changing them."""

import json
from pathlib import PurePath

MANIFEST_PATH = ".harness/managed-files.json"


def parse_manifest(content: bytes) -> dict:
    try:
        manifest = json.loads(content)
        if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
            raise ValueError("invalid schema")
        records = manifest.get("files")
        if not isinstance(records, list):
            raise ValueError("missing file list")
        paths = set()
        for record in records:
            path = record.get("path") if isinstance(record, dict) else None
            if not isinstance(path, str) or not path:
                raise ValueError("invalid path")
            relative = PurePath(path)
            checksum = record.get("sha256")
            if (relative.is_absolute() or ".." in relative.parts or path != relative.as_posix()
                    or not relative.parts or path == MANIFEST_PATH or path in paths
                    or not isinstance(checksum, str) or len(checksum) != 64
                    or any(character not in "0123456789abcdef" for character in checksum)
                    or record.get("mode") not in (None, "managed", "editable")):
                raise ValueError(f"invalid record: {path}")
            paths.add(path)
        return manifest
    except ValueError as error:
        raise ValueError(f"管理清单无效，请修复 {MANIFEST_PATH} 后重试（{error}）") from error
