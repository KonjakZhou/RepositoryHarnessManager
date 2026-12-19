# RepositoryHarnessManager

RepositoryHarnessManager 是一个本地命令行工具，用来在代码仓库中建立和维护工程规范。它内置面向 Codex 的模板。当前已完成第 1–5 阶段，支持安全初始化、健康检查、生成模块索引、恢复任务上下文，以及识别通用、Python 和 Node.js 项目。

## 项目命名

本机的项目主目录是 `/Users/bwmac0/Documents/code/github/RepositoryHarnessManager`。产品和发行包均名为 `RepositoryHarnessManager`，命令行入口为 `RepositoryHarnessManager` 和 `RHM`，Python 导入名为 `repository_harness_manager`。当前版本为 `0.1.0`。

## 安装与运行

需要 Python 3.11 或更高版本。在项目根目录运行：

```sh
python3 -m pip install -e .
RepositoryHarnessManager --help
RepositoryHarnessManager --version
```

核心功能在运行时仅依赖 Python 标准库。构建和安装使用 setuptools。

本地开发使用 Conda。`environment.yml` 声明了 Python 3.13 和所需的构建工具。如果还没有合适的环境，可以创建并使用名为 `RHM` 的环境：

```sh
conda env create --file environment.yml
conda run -n RHM python -m pip install --no-deps -e .
conda run -n RHM python -m unittest discover -s tests -v
```

在任意目录运行 `conda activate RHM` 即可激活环境。本机环境位于 `~/.conda/envs/RHM`，与仓库分开管理，移动仓库无需迁移 Python。该环境最初通过离线克隆创建，Conda 的 base 环境没有改动。

## 命令行用法

在交互终端中，初始化、接入和同步会先显示计划。发生冲突时，可逐项或批量覆盖、跳过，也可按需查看差异。检查最终计划后输入 `y` 执行，输入 `n` 或回车取消。

使用 `--dry-run` 可只查看计划。脚本和 `--json` 模式默认预览，添加 `--yes` 才执行（`--apply` 仍可用）。非交互执行遇到冲突时，须明确指定 `--on-conflict=overwrite` 或 `--on-conflict=skip`。退出码 `0` 表示成功或正常退出，`1` 表示健康或任务问题，`2` 表示参数、配置或读写错误，`3` 表示冲突阻止了全部或部分操作，`130` 表示用户中断。

```sh
RepositoryHarnessManager init ./new-project --description "Project goal"
RepositoryHarnessManager init ./new-project --description "Project goal" --dry-run
RepositoryHarnessManager adopt ./existing-project
RepositoryHarnessManager adopt ./existing-project --yes --on-conflict=skip
RepositoryHarnessManager doctor ./existing-project
RepositoryHarnessManager status ./existing-project
RepositoryHarnessManager sync ./existing-project
RepositoryHarnessManager sync ./existing-project --json --dry-run
RepositoryHarnessManager resume ./existing-project
```

- `init` 用于新目录或除 `.git` 外为空的目录。`adopt` 用于已有项目。两者都保留现有内容，遇到模板路径冲突会停止。
- 自动识别通过读取 Python 和 Node.js 的标志文件完成，无需执行目标项目代码。两者同时存在时会选用 `mixed`，也可以通过 `--profile` 手动指定。初始化后的架构尚未审核，模块登记表为空。Codex 的 `project-bootstrap` 技能可引导人工确认产品目标和业务边界。
- `doctor` 检查 JSON 状态、受管理文件的完整性、已批准模块的路径、受支持的技术栈配置和必备文档。它会报告未登记的源码目录、引用了其他已登记模块却未声明的依赖，以及受模板管理文件的改动。静态导入扫描可能漏掉动态导入、别名和部分语言特有的解析规则。项目登记表、产品简介等标记为 `editable` 的文件可以按需修改。
- `status` 查看项目、当前任务和检查结果。
- `sync` 根据模块登记表生成 `docs/architecture/modules.md`。只有当前索引与记录的哈希一致时，才会更新索引及其清单。它会报告发现的不一致，模块定义和批准仍由项目维护者决定。
- `resume` 从 `.harness/state.json` 读取当前任务 ID，并返回对应的 Markdown 任务记录和仓库状态。

如果目标仓库已有自己的 `AGENTS.md`，用 `RHM adopt ./existing-project --keep-agents` 可以直接保留它。首次接入时，跳过的文件不会被纳入管理清单。同步时，模块索引和对应的清单记录一起更新或一起跳过。已有管理清单损坏时，先根据提示修复清单，再重新运行命令。

