"""User-facing commands for repository setup and maintenance."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import __version__
from .core.filesystem import FileConflictError, UnsafePathError, diff_file
from .core.git import GitError
from .core.manifest import MANIFEST_PATH
from .core.reporting import Report
from .core.transaction import Transaction
from .templates.renderer import TemplateError
from .workflows.health import inspect_repository, resume_context
from .workflows.install import InstallError, plan_install
from .workflows.sync import INDEX_PATH, plan_sync

PRODUCT_NAME = "RepositoryHarnessManager"
OUTCOMES = {"create": "新增", "update": "更新", "unchanged": "保留", "conflict": "冲突",
            "created": "已新增", "updated": "已更新", "skipped": "已跳过"}
STATUSES = {"planned": "仅预览", "completed": "已完成", "partial": "部分完成",
            "cancelled": "已取消", "unchanged": "无需改动", "blocked": "遇到未解决冲突"}
OVERWRITE_DETAILS = {
    ".harness/project.json": "项目配置及模块登记表",
    ".harness/state.json": "任务状态（包括活动任务）",
}
FINDINGS = {
    "stack": "技术栈配置异常", "config": "项目配置不可用", "profile-drift": "技术栈与登记不一致",
    "module-missing": "已登记模块的路径缺失", "module-path": "模块路径无效",
    "dependency-drift": "发现未登记的模块依赖", "dependency-scan": "依赖扫描遇到问题",
    "managed-missing": "受管理文件缺失", "managed-modified": "受管理文件内容已变化",
    "managed-path": "受管理文件路径无效", "manifest": "管理清单不可用",
    "state": "任务状态不可用", "task-missing": "活动任务记录缺失",
    "required-missing": "必备文档缺失", "unregistered-path": "源代码目录尚未登记",
}


def _finding_text(item) -> str:
    severity = "错误" if item.severity == "error" else "警告"
    label = FINDINGS.get(item.code, item.code)
    return f"{severity} · {label} · {item.path or '项目根目录'}（{item.message}）"


def _confirm(prompt: str) -> bool:
    while True:
        answer = _ask(prompt)
        if answer in ("y", "yes", "n", "no", ""):
            return answer in ("y", "yes")
        print("请输入 y 或 n。")



def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=PRODUCT_NAME, description="管理仓库工程模板及项目状态。")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")
    for command in ("init", "adopt", "sync", "doctor", "status", "resume"):
        item = sub.add_parser(command, help={"init": "初始化新项目", "adopt": "接入已有项目", "sync": "同步模块索引", "doctor": "检查项目健康状态", "status": "查看项目状态", "resume": "恢复当前任务上下文"}[command])
        item.add_argument("path", nargs=None if command == "init" else "?", default=None if command == "init" else ".")
        item.add_argument("--json", action="store_true", help="输出纯 JSON；默认只预览写入计划")
        if command in ("init", "adopt", "sync"):
            group = item.add_mutually_exclusive_group()
            group.add_argument("--yes", "--apply", dest="yes", action="store_true", help="确认执行计划；--apply 为兼容别名")
            group.add_argument("--dry-run", action="store_true", help="仅显示计划")
            item.add_argument("--on-conflict", choices=("overwrite", "skip"), help="非交互冲突策略")
        if command in ("init", "adopt"):
            item.add_argument("--name", help="项目名称，默认取目录名")
            item.add_argument("--description", default="", help="项目简介")
            item.add_argument("--profile", choices=("auto", "generic", "python", "node", "mixed"), default="auto")
        if command == "adopt":
            item.add_argument("--keep-agents", action="store_true", help="保留现有 AGENTS.md")
    return parser


def _interactive(args: argparse.Namespace) -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty() and not args.json and not getattr(args, "dry_run", False) and not getattr(args, "yes", False)


def _ask(prompt: str, *, eof: str = "") -> str:
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return eof


def _output(value: dict, as_json: bool, lines: list[str]) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False) if as_json else "\n".join(lines))


def _not_adopted(root: Path) -> bool:
    harness = root / ".harness"
    if harness.is_symlink() or (harness.exists() and not harness.is_dir()):
        return False
    metadata = (root / ".harness/project.json", root / ".harness/state.json", root / MANIFEST_PATH)
    return all(not path.exists() and not path.is_symlink() for path in metadata)


def _sync_before_adopt(args: argparse.Namespace, root: Path, interactive: bool) -> int:
    message = "此项目尚未接入 RHM，请先运行 adopt，再执行 sync。"
    if interactive:
        print(message)
        if _confirm("现在进入 adopt 接入此目录？[y/N] "):
            next_args = build_parser().parse_args(["adopt", str(root)])
            return _write(next_args, original="sync")
        print("已取消，未修改文件。")
        return 0
    value = {"mode": "sync", "root": str(root), "status": "failed", "error": message,
             "applied": False, "results": [], "summary": {"planned": 0, "skipped": 0},
             "next_actions": ["adopt"]}
    _output(value, args.json, [message, f"下一步：adopt {root}"])
    return 2


def _overwrite_lines(paths: list[str]) -> list[str]:
    lines = []
    for path in paths:
        detail = OVERWRITE_DETAILS.get(path)
        lines.append(f"  {path}" + (f"（{detail}）" if detail else ""))
    return lines


def _choices(plan, preview: Report, hashes: dict[str, str], args: argparse.Namespace,
             interactive: bool) -> tuple[dict[str, str], bool]:
    choices = {}
    bulk = None
    for result, change in zip(preview.results, plan.transaction.changes):
        if result.outcome != "conflict" or change.path == MANIFEST_PATH:
            continue
        target = plan.root / change.path
        allowed = change.path in hashes
        if change.path in OVERWRITE_DETAILS and interactive:
            print(f"覆盖 {change.path} 会替换现有{OVERWRITE_DETAILS[change.path]}。")
        policy = bulk or args.on_conflict
        if policy:
            if policy == "skip" or allowed:
                choices[change.path] = policy
                continue
            if not interactive:
                continue
        if not interactive:
            continue
        reason = "已有文件与计划内容不同" if allowed else "目标不可读取或不是普通文件"
        while True:
            option = _ask(f"冲突 {change.path}（{reason}），选择 [o]覆盖 [s]跳过 [a]全部覆盖 [k]全部跳过 [d]查看差异 [q]取消（默认跳过）：", eof="q")
            if option == "d":
                if allowed:
                    try:
                        if target.is_symlink() or sha256(target.read_bytes()).hexdigest() != hashes[change.path]:
                            raise FileConflictError(f"文件在选择期间发生变化，请重新预览：{change.path}")
                        print(diff_file(target, change.content) or "内容没有文本差异")
                    except (UnicodeError, OSError):
                        print("无法展示文本差异")
                else:
                    print("目标不是可比较的普通文件")
            elif option in ("", "s", "k"):
                choices[change.path] = "skip"
                if option == "k":
                    bulk = "skip"
                break
            elif option in ("o", "a"):
                if not allowed:
                    print("无法覆盖此路径，请跳过或取消")
                    continue
                choices[change.path] = "overwrite"
                if option == "a":
                    bulk = "overwrite"
                break
            elif option == "q":
                return choices, True
            else:
                print("请输入菜单中的选项")
    return choices, False


def _write(args: argparse.Namespace, *, original: str | None = None) -> int:
    command = args.command
    interactive = _interactive(args)
    if command in ("init", "adopt"):
        try:
            plan = plan_install(command, Path(args.path), name=args.name, profile=args.profile,
                                description=args.description, keep_agents=getattr(args, "keep_agents", False))
        except InstallError as error:
            if command == "init" and "must be empty" in str(error) and interactive:
                print("目标目录已有内容。")
                if _confirm("改用 adopt 接入此目录？[y/N] "):
                    args.command = "adopt"
                    return _write(args, original=original or "init")
                print("已取消，未修改文件。")
                return 0
            raise
    else:
        root = Path(args.path).expanduser().resolve()
        if root.is_dir() and _not_adopted(root):
            return _sync_before_adopt(args, root, interactive)
        plan = plan_sync(root)
    preview = plan.preview()
    display = plan.selected({}).preview() if command in ("init", "adopt") else preview
    already_adopted = command == "adopt" and (plan.root / MANIFEST_PATH).is_file()
    print_lines = []
    if already_adopted:
        print_lines.append("此项目已接入 RHM。再次接入时，覆盖会用本次计划生成的内容替换现有文件。")
    print_lines.append(f"计划改动（尚未执行） · {command}: {plan.root}")
    print_lines.extend(f"  {OUTCOMES[item.outcome]}  {item.path}" for item in display.results)
    print_lines.append(f"共 {len(display.results)} 项")
    if command in ("init", "adopt"):
        print_lines.extend(f"  建议命令：{item}" for item in plan.stack.commands)
    if not args.json:
        print("\n".join(print_lines))
    # Record the versions presented before asking for conflict choices.
    conflict_hashes = {}
    if args.yes or interactive:
        for item in preview.results:
            target = plan.root / item.path
            if item.outcome == "conflict" and not target.is_symlink() and target.is_file():
                try:
                    conflict_hashes[item.path] = sha256(target.read_bytes()).hexdigest()
                except OSError:
                    continue
        if already_adopted and conflict_hashes and (interactive or (not args.json and args.on_conflict == "overwrite")):
            print("批量覆盖会替换以下可覆盖的冲突文件；已选择跳过的文件除外：")
            print("\n".join(_overwrite_lines(list(conflict_hashes))))
        choices, cancelled = _choices(plan, preview, conflict_hashes, args, interactive)
    else:
        choices, cancelled = {}, False
    if command == "sync" and choices.get(INDEX_PATH) == "skip":
        choices = {change.path: "skip" for change in plan.transaction.changes}
    unresolved = [item.path for item in preview.results if item.outcome == "conflict"
                  and item.path not in choices and item.path != MANIFEST_PATH]
    if command == "sync" and any(item.path == MANIFEST_PATH and item.outcome == "conflict" for item in preview.results):
        unresolved.append(MANIFEST_PATH)
    if cancelled:
        status = "cancelled"
        transaction = Transaction(plan.root, [])
    elif unresolved:
        status = "blocked"
        transaction = Transaction(plan.root, [])
    else:
        if command in ("init", "adopt"):
            transaction = plan.selected(choices, hashes=conflict_hashes)
        else:
            transaction = plan.transaction.with_choices(choices, hashes=conflict_hashes)
        status = "planned"
    selected = transaction.preview()
    if status == "planned" and selected.has_conflicts:
        status = "blocked"
        unresolved.extend(item.path for item in selected.results if item.outcome == "conflict")
    remaining = [item for item in selected.results if item.outcome in ("create", "update")]
    overwrites = [item.path for item in remaining if choices.get(item.path) == "overwrite"]
    skipped = sorted(path for path, choice in choices.items() if choice == "skip")
    if status == "planned" and not remaining:
        status = "partial" if skipped else "unchanged"
    if status == "planned" and interactive:
        print(f"最终计划：改动 {len(remaining)} 项，跳过 {len(skipped)} 项")
        for item in remaining:
            label = "覆盖" if choices.get(item.path) == "overwrite" else OUTCOMES[item.outcome]
            detail = OVERWRITE_DETAILS.get(item.path) if label == "覆盖" else None
            print(f"  {label}  {item.path}" + (f"（替换现有{detail}）" if detail else ""))
        for path in skipped:
            print(f"  跳过  {path}")
        if not _confirm("执行以上改动？[y/N] "):
            status = "cancelled"
    applied = False
    health = None
    if status == "planned" and (args.yes or interactive):
        selected = transaction.apply(expected=selected)
        applied = any(item.outcome in ("created", "updated") for item in selected.results)
        health = inspect_repository(plan.root)
        status = "partial" if skipped and not health.healthy else "completed"
    value = {"mode": command, "root": str(plan.root), "applied": applied,
             "status": status, "summary": {"planned": len(remaining), "skipped": len(skipped)},
             "next_actions": ["检查跳过文件并重新运行命令"] if skipped else [],
             "results": ([asdict(item) for item in (display if status == "blocked" else selected).results]
                         + [{"path": path, "outcome": "skipped", "detail": ""} for path in skipped
                            if status != "blocked"])}
    if command in ("init", "adopt"):
        value.update(detected_profile=plan.stack.profile, selected_profile=args.profile if args.profile != "auto" else plan.stack.profile,
                     git_clean=None if plan.git is None else plan.git.clean, signals=plan.stack.signals,
                     commands=plan.stack.commands, findings=plan.stack.findings, preserved_agents=plan.preserved_agents)
        if command == "adopt":
            value.update(already_adopted=already_adopted, overwrites=overwrites)
    else:
        value["findings"] = [asdict(item) for item in plan.health.findings]
    if original:
        value["origin_command"] = original
    lines = [f"结果：{STATUSES[status]}", f"目标：{plan.root}"]
    if unresolved:
        lines.append("未解决冲突：" + ", ".join(unresolved))
        if status == "blocked":
            lines.append("未写入文件。可在交互终端处理冲突，或用 --yes 和 --on-conflict 指定处理方式。")
            value["next_actions"].append("在交互终端处理冲突，或为 --yes 指定 --on-conflict")
    if skipped:
        lines.append("跳过：" + ", ".join(skipped))
    if status == "planned":
        lines.append("尚未执行。交互终端中确认，或使用 --yes 执行。")
    if applied and health is not None:
        value["health"] = health.to_dict()
        lines.append("已执行：" + ", ".join(item.path for item in remaining))
        lines.append("健康检查：" + ("通过" if health.healthy else "仍有问题，请运行 doctor"))
        lines.extend(_finding_text(item) for item in health.findings if item.severity == "error")
        if not health.healthy:
            value["next_actions"].append("运行 doctor 检查剩余问题")
        elif command in ("init", "adopt"):
            lines.append("下一步：检查 docs/architecture/overview.md，确认项目架构和模块边界。")
            value["next_actions"].append("检查 docs/architecture/overview.md，确认项目架构和模块边界")
    _output(value, args.json, lines)
    return 3 if status in ("blocked", "partial") else 1 if health and not health.healthy else 0


def _read(args: argparse.Namespace, *, allow_next: bool = True, original: str | None = None) -> int:
    report = inspect_repository(Path(args.path))
    root = report.root
    action = "adopt" if _not_adopted(root) else None
    if args.command == "doctor" and not action and report.config:
        try:
            if any(item.outcome in ("create", "update", "conflict") for item in plan_sync(root).preview().results):
                action = "sync"
        except (ValueError, OSError):
            pass
    if args.command == "status":
        action = action or ("resume" if report.state and report.state.get("active_task") and not any(item.code == "task-missing" for item in report.findings) else "doctor" if report.findings else None)
    if args.command == "resume":
        context = resume_context(root)
        action = action or ("doctor" if context.get("message") in ("Active task record is unavailable", "Task state is unavailable") else None)
        value = dict(context, next_actions=[action] if action else [])
        messages = {"No active task": "没有活动任务", "Task state is unavailable": "任务状态不可用",
                    "Active task record is unavailable": "活动任务记录不可用"}
        lines = ["任务上下文", context.get("task", messages.get(context.get("message"), ""))]
        if report.git:
            lines.append(f"仓库分支：{report.git.branch}，工作区{'干净' if report.git.clean else '有改动'}")
    else:
        value = dict(report.to_dict(), next_actions=[action] if action else [])
        if args.command == "doctor":
            lines = [f"健康检查：{'通过' if report.healthy else '发现问题'}"]
            lines += [_finding_text(item) for item in report.findings]
        else:
            lines = [f"项目状态：{report.config.name if report.config else '未接入'}",
                     f"技术栈：{report.stack.profile}",
                     f"模块数：{len(report.config.modules) if report.config else 0}",
                     f"活动任务：{report.state.get('active_task') if report.state else '无'}",
                     f"问题数：{len(report.findings)}"]
    if action:
        lines.append(f"下一步：{action} {root}")
    if original:
        value["origin_command"] = original
        value["mode"] = args.command
    _output(value, args.json, lines)
    if action and allow_next and _interactive(args) and _confirm(f"现在执行 {action}？[y/N] "):
        next_args = build_parser().parse_args([action, str(root)])
        return _write(next_args, original=args.command) if action in ("adopt", "sync") else _read(next_args, allow_next=False, original=args.command)
    return (0 if report.healthy else 1) if args.command == "doctor" else (0 if report.config else 1) if args.command == "status" else 0 if value.get("task") or value.get("message") == "No active task" else 1


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command is None:
        build_parser().print_help()
        return 0
    try:
        return _write(args) if args.command in ("init", "adopt", "sync") else _read(args)
    except KeyboardInterrupt:
        print("\n已取消", file=sys.stderr)
        return 130
    except (FileConflictError, UnsafePathError, GitError, TemplateError, InstallError, OSError, ValueError) as error:
        if args.json:
            _output({"mode": args.command, "status": "failed", "error": str(error),
                     "applied": False, "results": [], "summary": {}, "next_actions": []}, True, [])
        else:
            print(f"错误：{error}", file=sys.stderr)
        return 3 if isinstance(error, FileConflictError) else 2
