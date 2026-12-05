"""Structured results for preview and application."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from typing import Literal


Outcome = Literal["create", "update", "unchanged", "conflict", "created", "updated"]


@dataclass(frozen=True)
class FileResult:
    path: str
    outcome: Outcome
    detail: str = ""


@dataclass
class Report:
    results: list[FileResult] = field(default_factory=list)

    @property
    def has_conflicts(self) -> bool:
        return any(item.outcome == "conflict" for item in self.results)

    def to_json(self) -> str:
        return json.dumps({"results": [asdict(item) for item in self.results]}, indent=2)

    def to_text(self) -> str:
        return "\n".join(
            f"{item.outcome}: {item.path}" + (f" ({item.detail})" if item.detail else "")
            for item in self.results
        )

