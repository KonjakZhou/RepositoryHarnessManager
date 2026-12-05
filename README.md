# RepositoryHarnessManager

Repository-native engineering harness with a Codex-first template and a local CLI. Phases 1–5 include safe setup, health checks, a derived module index, task recovery, and Generic/Python/Node.js stack inspection.

## Name mapping

The canonical project directory is `/Users/bwmac0/Documents/code/github/RepositoryHarnessManager`. The product and distribution are named `RepositoryHarnessManager`; CLI commands are `RepositoryHarnessManager` and `RHM`. The Python import package is `repository_harness_manager`. The version is `0.1.0`.

## Install and run

Requires Python 3.11 or newer. From this directory:

```sh
python3 -m pip install -e .
RepositoryHarnessManager --help
RepositoryHarnessManager --version
```

The core uses only the Python standard library at runtime. Build installation uses setuptools.

For local development, `environment.yml` declares a Conda environment with Python 3.13 and the build tools. Create it without changing Conda's base environment, then install this project into that environment:

```sh
conda env create --file environment.yml
conda run -n RHM python -m pip install --no-deps -e .
conda run -n RHM python -m unittest discover -s tests -v
```

Use `conda activate RHM` from any directory to activate the named environment at `~/.conda/envs/RHM`. The environment is managed separately from the repository so moving the repository does not require moving Python. It was created using offline cloning; base packages were not changed.

## CLI workflows

All setup and sync commands preview changes by default. Review the output, then repeat the command with `--apply`. `--json` is available for structured output. Exit code 0 means success, 1 means a health or task-state problem, 2 means an invalid operation, and 3 means a file conflict.

```sh
RepositoryHarnessManager init ./new-project --description "Project goal"
RepositoryHarnessManager init ./new-project --description "Project goal" --apply
RepositoryHarnessManager adopt ./existing-project
RepositoryHarnessManager adopt ./existing-project --apply
RepositoryHarnessManager doctor ./existing-project
RepositoryHarnessManager status ./existing-project
RepositoryHarnessManager sync ./existing-project
RepositoryHarnessManager sync ./existing-project --apply
RepositoryHarnessManager resume ./existing-project
```

`init` accepts a new or otherwise empty directory; `adopt` accepts an existing one. Both preserve existing content and stop on a conflicting template path. Python and Node.js markers are inspected without running project code. A `mixed` profile is selected when both are present; `--profile` can override automatic detection. The architecture begins unreviewed with an empty module registry. The Codex `project-bootstrap` skill guides the human review of product intent and domain boundaries.

`doctor` validates JSON state, managed-file integrity, approved module paths, the supported stack files, and required documents. It warns about source directories that have no registry entry, Python/Node.js imports that point to undeclared registered modules, and edits to template-managed files. Static import scanning is conservative: dynamic imports, aliases, and some language-specific resolution rules may be missed. Edits to files designated `editable`, such as the project registry and product brief, are expected. `sync` derives `docs/architecture/modules.md` from the registry and can update that file and its manifest only while the index still matches its recorded hash. It reports discovered drift but does not guess or auto-approve domain modules. `resume` reads the active task ID from `.harness/state.json`, the corresponding Markdown task record, and current repository status.

## Bundled repository template

`templates.base` contains a stack-independent engineering contract for an eventual target repository. It includes a short `AGENTS.md`, a versioned `.harness/project.json` module registry, architecture and product docs, task state locations, and six focused Codex skills. The architecture starts unreviewed and the module registry starts empty; domain facts must be supplied by the actual project and reviewed. `CLAUDE.md` and `openspec/` are not part of this Codex-first base template.

The read-only renderer returns proposed files and SHA-256 records for `.harness/managed-files.json`:

```python
from pathlib import Path
from repository_harness_manager.templates.renderer import render_base
from repository_harness_manager.core.transaction import Transaction

bundle = render_base("example-project")
operation = Transaction(Path("example-project"), list(bundle.changes))
print(operation.preview().to_text())
# Apply only after reviewing the destination and preview.
print(operation.apply().to_text())
```

The renderer is also available as a library. It does not inspect a project or infer architecture.

## Core API

The `core` package provides:

- `config`: versioned JSON loading, module dependency validation, and create-only saving.
- `filesystem`: root-relative path checks, content comparison, and atomic create without replacement.
- `filesystem` also provides atomic copying and a unified text diff for previews.
- `git`: read-only repository, branch, and working-tree status inspection.
- `reporting`: structured file results with text and JSON output.
- `transaction`: preview, conflict preflight, atomic create or hash-guarded update, and best-effort rollback if a later step fails.

Example:

```python
from pathlib import Path
from repository_harness_manager.core.transaction import FileChange, Transaction

operation = Transaction(Path("my-repository"), [FileChange("docs/example.md", b"Hello\n")])
print(operation.preview().to_text())
# Review the preview before applying in a user-facing workflow.
print(operation.apply().to_text())
```

Existing files with different content cause a conflict unless an update supplies the exact recorded SHA-256 baseline. Identical files are unchanged. Each new file is fully written to a temporary file and published with an atomic hard link. Updates use a temporary file and replace after checking the baseline. If a later step fails, changed files are restored when their content still matches what the transaction wrote. This is a filesystem foundation, not a durable database transaction; unrelated processes changing paths concurrently can still interfere, and this implementation does not synchronize directories to disk for power-loss durability.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

CI runs the tests on Python 3.11, 3.12, and 3.13, then installs the package, checks both CLI options, and loads the installed template resources.


## Dependency declarations

Python 3.11+ is required; the local RHM Conda environment uses Python 3.13. Runtime and tests use only the standard library. Git CLI must be available for repository inspection and Git integration tests. Build/install tools are pip, setuptools>=68, and wheel.

- `pyproject.toml`: canonical package metadata and runtime/build requirements.
- `requirements.txt`: explicitly records that there are no third-party runtime dependencies.
- `requirements-dev.txt`: build/development Python requirements; unittest requires no extra package.
- `environment.yml`: named Conda environment and Python/tool requirements.

Before running local Python, inspect `conda env list` and reuse a suitable environment. To use this project’s environment:

```sh
conda activate RHM
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation --no-deps -e .
python -m unittest discover -s tests -v
```

Create the environment from `environment.yml` only if a suitable one is not already available. Do not install project dependencies into base.
