"""User-facing commands for repository setup and maintenance."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from . import __version__
from .core.filesystem import FileConflictError, UnsafePathError
from .core.git import GitError
from .templates.renderer import TemplateError
from .workflows.health import inspect_repository, resume_context
from .workflows.install import InstallError, plan_install
from .workflows.sync import plan_sync


PRODUCT_NAME = "RepositoryHarnessManager"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=PRODUCT_NAME, description="Manage a repository engineering harness.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")
    for command in ("init", "adopt"):
        item = sub.add_parser(command, help="Prepare a new repository" if command == "init" else "Add a harness to an existing repository")
        item.add_argument("path", nargs=None if command == "init" else "?", default=None if command == "init" else ".")
        item.add_argument("--name", help="Project name (defaults to target directory name)")
        item.add_argument("--description", default="", help="Confirmed one-line project description")
        item.add_argument("--profile", choices=("auto", "generic", "python", "node", "mixed"), default="auto")
        item.add_argument("--apply", action="store_true", help="Apply the reviewed preview; default is preview only")
        item.add_argument("--json", action="store_true", help="Output structured JSON")
    for command in ("doctor", "sync", "status", "resume"):
        item = sub.add_parser(command, help={"doctor": "Check harness health", "sync": "Refresh the derived module index", "status": "Show project and task status", "resume": "Show context for the active task"}[command])
        item.add_argument("path", nargs="?", default=".")
        item.add_argument("--json", action="store_true", help="Output structured JSON")
        if command == "sync":
            item.add_argument("--apply", action="store_true", help="Apply only when managed files match their recorded hashes")
    return parser


def _output(value: dict, as_json: bool, text: str) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False) if as_json else text)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        if args.command in ("init", "adopt"):
            plan = plan_install(args.command, Path(args.path), name=args.name, profile=args.profile, description=args.description)
            preview = plan.preview()
            report = plan.apply() if args.apply and not preview.has_conflicts else preview
            value = {"mode": args.command, "root": str(plan.root), "applied": args.apply and not preview.has_conflicts,
                     "detected_profile": plan.stack.profile, "selected_profile": args.profile if args.profile != "auto" else plan.stack.profile,
                     "git_clean": None if plan.git is None else plan.git.clean,
                     "signals": plan.stack.signals, "findings": plan.stack.findings,
                     "results": [item.__dict__ for item in report.results]}
            _output(value, args.json, f"{args.command}: {plan.root}\nprofile: {value['selected_profile']}\n" + report.to_text())
            return 3 if preview.has_conflicts else 0
        if args.command == "doctor":
            report = inspect_repository(Path(args.path))
            lines = [f"doctor: {report.root}", f"health: {'ok' if report.healthy else 'errors'}"]
            lines += [f"{item.severity}: {item.code}: {item.path}: {item.message}" for item in report.findings]
            _output(report.to_dict(), args.json, "\n".join(lines))
            return 0 if report.healthy else 1
        if args.command == "status":
            report = inspect_repository(Path(args.path))
            value = report.to_dict()
            project = value["project"] or {}
            _output(value, args.json, f"project: {project.get('name', 'unknown')}\nprofile: {project.get('profile', 'unknown')}\nmodules: {project.get('modules', 0)}\nactive task: {value['active_task'] or 'none'}\nfindings: {len(report.findings)}")
            return 0 if report.config is not None else 1
        if args.command == "resume":
            value = resume_context(Path(args.path))
            _output(value, args.json, value.get("task", value.get("message", "No active task")))
            return 0 if value.get("task") or value.get("message") == "No active task" else 1
        if args.command == "sync":
            plan = plan_sync(Path(args.path))
            preview = plan.preview()
            report = plan.apply() if args.apply and not preview.has_conflicts else preview
            value = {"root": str(plan.root), "applied": args.apply and not preview.has_conflicts,
                     "findings": [item.__dict__ for item in plan.health.findings],
                     "results": [item.__dict__ for item in report.results]}
            notes = "\n".join(f"{item.severity}: {item.code}: {item.path}: {item.message}" for item in plan.health.findings)
            _output(value, args.json, f"sync: {plan.root}\n" + (report.to_text() or "module index is current") + ("\n" + notes if notes else ""))
            return 3 if preview.has_conflicts else 0
    except (FileConflictError, UnsafePathError, GitError, TemplateError, InstallError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 2