对未接入的项目运行 `sync` 时，交互终端会询问是否进入 `adopt`，接入仍需确认写入。对已接入的项目再次运行 `adopt` 时，终端会提示项目已经接入，并在批量覆盖前列出可能被替换的文件。

对于 Node.js 项目，RHM 会报告 TypeScript 和 pnpm 的配置文件，以及 Electron、React、TypeScript、Vite 等已声明的依赖。它会根据 `package.json` 声明的包管理器建议可用的 `test`、`lint`、`check` 和 `build` 命令。如果没有声明，则尝试从锁文件识别唯一的包管理器，无法确定时使用 npm。RHM 只给出建议，不会执行这些脚本。

## 内置仓库模板

`templates.base` 提供一套不依赖特定技术栈的仓库工程约定。它包含简短的 `AGENTS.md`、带版本的模块登记表 `.harness/project.json`、架构和产品文档、任务状态记录位置，以及六项 Codex 技能。模板生成时，架构尚未审核，模块登记表为空，业务信息需由实际项目补充并审核。这套以 Codex 为主的基础模板不包含 `CLAUDE.md` 或 `openspec/`。

只读渲染器会返回拟生成的文件，以及写入 `.harness/managed-files.json` 的 SHA-256 记录：

```python
from pathlib import Path
from repository_harness_manager.templates.renderer import render_base
from repository_harness_manager.core.transaction import Transaction

bundle = render_base("example-project")
operation = Transaction(Path("example-project"), list(bundle.changes))
print(operation.preview().to_text())
# 检查目标路径和预览结果后，再应用改动。
print(operation.apply().to_text())
```

也可以在 Python 代码中直接调用渲染器。它根据传入的信息生成模板，无需检查目标项目或推断其架构。

## 核心 API

- `config` 读取带版本的 JSON 配置，校验模块依赖，并以不覆盖现有文件的方式保存配置。
- `filesystem` 校验相对于仓库根目录的路径，比较文件内容，原子地创建或复制文件，并为预览生成统一格式的文本差异。
- `git` 以只读方式检查 Git 仓库、分支和工作区状态。
- `reporting` 提供结构化的文件操作结果，支持文本和 JSON 输出。
- `transaction` 预览改动，提前检查冲突，原子创建文件或在哈希验证通过后更新文件，并在后续步骤失败时尽力回滚。

```python
from pathlib import Path
from repository_harness_manager.core.transaction import FileChange, Transaction

operation = Transaction(Path("my-repository"), [FileChange("docs/example.md", b"Hello\n")])
print(operation.preview().to_text())
# 在面向用户的流程中，先检查预览，再应用改动。
print(operation.apply().to_text())
```

已有文件与目标内容相同时保持原样。内容不同时，更新操作必须提供与现有文件完全匹配的 SHA-256 基准值，否则会报告冲突。创建文件时先完整写入临时文件，再通过硬链接原子地放到目标路径。更新时会在验证基准值后用临时文件替换目标。如果后续步骤失败，只会恢复内容仍与本次操作写入时一致的文件。其他进程并发修改路径仍可能干扰这些操作，实现也没有将目录同步到磁盘以保证断电后的持久性。

## 测试

```sh
python3 -m unittest discover -s tests -v
```

CI 会分别在 Python 3.11、3.12 和 3.13 上运行测试，再安装软件包，检查两个 CLI 入口，并验证安装后的模板资源可以加载。

## 依赖说明

项目要求 Python 3.11 或更高版本，本地 `RHM` Conda 环境使用 Python 3.13。运行和测试只使用 Python 标准库，没有第三方 Python 运行依赖。仓库检查和 Git 集成测试需要 Git 命令行工具。构建和安装需要 pip、`setuptools>=68` 和 wheel。

- `pyproject.toml` 声明软件包元数据、运行依赖和构建要求。
- `requirements.txt` 明确记录没有第三方运行依赖。
- `requirements-dev.txt` 列出构建和开发依赖。测试使用标准库的 `unittest`。
- `environment.yml` 声明 Conda 环境名、Python 版本和所需工具。

在本机运行 Python 前，先用 `conda env list` 查看现有环境，并优先复用合适的环境。使用项目的开发环境时运行：

```sh
conda activate RHM
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation --no-deps -e .
python -m unittest discover -s tests -v
```

只有缺少合适环境时才根据 `environment.yml` 创建新环境。请勿将项目依赖安装到 Conda 的 base 环境中。
